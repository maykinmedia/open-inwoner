from django.utils.translation import gettext_lazy as _

from aldryn_apphooks_config.app_base import CMSConfigApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.navigation.manifest import AppNavigation, Section

from .cms_appconfig import ProfileConfig


@apphook_pool.register
class ProfileApphook(CMSConfigApp):
    app_name = "profile"
    name = _("Profile Application")
    app_config = ProfileConfig
    # placement of a new page: in the account menu instead of the main menu
    in_navigation = False
    in_account_menu = True

    navigation = AppNavigation(
        sections=(
            Section(
                "afspraken",
                _("Mijn afspraken"),
                "profile:appointments",
                requires="profile_section:appointments",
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
    )

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.profile.urls"]
