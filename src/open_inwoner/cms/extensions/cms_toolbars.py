from django.contrib.contenttypes.models import ContentType
from django.http import HttpRequest
from django.utils.translation import gettext as _

from cms.cms_toolbars import PAGE_MENU_IDENTIFIER
from cms.models import PageContent
from cms.toolbar_base import CMSToolbar
from cms.toolbar_pool import toolbar_pool
from cms.utils.page_permissions import user_can_change_page
from cms.utils.urlutils import add_url_parameters, admin_reverse

from open_inwoner.cms.navigation.manifest import classify, qualified_url_name

from .models import CommonExtension

# the CMS endpoints that render an object in edit or preview mode
CMS_RENDER_OBJECT_ENDPOINTS = (
    "cms_placeholder_render_object_edit",
    "cms_placeholder_render_object_preview",
)


def get_section_page_content(request: HttpRequest, language: str) -> PageContent | None:
    """
    The published content of the page standing for the section the current view
    belongs to (e.g. 'Mijn vragen'); None if there is no such section or page.
    """
    match = request.resolver_match
    if match is None or not (section := classify(qualified_url_name(match)).section):
        return None

    extension = (
        CommonExtension.objects.filter(section=section)
        .select_related("extended_object")
        .first()
    )
    if not extension:
        return None
    return extension.extended_object.get_content_obj(language, fallback=False) or None


@toolbar_pool.register
class PageContentObjectToolbar(CMSToolbar):
    """
    Set the CMS page's content as the toolbar object when no view has set one.

    Without an object, the toolbar has no edit button on the live page, and no
    structure mode switcher or publish button in edit mode. For regular CMS
    pages, the CMS sets the object itself, so this does nothing. The CMS leaves
    it to the views of an apphook page, and ours don't set one.

    Which content is set depends on how the page is rendered:

    - on the live page, the published content, as the CMS sets for regular pages.
      On a view of a section, that's the page standing for the section (e.g.
      'Mijn vragen'), not the page of the section's app ('Mijn zaken'): the
      section page's own path leads here, so it has no other page to edit from.
    - on the CMS edit and preview endpoints, the version being edited or
      previewed, which needn't be the latest. For an apphook page, these
      endpoints replace the toolbar before rendering the apphook's view, so the
      object can't be set any earlier in the request (e.g. by a middleware).

    This runs when the toolbar is rendered for staff, before the page body and
    before the toolbars add their buttons in `post_template_populate`. Visitors
    don't need an object: placeholders fall back to the published content.
    """

    def populate(self):
        if self.toolbar.obj is not None:
            return

        page_content = self.get_rendered_page_content()
        if page_content:
            self.toolbar.set_object(page_content)

    def get_rendered_page_content(self) -> PageContent | None:
        match = self.request.resolver_match
        if match is not None and match.url_name in CMS_RENDER_OBJECT_ENDPOINTS:
            content_type_id, object_id = match.args
            content_type = ContentType.objects.get_for_id(content_type_id)
            if content_type.model_class() is not PageContent:
                return None
            return PageContent.admin_manager.filter(pk=object_id).first()

        if content := get_section_page_content(self.request, self.current_lang):
            return content

        # page is a lazy object, so `is None` doesn't work
        page = self.request.current_page
        if not page:
            return None
        return page.get_content_obj(self.current_lang, fallback=False) or None


@toolbar_pool.register
class SectionPageMenuToolbar(CMSToolbar):
    """
    Let the page menu manage the page standing for a section on its live views.

    The views of a section (e.g. 'Mijn vragen') are below the root of another app
    (e.g. 'Mijn zaken'). The CMS builds the page menu for the page of that app, and
    disables it. Replace its items by the settings of the section's own page, the
    one the edit button opens. The other items need edit mode, where the CMS
    provides the full menu.
    """

    def populate(self):
        page_content = get_section_page_content(self.request, self.current_lang)
        if not page_content:
            return

        page_menu = self.toolbar.get_menu(PAGE_MENU_IDENTIFIER)
        if not page_menu:
            return

        for item in list(page_menu.items):
            page_menu.remove_item(item)

        page = page_content.page
        user = self.request.user
        language = self.toolbar.request_language
        page_menu.add_modal_item(
            _("Page settings"),
            url=add_url_parameters(
                admin_reverse("cms_pagecontent_change", args=(page_content.pk,)),
                language=language,
            ),
            disabled=not user_can_change_page(user, page=page, site=self.current_site),
            on_close=self.toolbar.REFRESH_PAGE,
        )
        page_menu.add_modal_item(
            _("Advanced settings"),
            url=add_url_parameters(
                admin_reverse("cms_page_advanced", args=(page.pk,)),
                language=language,
            ),
            disabled=not page.has_advanced_settings_permission(user),
        )
        page_menu.disabled = False
