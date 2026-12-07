from unittest import mock

from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, SimpleTestCase, TestCase

from open_inwoner.accounts.eherkenning_session import EHerkenningSessionContext
from open_inwoner.accounts.tests.factories import (
    UserFactory,
    eHerkenningUserFactory,
)
from open_inwoner.cms.navigation import conditions
from open_inwoner.cms.navigation.conditions import (
    USER_CONDITIONS,
    UserCondition,
    UserConditions,
)


class CanSwitchBranchTests(TestCase):
    def _request(self, user, *, restricted=False):
        request = RequestFactory().get("/")
        request.user = user
        request.session = {
            EHerkenningSessionContext.KVK_BRANCH_RESTRICTION_SESSION_KEY: restricted
        }
        return request

    def _check(self, request) -> bool:
        return USER_CONDITIONS["can_switch_branch"].check(request)

    def test_eherkenning_user(self):
        self.assertTrue(self._check(self._request(eHerkenningUserFactory())))

    def test_eherkenning_user_restricted_to_branch(self):
        request = self._request(eHerkenningUserFactory(), restricted=True)

        self.assertFalse(self._check(request))

    def test_other_users(self):
        self.assertFalse(self._check(self._request(UserFactory())))
        self.assertFalse(self._check(self._request(AnonymousUser())))


class UserConditionsTests(SimpleTestCase):
    def test_each_condition_checked_once(self):
        check = mock.Mock(return_value=True)
        request = RequestFactory().get("/")

        with mock.patch.dict(
            conditions.USER_CONDITIONS, {"test": UserCondition("test", check)}
        ):
            met = UserConditions(request)

            self.assertTrue(met.met("test"))
            self.assertTrue(met.all_met(["test", "test"]))

        check.assert_called_once_with(request)

    def test_all_met(self):
        checks = {
            "yes": UserCondition("yes", lambda request: True),
            "no": UserCondition("no", lambda request: False),
        }

        with mock.patch.dict(conditions.USER_CONDITIONS, checks):
            met = UserConditions(RequestFactory().get("/"))

            self.assertTrue(met.all_met([]))
            self.assertTrue(met.all_met(["yes"]))
            self.assertFalse(met.all_met(["yes", "no"]))
