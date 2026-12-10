import copy
import logging  # noqa: TID251 - only used for log levels
from unittest.mock import Mock, patch

from django.contrib.auth import login
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.middleware import SessionMiddleware
from django.forms.models import model_to_dict
from django.test import RequestFactory, TestCase
from django.utils.translation import gettext as _

import requests_mock
from freezegun import freeze_time
from timeline_logger.models import TimelineLog

from open_inwoner.accounts.choices import LoginTypeChoices
from open_inwoner.accounts.signals import update_user_on_login
from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.haalcentraal.clients import BRPClient
from open_inwoner.haalcentraal.models import HaalCentraalConfig
from open_inwoner.haalcentraal.tests.mixins import HaalCentraalMixin
from open_inwoner.openzaak.tests.factories import ServiceFactory
from open_inwoner.utils.test import ClearCachesMixin
from open_inwoner.utils.tests.helpers import AssertTimelineLogMixin


def _login(user):
    request = RequestFactory().get("/")
    request.user = user
    update_user_on_login(sender=None, user=user, request=request)


def _new_digid_user(**kwargs):
    return UserFactory(
        first_name="",
        infix="",
        last_name="",
        login_type=LoginTypeChoices.digid,
        bsn="999993847",
        **kwargs,
    )


@requests_mock.Mocker()
class TestBRPUpdateOnLogin(ClearCachesMixin, HaalCentraalMixin, TestCase):
    def test_login_updates_user_data_v_2(self, m):
        self._setUpMocks_v_2(m)
        self._setUpService()
        user = _new_digid_user()

        _login(user)

        user.refresh_from_db()
        self.assertEqual(user.first_name, "Merel")
        self.assertEqual(user.infix, "de")
        self.assertEqual(user.last_name, "Kooyman")
        self.assertEqual(user.street, "King Olivereiland")
        self.assertEqual(user.housenumber, "64")
        self.assertEqual(user.city, "'s-Gravenhage")
        self.assertTrue(user.is_prepopulated)

    def test_login_updates_user_data_v_1_3(self, m):
        self._setUpMocks_v_1_3(m)
        self._setUpService()
        self._setUpVersion("1.3")
        user = _new_digid_user()

        _login(user)

        user.refresh_from_db()
        self.assertEqual(user.first_name, "Merel")
        self.assertEqual(user.infix, "de")
        self.assertEqual(user.last_name, "Kooyman")
        self.assertEqual(user.street, "King Olivereiland")
        self.assertEqual(user.housenumber, "64")
        self.assertEqual(user.city, "'s-Gravenhage")
        self.assertTrue(user.is_prepopulated)

    def test_login_refreshes_already_prepopulated_user(self, m):
        self._setUpMocks_v_2(m)
        self._setUpService()
        user = UserFactory(
            first_name="Old",
            infix="",
            last_name="Name",
            street="Old street",
            login_type=LoginTypeChoices.digid,
            bsn="999993847",
            is_prepopulated=True,
        )

        _login(user)

        user.refresh_from_db()
        self.assertEqual(user.first_name, "Merel")
        self.assertEqual(user.infix, "de")
        self.assertEqual(user.last_name, "Kooyman")
        self.assertEqual(user.street, "King Olivereiland")
        self.assertTrue(user.is_prepopulated)

    def test_saving_user_does_not_fetch_brp_data(self, m):
        self._setUpMocks_v_2(m)
        self._setUpService()

        user = _new_digid_user()
        user.first_name = "Changed"
        user.save()

        self.assertEqual(m.request_history, [])
        user.refresh_from_db()
        self.assertFalse(user.is_prepopulated)

    def test_request_adds_configured_headers_v_1_3(self, m):
        config = HaalCentraalConfig.get_solo()
        config.headers = [
            {"key": "x-origin-oin", "value": "00000001234567890000"},
            {"key": "x-doelbinding", "value": "Huisvesting"},
        ]
        config.save()
        self._setUpMocks_v_1_3(m)
        self._setUpService()
        self._setUpVersion("1.3")
        user = _new_digid_user()

        _login(user)

        request = m.request_history[-1]
        self.assertEqual(request.headers["x-origin-oin"], "00000001234567890000")
        self.assertEqual(request.headers["x-doelbinding"], "Huisvesting")

    def test_user_is_not_updated_without_defining_service(self, m):
        self._setUpMocks_v_2(m)
        user = _new_digid_user()

        _login(user)

        user.refresh_from_db()
        self.assertEqual(user.first_name, "")
        self.assertEqual(user.infix, "")
        self.assertEqual(user.last_name, "")
        self.assertEqual(user.street, "")
        self.assertEqual(user.housenumber, "")
        self.assertEqual(user.city, "")
        self.assertFalse(user.is_prepopulated)

    def test_user_without_bsn_is_not_updated(self, m):
        self._setUpMocks_v_2(m)
        self._setUpService()
        user = UserFactory(
            first_name="", infix="", last_name="", login_type=LoginTypeChoices.default
        )

        _login(user)

        self.assertEqual(m.request_history, [])
        user.refresh_from_db()
        self.assertEqual(user.first_name, "")
        self.assertFalse(user.is_prepopulated)

    def test_login_does_not_raise_when_client_construction_fails(self, m):
        user = _new_digid_user()

        with patch.object(
            BRPClient, "from_config", side_effect=RuntimeError("boom")
        ) as mock_from_config:
            _login(user)

        mock_from_config.assert_called_once()
        user.refresh_from_db()
        self.assertEqual(user.first_name, "")
        self.assertFalse(user.is_prepopulated)

    def test_login_does_not_raise_when_fetching_fails(self, m):
        user = _new_digid_user()
        client = Mock(spec=BRPClient)
        client.fetch_brp_data_for_bsn.side_effect = RuntimeError("boom")

        with patch.object(BRPClient, "from_config", return_value=client):
            _login(user)

        client.fetch_brp_data_for_bsn.assert_called_once_with("999993847")
        user.refresh_from_db()
        self.assertEqual(user.first_name, "")
        self.assertFalse(user.is_prepopulated)

    def test_empty_response_from_haalcentraal(self, m):
        self._setUpService()
        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_2.0.yaml"),
        )
        m.post(
            "https://personen/api/brp/personen",
            status_code=200,
            json={"personen": [], "type": "RaadpleegMetBurgerservicenummer"},
        )
        user = _new_digid_user()

        _login(user)

        user.refresh_from_db()
        self.assertEqual(user.first_name, "")
        self.assertEqual(user.infix, "")
        self.assertEqual(user.last_name, "")
        self.assertEqual(user.street, "")
        self.assertEqual(user.housenumber, "")
        self.assertEqual(user.city, "")
        self.assertFalse(user.is_prepopulated)

    def test_wrong_date_format_saves_birthday_none_brp_v_1_3(self, m):
        self._setUpService()
        self._setUpVersion("1.3")
        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_1.3.yaml"),
        )
        m.get(
            "https://personen/api/brp/ingeschrevenpersonen/999993847?fields=geslachtsaanduiding,"
            "naam.voornamen,naam.geslachtsnaam,naam.voorletters,naam.voorvoegsel,"
            "verblijfplaats.straat,verblijfplaats.huisletter,"
            "verblijfplaats.huisnummertoevoeging,verblijfplaats.woonplaats,"
            "verblijfplaats.postcode,verblijfplaats.land.omschrijving,"
            "geboorte.datum.datum,geboorte.plaats.omschrijving",
            status_code=200,
            json={
                "geboorte": {
                    "datum": {
                        "datum": "1982-04",
                    },
                }
            },
        )
        user = _new_digid_user()

        _login(user)

        user.refresh_from_db()
        self.assertEqual(user.first_name, "")
        self.assertEqual(user.infix, "")
        self.assertEqual(user.last_name, "")
        self.assertEqual(user.street, "")
        self.assertEqual(user.housenumber, "")
        self.assertEqual(user.city, "")
        self.assertTrue(user.is_prepopulated)

    def test_user_is_not_updated_when_http_404(self, m):
        self._setUpService()
        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_2.0.yaml"),
        )
        m.post(
            "https://personen/api/brp/personen",
            status_code=404,
        )
        user = _new_digid_user()

        _login(user)

        user.refresh_from_db()
        self.assertEqual(user.first_name, "")
        self.assertEqual(user.infix, "")
        self.assertEqual(user.last_name, "")
        self.assertEqual(user.street, "")
        self.assertEqual(user.housenumber, "")
        self.assertEqual(user.city, "")
        self.assertFalse(user.is_prepopulated)

    def test_user_is_not_updated_when_http_500(self, m):
        self._setUpService()
        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_2.0.yaml"),
        )
        m.post(
            "https://personen/api/brp/personen",
            status_code=500,
        )
        user = _new_digid_user()

        _login(user)

        user.refresh_from_db()
        self.assertEqual(user.first_name, "")
        self.assertEqual(user.infix, "")
        self.assertEqual(user.last_name, "")
        self.assertEqual(user.street, "")
        self.assertEqual(user.housenumber, "")
        self.assertEqual(user.city, "")
        self.assertFalse(user.is_prepopulated)


