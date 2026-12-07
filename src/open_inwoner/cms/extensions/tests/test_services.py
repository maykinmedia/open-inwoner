from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase, TestCase

from cms import api
from cms.models import PageContent

from open_inwoner.accounts.tests.factories import (
    DigidUserFactory,
    UserFactory,
    eHerkenningUserFactory,
)
from open_inwoner.cms.cases.cms_apps import CasesApphook
from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.extensions.models import CommonExtension, PagePlacement
from open_inwoner.cms.extensions.services import (
    apply_page_defaults,
    may_access,
    user_access_level,
)
from open_inwoner.cms.inbox.cms_apps import InboxApphook
from open_inwoner.cms.products.cms_apps import ProductsApphook
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.tests import cms_tools

PUBLIC = CommonExtension(access_level=AccessLevel.ANONYMOUS)
LOGGED_IN = CommonExtension(access_level=AccessLevel.LOGGED_IN)
VERIFIED = CommonExtension(access_level=AccessLevel.VERIFIED)
STAFF = CommonExtension(access_level=AccessLevel.STAFF)


class UserAccessLevelTests(SimpleTestCase):
    def test_anonymous_user(self):
        self.assertEqual(user_access_level(AnonymousUser()), AccessLevel.ANONYMOUS)

    def test_user_without_bsn_or_kvk(self):
        user = UserFactory.build(bsn="", kvk="")

        self.assertEqual(user_access_level(user), AccessLevel.LOGGED_IN)

    def test_digid_user(self):
        self.assertEqual(
            user_access_level(DigidUserFactory.build()), AccessLevel.VERIFIED
        )

    def test_eherkenning_user(self):
        self.assertEqual(
            user_access_level(eHerkenningUserFactory.build()), AccessLevel.VERIFIED
        )

    def test_staff_user(self):
        user = UserFactory.build(bsn="", kvk="", is_staff=True)

        self.assertEqual(user_access_level(user), AccessLevel.STAFF)

    def test_staff_digid_user_gets_highest_level(self):
        user = DigidUserFactory.build(is_staff=True)

        self.assertEqual(user_access_level(user), AccessLevel.STAFF)


class MayAccessTests(SimpleTestCase):
    def setUp(self):
        self.anonymous = AnonymousUser()
        self.user = UserFactory.build(bsn="", kvk="")
        self.digid_user = DigidUserFactory.build()
        self.staff_user = UserFactory.build(bsn="", kvk="", is_staff=True)

    def test_page_without_extension_open_to_everyone(self):
        self.assertTrue(may_access(None, self.anonymous))

    def test_public_page_open_to_everyone(self):
        self.assertTrue(may_access(PUBLIC, self.anonymous))

    def test_logged_in_page(self):
        self.assertFalse(may_access(LOGGED_IN, self.anonymous))
        self.assertTrue(may_access(LOGGED_IN, self.user))
        self.assertTrue(may_access(LOGGED_IN, self.digid_user))

    def test_verified_page(self):
        self.assertFalse(may_access(VERIFIED, self.anonymous))
        self.assertFalse(may_access(VERIFIED, self.user))
        self.assertTrue(may_access(VERIFIED, self.digid_user))

    def test_staff_page(self):
        self.assertFalse(may_access(STAFF, self.digid_user))
        self.assertTrue(may_access(STAFF, self.staff_user))

    def test_staff_user_may_access_every_page(self):
        for extension in (PUBLIC, LOGGED_IN, VERIFIED, STAFF):
            with self.subTest(level=extension.access_level):
                self.assertTrue(may_access(extension, self.staff_user))


class ApplyPageDefaultsTests(TestCase):
    def setUp(self):
        super().setUp()
        cms_tools.reset_versionables_content_type_cache()
        self.homepage = cms_tools.create_homepage()

    def _contents(self, page):
        return PageContent._original_manager.filter(page=page)

    def test_new_app_page_gets_defaults_of_its_app(self):
        page = cms_tools.create_apphook_page(ProfileApphook, parent_page=self.homepage)

        for content in self._contents(page):
            self.assertFalse(content.in_navigation)
            self.assertTrue(content.pageplacement.in_account_menu)
        extension = CommonExtension.objects.get(extended_object=page)
        self.assertEqual(extension.access_level, AccessLevel.LOGGED_IN)
        self.assertEqual(extension.menu_icon, "person")
        self.assertTrue(extension.user_specific_visibility_condition)

    def test_given_settings_override_defaults(self):
        page = cms_tools.create_apphook_page(
            ProfileApphook,
            parent_page=self.homepage,
            extension_args={"menu_icon": "inbox"},
        )

        extension = CommonExtension.objects.get(extended_object=page)
        self.assertEqual(extension.menu_icon, "inbox")
        self.assertEqual(extension.access_level, AccessLevel.LOGGED_IN)

    def test_page_given_an_app_gets_its_defaults(self):
        page = api.create_page(
            "Onderwerpen", "cms/fullwidth.html", "nl", in_navigation=True
        )
        cms_tools.publish_page(page, "nl")

        page.application_urls = ProductsApphook.__name__
        page.save()

        for content in self._contents(page):
            self.assertFalse(content.in_navigation)
        extension = CommonExtension.objects.get(extended_object=page)
        self.assertEqual(extension.menu_icon, "description")

    def test_page_given_an_app_keeps_what_editors_set(self):
        page = api.create_page("Onderwerpen", "cms/fullwidth.html", "nl")
        CommonExtension.objects.create(
            extended_object=page,
            access_level=AccessLevel.STAFF,
            menu_icon="group",
            section="afspraken",
        )

        page.application_urls = ProductsApphook.__name__
        page.save()

        extension = CommonExtension.objects.get(extended_object=page)
        self.assertEqual(extension.access_level, AccessLevel.STAFF)
        self.assertEqual(extension.menu_icon, "group")
        self.assertEqual(extension.section, "")

    def test_page_given_an_app_keeps_where_it_is_listed(self):
        page = api.create_page(
            "Mijn profiel", "cms/fullwidth.html", "nl", in_navigation=True
        )
        PagePlacement.objects.create(
            extended_object=self._contents(page).get(), in_account_menu=False
        )

        page.application_urls = ProfileApphook.__name__
        page.save()

        content = self._contents(page).get()
        self.assertTrue(content.in_navigation)
        self.assertFalse(content.pageplacement.in_account_menu)

    def test_app_page_keeps_its_settings(self):
        page = cms_tools.create_apphook_page(CasesApphook, parent_page=self.homepage)
        CommonExtension.objects.filter(extended_object=page).update(menu_icon="group")

        page.save()
        page.application_urls = InboxApphook.__name__
        page.save()

        extension = CommonExtension.objects.get(extended_object=page)
        self.assertEqual(extension.menu_icon, "group")

    def test_page_without_app_unchanged(self):
        page = api.create_page("Pagina", "cms/fullwidth.html", "nl")

        apply_page_defaults(page)
        page.save()

        self.assertFalse(CommonExtension.objects.filter(extended_object=page).exists())
