from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.navigation.manifest import AppNavigation


@apphook_pool.register
class SSDApphook(CMSApp):
    app_name = "ssd"
    name = _("Mijn Uitkeringen app")

    navigation = AppNavigation(requires="ssd_configured")

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.benefits.urls"]