def _login_through_django(user):
    """Log in with ``django.contrib.auth.login``, so ``user_logged_in`` is sent."""
    request = RequestFactory().get("/")
    SessionMiddleware(lambda request: None).process_request(request)
    request.user = AnonymousUser()
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")


BRP_FIELDS = ["first_name", "infix", "last_name", "street", "housenumber", "city"]


@requests_mock.Mocker()
class TestBRPUpdateOnRepeatedLogin(ClearCachesMixin, HaalCentraalMixin, TestCase):
    """
    Regression tests for #3202: BRP data used to be fetched only on the first
    login (while the user was not yet prepopulated), so later changes in the
    BRP never reached the user's profile.
    """

    def setUp(self):
        super().setUp()
        self._setUpService()
        self.first_response = self.load_json_mock(
            "ingeschrevenpersonen.999993847_2.1.json"
        )
        self.second_response = copy.deepcopy(self.first_response)
        persoon = self.second_response["personen"][0]
        persoon["naam"]["geslachtsnaam"] = "Jansen"
        persoon["verblijfplaats"]["verblijfadres"].update(
            {
                "officieleStraatnaam": "Nieuwe Straat",
                "huisnummer": 12,
                "woonplaats": "Utrecht",
            }
        )

    def _setUpChangingBRPMocks(self, m):
        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_2.1.yaml"),
        )
        m.post(
            "https://personen/api/brp/personen",
            [{"json": self.first_response}, {"json": self.second_response}],
        )

    def _brp_requests(self, m):
        return [
            r
            for r in m.request_history
            if r.method == "POST" and r.url == "https://personen/api/brp/personen"
        ]

    def test_subsequent_login_picks_up_changed_brp_data(self, m):
        self._setUpChangingBRPMocks(m)
        user = _new_digid_user()

        _login_through_django(user)

        user.refresh_from_db()
        self.assertTrue(user.is_prepopulated)
        self.assertEqual(
            model_to_dict(user, fields=BRP_FIELDS),
            {
                "first_name": "Merel",
                "infix": "de",
                "last_name": "Kooyman",
                "street": "King Olivereiland",
                "housenumber": "64",
                "city": "'s-Gravenhage",
            },
        )

        _login_through_django(user)

        user.refresh_from_db()
        self.assertEqual(len(self._brp_requests(m)), 2)
        self.assertTrue(user.is_prepopulated)
        self.assertEqual(
            model_to_dict(user, fields=BRP_FIELDS),
            {
                "first_name": "Merel",
                "infix": "de",
                "last_name": "Jansen",
                "street": "Nieuwe Straat",
                "housenumber": "12",
                "city": "Utrecht",
            },
        )

    def test_each_login_fetches_brp_data_once(self, m):
        self._setUpChangingBRPMocks(m)
        user = _new_digid_user()

        for expected_requests in (1, 2):
            with self.subTest(login=expected_requests):
                _login_through_django(user)

                self.assertEqual(len(self._brp_requests(m)), expected_requests)


