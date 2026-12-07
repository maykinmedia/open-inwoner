from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase

from open_inwoner.accounts.tests.factories import (
    DigidUserFactory,
    UserFactory,
    eHerkenningUserFactory,
)
from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.extensions.services import may_access, user_access_level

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
