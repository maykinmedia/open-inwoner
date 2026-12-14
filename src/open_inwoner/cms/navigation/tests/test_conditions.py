from unittest import mock

from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase, TestCase

from open_inwoner.accounts.eherkenning_session import EHerkenningSessionContext
from open_inwoner.accounts.tests.factories import (
    DigidUserFactory,
    UserFactory,
    eHerkenningUserFactory,
)
from open_inwoner.cms.navigation import conditions
from open_inwoner.cms.navigation.conditions import (
    USER_CONDITIONS,
    UserCondition,
    UserConditions,
)
from open_inwoner.ssd.services import _has_benefits_cache_key
from open_inwoner.ssd.tests.factories import SSDConfigFactory
from open_inwoner.utils.test import ClearCachesMixin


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


class HasBenefitsTests(ClearCachesMixin, TestCase):
    def _check(self, user) -> bool:
        request = RequestFactory().get("/")
        request.user = user
        return USER_CONDITIONS["has_benefits"].check(request)

    def test_anonymous(self):
        self.assertFalse(self._check(AnonymousUser()))

    def test_user_without_bsn(self):
        self.assertFalse(self._check(UserFactory(bsn="")))

    def test_unknown_assumes_benefits(self):
        self.assertTrue(self._check(DigidUserFactory()))

    def test_remembered(self):
        config = SSDConfigFactory()
        user = DigidUserFactory()

        for has_benefits in (True, False):
            with self.subTest(has_benefits=has_benefits):
                cache.set(_has_benefits_cache_key(user, config), has_benefits)

                self.assertIs(self._check(user), has_benefits)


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

    def test_staff_override(self):
        checks = {
            "overridden": UserCondition("o", lambda r: False, staff_override=True),
            "checked": UserCondition("c", lambda r: False),
        }

        for is_staff, overridden in ((True, True), (False, False)):
            with self.subTest(is_staff=is_staff):
                request = RequestFactory().get("/")
                request.user = mock.Mock(is_staff=is_staff)

                with mock.patch.dict(conditions.USER_CONDITIONS, checks):
                    met = UserConditions(request)

                    self.assertIs(met.met("overridden"), overridden)
                    self.assertFalse(met.met("checked"))

    def test_staff_see_benefits(self):
        self.assertTrue(USER_CONDITIONS["has_benefits"].staff_override)
        self.assertFalse(USER_CONDITIONS["can_switch_branch"].staff_override)
