from django.utils.translation import gettext_lazy as _

from aldryn_apphooks_config.app_base import CMSConfigApp
from cms.apphook_pool import apphook_pool

from .cms_appconfig import ContactFormAppConfig


@apphook_pool.register
class OpenklantApphook(CMSConfigApp):
    app_name = "openklant"
    name = _("Openklant application")
    app_config = ContactFormAppConfig

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.openklant.urls"]
