from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.utils import display_for_field, display_for_value, unquote
from django.core.exceptions import ImproperlyConfigured
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _

from cms.admin.pageadmin import PageContentAdmin
from cms.extensions import PageExtensionAdmin
from django_prosemirror.fields import ProsemirrorFieldDocument
from djangocms_versioning import versionables
from djangocms_versioning.constants import DRAFT, PUBLISHED
from djangocms_versioning.helpers import version_list_url
from djangocms_versioning.models import Version

from open_inwoner.cms.navigation.manifest import section_choices
from open_inwoner.components.templatetags.render_tags import prosemirror_content

from .constants import Icons
from .forms import (
    PAGE_OPTION_FIELDS,
    PLACEMENT_FIELDS,
    PageSettingsForm,
    condition_label,
    page_settings_form_for,
)
from .models import CommonExtension, PagePlacement
from .services import app_settings_model

# States that djangocms-versioning refuses to delete, see the `forbidden` check in
# its VersionAdmin.delete_selected. Published content should be unpublished first,
# drafts should be discarded.
PROTECTED_STATES = (PUBLISHED, DRAFT)


class VersionAdmin(admin.ModelAdmin):
    """
    Register the concrete Version model so admin listings of related objects render
    a link to it. Notably the user deletion confirmation, where versions authored by
    the user block the deletion via Version.created_by's PROTECT.

    djangocms-versioning registers only the per-content-type proxy models, leaving
    Version itself unregistered and its entries unlinked. Do not subclass its
    VersionAdmin here: that class assumes a proxy model.
    """

    fields = (
        "grouper_link",
        "content",
        "number",
        "state",
        "created_by",
        "created",
        "modified",
    )
    readonly_fields = fields

    # the changelist is not linked anywhere, but it stays reachable by url and its
    # bulk delete would skip the per-version checks below
    actions = None

    # djangocms-versioning ships admin/djangocms_versioning/change_list.html for its
    # own version admin, and django picks that up here based on the app label. It
    # includes a breadcrumb template that only that admin puts in the context, so
    # rendering it from this admin fails. Use the stock template instead.
    change_list_template = "admin/change_list.html"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        # A version cannot be edited here: saving the form would set `state`, which
        # raises because the field is write-protected. Use the actions on the
        # version list to publish, archive or revert a version.
        return False

    def _deletion_error(self, obj):
        """
        Return why `obj` may not be deleted, or None when it may.

        Read the setting rather than djangocms_versioning.conf, which binds it once
        at import time and so never sees a change.
        """
        if not getattr(settings, "DJANGOCMS_VERSIONING_ALLOW_DELETING_VERSIONS", False):
            return _("Deleting versions is disabled.")
        if obj.state in PROTECTED_STATES:
            return _(
                "Draft or published versions cannot be deleted. First unpublish "
                "or use discard for drafts."
            )
        return None

    def change_view(self, request, object_id, form_url="", extra_context=None):
        # hide the delete button for versions that may not be deleted, so nobody is
        # sent to a confirmation page that only refuses
        obj = self.get_object(request, unquote(object_id))
        extra_context = {
            **(extra_context or {}),
            "show_delete": obj is not None and not self._deletion_error(obj),
        }
        return super().change_view(request, object_id, form_url, extra_context)

    def delete_view(self, request, object_id, extra_context=None):
        """
        Refuse to delete published and draft versions, or anything at all when
        DJANGOCMS_VERSIONING_ALLOW_DELETING_VERSIONS is off.

        Deleting a version also deletes its content object, and the page itself when
        it was the last version. Note this cannot be expressed in
        `has_delete_permission`: the deletion confirmation of a related model calls
        it, and a False there replaces the list of blocking versions with a generic
        permissions message.
        """
        obj = self.get_object(request, unquote(object_id))
        error = self._deletion_error(obj) if obj is not None else None
        if error:
            self.message_user(request, error, messages.ERROR)
            return redirect(
                "admin:djangocms_versioning_version_change", object_id=object_id
            )
        return super().delete_view(request, object_id, extra_context)

    @admin.display(description=_("Belongs to"))
    def grouper_link(self, obj):
        """
        Identify the object the version belongs to, e.g. the CMS page.

        The version itself only renders as "Version #<pk>", which says nothing about
        what is being versioned.
        """
        if obj.content is None or not versionables.exists_for_content(obj.content):
            return self.get_empty_value_display()
        return format_html(
            '<a href="{}">{}</a>',
            version_list_url(obj.content),
            obj.grouper,
        )


admin.site.register(Version, VersionAdmin)


class CommonExtensionAdmin(PageExtensionAdmin):
    # deprecated, set from `access_level` on save
    exclude = ("requires_auth", "requires_auth_bsn_or_kvk")

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "menu-icons/",
                self.admin_site.admin_view(self.menu_icons_view),
                name="cms_extensions_menu_icons",
            ),
        ]
        return custom_urls + urls

    def menu_icons_view(self, request):
        context = {
            **self.admin_site.each_context(request),
            "title": _("Menu icons"),
            "icons": Icons.choices,
        }
        return TemplateResponse(request, "admin/menu_icons.html", context)

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        formfield = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "menu_icon":
            formfield.help_text = format_html(
                '{} <a href="{}" target="_blank">{}</a>&nbsp;',
                formfield.help_text,
                reverse("admin:cms_extensions_menu_icons"),
                _("click here to view all available icons"),
            )
        return formfield


