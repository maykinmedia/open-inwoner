from django.utils.translation import gettext_lazy as _

from aldryn_apphooks_config.app_base import CMSConfigApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.navigation.manifest import AppNavigation, PageDefaults, Section

from .cms_appconfig import ProfileConfig


@apphook_pool.register
class ProfileApphook(CMSConfigApp):
    app_name = "profile"
    name = _("Profile Application")
    app_config = ProfileConfig
    navigation = AppNavigation(
        sections=(
            Section(
                "afspraken",
                _("Mijn afspraken"),
                "profile:appointments",
                requires="profile_section:appointments",
            ),
            Section(
                "meldingsvoorkeuren",
                _("Meldingsvoorkeuren"),
                "profile:notifications",
                requires="profile_section:notifications",
            ),
        ),
        flows=frozenset(
            {
                "profile:registration_necessary",
                "profile:email_verification_user",
                "profile:invite_accept",
            }
        ),
        help_texts={"profile:detail": "account_help_text"},
        # in the account menu instead of the main menu
        defaults=PageDefaults(
            in_main_menu=False,
            in_account_menu=True,
            access_level=AccessLevel.LOGGED_IN,
            menu_icon="person",
        ),
    )

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.profile.urls"]
