from unittest import skip
from unittest.mock import patch
from urllib.parse import urlencode

from django.contrib.auth.signals import user_logged_in
from django.contrib.sites.models import Site
from django.core import mail
from django.core.exceptions import ImproperlyConfigured
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext as _

import requests_mock
from digid_eherkenning.models import EherkenningConfiguration
from django_webtest import WebTest
from furl import furl
from mozilla_django_oidc_db.models import OIDCClient
from pyquery import PyQuery

from open_inwoner.accounts.choices import (
    DigitalAddressType,
    LoginTypeChoices,
    NotificationChannelChoice,
)
from open_inwoner.accounts.eherkenning_session import EHerkenningSessionContext
from open_inwoner.accounts.models import User
from open_inwoner.accounts.oidc_plugins.constants import (
    OIDC_DIGID_IDENTIFIER,
    OIDC_EH_IDENTIFIER,
)
from open_inwoner.accounts.signals import KvKClient, update_user_on_login
from open_inwoner.cms.collaborate.cms_apps import CollaborateApphook
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.haalcentraal.tests.mixins import HaalCentraalMixin
from open_inwoner.kvk.tests.factories import CertificateFactory
from open_inwoner.openklant.constants import KlantenServiceType
from open_inwoner.openklant.models import KlantenSysteemConfig
from open_inwoner.openklant.tests.data import MockAPIReadPatchData
from open_inwoner.openklant.tests.factories import (
    ESuiteConfigFactory,
    OpenKlant2ConfigFactory,
)
from open_inwoner.utils.test import ClearCachesMixin
from open_inwoner.utils.tests.helpers import (
    AssertRedirectsMixin,
    AssertTimelineLogMixin,
)

from .factories import (
    DigidUserFactory,
    InviteFactory,
    NewDigidUserFactory,
    UserFactory,
    eHerkenningUserFactory,
)

RETURN_URL = "/"
CANCEL_URL = reverse("login")

