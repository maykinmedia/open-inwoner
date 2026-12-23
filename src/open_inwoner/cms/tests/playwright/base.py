from django.test import override_settings
from django.urls import clear_url_caches

from cms.appresolver import clear_app_resolvers
from maykin_2fa.test import disable_admin_mfa

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.tests.playwright.pages import EditorPage
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.utils.test import ClearCachesMixin
from open_inwoner.utils.tests.playwright import PlaywrightSyncLiveServerTestCase


@disable_admin_mfa()
@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class CMSAdminTests(ClearCachesMixin, PlaywrightSyncLiveServerTestCase):
    """
    Base class for browser tests that use the CMS the way an editor does: through
    the admin, the toolbar and the structure board.

    See `open_inwoner.cms.tests.playwright.pages` for the page objects to do so.
    """

    # the admin index groups editors navigate by (not loaded on migrate in CI)
    fixtures = ["django-admin-index"]

    def setUp(self):
        super().setUp()
        # see the helper's docstring: without this the CMS toolbar 500s
        cms_tools.reset_versionables_content_type_cache()

        # don't leak the URLs of apphook pages into the next test
        self.addCleanup(clear_url_caches)
        self.addCleanup(clear_app_resolvers)

        self.user = UserFactory(is_staff=True, is_superuser=True)

        # avoid the cookie banner overlapping/intercepting clicks
        config = SiteConfiguration.get_solo()
        config.cookie_info_text = ""
        config.save()

    def log_in_to_admin(self, editor: EditorPage):
        editor.goto(self.live_reverse("admin:login"))
        editor.page.locator("input[name='auth-username']").fill(self.user.email)
        editor.page.locator("input[name='auth-password']").fill("secret")
        editor.page.locator("input[name='auth-password']").press("Enter")
        editor.page.wait_for_url(self.live_reverse("admin:index"))
