from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.navigation.manifest import AppNavigation


@apphook_pool.register
class SitemapApphook(CMSApp):
    app_name = "sitemap"
    name = _("Sitemap app")
    # Reached through the footer, not the main menu
    in_navigation = False

    navigation = AppNavigation()

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.sitemap.urls"]
