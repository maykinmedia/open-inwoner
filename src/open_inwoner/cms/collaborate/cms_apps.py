from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.navigation.manifest import AppNavigation, PageDefaults


@apphook_pool.register
class CollaborateApphook(CMSApp):
    app_name = "collaborate"
    name = _("Collaborate Application")

    navigation = AppNavigation(
        help_texts={"collaborate:plan_list": "plan_help_text"},
        defaults=PageDefaults(access_level=AccessLevel.LOGGED_IN, menu_icon="group"),
    )

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.collaborate.urls"]