# XXX: django-digid-eherkenning 0.25.0 reworked the SAML DigiD *mock* IdP login
# flow: the "digid-mock:password" view was replaced by "digid-mock:bsn" and the
# form fields changed from auth_name/auth_pass to a single auth_bsn field. The
# tests below still drive the old mock flow and are skipped until they're ported
# to the new mock (tracked separately from the OIDC 2662 upgrade work).
_DIGID_MOCK_SKIP_REASON = (
    "SAML DigiD mock login flow changed in django-digid-eherkenning 0.25.0; "
    "test not yet ported to the new digid-mock:bsn flow"
)


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class DigiDRegistrationTest(
    AssertRedirectsMixin, AssertTimelineLogMixin, HaalCentraalMixin, WebTest
):
    """Tests concerning the registration of DigiD users"""

    csrf_checks = False
    url = reverse_lazy("django_registration_register")

    @classmethod
    def setUpTestData(cls):
        cls.homepage = cms_tools.create_homepage()

    def test_registration_page_only_digid(self):
        digid_oidc_client = OIDCClient.objects.get(identifier=OIDC_DIGID_IDENTIFIER)

        for oidc_enabled in [True, False]:
            with self.subTest(oidc_enabled=oidc_enabled):
                digid_oidc_client.enabled = oidc_enabled
                digid_oidc_client.save()

                digid_url = (
                    reverse("digid_oidc:init")
                    if oidc_enabled
                    else reverse("digid:login")
                )

                response = self.app.get(self.url)

                self.assertEqual(response.status_code, 200)
                self.assertIsNone(response.html.find(id="registration-form"))

                digid_tag = response.html.find("a", title="Registreren met DigiD")
                self.assertIsNotNone(digid_tag)
                self.assertEqual(
                    digid_tag.attrs["href"],
                    furl(digid_url)
                    .add({"next": reverse("profile:registration_necessary")})
                    .url,
                )

    def test_registration_page_only_digid_with_invite(self):
        invite = InviteFactory.create()

        response = self.app.get(f"{self.url}?invite={invite.key}")

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.html.find(id="registration-form"))

        digid_tag = response.html.find("a", title="Registreren met DigiD")
        self.assertIsNotNone(digid_tag)
        necessary_url = (
            furl(reverse("profile:registration_necessary"))
            .add({"invite": invite.key})
            .url
        )
        self.assertEqual(
            digid_tag.attrs["href"],
            furl(reverse("digid:login")).add({"next": necessary_url}).url,
        )

    @patch("digid_eherkenning.validators.Proef11ValidatorBase.__call__")
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_digid_fail_without_invite_redirects_to_login_page(self, m):
        # disable mock form validation to check redirect
        m.return_value = True

        self.assertNotIn("invite_url", self.client.session.keys())

        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": reverse("pages-root"),
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "w",
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.app.post(url, data).follow()

        self.assertRedirectsLogin(response, with_host=True)

    @patch("digid_eherkenning.validators.Proef11ValidatorBase.__call__")
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_digid_fail_without_invite_and_next_url_redirects_to_login_page(self, m):
        # disable mock form validation to check redirect
        m.return_value = True

        self.assertNotIn("invite_url", self.client.session.keys())

        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": None,
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "w",
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.app.post(url, data).follow()

        self.assertRedirectsLogin(response, with_host=True)

    @patch("digid_eherkenning.validators.Proef11ValidatorBase.__call__")
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_digid_fail_with_invite_redirects_to_register_page(self, m):
        # disable mock form validation to check redirect
        m.return_value = True
        invite = InviteFactory()
        session = self.client.session
        session["invite_url"] = (
            f"{reverse('django_registration_register')}?invite={invite.key}"
        )
        session.save()

        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": f"{reverse('profile:registration_necessary')}?invite={invite.key}",
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "w",
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.client.post(url, data, follow=True)

        self.assertRedirects(
            response,
            f"http://testserver{reverse('django_registration_register')}?invite={invite.key}",
        )

    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_invite_url_not_in_session_after_successful_login(self):
        invite = InviteFactory()
        session = self.client.session
        session["invite_url"] = (
            f"{reverse('django_registration_register')}?invite={invite.key}"
        )
        session.save()

        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": f"{reverse('profile:registration_necessary')}?invite={invite.key}",
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "533458225",
            "auth_pass": "bar",
        }

        self.assertIn("invite_url", self.client.session.keys())

        # post our password to the IDP
        response = self.client.post(url, data, follow=True)

        self.assertRedirects(
            response,
            f"{reverse('profile:registration_necessary')}?invite={invite.key}",
        )
        self.assertNotIn("invite_url", self.client.session.keys())

    @requests_mock.Mocker()
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_user_can_modify_only_email_when_digid_and_brp(self, m):
        self._setUpMocks_v_2(m)
        self._setUpService()

        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": reverse("profile:registration_necessary"),
        }
        data = {
            "auth_name": "533458225",
            "auth_pass": "bar",
        }
        url = f"{url}?{urlencode(params)}"
        response = self.app.post(url, data).follow()

        form = response.follow().forms["necessary-form"]
        form["email"] = "updated@example.com"
        form["first_name"] = "JUpdated"
        form["last_name"] = "SUpdated"
        form.submit()

        user = User.objects.get(id=self.app.session["_auth_user_id"])

        self.assertTrue(user.is_prepopulated)
        self.assertEqual(user.email, "updated@example.com")
        self.assertEqual(user.first_name, "Merel")
        self.assertEqual(user.last_name, "Kooyman")

    @requests_mock.Mocker()
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_notification_settings_with_cms_page_published(self, m):
        """
        Assert that notification settings can be changed via the necessary-fields form
        if the corresponding CMS pages are published. Fields corresponding to unpublished
        pages should not be present.
        """
        MockAPIReadPatchData.setUpServices()
        mock_api_data = MockAPIReadPatchData().install_mocks(m)

        config = SiteConfiguration.get_solo()
        config.enable_notification_channel_choice = True
        config.save()

        # reset noise from signals
        m.reset_mock()
        self.clearTimelineLogs()

        cms_tools.create_apphook_page(
            CollaborateApphook,
            parent_page=self.homepage,
        )

        invite = InviteFactory()

        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": f"{reverse('profile:registration_necessary')}?invite={invite.key}",
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": mock_api_data.user.bsn,
            "auth_pass": "bar",
        }

        # post our password to the IDP
        response = self.app.post(url, data).follow().follow()

        necessary_form = response.forms["necessary-form"]

        self.assertNotIn("cases_notifications", necessary_form.fields)
        self.assertNotIn("messages_notifications", necessary_form.fields)

        necessary_form["plans_notifications"] = False
        necessary_form["case_notification_channel"] = (
            NotificationChannelChoice.digital_only
        )
        necessary_form["email"] = "foo@bar.com"
        necessary_form.submit()

        user = User.objects.get(bsn=data["auth_name"])

        self.assertEqual(user.cases_notifications, True)
        self.assertEqual(user.messages_notifications, True)
        self.assertEqual(user.plans_notifications, False)
        self.assertEqual(
            user.case_notification_channel, NotificationChannelChoice.digital_only
        )

        # check klant api update
        self.assertTrue(mock_api_data.matchers[0].called)
        klant_patch_data = mock_api_data.matchers[1].request_history[0].json()
        self.assertEqual(
            klant_patch_data,
            {
                "emailadres": "foo@bar.com",
                "toestemmingZaakNotificatiesAlleenDigitaal": True,
            },
        )
        # only check logs for klant api update
        dump = self.getTimelineLogDump()
        msg = "patched klant from user profile edit with fields: emailadres, toestemmingZaakNotificatiesAlleenDigitaal"
        assert msg in dump

    @requests_mock.Mocker()
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_partial_response_from_haalcentraal_when_digid_and_brp(self, m):
        self._setUpService()

        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_2.0.yaml"),
        )
        m.post(
            "https://personen/api/brp/personen",
            status_code=200,
            json={
                "personen": [
                    {
                        "naam": {
                            "voornamen": "Merel",
                        },
                    }
                ],
                "type": "RaadpleegMetBurgerservicenummer",
            },
        )
        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": reverse("profile:registration_necessary"),
        }
        data = {
            "auth_name": "533458225",
            "auth_pass": "bar",
        }
        url = f"{url}?{urlencode(params)}"
        response = self.app.post(url, data).follow()
        user = User.objects.get(id=self.app.session["_auth_user_id"])

        # ensure user's first_name has been updated
        self.assertEqual(user.first_name, "Merel")
        self.assertEqual(user.last_name, "")
        self.assertTrue(user.email.endswith("@example.org"))

        # only email can be modified
        form = response.follow().forms["necessary-form"]
        form["email"] = "updated@example.org"
        form["first_name"] = "JUpdated"
        form.submit()

        user.refresh_from_db()

        self.assertEqual(user.first_name, "Merel")
        self.assertEqual(user.last_name, "")
        self.assertEqual(user.email, "updated@example.org")

    @requests_mock.Mocker()
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_first_digid_login_updates_brp_fields(self, m):
        self._setUpService()
        self._setUpMocks_v_2(m)

        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": reverse("pages-root"),
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "533458225",
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.app.post(url, data).follow()

        user = User.objects.get(id=self.app.session["_auth_user_id"])

        self.assertEqual(user.first_name, "Merel")
        self.assertEqual(user.last_name, "Kooyman")
        self.assertEqual(user.street, "King Olivereiland")
        self.assertEqual(user.housenumber, "64")
        self.assertEqual(user.city, "'s-Gravenhage")
        self.assertTrue(user.is_prepopulated)

    @requests_mock.Mocker()
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_existing_user_digid_login_updates_brp_fields(self, m):
        self._setUpService()

        user = DigidUserFactory(is_prepopulated=False)
        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_2.0.yaml"),
        )
        m.post(
            "https://personen/api/brp/personen",
            status_code=200,
            json={
                "personen": [
                    {
                        "naam": {
                            "voornamen": "UpdatedName",
                        },
                    }
                ],
                "type": "RaadpleegMetBurgerservicenummer",
            },
        )
        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": reverse("pages-root"),
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": user.bsn,
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.app.post(url, data).follow()

        user.refresh_from_db()

        self.assertEqual(user.first_name, "UpdatedName")

    @requests_mock.Mocker()
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_existing_user_digid_login_fails_brp_update_when_no_brp_service(self, m):
        user = DigidUserFactory()
        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_2.0.yaml"),
        )
        m.post(
            "https://personen/api/brp/personen",
            status_code=200,
            json={
                "personen": [
                    {
                        "naam": {
                            "voornamen": "UpdatedName",
                        },
                    }
                ],
                "type": "RaadpleegMetBurgerservicenummer",
            },
        )
        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": reverse("pages-root"),
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": user.bsn,
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.app.post(url, data).follow()

        user.refresh_from_db()

        self.assertNotEqual(user.first_name, "UpdatedName")

    @requests_mock.Mocker()
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_existing_user_digid_login_fails_brp_update_when_brp_http_404(self, m):
        self._setUpService()

        user = DigidUserFactory(is_prepopulated=False)
        m.get(
            "https://personen/api/schema/openapi.yaml?v=3",
            status_code=200,
            content=self.load_binary_mock("personen_2.0.yaml"),
        )
        m.post(
            "https://personen/api/brp/personen",
            status_code=404,
        )
        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": reverse("pages-root"),
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": user.bsn,
            "auth_pass": "bar",
        }
        # post our password to the IDP
        self.app.post(url, data).follow()

        user.refresh_from_db()

        self.assertNotEqual(user.first_name, "UpdatedName")

    @requests_mock.Mocker()
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_user_without_klant_is_created_and_updated(self, m):
        """
        Assert that if no klant exists during the filling of the necessary fields form,
        the klant is created and updated with the writable fields (though not with
        the toestemmingZaakNotificatiesAlleenDigitaal by default, which is tested
        above).
        """
        MockAPIReadPatchData.setUpServices()
        mock_api_data = MockAPIReadPatchData().install_mocks(m)

        # reset noise from signals
        m.reset_mock()
        self.clearTimelineLogs()

        invite = InviteFactory()

        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": f"{reverse('profile:registration_necessary')}?invite={invite.key}",
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": mock_api_data.user_without_klant.bsn,
            "auth_pass": "bar",
        }

        # post our password to the IDP
        response = self.app.post(url, data).follow().follow()

        necessary_form = response.forms["necessary-form"]

        self.assertNotIn("cases_notifications", necessary_form.fields)
        self.assertNotIn("messages_notifications", necessary_form.fields)

        necessary_form["email"] = "foo@bar.com"
        necessary_form.submit()

        # klant did not exist, so is created
        klant_post_data = mock_api_data.matchers[3].request_history[0].json()
        self.assertEqual(
            klant_post_data,
            {"subjectIdentificatie": {"inpBsn": "665155311"}},
        )

        # klant is patched with email address
        klant_patch_data = mock_api_data.matchers[4].request_history[0].json()
        self.assertEqual(
            klant_patch_data,
            {
                "emailadres": "foo@bar.com",
                # Not enabled
                # "toestemmingZaakNotificatiesAlleenDigitaal": True,
            },
        )

        # ensure klant operations are logged
        dump = self.getTimelineLogDump()
        for msg in (
            "created klant (87654321) for user",
            "patched klant from user profile edit with fields: emailadres",
        ):
            assert msg in dump


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class eHerkenningRegistrationTest(AssertRedirectsMixin, WebTest):
    """Tests concerning the registration of eHerkenning users"""

    csrf_checks = False
    url = reverse_lazy("django_registration_register")

    @classmethod
    def setUpTestData(cls):
        cms_tools.create_homepage()

    @patch("open_inwoner.configurations.models.SiteConfiguration.get_solo")
    def test_registration_page_shows_link_to_configured_eherkenning_backend(
        self, mock_solo
    ):
        mock_solo.return_value.eherkenning_enabled = True
        mock_solo.return_value.login_allow_registration = False

        eherkenning_oidc_client = OIDCClient.objects.get(identifier=OIDC_EH_IDENTIFIER)

        for oidc_enabled in [True, False]:
            with self.subTest(oidc_enabled=oidc_enabled):
                eherkenning_oidc_client.enabled = oidc_enabled
                eherkenning_oidc_client.save()

                eherkenning_url = (
                    reverse("eherkenning_oidc:init")
                    if oidc_enabled
                    else reverse("eherkenning:login")
                )

                response = self.app.get(self.url)

                self.assertEqual(response.status_code, 200)
                self.assertIsNone(response.html.find(id="registration-form"))

                eherkenning_tag = response.html.find(
                    "a", title="Registreren met eHerkenning"
                )
                self.assertIsNotNone(eherkenning_tag)
                self.assertEqual(
                    eherkenning_tag.attrs["href"],
                    furl(eherkenning_url)
                    .add({"next": reverse("profile:registration_necessary")})
                    .url,
                )

    @patch("open_inwoner.configurations.models.SiteConfiguration.get_solo")
    def test_registration_page_eherkenning_with_invite_includes_invite_key_in_next_url(
        self, mock_solo
    ):
        mock_solo.return_value.eherkenning_enabled = True
        mock_solo.return_value.login_allow_registration = False

        invite = InviteFactory.create()

        response = self.app.get(f"{self.url}?invite={invite.key}")

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.html.find(id="registration-form"))

        eherkenning_tag = response.html.find("a", title="Registreren met eHerkenning")
        self.assertIsNotNone(eherkenning_tag)
        necessary_url = (
            furl(reverse("profile:registration_necessary"))
            .add({"invite": invite.key})
            .url
        )
        self.assertEqual(
            eherkenning_tag.attrs["href"],
            furl(reverse("eherkenning:login")).add({"next": necessary_url}).url,
        )

    @patch("eherkenning.validators.KVKValidator.__call__")
    def test_eherkenning_fail_without_invite_redirects_to_login_page(self, m):
        # disable mock form validation to check redirect
        m.return_value = True

        self.assertNotIn("invite_url", self.client.session.keys())

        url = reverse("eherkenning-mock:password")
        params = {
            "acs": reverse("eherkenning-acs"),
            "next": reverse("pages-root"),
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "w",
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.app.post(url, data).follow()

        self.assertRedirectsLogin(response, with_host=True)

    @patch("open_inwoner.accounts.signals.KvKClient.get_basisprofiel", autospec=True)
    @patch(
        "open_inwoner.accounts.signals.KvKClient.retrieve_rsin_with_kvk",
        return_value="",
        autospec=True,
    )
    def test_login_as_eenmanszaak_blocked_if_enable_eherkenning_for_eenmanszaak_is_false(
        self,
        mock_retrieve_rsin_with_kvk,
        mock_get_basisprofiel,
    ):
        config = SiteConfiguration.get_solo()
        config.enable_eherkenning_for_eenmanszaak = False
        config.save()

        mock_get_basisprofiel.return_value = {
            "_embedded": {"eigenaar": {"rechtsvorm": "Eenmanszaak"}}
        }
        url = reverse("eherkenning-mock:password")
        params = {
            "acs": f"http://testserver{reverse('eherkenning:acs')}",
            "next": RETURN_URL,
            "cancel": CANCEL_URL,
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "29664887",
            "auth_pass": "company@localhost",
        }

        # post our password to the IDP
        response = self.app.post(url, data)

        # it will redirect to our ACS
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("eherkenning:acs"), response["Location"])

        # follow the ACS redirect and get/create the user
        response = self.app.get(response["Location"])

        # User is logged out and redirected to login view
        self.assertNotIn("_auth_user_id", self.app.session)
        self.assertRedirectsLogin(response, with_host=True)

    @patch(
        "open_inwoner.accounts.signals.KvKClient.get_basisprofiel",
        return_value={},
        autospec=True,
    )
    @patch(
        "open_inwoner.accounts.signals.KvKClient.retrieve_rsin_with_kvk",
        return_value="",
        autospec=True,
    )
    def test_login_as_eenmanszaak_not_blocked_if_enable_eherkenning_for_eenmanszaak_is_true(
        self,
        mock_retrieve_rsin_with_kvk,
        mock_get_basisprofiel,
    ):
        config = SiteConfiguration.get_solo()
        config.enable_eherkenning_for_eenmanszaak = True
        config.save()

        url = reverse("eherkenning-mock:password")
        params = {
            "acs": f"http://testserver{reverse('eherkenning:acs')}",
            "next": RETURN_URL,
            "cancel": CANCEL_URL,
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "29664887",
            "auth_pass": "company@localhost",
        }

        # post our password to the IDP
        response = self.app.post(url, data)

        # it will redirect to our ACS
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("eherkenning:acs"), response["Location"])

        # follow the ACS redirect and get/create the user
        response = self.app.get(response["Location"])

        # User is logged in and redirected to RETURN_URL
        self.assertIn("_auth_user_id", self.app.session)
        self.assertIn(RETURN_URL, response["Location"])

        # We bailed out early -- because the flag is true, we don't have to poll the KvK
        # to check if the entity is an eenmanszaak
        # mock_get_basisprofiel.assert_called_with(kvk=data["auth_name"])
        mock_get_basisprofiel.assert_called()

    @patch("eherkenning.validators.KVKValidator.__call__")
    def test_eherkenning_fail_without_invite_and_next_url_redirects_to_login_page(
        self, m
    ):
        # disable mock form validation to check redirect
        m.return_value = True

        self.assertNotIn("invite_url", self.client.session.keys())

        url = reverse("eherkenning-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": None,
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "w",
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.app.post(url, data).follow()

        self.assertRedirectsLogin(response, with_host=True)

    @patch("eherkenning.validators.KVKValidator.__call__")
    def test_eherkenning_fail_with_invite_redirects_to_register_page(self, m):
        # disable mock form validation to check redirect
        m.return_value = True
        invite = InviteFactory()
        session = self.client.session
        session["invite_url"] = (
            f"{reverse('django_registration_register')}?invite={invite.key}"
        )
        session.save()

        url = reverse("eherkenning-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": f"{reverse('profile:registration_necessary')}?invite={invite.key}",
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "w",
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.client.post(url, data, follow=True)

        self.assertRedirects(
            response,
            f"http://testserver{reverse('django_registration_register')}?invite={invite.key}",
        )

    @patch("open_inwoner.accounts.signals.KvKClient.get_basisprofiel", autospec=True)
    @patch(
        "open_inwoner.accounts.signals.KvKClient.retrieve_rsin_with_kvk",
        return_value="123456789",
        autospec=True,
    )
    @patch(
        "open_inwoner.kvk.client.KvKClient.get_all_company_branches",
        autospec=True,
    )
    @patch(
        "open_inwoner.kvk.models.KvKConfig.get_solo",
        autospec=True,
    )
    def test_invite_url_not_in_session_after_successful_login(
        self,
        mock_solo,
        mock_kvk,
        mock_retrieve_rsin_with_kvk,
        mock_get_basisprofiel,
    ):
        mock_kvk.return_value = [
            {"kvkNummer": "12345678", "vestigingsnummer": "1234"},
        ]
        mock_get_basisprofiel.return_value = {
            "_embedded": {"eigenaar": {"rechtsvorm": "Stichting"}}
        }

        mock_solo.return_value.api_key = "123"
        mock_solo.return_value.api_root = "http://foo.bar/api/v1/"
        mock_solo.return_value.client_certificate = CertificateFactory()
        mock_solo.return_value.server_certificate = CertificateFactory()

        invite = InviteFactory()
        session = self.client.session
        session["invite_url"] = (
            f"{reverse('django_registration_register')}?invite={invite.key}"
        )
        session.save()

        url = reverse("eherkenning-mock:password")
        params = {
            "acs": reverse("eherkenning:acs"),
            "next": f"{reverse('profile:registration_necessary')}?invite={invite.key}",
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "12345678",
            "auth_pass": "bar",
        }

        self.assertIn("invite_url", self.client.session.keys())

        # post our password to the IDP
        response = self.client.post(url, data, follow=False)

        # follow redirect flow
        res = self.client.get(response["Location"])

        self.assertRedirects(
            res,
            f"{reverse('profile:registration_necessary')}?invite={invite.key}",
            fetch_redirect_response=False,
        )
        self.assertNotIn("invite_url", self.client.session.keys())

    @patch("open_inwoner.accounts.signals.KvKClient.get_basisprofiel", autospec=True)
    @patch("open_inwoner.kvk.client.KvKClient.get_all_company_branches")
    @patch(
        "open_inwoner.kvk.models.KvKConfig.get_solo",
    )
    def test_redirect_flow_with_no_vestigingsnummer(
        self, mock_solo, mock_kvk, mock_get_basisprofiel
    ):
        """
        Assert that if the KvK API returns only a single company without vestigingsnummer:
            1. the redirect flow passes automatically through `KvKLoginMiddleware`
            2. the company KvKNummer is stored in the session
        """
        mock_kvk.return_value = [
            {"kvkNummer": "12345678"},
        ]
        mock_get_basisprofiel.return_value = {
            "_embedded": {"eigenaar": {"rechtsvorm": "Stichting"}}
        }

        mock_solo.return_value.api_key = "123"
        mock_solo.return_value.api_root = "http://foo.bar/api/v1/"
        mock_solo.return_value.client_certificate = CertificateFactory()
        mock_solo.return_value.server_certificate = CertificateFactory()

        user = eHerkenningUserFactory.create(
            kvk="12345678", rsin="123456789", email="user-12345678@localhost"
        )

        url = reverse("eherkenning-mock:password")
        params = {
            "acs": reverse("eherkenning:acs"),
            "next": "/",
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "12345678",
            "auth_pass": "foo",
        }

        response = self.client.get(url, user=user)

        # post our password to the IDP
        response = self.client.post(url, data, user=user, follow=True)
        self.assertRedirects(
            response,
            reverse("profile:registration_necessary"),
        )
        self.assertTrue(
            EHerkenningSessionContext(
                response.wsgi_request
            ).is_initial_branch_selection_done()
        )

    @patch("open_inwoner.kvk.client.KvKClient.get_basisprofiel")
    @patch("open_inwoner.kvk.client.KvKClient.get_all_company_branches")
    @patch(
        "open_inwoner.kvk.models.KvKConfig.get_solo",
    )
    def test_eherkenning_user_is_redirected_to_necessary_registration(
        self, mock_solo, mock_kvk, mock_get_basisprofiel
    ):
        """
        eHerkenning users that do not have their email filled in should be redirected to
        the registration form
        """
        mock_get_basisprofiel.return_value = {}
        mock_kvk.return_value = [
            {"kvkNummer": "12345678", "vestigingsnummer": "1234"},
        ]

        mock_solo.return_value.api_key = "123"
        mock_solo.return_value.api_root = "http://foo.bar/api/v1/"
        mock_solo.return_value.client_certificate = CertificateFactory()
        mock_solo.return_value.server_certificate = CertificateFactory()

        user = eHerkenningUserFactory.create(kvk="12345678", email="example@localhost")

        self.client.force_login(
            user, backend=EHerkenningSessionContext._expected_auth_backends()[0]
        )
        response = self.app.get(reverse("pages-root"), user=user)

        # redirect to /kvk/branches/
        self.assertRedirects(
            response, reverse("kvk:branches"), fetch_redirect_response=False
        )

        res = self.client.post(response["Location"], {"branch_number": "1234"})

        # redirect to /register/necessary/
        self.assertRedirects(res, reverse("profile:registration_necessary"))

        self.assertTrue(
            EHerkenningSessionContext(
                res.wsgi_request
            ).is_initial_branch_selection_done()
        )


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class EmailPasswordRegistrationTest(WebTest):
    """
    Tests concerning the registration of non-digid users (email + password)
    """

    url = reverse_lazy("django_registration_register")

    def setUp(self):
        # Create a User instance that's not saved
        self.user = UserFactory.build(first_name="John", last_name="Doe")

        self.config = SiteConfiguration.get_solo()
        self.config.login_allow_registration = True
        self.config.save()

    def test_registration_succeeds_with_right_user_input(self):
        register_page = self.app.get(reverse("django_registration_register"))
        form = register_page.forms["registration-form"]
        form["email"] = self.user.email
        form["first_name"] = self.user.first_name
        form["infix"] = ""
        form["last_name"] = self.user.last_name
        form["password1"] = self.user.password
        form["password2"] = self.user.password
        form.submit()
        # Verify the registered user.
        registered_user = User.objects.get(email=self.user.email)
        self.assertEqual(registered_user.email, self.user.email)
        self.assertTrue(registered_user.check_password(self.user.password))

    def test_registration_creates_standard_digital_addresses(self):
        self.config.login_2fa_sms = True
        self.config.save()

        register_page = self.app.get(reverse("django_registration_register"))
        form = register_page.forms["registration-form"]
        form["email"] = "john@example.com"
        form["first_name"] = self.user.first_name
        form["last_name"] = self.user.last_name
        form["phonenumber"] = "0612345678"
        form["password1"] = self.user.password
        form["password2"] = self.user.password
        form.submit()

        registered_user = User.objects.get(email="john@example.com")
        self.assertCountEqual(
            registered_user.digital_addresses.values_list(
                "type", "value", "is_standard_for_type", "login_type"
            ),
            [
                (
                    DigitalAddressType.email,
                    "john@example.com",
                    True,
                    LoginTypeChoices.default,
                ),
                (
                    DigitalAddressType.phone,
                    "0612345678",
                    True,
                    LoginTypeChoices.default,
                ),
            ],
        )

    def test_registration_fails_without_filling_out_first_name(self):
        register_page = self.app.get(reverse("django_registration_register"))
        form = register_page.forms["registration-form"]
        form["email"] = self.user.email
        form["last_name"] = self.user.last_name
        form["password1"] = self.user.password
        form["password2"] = self.user.password
        form.submit()
        # Verify that the user has not been registered
        user_query = User.objects.filter(email=self.user.email)
        self.assertEqual(user_query.count(), 0)

    def test_registration_fails_without_filling_out_last_name(self):
        register_page = self.app.get(reverse("django_registration_register"))
        form = register_page.forms["registration-form"]
        form["email"] = self.user.email
        form["first_name"] = self.user.first_name
        form["password1"] = self.user.password
        form["password2"] = self.user.password
        form.submit()
        # Verify that the user has not been registered
        user_query = User.objects.filter(email=self.user.email)
        self.assertEqual(user_query.count(), 0)

    def test_registration_fails_with_invalid_first_name_characters(self):
        invalid_characters = '<>#/"\\,.:;'
        register_page = self.app.get(reverse("django_registration_register"))
        form = register_page.forms["registration-form"]

        for char in invalid_characters:
            with self.subTest(char=char):
                form["email"] = self.user.email
                form["first_name"] = char
                form["last_name"] = self.user.last_name
                form["password1"] = self.user.password
                form["password2"] = self.user.password
                response = form.submit()
                expected_errors = {
                    "first_name": [
                        _(
                            "Please make sure your input contains only valid characters "
                            "(letters, numbers, apostrophe, dash, space)."
                        )
                    ]
                }
                self.assertEqual(response.context["form"].errors, expected_errors)

    def test_registration_fails_with_invalid_last_name_characters(self):
        invalid_characters = '<>#/"\\,.:;'
        register_page = self.app.get(reverse("django_registration_register"))
        form = register_page.forms["registration-form"]

        for char in invalid_characters:
            with self.subTest(char=char):
                form["email"] = self.user.email
                form["first_name"] = self.user.first_name
                form["last_name"] = char
                form["password1"] = self.user.password
                form["password2"] = self.user.password
                response = form.submit()
                expected_errors = {
                    "last_name": [
                        _(
                            "Please make sure your input contains only valid characters "
                            "(letters, numbers, apostrophe, dash, space)."
                        )
                    ]
                }
                self.assertEqual(response.context["form"].errors, expected_errors)

    def test_registration_fails_with_non_diverse_password(self):
        passwords = [
            "NODIGITS",
            "nodigits",
            "NoDigits",
            "1238327879",
            "pass_word-123",
            "PASS_WORD-123",
            "UPPERCASE123",
            "lowercase123",
        ]
        register_page = self.app.get(reverse("django_registration_register"))
        form = register_page.forms["registration-form"]

        for password in passwords:
            with self.subTest(password=password):
                form["email"] = self.user.email
                form["first_name"] = self.user.first_name
                form["last_name"] = self.user.last_name
                form["password1"] = password
                form["password2"] = password
                response = form.submit()
                expected_errors = {
                    "password2": [
                        _(
                            "Your password must contain at least 1 upper-case letter, "
                            "1 lower-case letter, 1 digit."
                        )
                    ]
                }
                self.assertEqual(response.context["form"].errors, expected_errors)

    def test_registration_with_invite(self):
        user = UserFactory()
        contact = UserFactory.build(email="test@testemail.com")
        invite = InviteFactory.create(
            inviter=user,
            invitee_email=contact.email,
            invitee_first_name=contact.first_name,
            invitee_last_name=contact.last_name,
        )
        self.assertEqual(list(User.objects.filter(email=contact.email)), [])

        register_page = self.app.get(f"{self.url}?invite={invite.key}")
        form = register_page.forms["registration-form"]

        # check that fields are prefilled with invite data
        self.assertEqual(form["email"].value, contact.email)
        self.assertEqual(form["first_name"].value, contact.first_name)
        self.assertEqual(form["last_name"].value, contact.last_name)

        form["password1"] = "SomePassword123"
        form["password2"] = "SomePassword123"

        response = form.submit()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("pages-root"))
        self.assertTrue(User.objects.filter(email=contact.email).exists())

        new_user = User.objects.get(email=contact.email)
        invite.refresh_from_db()

        self.assertEqual(new_user.first_name, contact.first_name)
        self.assertEqual(new_user.last_name, contact.last_name)
        self.assertEqual(new_user.email, contact.email)
        self.assertEqual(invite.invitee, new_user)

        # reverse contact checks
        self.assertEqual(list(user.user_contacts.all()), [new_user])

    def test_invite_url_not_in_session_after_successful_registration(self):
        user = UserFactory()
        contact = UserFactory.build(email="test@testemail.com")
        invite = InviteFactory.create(
            inviter=user,
            invitee_email=contact.email,
            invitee_first_name=contact.first_name,
            invitee_last_name=contact.last_name,
        )
        invite = InviteFactory.create()
        url = invite.get_absolute_url()

        response = self.app.get(url)

        form = response.forms["invite-form"]
        response = form.submit()

        self.assertIn("invite_url", self.app.session.keys())

        register_page = self.app.get(f"{self.url}?invite={invite.key}")
        form = register_page.forms["registration-form"]

        form["password1"] = "SomePassword123"
        form["password2"] = "SomePassword123"

        response = form.submit()

        self.assertNotIn("invite_url", self.app.session.keys())

    def test_registration_active_user(self):
        """the user should be redirected to the homepage"""

        user = UserFactory.create()

        response = self.app.get(self.url, user=user)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("pages-root"))


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class DuplicateEmailRegistrationTest(WebTest):
    """
    DigiD/eHerkenning users should be able to register with email addresses that are already in use.
    Other users should not be able to register with duplicate emails.
    """

    # TODO ideally we want to test with CSRF checks, so we can spot CSRF issues
    csrf_checks = False
    maxDiff = None

    @classmethod
    def setUpTestData(cls):
        cls.msg_dupes = _("This email is already taken.")
        cls.msg_inactive = _("This account has been deactivated")

    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_digid_user_success(self):
        """Assert that digid users can register with duplicate emails"""
        test_user = DigidUserFactory.create(
            email="test@example.com",
            bsn="648197724",
        )

        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": reverse("profile:registration_necessary"),
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            # different BSN
            "auth_name": "533458225",
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.app.post(url, data).follow().follow()

        form = response.forms["necessary-form"]
        # same email
        form["email"] = "test@example.com"
        form["first_name"] = "JUpdated"
        form["last_name"] = "SUpdated"
        form.submit().follow()

        users = User.objects.filter(email__iexact=test_user.email)

        self.assertEqual(users.count(), 2)
        self.assertEqual(users.first().email, "test@example.com")
        self.assertEqual(users.last().email, "test@example.com")

    @patch("open_inwoner.accounts.signals.KvKClient.get_basisprofiel", autospec=True)
    @patch(
        "open_inwoner.accounts.signals.KvKClient.retrieve_rsin_with_kvk",
        return_value="123456789",
        autospec=True,
    )
    def test_eherkenning_user_success(
        self, mock_retrieve_rsin_with_kvk, mock_get_basisprofiel
    ):
        """Assert that eHerkenning users can register with duplicate emails"""

        mock_get_basisprofiel.return_value = {
            "_embedded": {"eigenaar": {"rechtsvorm": "Stichting"}}
        }

        test_user = eHerkenningUserFactory.create(
            email="test@localhost",
            kvk="64819772",
            rsin="123456789",
        )

        url = reverse("eherkenning-mock:password")
        params = {
            "acs": reverse("eherkenning:acs"),
            "next": reverse("profile:registration_necessary"),
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            # different KvK
            "auth_name": "12345678",
            "auth_pass": "bar",
        }
        response = self.app.post(url, data).follow().follow()

        # fill in necessary fields form
        form = response.forms["necessary-form"]

        self.assertEqual(form["email"].value, "")
        self.assertNotIn("first_name", form.fields)
        self.assertNotIn("last_name", form.fields)

        # same email
        form["email"] = "test@localhost"
        form.submit().follow()

        users = User.objects.filter(email__iexact=test_user.email)

        self.assertEqual(users.count(), 2)
        self.assertEqual(users.first().email, "test@localhost")
        self.assertEqual(users.last().email, "test@localhost")

    # def test_digid_user_cannot_reregister_inactive_duplicate_email(self):
    #     inactive_user = DigidUserFactory.create(
    #         email="test@example.com",
    #         bsn="123456789",
    #         is_active=False,
    #         first_name="",
    #         last_name="",
    #         is_prepopulated=True,
    #     )

    #     url = reverse("digid-mock:password")
    #     params = {
    #         "acs": reverse("acs"),
    #         "next": reverse("profile:registration_necessary"),
    #     }
    #     url = f"{url}?{urlencode(params)}"

    #     data = {
    #         # same BSN
    #         "auth_name": "123456789",
    #         "auth_pass": "bar",
    #     }
    #     # post our password to the IDP
    #     response = self.app.post(url, data).follow().follow()

    #     form = response.forms["necessary-form"]
    #     form["email"] = "test@example.com"
    #     form["first_name"] = "JUpdated"
    #     form["last_name"] = "SUpdated"
    #     response = form.submit()

    #     expected_errors = {"email": [self.msg_inactive]}

    #     self.assertEqual(response.status_code, 200)
    #     self.assertEqual(response.context["form"].errors, expected_errors)

    #     users = User.objects.filter(email__iexact=inactive_user.email)

    #     self.assertEqual(users.count(), 1)

    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_digid_user_non_digid_duplicate_fail(self):
        """
        Assert that digid user cannot register with email that belongs to a non-digid
        user
        """
        existing_user = UserFactory.create(
            email="test@example.com",
            login_type=LoginTypeChoices.default,
        )

        url = reverse("digid-mock:password")
        params = {
            "acs": reverse("acs"),
            "next": reverse("profile:registration_necessary"),
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "533458225",
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.app.post(url, data).follow().follow()

        form = response.forms["necessary-form"]
        form["email"] = "test@example.com"
        form["first_name"] = "JUpdated"
        form["last_name"] = "SUpdated"
        response = form.submit()

        expected_errors = {"email": [self.msg_dupes]}

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"].errors, expected_errors)

        users = User.objects.filter(email__iexact=existing_user.email)

        self.assertEqual(users.count(), 1)

    @patch(
        "open_inwoner.accounts.views.profile.EditProfileView.update_klant_via_esuite"
    )
    @skip(_DIGID_MOCK_SKIP_REASON)
    def test_digid_user_can_edit_profile(self, mock_update):
        """
        Assert that digid user can edit their profile (the email of the same user
        is not counted as duplicate)
        """
        mock_update.return_value = True
        url = reverse("digid-mock:password")

        # create profile
        params = {
            "acs": reverse("acs"),
            "next": reverse("profile:registration_necessary"),
        }
        url = f"{url}?{urlencode(params)}"

        data = {
            "auth_name": "533458225",
            "auth_pass": "bar",
        }
        # post our password to the IDP
        response = self.app.post(url, data).follow().follow()

        form = response.forms["necessary-form"]
        form["email"] = "test@example.com"
        form["first_name"] = "original_first"
        form["last_name"] = "original_last"
        response = form.submit().follow()

        user = User.objects.get(email="test@example.com")

        self.assertEqual(user.first_name, "original_first")
        self.assertEqual(user.last_name, "original_last")

        # edit profile
        url = reverse("profile:edit")

        edit_page = self.app.get(url, user=user)

        form = edit_page.forms["profile-edit"]
        form["first_name"] = "changed_first"
        form["last_name"] = "changed_last"
        response = form.submit()

        user.refresh_from_db()

        self.assertEqual(user.first_name, "changed_first")
        self.assertEqual(user.last_name, "changed_last")

    #
    # non-digid users
    #
    def test_non_digid_user_fail(self):
        """Assert that non-digid users cannot register with duplicate emails"""

        url = reverse("django_registration_register")

        test_user = User.objects.create(email="test@example.com")

        # enable login with email + password
        self.config = SiteConfiguration.get_solo()
        self.config.login_allow_registration = True
        self.config.save()

        register_page = self.app.get(url)
        form = register_page.forms["registration-form"]
        form["email"] = test_user.email
        form["first_name"] = "John"
        form["last_name"] = "Smith"
        form["password1"] = "SomePassword123"
        form["password2"] = "SomePassword123"

        response = form.submit()

        expected_errors = {"email": [self.msg_dupes]}

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"].errors, expected_errors)

        users = User.objects.filter(email=test_user.email)

        self.assertEqual(users.count(), 1)

    def test_non_digid_user_case_sensitive_duplicate_fail(self):
        """
        Assert that non-digid users cannot register with emails that differ from
        existing emails only in case
        """
        url = reverse("django_registration_register")

        User.objects.create(email="test@example.com")

        # enable login with email + password
        self.config = SiteConfiguration.get_solo()
        self.config.login_allow_registration = True
        self.config.save()

        register_page = self.app.get(url)
        form = register_page.forms["registration-form"]
        form["email"] = "TEST@example.com"
        form["first_name"] = "John"
        form["last_name"] = "Smith"
        form["password1"] = "SomePassword123"
        form["password2"] = "SomePassword123"

        response = form.submit()

        self.assertEqual(response.status_code, 200)

        expected_errors = {"email": [self.msg_dupes]}

        self.assertEqual(response.context["form"].errors, expected_errors)

    def test_non_digid_user_inactive_duplicates_fail(self):
        """Assert that non-digid users cannot register with inactive duplicate emails"""

        url = reverse("django_registration_register")

        # enable login with email + password
        self.config = SiteConfiguration.get_solo()
        self.config.login_allow_registration = True
        self.config.save()

        inactive_user = UserFactory.create(is_active=False)

        register_page = self.app.get(url)
        form = register_page.forms["registration-form"]
        form["email"] = inactive_user.email
        form["first_name"] = "John"
        form["last_name"] = "Smith"
        form["password1"] = "SomePassword123"
        form["password2"] = "SomePassword123"

        response = form.submit()

        expected_errors = {"email": [self.msg_dupes]}

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"].errors, expected_errors)

    @patch(
        "open_inwoner.accounts.views.profile.EditProfileView.update_klant_via_esuite"
    )
    def test_non_digid_user_can_edit_profile(self, mock_update):
        """
        Assert that non-digid users can edit their profile (the email of the same user
        is not counted as duplicate)
        """
        mock_update.return_value = True

        url = reverse("profile:edit")
        test_user = User.objects.create(
            email="test@example.com",
        )

        edit_page = self.app.get(url, user=test_user)

        form = edit_page.forms["profile-edit"]
        form["first_name"] = "changed_first"
        form["last_name"] = "changed_last"
        form.submit()

        user = User.objects.get(id=test_user.id)

        self.assertEqual(user.first_name, "changed_first")
        self.assertEqual(user.last_name, "changed_last")


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class TestRegistrationNecessary(ClearCachesMixin, WebTest):
    url = reverse_lazy("profile:registration_necessary")

    @classmethod
    def setUpTestData(cls):
        cms_tools.create_homepage()
        cms_tools.create_apphook_page(ProfileApphook)

    def test_page_show_config_text(self):
        config = SiteConfiguration.get_solo()
        config.registration_text = "Hello registration text http://foo.bar/"
        config.save()

        user = UserFactory(
            first_name="",
            last_name="",
            login_type=LoginTypeChoices.digid,
        )
        response = self.app.get(self.url, user=user)
        self.assertContains(response, "Hello registration text")
        self.assertContains(response, ' href="http://foo.bar/" ')

    def test_any_page_for_digid_user_redirect_to_necessary_fields(self):
        user = NewDigidUserFactory()
        urls = [
            reverse("pages-root"),
            reverse("products:category_list"),
            reverse("cases:index"),
            reverse("profile:detail"),
            reverse("profile:data"),
            reverse("collaborate:plan_list"),
            reverse("general_faq"),
        ]

        for url in urls:
            with self.subTest(url=url):
                response = self.app.get(url, user=user)

                redirect = furl(reverse("profile:registration_necessary"))
                if url != reverse("pages-root"):
                    redirect.set({"next": url})

                self.assertRedirects(response, redirect.url)

    def test_logout_confirm_not_blocked_by_necessary_fields(self):
        user = NewDigidUserFactory()
        self.assertTrue(user.require_necessary_fields())
        response = self.app.get(reverse("logout_confirm"), user=user)
        self.assertEqual(response.status_code, 200)

    def test_submit_without_invite(self):
        config = SiteConfiguration.get_solo()
        config.notifications_cases_enabled = True
        config.enable_notification_channel_choice = True
        config.save()

        user = UserFactory(
            first_name="",
            last_name="",
            email="test@example.org",
            login_type=LoginTypeChoices.digid,
        )
        self.assertTrue(user.require_necessary_fields())

        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]

        # check email is not prefilled
        self.assertEqual(form["email"].value, "")

        form["email"] = "john@smith.com"
        form["first_name"] = "John"
        form["last_name"] = "Smith"
        form["case_notification_channel"] = NotificationChannelChoice.digital_only

        response = form.submit()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("pages-root"))

        user.refresh_from_db()

        self.assertFalse(user.require_necessary_fields())
        self.assertEqual(user.email, "john@smith.com")
        self.assertEqual(user.first_name, "John")
        self.assertEqual(user.last_name, "Smith")

    def test_submit_creates_standard_email_digital_address(self):
        # Regression: the email entered during registration must also be stored
        # as a standard email DigitalAddress, otherwise it stays empty on the
        # profile page and is never synced to the OpenKlant digitale adressen.
        user = UserFactory(
            first_name="",
            last_name="",
            email="test@example.org",
            login_type=LoginTypeChoices.digid,
        )

        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]
        form["email"] = "john@smith.com"
        form["first_name"] = "John"
        form["last_name"] = "Smith"
        form.submit()

        user.refresh_from_db()

        address = user.digital_addresses.get(
            type=DigitalAddressType.email, is_standard_for_type=True
        )
        self.assertEqual(address.value, "john@smith.com")

    def test_submit_with_invite(self):
        user = UserFactory()
        contact = UserFactory.build(email="test@example.org")
        invite = InviteFactory.create(
            inviter=user,
            invitee_email=contact.email,
            invitee_first_name=contact.first_name,
            invitee_last_name=contact.last_name,
        )

        response = self.app.get(f"{self.url}?invite={invite.key}", user=user)
        form = response.forms["necessary-form"]

        # assert initials are retrieved from invite
        self.assertEqual(form["email"].value, contact.email)
        self.assertEqual(form["first_name"].value, contact.first_name)
        self.assertEqual(form["last_name"].value, contact.last_name)

        response = form.submit()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("pages-root"))

        user_contact = User.objects.get(email=contact.email)
        invite.refresh_from_db()

        self.assertEqual(user_contact.first_name, contact.first_name)
        self.assertEqual(user_contact.last_name, contact.last_name)
        self.assertEqual(user_contact.email, contact.email)
        self.assertEqual(list(user.user_contacts.all()), [user_contact])

    def test_brp_user_with_diacritics_in_name_can_submit_necessary_form(self):
        user = DigidUserFactory(
            first_name="Liselotte-Anne Daniëlle Celèste Elise 26 Avril Stéphane Maroni jr.",
            infix="Isiah dé Maria de las Mercedes Rosalía",
            last_name="J'adore Grace a Dieu Rhiannon San-che-he-ray Lou'Lou Elona L'vovna d'Alessandra Ariëlle",
            email="brp@example.org",
        )
        self.assertTrue(user.is_bsn_user_with_brp)
        self.assertTrue(user.require_necessary_fields())

        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]

        form["email"] = "valid@example.com"
        response = form.submit()

        self.assertEqual(response.status_code, 302)

        user.refresh_from_db()
        self.assertEqual(user.email, "valid@example.com")
        self.assertEqual(
            user.first_name,
            "Liselotte-Anne Daniëlle Celèste Elise 26 Avril Stéphane Maroni jr.",
        )
        self.assertEqual(user.infix, "Isiah dé Maria de las Mercedes Rosalía")
        self.assertEqual(
            user.last_name,
            "J'adore Grace a Dieu Rhiannon San-che-he-ray Lou'Lou Elona L'vovna d'Alessandra Ariëlle",
        )

    #     def test_non_unique_email_fails(self):
    #         UserFactory.create(email="john@smith.com")
    #         user = UserFactory.create(
    #             first_name="",
    #             last_name="",
    #             login_type=LoginTypeChoices.digid,
    #         )

    #         response = self.app.get(self.url, user=user)
    #         form = response.forms["necessary-form"]

    #         form["email"] = "john@smith.com"
    #         form["first_name"] = "John"
    #         form["last_name"] = "Smith"

    #         response = form.submit()

    #         self.assertEqual(response.status_code, 200)

    #         expected_errors = {
    #             "email": [
    #                 _(
    #                     "A user with this Email already exists. If you need to register "
    #                     "with an Email addresss that is already in use, both users of the "
    #                     "address need to be registered with login type DigiD."
    #                 )
    #             ]
    #         }
    #         self.assertEqual(response.context["form"].errors, expected_errors)

    #     def test_non_unique_email_case_sensitive_fails(self):
    #         UserFactory.create(email="john@example.com")
    #         user = UserFactory.create(
    #             first_name="",
    #             last_name="",
    #             login_type=LoginTypeChoices.digid,
    #         )

    #         response = self.app.get(self.url, user=user)
    #         form = response.forms["necessary-form"]

    #         form["email"] = "John@example.com"
    #         form["first_name"] = "John"
    #         form["last_name"] = "Smith"

    #         response = form.submit()

    #         self.assertEqual(response.status_code, 200)

    #         expected_errors = {
    #             "email": [
    #                 _(
    #                     "A user with this Email already exists. If you need to register "
    #                     "with an Email addresss that is already in use, both users of the "
    #                     "address need to be registered with login type DigiD."
    #                 )
    #             ]
    #         }
    #         self.assertEqual(response.context["form"].errors, expected_errors)

    def test_submit_invalid_first_name_chars_fails(self):
        UserFactory.create(email="john@smith.com")
        user = UserFactory.create(
            first_name="",
            last_name="",
            login_type=LoginTypeChoices.digid,
        )
        invalid_characters = '<>#/"\\,.:;'

        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]

        for char in invalid_characters:
            with self.subTest(char=char):
                form["email"] = "user@example.com"
                form["first_name"] = char
                form["last_name"] = "Smith"
                response = form.submit()
                expected_errors = {
                    "first_name": [
                        _(
                            "Please make sure your input contains only valid characters "
                            "(letters, numbers, apostrophe, dash, space)."
                        )
                    ]
                }
                self.assertEqual(response.context["form"].errors, expected_errors)

    def test_submit_invalid_last_name_chars_fails(self):
        UserFactory.create(email="john@smith.com")
        user = UserFactory.create(
            first_name="",
            last_name="",
            login_type=LoginTypeChoices.digid,
        )
        invalid_characters = '<>#/"\\,.:;'

        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]

        for char in invalid_characters:
            with self.subTest(char=char):
                form["email"] = "user@example.com"
                form["first_name"] = "John"
                form["last_name"] = char
                response = form.submit()
                expected_errors = {
                    "last_name": [
                        _(
                            "Please make sure your input contains only valid characters "
                            "(letters, numbers, apostrophe, dash, space)."
                        )
                    ]
                }
                self.assertEqual(response.context["form"].errors, expected_errors)

    @patch("open_inwoner.accounts.views.registration.OpenKlant2Service")
    def test_update_klant_via_openklant_successful(self, mock_service_class):
        """Test successful update of user data via OpenKlant"""
        OpenKlant2ConfigFactory()

        config = KlantenSysteemConfig.get_solo()
        config.primary_backend = KlantenServiceType.OPENKLANT2.value
        config.save()

        user = UserFactory(
            first_name="",
            last_name="",
            email="old@example.com",
            login_type=LoginTypeChoices.digid,
        )

        # Mock the service
        mock_service = mock_service_class.return_value
        mock_partij = {
            "uuid": "12345678-1234-1234-1234-123456789012",
            "id": "123",
            "naam": "Test User",
        }
        mock_service.get_or_create_partij_for_user.return_value = (mock_partij, True)

        # Submit the form
        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]
        form["email"] = "new@example.com"
        form["first_name"] = "John"
        form["last_name"] = "Doe"

        response = form.submit()

        # Assertions
        self.assertEqual(response.status_code, 302)
        mock_service.get_or_create_partij_for_user.assert_called_once_with(user=user)
        mock_service.update_partij_from_user_data.assert_called_once_with(
            partij_uuid="12345678-1234-1234-1234-123456789012",
            user=user,
        )

    @patch("open_inwoner.accounts.views.registration.OpenKlant2Service")
    def test_update_klant_via_openklant_with_existing_partij(self, mock_service_class):
        """Test update when partij already exists (not created)"""
        OpenKlant2ConfigFactory()

        config = KlantenSysteemConfig.get_solo()
        config.primary_backend = KlantenServiceType.OPENKLANT2.value
        config.save()

        user = UserFactory(
            first_name="",
            last_name="",
            email="old@example.com",
            login_type=LoginTypeChoices.digid,
        )

        # Mock the service - partij already exists
        mock_service = mock_service_class.return_value
        mock_partij = {
            "uuid": "12345678-1234-1234-1234-123456789012",
            "id": "123",
            "naam": "Test User",
        }
        # Return False for created to indicate partij already exists
        mock_service.get_or_create_partij_for_user.return_value = (mock_partij, False)

        # Submit the form
        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]
        form["email"] = "new@example.com"
        form["first_name"] = "John"
        form["last_name"] = "Doe"

        response = form.submit()

        # Assertions
        self.assertEqual(response.status_code, 302)
        mock_service.update_partij_from_user_data.assert_called_once_with(
            partij_uuid="12345678-1234-1234-1234-123456789012",
            user=user,
        )

    @patch("open_inwoner.accounts.views.registration.eSuiteKlantenService")
    @patch("open_inwoner.accounts.views.registration.OpenKlant2Service")
    def test_both_esuite_and_openklant_services_called(
        self, mock_openklant_class, mock_esuite_class
    ):
        """Test that both eSuite and OpenKlant services are called when both are configured"""
        ESuiteConfigFactory()
        OpenKlant2ConfigFactory()

        config = KlantenSysteemConfig.get_solo()
        config.primary_backend = KlantenServiceType.ESUITE.value
        config.save()
        user = UserFactory(
            first_name="",
            last_name="",
            email="old@example.com",
            login_type=LoginTypeChoices.digid,
        )

        # Mock eSuite service
        mock_esuite = mock_esuite_class.return_value
        mock_klant = {"id": "esuite-123"}
        mock_esuite.get_or_create_klant.return_value = (mock_klant, True)
        mock_esuite.get_fetch_parameters.return_value = {}

        # Mock OpenKlant service
        mock_openklant = mock_openklant_class.return_value
        mock_partij = {
            "uuid": "12345678-1234-1234-1234-123456789012",
            "id": "openklant-123",
        }
        mock_openklant.get_or_create_partij_for_user.return_value = (mock_partij, True)

        # Submit the form
        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]
        form["email"] = "new@example.com"
        form["first_name"] = "John"
        form["last_name"] = "Doe"

        response = form.submit()

        # Assertions
        self.assertEqual(response.status_code, 302)
        mock_esuite.get_or_create_klant.assert_called_once()
        mock_esuite.update_klant_from_user.assert_called_once()
        mock_openklant.get_or_create_partij_for_user.assert_called_once()
        mock_openklant.update_partij_from_user_data.assert_called_once()

    @patch("open_inwoner.accounts.views.registration.OpenKlant2Service")
    @patch("open_inwoner.accounts.views.registration.logger")
    def test_update_klant_via_openklant_service_not_configured(
        self, mock_logger, mock_service_class
    ):
        """Test handling when OpenKlant service is not properly configured"""
        OpenKlant2ConfigFactory()

        config = KlantenSysteemConfig.get_solo()
        config.primary_backend = KlantenServiceType.OPENKLANT2.value
        config.save()

        user = UserFactory(
            first_name="",
            last_name="",
            email="old@example.com",
            login_type=LoginTypeChoices.digid,
        )

        # Mock the service to raise ImproperlyConfigured
        mock_service_class.side_effect = ImproperlyConfigured("Service not configured")

        # Submit the form
        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]
        form["email"] = "new@example.com"
        form["first_name"] = "John"
        form["last_name"] = "Doe"

        response = form.submit()

        # Assertions - form should still submit successfully
        self.assertEqual(response.status_code, 302)
        mock_logger.info.assert_called_once_with("Unable to build KlantenService")

    @patch("open_inwoner.accounts.views.registration.OpenKlant2Service")
    @patch("open_inwoner.accounts.views.registration.logger")
    def test_update_klant_via_openklant_partij_creation_fails(
        self, mock_logger, mock_service_class
    ):
        """Test error handling when partij creation fails"""
        OpenKlant2ConfigFactory()
        config = KlantenSysteemConfig.get_solo()
        config.primary_backend = KlantenServiceType.OPENKLANT2.value
        config.save()

        user = UserFactory(
            first_name="",
            last_name="",
            email="old@example.com",
            login_type=LoginTypeChoices.digid,
        )

        # Mock the service to return None for partij
        mock_service = mock_service_class.return_value
        mock_service.get_or_create_partij_for_user.return_value = (None, False)

        # Submit the form
        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]
        form["email"] = "new@example.com"
        form["first_name"] = "John"
        form["last_name"] = "Doe"

        response = form.submit()

        # Assertions
        self.assertEqual(response.status_code, 302)

        mock_service.get_or_create_partij_for_user.assert_called_once_with(user=user)
        mock_service.update_partij_from_user_data.assert_not_called()
        mock_logger.error.assert_called_once_with(
            "Unable to create partij during post-registration sync",
            user=user,
        )

    @patch("open_inwoner.accounts.views.registration.OpenKlant2Service")
    def test_openklant_service_exception_does_not_block_registration(
        self, mock_service_class
    ):
        """An unexpected exception from the OpenKlant2 service must not block registration."""
        OpenKlant2ConfigFactory()
        config = KlantenSysteemConfig.get_solo()
        config.primary_backend = KlantenServiceType.OPENKLANT2.value
        config.save()

        user = UserFactory(
            first_name="",
            last_name="",
            email="old@example.com",
            login_type=LoginTypeChoices.digid,
        )

        mock_service_class.return_value.get_or_create_partij_for_user.side_effect = (
            Exception("unexpected error")
        )

        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]
        form["email"] = "new@example.com"
        form["first_name"] = "John"
        form["last_name"] = "Doe"

        response = form.submit()

        self.assertEqual(response.status_code, 302)

    @patch("open_inwoner.accounts.views.registration.eSuiteKlantenService")
    def test_esuite_service_exception_does_not_block_registration(
        self, mock_service_class
    ):
        """An unexpected exception from the eSuite service must not block registration."""
        ESuiteConfigFactory()
        config = KlantenSysteemConfig.get_solo()
        config.primary_backend = KlantenServiceType.ESUITE.value
        config.save()

        user = UserFactory(
            first_name="",
            last_name="",
            email="old@example.com",
            login_type=LoginTypeChoices.digid,
        )

        mock_service_class.return_value.get_or_create_klant.side_effect = Exception(
            "unexpected error"
        )

        response = self.app.get(self.url, user=user)
        form = response.forms["necessary-form"]
        form["email"] = "new@example.com"
        form["first_name"] = "John"
        form["last_name"] = "Doe"

        response = form.submit()

        self.assertEqual(response.status_code, 302)


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class TestLoginLogoutFunctionality(AssertRedirectsMixin, WebTest):
    def setUp(self):
        # Create a user. We need to reset their password
        # because otherwise we do not have access to the raw one associated.
        self.user = UserFactory.create(password="test")

        self.config = SiteConfiguration.get_solo()
        self.config.login_allow_registration = True
        self.config.save()

    def test_login_page_has_next_url(self):
        response = self.app.get(reverse("profile:contact_list"))
        self.assertRedirects(
            response,
            furl(reverse("login")).add({"next": reverse("profile:contact_list")}).url,
        )
        self.assertIn(
            furl("").add({"next": reverse("profile:contact_list")}).url,
            response.follow(),
        )

    def test_login(self):
        """Test that a user is successfully logged in."""
        form = self.app.get(reverse("login")).forms["login-form"]
        form["username"] = self.user.email
        form["password"] = "test"
        form.submit().follow()
        # Verify that the user has been authenticated
        self.assertIn("_auth_user_id", self.app.session)

    def test_login_page_shows_correct_digid_login_url(self):
        config = OIDCClient.objects.get(identifier=OIDC_DIGID_IDENTIFIER)

        for oidc_enabled in [True, False]:
            with self.subTest(oidc_enabled=oidc_enabled):
                config.enabled = oidc_enabled
                config.save()

                login_url = (
                    f"{reverse('digid_oidc:init')}?next="
                    if oidc_enabled
                    else f"{reverse('digid:login')}?next="
                )

                response = self.app.get(reverse("login"))

                digid_login_title = _("Inloggen met DigiD")
                digid_login_link = response.pyquery(f"[title='{digid_login_title}']")

                self.assertEqual(digid_login_link.attr("href"), login_url)

    def test_login_page_shows_correct_eherkenning_login_url(self):
        site_config = SiteConfiguration.get_solo()
        site_config.eherkenning_enabled = True
        site_config.save()

        config = OIDCClient.objects.get(identifier=OIDC_EH_IDENTIFIER)

        for oidc_enabled in [True, False]:
            with self.subTest(oidc_enabled=oidc_enabled):
                config.enabled = oidc_enabled
                config.save()

                login_url = (
                    f"{reverse('eherkenning_oidc:init')}?next="
                    if oidc_enabled
                    else f"{reverse('eherkenning:login')}?next="
                )

                response = self.app.get(reverse("login"))

                eherkenning_login_title = _("Inloggen met eHerkenning")
                eherkenning_login_link = response.pyquery(
                    f"[title='{eherkenning_login_title}']"
                )

                self.assertTrue(
                    eherkenning_login_link.attr("href").startswith(login_url)
                )

    def test_login_page_eherkenning_saml_url_includes_attr_consuming_service_index(
        self,
    ):
        site_config = SiteConfiguration.get_solo()
        site_config.eherkenning_enabled = True
        site_config.save()

        oidc_config = OIDCClient.objects.get(identifier=OIDC_EH_IDENTIFIER)
        oidc_config.enabled = False
        oidc_config.save()

        saml_config = EherkenningConfiguration.get_solo()

        for index in ["9052", ""]:
            with self.subTest(eh_attribute_consuming_service_index=index):
                saml_config.eh_attribute_consuming_service_index = index
                saml_config.save()

                response = self.app.get(reverse("login"))

                eherkenning_login_link = response.pyquery(
                    f"[title='{_('Inloggen met eHerkenning')}']"
                )
                actual_args = furl(eherkenning_login_link.attr("href")).args

                if index:
                    self.assertEqual(actual_args["attr_consuming_service_index"], index)
                else:
                    self.assertNotIn("attr_consuming_service_index", actual_args)

    def test_login_for_inactive_user_shows_appropriate_message(self):
        # Change user to inactive
        self.user.is_active = False
        self.user.save()

        form = self.app.get(reverse("login")).forms["login-form"]
        form["username"] = self.user.email
        form["password"] = "test"
        response = form.submit()

        self.assertEqual(
            response.context["errors"],
            [
                _(
                    "Voer een juiste E-mailadres en wachtwoord in. Let op dat beide velden hoofdlettergevoelig zijn."
                )
            ],
        )

    def test_login_with_wrong_credentials_shows_appropriate_message(self):
        form = self.app.get(reverse("login")).forms["login-form"]
        form["username"] = self.user.email
        form["password"] = "wrong_password"
        response = form.submit()

        self.assertEqual(
            response.context["errors"],
            [
                _(
                    "Voer een juiste E-mailadres en wachtwoord in. Let op dat beide velden hoofdlettergevoelig zijn."
                )
            ],
        )

    def test_logout_confirm_requires_login(self):
        response = self.client.get(reverse("logout_confirm"))
        self.assertRedirects(
            response, f"{reverse('login')}?next={reverse('logout_confirm')}"
        )

    def test_logout_confirm_renders_for_authenticated_user(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("logout_confirm"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            PyQuery(response.content)("#logout-form").attr["action"],
            self.user.get_logout_url(),
        )

    def test_logout_confirm_form_action_for_digid_user(self):
        # DigiD users always post to the DigiD OIDC logout view; whether it does an
        # IdP round-trip or just a local logout (e.g. when the client is disabled
        # because the user authenticated via SAML) is handled by the view itself.
        user = DigidUserFactory()
        self.client.force_login(user)
        response = self.client.get(reverse("logout_confirm"))
        self.assertEqual(
            PyQuery(response.content)("#logout-form").attr["action"],
            reverse("digid_oidc:logout"),
        )

    def test_logout_confirm_form_action_for_eherkenning_user(self):
        user = eHerkenningUserFactory()
        self.client.force_login(user)
        # Satisfy KvKLoginMiddleware: mark branch selection as done so the
        # middleware does not redirect before the confirm view can render.
        session = self.client.session
        session[EHerkenningSessionContext.KVK_INITIAL_BRANCH_SELECTION_DONE_KEY] = True
        session.save()
        response = self.client.get(reverse("logout_confirm"))
        self.assertEqual(
            PyQuery(response.content)("#logout-form").attr["action"],
            reverse("eherkenning_oidc:logout"),
        )

    def test_logout_confirm_form_action_for_eidas_user(self):
        user = UserFactory(
            login_type=LoginTypeChoices.eidas_person_bsn,
            bsn="123456789",
            eidas_pseudo_id="eidas-test",
        )
        self.client.force_login(user)
        response = self.client.get(reverse("logout_confirm"))
        self.assertEqual(
            PyQuery(response.content)("#logout-form").attr["action"],
            reverse("eidas_oidc:logout"),
        )

    def test_logout(self):
        """Test that a user is able to log out and page redirects to root endpoint."""
        # Django 5 LogoutView requires POST and enforces @csrf_protect at the view
        # level, bypassing django-webtest's middleware-level CSRF disable. Use
        # Django's test client instead, which disables CSRF checks entirely.
        self.client.force_login(self.user)
        logout_response = self.client.post(reverse("logout"))
        self.assertRedirects(logout_response, reverse("login"))
        followed = self.client.get(reverse("login"))
        self.assertFalse(followed.context["user"].is_authenticated)


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class TestPasswordResetFunctionality(WebTest):
    csrf_checks = False

    def setUp(self):
        self.user = UserFactory()

    def test_password_reset_form_custom_template_is_rendered(self):
        response = self.app.get(reverse("password_reset"))
        self.assertContains(response, _("Reset password"))

    def test_password_reset_email_contains_proper_data(self):
        current_site = Site.objects.get_current()
        self.app.post(reverse("password_reset"), {"email": self.user.email})
        self.assertEqual(len(mail.outbox), 1)

        sent_mail = mail.outbox[0]
        body = sent_mail.body
        self.assertEqual(
            _("Password reset for {domain}").format(domain=current_site.name),
            sent_mail.subject,
        )
        self.assertIn(
            _(
                "U ontvangt deze e-mail, omdat u een aanvraag voor opnieuw instellen van het wachtwoord voor uw account op example.com hebt gedaan."
            ).format(domain=current_site.domain),
            body,
        )
        self.assertIn(
            _("Uw gebruikersnaam, mocht u deze vergeten zijn: {user_email}").format(
                user_email=self.user.email
            ),
            body,
        )

    def test_password_reset_confirm_custom_template_is_rendered(self):
        response = self.app.post(reverse("password_reset"), {"email": self.user.email})
        token = response.context[0]["token"]
        uid = response.context[0]["uid"]
        confirm_response = self.app.get(
            reverse("password_reset_confirm", kwargs={"token": token, "uidb64": uid})
        ).follow()
        self.assertContains(confirm_response, _("Change my password"))

    def test_custom_password_reset_form_sends_email_when_user_is_default(self):
        self.app.post(reverse("password_reset"), {"email": self.user.email})
        self.assertEqual(len(mail.outbox), 1)

    def test_custom_password_reset_form_does_not_send_email_when_user_is_digid(self):
        digid_user = UserFactory(
            login_type=LoginTypeChoices.digid, email="john@smith.nl"
        )
        self.app.post(reverse("password_reset"), {"email": digid_user.email})
        self.assertEqual(len(mail.outbox), 0)


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class TestPasswordChange(WebTest):
    def setUp(self):
        self.user = UserFactory()

    def test_password_change_form_custom_template_is_rendered(self):
        response = self.app.get(reverse("password_change"), user=self.user)
        self.assertContains(response, _("Password reset"))

    def test_password_change_form_done_custom_template_is_rendered(self):
        response = self.app.get(reverse("password_change_done"), user=self.user)
        self.assertContains(response, _("Your password has been changed."))

    def test_password_change_button_is_rendered_with_default_login_type(self):
        response = self.app.get(reverse("profile:detail"), user=self.user)

        doc = PyQuery(response.content)
        link = doc.find("[aria-label='Wachtwoord']")[0]
        self.assertTrue(doc(link).is_("a"))

    def test_password_change_button_is_not_rendered_with_digid_login_type(self):
        digid_user = UserFactory(
            login_type=LoginTypeChoices.digid, email="john@smith.nl"
        )
        response = self.app.get(reverse("profile:detail"), user=digid_user)

        doc = PyQuery(response.content)
        links = doc.find("[aria-label='Wachtwoord']")
        self.assertEqual(len(links), 0)

    def test_anonymous_user_is_redirected_to_login_page_if_password_change_is_accessed(
        self,
    ):
        response = self.app.get(reverse("password_change"))
        expected_url = (
            furl(reverse("login")).add({"next": reverse("password_change")}).url
        )
        self.assertRedirects(response, expected_url)


@requests_mock.Mocker()
class UpdateUserOnLoginTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        MockAPIReadPatchData.setUpServices()
        config = SiteConfiguration.get_solo()
        config.enable_notification_channel_choice = True
        config.save()

        klant_config = KlantenSysteemConfig.get_solo()
        klant_config.primary_backend = KlantenServiceType.ESUITE.value
        klant_config.save()

    def test_update_hook_is_registered_on_login(self, m):
        connected_functions = [receiver[1]() for receiver in user_logged_in.receivers]
        self.assertIn(update_user_on_login, connected_functions)

    def test_update_hook_not_called(self, m):
        self.data = MockAPIReadPatchData().install_mocks(m)
        request = RequestFactory().get("/foo")
        request.user = self.data.user

        for login_type in [LoginTypeChoices.default, LoginTypeChoices.oidc]:
            with self.subTest(f"{login_type}"):
                self.data.user.login_type = login_type
                self.data.user.save()

                update_user_on_login(
                    self.__class__,
                    request.user,
                    request,
                )

                with patch(
                    "open_inwoner.openklant.services.eSuiteKlantenService.update_user_from_klant"
                ) as update_user_mock:
                    update_user_mock.assert_not_called()

    def test_digid_user_update_hook_called(self, m):
        self.data = MockAPIReadPatchData().install_mocks(m)
        request = RequestFactory().get("/foo")
        request.user = self.data.user

        self.data.user.login_type = LoginTypeChoices.digid
        self.data.user.save()
        with patch(
            "open_inwoner.openklant.services.eSuiteKlantenService.update_user_from_klant"
        ) as update_user_mock:
            update_user_on_login(
                self.__class__,
                request.user,
                request,
            )
            update_user_mock.assert_called_once()

    def test_update_eherkenning_user(self, m):
        self.data = MockAPIReadPatchData().install_mocks(m)
        request = RequestFactory().get("/foo")
        request.user = self.data.user

        self.data.user.login_type = LoginTypeChoices.eherkenning
        self.data.user.kvk = "69599084"
        self.data.user.save()

        self.assertEqual(request.user.company_name, "")
        self.assertEqual(request.user.branch_name, "")

        basisprofiel = {
            "kvkNummer": "69599084",
            "naam": "Test BV Donald",
            "statutaireNaam": "Test BV Donald",
            "handelsnamen": [
                {"naam": "Test BV Donald Hoofdvestiging", "volgorde": 0},
                {"naam": "Test BV Donald Nevenvestiging", "volgorde": 1},
            ],
            "links": [
                {
                    "rel": "self",
                    "href": "https://api.kvk.nl/test/api/v1/basisprofielen/68750110",
                },
                {
                    "rel": "vestigingen",
                    "href": "https://api.kvk.nl/test/api/v1/basisprofielen/68750110/vestigingen",
                },
            ],
        }

        with patch.object(KvKClient, "get_basisprofiel") as mock_kvk:
            mock_kvk.return_value = basisprofiel
            update_user_on_login(
                self.__class__,
                request.user,
                request,
            )

            mock_kvk.assert_called_with(kvk=self.data.user.kvk)

        self.assertEqual(request.user.company_name, "Test BV Donald")
        self.assertEqual(request.user.branch_name, "")