admin.site.register(CommonExtension, CommonExtensionAdmin)


# The page's own settings join the CMS's "Page settings". Set on the CMS's admin
# class rather than by registering a subclass: djangocms-versioning replaces the
# registered admin with a subclass of its own, which inherits this.
PageContentAdmin.change_form = PageSettingsForm


def _page_setting_display(name: str, model, settings_of):
    """
    How the setting `name` shows when the page settings are read-only (e.g. for
    published content): the field is not on the page content, so the admin finds
    it as a method of the same name, read from the `model` instance that
    `settings_of(page_content)` returns.
    """
    model_field = model._meta.get_field(name)

    @admin.display(description=PageSettingsForm.base_fields[name].label)
    def display(self, page_content):
        settings = settings_of(page_content)
        value = getattr(settings, name) if settings else model_field.get_default()
        if name == "section":
            # the choices are only known once the apphooks are loaded
            return display_for_value(
                dict(section_choices()).get(value, value),
                self.get_empty_value_display(),
            )
        return display_for_field(value, model_field, self.get_empty_value_display())

    return display


for _name in PLACEMENT_FIELDS:
    setattr(
        PageContentAdmin,
        _name,
        _page_setting_display(
            _name,
            PagePlacement,
            lambda content: PagePlacement.objects.filter(
                extended_object=content
            ).first(),
        ),
    )
for _name in PAGE_OPTION_FIELDS:
    setattr(
        PageContentAdmin,
        _name,
        _page_setting_display(
            _name,
            CommonExtension,
            lambda content: CommonExtension.objects.filter(
                extended_object=content.page
            ).first(),
        ),
    )


# The 'Alleen tonen als ...' setting is labelled and shown per page: the form does
# that when it's editable, these when it's read-only (the CMS then takes the
# label from the form's Meta and the rows from the fieldsets).
_CONDITION_FIELD = "user_specific_visibility_condition"
_cms_get_form = PageContentAdmin.get_form
_cms_get_fieldsets = PageContentAdmin.get_fieldsets


def _get_form(self, request, obj=None, **kwargs):
    form = _cms_get_form(self, request, obj, **kwargs)
    # a new form class for each call, so this doesn't leak into other requests
    if obj is not None and (label := condition_label(obj.page)):
        form._meta.labels = {**(form._meta.labels or {}), _CONDITION_FIELD: label}
    return form


def _get_fieldsets(self, request, obj=None):
    fieldsets = _cms_get_fieldsets(self, request, obj)
    if (
        obj is None
        or _CONDITION_FIELD not in self.get_readonly_fields(request, obj)
        or condition_label(obj.page)
    ):
        # editable, the form hides the field itself: it must stay in the
        # fieldsets, or saving would reset it
        return fieldsets
    return [
        (
            name,
            {
                **options,
                "fields": [f for f in options["fields"] if f != _CONDITION_FIELD],
            },
        )
        for name, options in fieldsets
    ]


PageContentAdmin.get_form = _get_form
PageContentAdmin.get_fieldsets = _get_fieldsets


# A page whose app has settings of its own (`page_settings` of its apphook) gets a
# form with those as well.
_cms_get_form_class = PageContentAdmin.get_form_class
# the settings that have a display method on the admin
_app_setting_names: set[str] = set()


def _app_setting_display(name: str):
    """
    How the setting `name` of the page's app shows when the page settings are
    read-only, see `_page_setting_display`. The label comes from the form's Meta.
    """

    def display(self, page_content):
        # looked up per page: several apps can have a setting with this name
        model = app_settings_model(page_content.page)
        settings = model.objects.filter(extended_object=page_content).first()
        model_field = model._meta.get_field(name)
        value = getattr(settings, name) if settings else model_field.get_default()
        if isinstance(value, ProsemirrorFieldDocument):
            if not value:
                return self.get_empty_value_display()
            return mark_safe(prosemirror_content(value))  # noqa: S308
        return display_for_field(value, model_field, self.get_empty_value_display())

    return display


def _get_form_class(self, request, obj=None, **kwargs):
    form_class = _cms_get_form_class(self, request, obj, **kwargs)
    if form_class is not PageSettingsForm or obj is None:
        return form_class
    model = app_settings_model(obj.page)
    if model is None:
        return form_class

    form_class = page_settings_form_for(model)
    # only here, as the apphooks aren't loaded yet when this module is
    for name in form_class.app_settings_fields:
        if name in _app_setting_names:
            continue
        if hasattr(PageContentAdmin, name):
            raise ImproperlyConfigured(
                f"{model._meta.label}.{name} has the name of an admin attribute"
            )
        setattr(PageContentAdmin, name, _app_setting_display(name))
        _app_setting_names.add(name)
    return form_class


PageContentAdmin.get_form_class = _get_form_class
