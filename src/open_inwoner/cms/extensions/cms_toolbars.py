from cms.models import PageContent
from cms.toolbar_base import CMSToolbar
from cms.toolbar_pool import toolbar_pool

from open_inwoner.cms.navigation.manifest import classify, qualified_url_name

from .models import CommonExtension
from .services import get_rendered_page_content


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
        if match is not None and (
            section := classify(qualified_url_name(match)).section
        ):
            extension = (
                CommonExtension.objects.filter(section=section)
                .select_related("extended_object")
                .first()
            )
            if extension and (
                content := extension.extended_object.get_content_obj(
                    self.current_lang, fallback=False
                )
            ):
                return content

        return get_rendered_page_content(self.request, self.current_lang)
