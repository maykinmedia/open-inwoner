from django.contrib.contenttypes.models import ContentType
from django.template import Context
from django.utils.translation import gettext_lazy as _

from cms.models import CMSPlugin, Placeholder
from cms.plugin_base import CMSPluginBase
from cms.plugin_pool import plugin_pool
from djangocms_alias.models import AliasContent

from open_inwoner.cms.extensions.constants import FooterColumn
from open_inwoner.cms.navigation.services import RequestNavigation

from .models import CMSFlatPageModel


def footer_column(placeholder: Placeholder | None) -> FooterColumn | None:
    """The footer column `placeholder` belongs to, if it is one."""
    if placeholder is None or placeholder.content_type_id != (
        ContentType.objects.get_for_model(AliasContent).pk
    ):
        return None
    # not through `placeholder.source`: its manager only finds published content,
    # while a draft is rendered in edit mode
    static_code = (
        AliasContent._base_manager.filter(pk=placeholder.object_id)
        .values_list("alias__static_code", flat=True)
        .first()
    )
    return FooterColumn.for_static_code(static_code)


@plugin_pool.register_plugin
class FooterPagesPlugin(CMSPluginBase):
    """The pages set to be in the footer column the plugin is in."""

    name = _("Pages List")
    render_template = "cms/footer/footer_pages_plugin.html"
    cache = False

    def render(
        self, context: Context, instance: CMSPlugin, placeholder: str
    ) -> Context:
        # `placeholder` is only the slot name
        column = footer_column(instance.placeholder)
        navigation = RequestNavigation.from_context(context)
        context["footer_items"] = navigation.footer_column(column) if column else ()
        return context


@plugin_pool.register_plugin
class CMSFlatPagePlugin(CMSPluginBase):
    name = _("CMS Flatpage Plugin")
    model = CMSFlatPageModel
    render_template = "cms/cms_flatpage.html"
    # the heading is the page's title; `title` is deprecated
    fields = ("content",)

    def render(self, context, instance, placeholder):
        # access to the page is checked by `PageAccessMiddleware`
        context["cms_flatpage_plugin"] = instance
        return context
