from django.template import Context
from django.utils.translation import gettext_lazy as _

from cms.models import CMSPlugin
from cms.plugin_base import CMSPluginBase
from cms.plugin_pool import plugin_pool

from open_inwoner.cms.navigation.services import RequestNavigation

from .models import CMSFlatPageModel


@plugin_pool.register_plugin
class FooterPagesPlugin(CMSPluginBase):
    name = _("Pages List")
    render_template = "cms/footer/footer_pages_plugin.html"
    cache = False

    def render(
        self, context: Context, instance: CMSPlugin, placeholder: str
    ) -> Context:
        context["footer_items"] = RequestNavigation.from_context(context).footer
        return context


@plugin_pool.register_plugin
class CMSFlatPagePlugin(CMSPluginBase):
    name = _("CMS Flatpage Plugin")
    model = CMSFlatPageModel
    render_template = "cms/cms_flatpage.html"

    def render(self, context, instance, placeholder):
        # access to the page is checked by `PageAccessMiddleware`
        context["cms_flatpage_plugin"] = instance
        return context
