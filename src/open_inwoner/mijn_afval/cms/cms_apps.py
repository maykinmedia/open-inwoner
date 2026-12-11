from django.utils.translation import gettext_lazy as _

from aldryn_apphooks_config.app_base import CMSConfigApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.navigation.manifest import AppNavigation, PageDefaults

from .cms_appconfig import MijnAfvalApphookConfig


@apphook_pool.register
class MijnAfvalApphook(CMSConfigApp):
    app_name = "mijn_afval"
    name = _("Mijn Afval app")
    app_config = MijnAfvalApphookConfig

    navigation = AppNavigation(
        defaults=PageDefaults(access_level=AccessLevel.LOGGED_IN, menu_icon="delete"),
    )

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.mijn_afval.urls"]
