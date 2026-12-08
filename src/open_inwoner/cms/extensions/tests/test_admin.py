from django.test import TestCase, override_settings
from django.urls import reverse

from cms.models import Page, PageContent
from cms.utils.permissions import set_current_user
from django_webtest import WebTest
from maykin_2fa.test import disable_admin_mfa
from pyquery import PyQuery

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.extensions.constants import AccessLevel, FooterColumn, Icons
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.navigation.manifest import section_choices
from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.utils import page_setup
from open_inwoner.openklant.models import ContactFormSettings


@disable_admin_mfa()
class MenuIconsAdminViewTests(WebTest):
    def setUp(self):
        set_current_user(
            None
        )  # otherwise will assume previous user is logged in (who is often deleted after test)
        return super().setUp()

    def test_get_menu_icons(self):
        user = UserFactory(is_staff=True, is_superuser=True)
        url = reverse("admin:cms_extensions_menu_icons")

        response = self.app.get(url, user=user)

        self.assertEqual(response.status_code, 200)
        for value, label in Icons.choices:
            self.assertContains(response, value)
            self.assertContains(response, label)

    def test_menu_icon_help_text_links_to_menu_icons_page(self):
        user = UserFactory(is_staff=True, is_superuser=True)
        url = reverse("admin:extensions_commonextension_add")

        response = self.app.get(url, user=user)

        self.assertContains(response, reverse("admin:cms_extensions_menu_icons"))

    def test_form_offers_access_level_instead_of_deprecated_flags(self):
        user = UserFactory(is_staff=True, is_superuser=True)
        url = reverse("admin:extensions_commonextension_add")

        form = self.app.get(url, user=user).forms["commonextension_form"]

        self.assertIn("access_level", form.fields)
        self.assertNotIn("requires_auth", form.fields)
        self.assertNotIn("requires_auth_bsn_or_kvk", form.fields)


@disable_admin_mfa()
@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class ReadOnlyPageSettingsTests(TestCase):
    """
    Published content can't be changed, so the CMS shows its page settings
    read-only, with the page's own settings among them.
    """

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # see the helper's docstring: otherwise versioning can't find the versions
        cms_tools.reset_versionables_content_type_cache()
        cls.user = UserFactory(is_staff=True, is_superuser=True)
        cls.home = cms_tools.create_homepage()

    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def _settings(self) -> dict[str, str]:
        content = PageContent.admin_manager.get(page=self.home, language="nl")
        url = reverse("admin:cms_pagecontent_change", args=[content.pk])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        return {
            row("label").text().rstrip(":"): row(".readonly").text()
            for row in PyQuery(response.content)(".form-row").items()
        }

    def test_settings_shown_with_their_labels_and_values(self):
        section, section_label = section_choices()[0]
        page_setup.set_page_placement(self.home, footer_column=FooterColumn.RIGHT)
        CommonExtension.objects.create(
            extended_object=self.home,
            access_level=AccessLevel.VERIFIED,
            section=section,
        )

        settings = self._settings()

        self.assertEqual(settings["Footer"], "Rechts")
        self.assertEqual(settings["Toegang"], "Ingelogd met DigiD of eHerkenning")
        self.assertEqual(settings["Onderdeel"], section_label)

    def test_user_condition_named(self):
        # the page's app has a user condition
        Page.objects.filter(pk=self.home.pk).update(application_urls="SSDApphook")

        settings = self._settings()

        self.assertIn("Alleen tonen als de gebruiker een uitkering heeft", settings)

    def test_user_condition_hidden_without_one(self):
        settings = self._settings()

        self.assertFalse(
            [label for label in settings if label.startswith("Alleen tonen als")]
        )

    def test_defaults_shown_without_settings(self):
        settings = self._settings()

        self.assertEqual(settings["Footer"], "-")
        self.assertEqual(settings["Toegang"], "Iedereen")
        self.assertEqual(settings["Onderdeel"], "-")

    def test_settings_of_app_shown(self):
        Page.objects.filter(pk=self.home.pk).update(application_urls="OpenklantApphook")
        ContactFormSettings.objects.create(
            extended_object=PageContent.admin_manager.get(page=self.home),
            description_anonymous_user="<p>Stel uw <strong>vraag</strong></p>",
        )
        anonymous, authenticated = (
            str(ContactFormSettings._meta.get_field(name).verbose_name)
            for name in ("description_anonymous_user", "description_authenticated_user")
        )

        settings = self._settings()

        self.assertEqual(settings[anonymous], "Stel uw vraag")
        self.assertEqual(settings[authenticated], "-")
