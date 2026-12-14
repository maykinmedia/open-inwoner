from datetime import date, datetime
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from freezegun import freeze_time

from open_inwoner.accounts.tests.factories import DigidUserFactory, UserFactory
from open_inwoner.ssd.client import JaaropgaveClient, UitkeringClient
from open_inwoner.ssd.exceptions import SSDClientException
from open_inwoner.ssd.models import SSDConfig
from open_inwoner.ssd.services import (
    HAS_BENEFITS_TIMEOUT,
    _reports_change_at,
    check_user_has_benefits,
    user_has_benefits,
)
from open_inwoner.utils.test import ClearCachesMixin

from .factories import SSDConfigFactory


@freeze_time("2024-06-10")
class CheckUserHasBenefitsTests(ClearCachesMixin, TestCase):
    def setUp(self):
        super().setUp()
        SSDConfigFactory(
            maandspecificatie_enabled=True,
            maandspecificatie_delta=3,
            maandspecificatie_available_from=1,
            jaaropgave_enabled=True,
            jaaropgave_delta=2,
            jaaropgave_available_from="01-01",
        )
        self.user = DigidUserFactory()

    def _check(self, *, months=(), years=()):
        """Check with reports for the given report dates, as SSD formats them."""
        with (
            patch.object(
                UitkeringClient, "has_reports", side_effect=lambda bsn, d: d in months
            ) as monthly,
            patch.object(
                JaaropgaveClient, "has_reports", side_effect=lambda bsn, d: d in years
            ) as yearly,
        ):
            result = check_user_has_benefits(self.user)
        return result, monthly, yearly

    def test_newest_month_first_stops_at_first_report(self):
        result, monthly, yearly = self._check(months={"202405"})

        self.assertIs(result, True)
        self.assertEqual(
            [call.args[1] for call in monthly.call_args_list], ["202406", "202405"]
        )
        yearly.assert_not_called()

    def test_years_only_without_a_month(self):
        result, monthly, yearly = self._check(years={"2022"})

        self.assertIs(result, True)
        self.assertEqual(monthly.call_count, 3)
        self.assertEqual(
            [call.args[1] for call in yearly.call_args_list], ["2023", "2022"]
        )

    def test_remembers_the_answer(self):
        for months, expected in (({"202406"}, True), (set(), False)):
            with self.subTest(expected=expected):
                self.clear_caches()

                self._check(months=months)

                self.assertIs(user_has_benefits(self.user), expected)

    def test_failure_remembers_nothing(self):
        with patch.object(
            UitkeringClient, "has_reports", side_effect=SSDClientException
        ):
            self.assertIsNone(check_user_has_benefits(self.user))

        self.assertIsNone(user_has_benefits(self.user))

    def test_user_without_bsn(self):
        user = UserFactory(bsn="")

        with patch.object(UitkeringClient, "has_reports") as monthly:
            self.assertIs(check_user_has_benefits(user), False)

        monthly.assert_not_called()

    def test_kept_for_a_day(self):
        with patch("open_inwoner.ssd.services.cache.set") as cache_set:
            self._check()

        self.assertEqual(cache_set.call_args.args[2], HAS_BENEFITS_TIMEOUT)

    def test_forgotten_when_the_next_report_comes(self):
        self._check(months={"202406"})

        # the July maandspecificatie comes before the next jaaropgave
        with freeze_time("2024-07-01"):
            self.assertIsNone(user_has_benefits(self.user))

    def test_forgotten_when_reports_offered_change(self):
        self._check(months={"202406"})

        SSDConfig.objects.update(jaaropgave_enabled=False)

        self.assertIsNone(user_has_benefits(self.user))


class ReportsChangeAtTests(TestCase):
    def _change_at(self, now: str, **config) -> date | None:
        defaults = {
            "maandspecificatie_enabled": True,
            "maandspecificatie_available_from": 25,
            "jaaropgave_enabled": True,
            "jaaropgave_available_from": "29-01",
        }
        change_at = _reports_change_at(
            timezone.make_aware(datetime.fromisoformat(now)),
            SSDConfig(**{**defaults, **config}),
        )
        return change_at.date() if change_at else None

    def test_month_before_and_after_available_from(self):
        self.assertEqual(self._change_at("2024-06-10"), date(2024, 6, 25))
        self.assertEqual(self._change_at("2024-06-25"), date(2024, 7, 25))
        self.assertEqual(self._change_at("2024-12-30"), date(2025, 1, 25))

    def test_year_comes_first(self):
        self.assertEqual(self._change_at("2024-01-26"), date(2024, 1, 29))

    def test_only_one_enabled(self):
        self.assertEqual(
            self._change_at("2024-06-10", maandspecificatie_enabled=False),
            date(2025, 1, 29),
        )
        self.assertEqual(
            self._change_at("2024-01-26", jaaropgave_enabled=False),
            date(2024, 2, 25),
        )

    def test_none_enabled(self):
        self.assertIsNone(
            self._change_at(
                "2024-06-10", maandspecificatie_enabled=False, jaaropgave_enabled=False
            )
        )
