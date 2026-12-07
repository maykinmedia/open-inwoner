from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.navigation.manifest import AppNavigation, PageDefaults


@apphook_pool.register
class InboxApphook(CMSApp):
    app_name = "inbox"
    name = _("Inbox Application")

    navigation = AppNavigation(
        defaults=PageDefaults(
            access_level=AccessLevel.LOGGED_IN,
            menu_icon="inbox",
            menu_indicator="inbox_new_messages",
        ),
    )

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.inbox.urls"]
