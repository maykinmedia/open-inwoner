from django.core.exceptions import PermissionDenied
from django.template import Context
from django.utils.translation import gettext_lazy as _

import structlog
from cms.models import CMSPlugin, PageContent
from cms.plugin_base import CMSPluginBase
from cms.plugin_pool import plugin_pool

from open_inwoner.cms.navigation.services import RequestNavigation

from .models import CMSFlatPageModel

logger = structlog.stdlib.get_logger(__name__)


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
        cms_plugin_placeholder = instance.placeholder
        # Page.placeholders M2M was removed in CMS 4 (migration 0028_remove_page_placeholders).
        # Placeholders now belong to PageContent objects, so look up via PageContent instead.
        page_contents = PageContent._original_manager.filter(
            placeholders=cms_plugin_placeholder
        )

        if page_contents.count() > 1:
            logger.warning("Multiple CMS pages found for CMSFlatPagePlugin")

        cms_page = page_contents.first().page if page_contents.exists() else None

        if not hasattr(context, "user") or not context["user"].is_authenticated:
            if (
                hasattr(cms_page, "commonextension")
                and cms_page.commonextension.requires_auth
            ):
                raise PermissionDenied

        context["cms_flatpage_plugin"] = instance
        return context
