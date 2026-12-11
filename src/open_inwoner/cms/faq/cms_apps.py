from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.navigation.manifest import AppNavigation, PageDefaults


@apphook_pool.register
class FAQApphook(CMSApp):
    app_name = "faq"
    name = _("Veelgestelde vragen app")

    navigation = AppNavigation(
        requires="faq_questions_exist",
        defaults=PageDefaults(menu_icon="help_outline"),
    )

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.faq.urls"]
