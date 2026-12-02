from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase

from open_inwoner.accounts.tests.factories import (
    DigidUserFactory,
    UserFactory,
    eHerkenningUserFactory,
)
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.extensions.services import page_hidden_for_user

PUBLIC = CommonExtension()
LOGIN_ONLY = CommonExtension(requires_auth=True)
# `CommonExtension.save()` also sets `requires_auth`; these are not saved
BSN_OR_KVK_ONLY = CommonExtension(requires_auth=True, requires_auth_bsn_or_kvk=True)
BSN_OR_KVK_ONLY_UNSAVED_FLAGS = CommonExtension(requires_auth_bsn_or_kvk=True)


class PageHiddenForUserTests(SimpleTestCase):
    def setUp(self):
        self.anonymous = AnonymousUser()
        self.user = UserFactory.build(bsn="", kvk="")
        self.digid_user = DigidUserFactory.build()
        self.eherkenning_user = eHerkenningUserFactory.build()
        self.staff_user = UserFactory.build(bsn="", kvk="", is_staff=True)

    def test_page_without_extension_shown(self):
        self.assertFalse(page_hidden_for_user(None, self.anonymous))

    def test_public_page_shown(self):
        self.assertFalse(page_hidden_for_user(PUBLIC, self.anonymous))

    def test_login_page_hidden_for_anonymous_user(self):
        self.assertTrue(page_hidden_for_user(LOGIN_ONLY, self.anonymous))

    def test_login_page_shown_for_user(self):
        self.assertFalse(page_hidden_for_user(LOGIN_ONLY, self.user))

    def test_bsn_or_kvk_page_hidden_for_anonymous_user(self):
        self.assertTrue(page_hidden_for_user(BSN_OR_KVK_ONLY, self.anonymous))
        self.assertTrue(
            page_hidden_for_user(BSN_OR_KVK_ONLY_UNSAVED_FLAGS, self.anonymous)
        )

    def test_bsn_or_kvk_page_hidden_for_user_without_bsn_or_kvk(self):
        self.assertTrue(page_hidden_for_user(BSN_OR_KVK_ONLY, self.user))

    def test_bsn_or_kvk_page_shown_for_digid_user(self):
        self.assertFalse(page_hidden_for_user(BSN_OR_KVK_ONLY, self.digid_user))

    def test_bsn_or_kvk_page_shown_for_eherkenning_user(self):
        self.assertFalse(page_hidden_for_user(BSN_OR_KVK_ONLY, self.eherkenning_user))

    def test_staff_user_sees_every_page(self):
        self.assertFalse(page_hidden_for_user(LOGIN_ONLY, self.staff_user))
        self.assertFalse(page_hidden_for_user(BSN_OR_KVK_ONLY, self.staff_user))
