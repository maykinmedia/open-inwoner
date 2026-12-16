from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.navigation.manifest import AppNavigation, PageDefaults


@apphook_pool.register
class SSDApphook(CMSApp):
    app_name = "ssd"
    name = _("Mijn Uitkeringen app")

    navigation = AppNavigation(
        requires="ssd_configured",
        user_condition="has_benefits",
        defaults=PageDefaults(access_level=AccessLevel.VERIFIED, menu_icon="euro"),
    )

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.benefits.urls"]
