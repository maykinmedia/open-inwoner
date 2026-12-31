from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.navigation.manifest import AppNavigation

from .models import ContactFormSettings


@apphook_pool.register
class OpenklantApphook(CMSApp):
    app_name = "openklant"
    name = _("Openklant application")
    navigation = AppNavigation(requires="contact_registration_enabled")
    page_settings = ContactFormSettings

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.openklant.urls"]
