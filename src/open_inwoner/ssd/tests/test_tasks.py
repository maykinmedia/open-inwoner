from unittest.mock import patch

from django.contrib.auth.signals import user_logged_in
from django.core.cache import cache
from django.test import RequestFactory, TestCase

from open_inwoner.accounts.tests.factories import DigidUserFactory, UserFactory
from open_inwoner.ssd.services import _has_benefits_cache_key
from open_inwoner.ssd.tasks import check_benefits_for_user
from open_inwoner.utils.test import ClearCachesMixin

from .factories import SSDConfigFactory


class CheckBenefitsForUserTests(ClearCachesMixin, TestCase):
    @patch("open_inwoner.ssd.tasks.check_user_has_benefits")
    def test_checks_user_with_bsn(self, check):
        user = DigidUserFactory()

        check_benefits_for_user.run(user_id=user.pk)

        check.assert_called_once_with(user)

    @patch("open_inwoner.ssd.tasks.check_user_has_benefits")
    def test_skips_user_without_bsn(self, check):
        check_benefits_for_user.run(user_id=UserFactory(bsn="").pk)

        check.assert_not_called()

    def test_unknown_user(self):
        # must not raise, e.g. if the user was deleted between dispatch and run
        check_benefits_for_user.run(user_id=0)


class CheckBenefitsOnLoginTests(ClearCachesMixin, TestCase):
    def _log_in(self, user):
        request = RequestFactory().get("/")
        request.user = user
        with patch.object(check_benefits_for_user, "apply_async") as apply_async:
            user_logged_in.send(sender=None, request=request, user=user)
        return apply_async

    def test_dispatched_while_unknown(self):
        SSDConfigFactory()

        self._log_in(DigidUserFactory()).assert_called_once()

    def test_not_dispatched_while_known(self):
        config = SSDConfigFactory()
        user = DigidUserFactory()

        for has_benefits in (True, False):
            with self.subTest(has_benefits=has_benefits):
                cache.set(_has_benefits_cache_key(user, config), has_benefits)

                self._log_in(user).assert_not_called()

    def test_not_dispatched_without_ssd(self):
        self._log_in(DigidUserFactory()).assert_not_called()

    def test_not_dispatched_without_bsn(self):
        SSDConfigFactory()

        self._log_in(UserFactory(bsn="")).assert_not_called()

    def test_failing_lookup_does_not_block_login(self):
        # stored without validation
        SSDConfigFactory(jaaropgave_available_from="29-1x")

        self._log_in(DigidUserFactory()).assert_not_called()
