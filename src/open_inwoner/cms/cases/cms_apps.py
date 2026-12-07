from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.navigation.manifest import AppNavigation, Section


@apphook_pool.register
class CasesApphook(CMSApp):
    app_name = "cases"
    name = _("ZGW Application")

    navigation = AppNavigation(
        sections=(
            Section(
                "contactmomenten",
                _("Mijn vragen"),
                "cases:contactmoment_list",
                routes=frozenset({"cases:contactmoment_detail", "cases:kcm_redirect"}),
                requires="profile_section:questions",
            ),
        ),
    )

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.cases.urls"]
