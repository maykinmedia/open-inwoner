from unittest.mock import patch

from django.test import override_settings
from django.urls import reverse

from django_webtest import WebTest

from open_inwoner.accounts.tests.factories import DigidUserFactory
from open_inwoner.cms.tests import cms_tools
from open_inwoner.mijn_afval.cms.cms_apps import MijnAfvalApphook
from open_inwoner.mijn_afval.exceptions import KlantNotFound, MijnAfvalException
from open_inwoner.mijn_afval.models import MijnAfvalConfig
from open_inwoner.openzaak.tests.factories import ServiceFactory


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class AfvalProfielViewMessagesTest(WebTest):
    def setUp(self):
        cms_tools.create_apphook_page(MijnAfvalApphook)
        config = MijnAfvalConfig.get_solo()
        config.openafval_service = ServiceFactory()
        config.save()

        self.user = DigidUserFactory()
        self.url = reverse("mijn_afval:afval-profiel")

    def _get_messages(self, side_effect):
        with patch(
            "open_inwoner.mijn_afval.views.OpenAfvalAPIClient.get_afval_profiel",
            side_effect=side_effect,
        ):
            response = self.app.get(self.url, user=self.user)

        self.assertEqual(response.status_code, 200)
        return [
            (message.level_tag, message.message)
            for message in response.context["messages"]
        ]

    def test_klant_not_found_shows_info_message(self):
        messages = self._get_messages(KlantNotFound)

        self.assertEqual(
            messages, [("info", "Er zijn geen afvalgegevens bij ons bekend.")]
        )

    def test_other_api_error_shows_error_message(self):
        messages = self._get_messages(MijnAfvalException)

        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0][0], "error")