class TestLogging(HaalCentraalMixin, AssertTimelineLogMixin, TestCase):
    def setUp(self):
        super().setUp()
        config = HaalCentraalConfig.get_solo()
        config.service = ServiceFactory(api_root="https://personen/api/brp")
        config.save()

    @freeze_time("2021-10-18 13:00:00")
    @requests_mock.Mocker()
    def test_login_logs_brp_retrieval(self, m):
        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_2.0.yaml"),
        )
        m.post(
            "https://personen/api/brp/personen",
            status_code=200,
            json=self.load_json_mock("ingeschrevenpersonen.999993847_2.0.json"),
        )
        user = _new_digid_user()

        _login(user)

        self.assertTimelineLog(
            "Retrieving data for user from haal centraal based on BSN",
            level=logging.INFO,
        )
        self.assertTimelineLog(
            _("data was retrieved from haal centraal"),
            level=logging.INFO,
        )

    @requests_mock.Mocker()
    def test_single_entry_is_logged_when_there_is_an_error(self, m):
        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_2.0.yaml"),
        )
        m.post(
            "https://personen/api/brp/personen",
            status_code=500,
        )
        user = _new_digid_user()

        _login(user)

        self.assertTimelineLog(
            "Retrieving data for user from haal centraal based on BSN",
            level=logging.INFO,
        )
        self.assertEqual(TimelineLog.objects.count(), 1)
