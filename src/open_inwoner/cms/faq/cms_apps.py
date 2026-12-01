from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool


@apphook_pool.register
class FAQApphook(CMSApp):
    app_name = "faq"
    name = _("Veelgestelde vragen app")

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.faq.urls"]
