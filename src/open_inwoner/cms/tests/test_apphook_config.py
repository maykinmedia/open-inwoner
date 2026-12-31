from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from cms.models import Page, PageContent
from cms.toolbar.utils import get_object_edit_url, get_object_preview_url
from djangocms_versioning.models import Version
from maykin_2fa.test import disable_admin_mfa

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.collaborate.cms_apps import CollaborateApphook
from open_inwoner.cms.profile.cms_appconfig import ProfileConfig
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.utils.apphook_config import get_page_app_config


class GetPageAppConfigTests(TestCase):
    def _get_request(self, page: Page | None):
        # the path of the CMS edit endpoint doesn't resolve to the page's apphook
        request = RequestFactory().get("/admin/cms/placeholder/object/1/edit/1/")
        request.current_page = page
        return request

    def test_page_with_app_config(self):
        page = cms_tools.create_apphook_page(ProfileApphook)

        namespace, config = get_page_app_config(self._get_request(page))

        self.assertEqual(namespace, "profile")
        self.assertEqual(config, ProfileConfig.objects.get())

    def test_page_with_custom_namespace(self):
        page = cms_tools.create_apphook_page(ProfileApphook)
        Page.objects.filter(pk=page.pk).update(application_namespace="custom")
        page.refresh_from_db()
        custom_config = ProfileConfig.objects.create(namespace="custom")

        namespace, config = get_page_app_config(self._get_request(page))

        self.assertEqual(namespace, "custom")
        self.assertEqual(config, custom_config)

    def test_page_without_existing_app_config(self):
        page = cms_tools.create_apphook_page(ProfileApphook)
        ProfileConfig.objects.all().delete()

        namespace, config = get_page_app_config(self._get_request(page))

        self.assertEqual(namespace, "profile")
        self.assertIsNone(config)

    def test_apphook_without_app_config(self):
        page = cms_tools.create_apphook_page(CollaborateApphook)

        self.assertEqual(get_page_app_config(self._get_request(page)), ("", None))

    def test_no_current_page(self):
        self.assertEqual(get_page_app_config(self._get_request(None)), ("", None))


@disable_admin_mfa()
@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class ProfilePageAppConfigTests(TestCase):
    """
    The app config applies wherever an editor sees the page, also when the CMS
    renders it on its own edit and preview endpoints.
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # see the helper's docstring: otherwise versioning can't find the versions
        cms_tools.reset_versionables_content_type_cache()

        cls.user = UserFactory(is_staff=True, is_superuser=True)
        cms_tools.create_homepage()
        page = cms_tools.create_apphook_page(ProfileApphook)
        cls.config = ProfileConfig.objects.get()

        published = PageContent.admin_manager.get(page=page, language="nl")
        draft = Version.objects.get_for_content(published).copy(cls.user).content
        cls.urls = {
            "live": page.get_absolute_url("nl"),
            "edit": get_object_edit_url(draft, language="nl"),
            "preview": get_object_preview_url(draft, language="nl"),
        }

    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def test_toolbar_links_to_app_config_of_page(self):
        config_url = reverse(
            "admin:profile_profileconfig_change", kwargs={"object_id": self.config.pk}
        )

        for mode, url in self.urls.items():
            with self.subTest(mode=mode):
                response = self.client.get(url)

                self.assertContains(response, config_url)

    def test_enabled_section_is_shown(self):
        for mode, url in self.urls.items():
            with self.subTest(mode=mode):
                response = self.client.get(url)

                self.assertContains(response, 'id="profile-section-actions"')

    def test_disabled_section_is_hidden(self):
        self.config.actions = False
        self.config.save()

        for mode, url in self.urls.items():
            with self.subTest(mode=mode):
                response = self.client.get(url)

                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, 'id="profile-section-actions"')
