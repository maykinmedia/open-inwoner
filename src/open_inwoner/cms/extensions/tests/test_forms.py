from django.contrib.contenttypes.models import ContentType
from django.test import override_settings

from cms import api
from cms.models import Page, PageContent
from cms.utils.urlutils import admin_reverse
from django_webtest import WebTest
from djangocms_versioning.models import Version
from maykin_2fa.test import disable_admin_mfa

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.extensions.constants import AccessLevel, IndicatorChoices
from open_inwoner.cms.extensions.models import CommonExtension, PagePlacement
from open_inwoner.cms.tests import cms_tools


@disable_admin_mfa()
@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class PageSettingsFormTests(WebTest):
    """The page's own settings in the CMS's "Page settings"."""

    def setUp(self):
        super().setUp()
        cms_tools.reset_versionables_content_type_cache()
        self.user = UserFactory(is_staff=True, is_superuser=True)
        cms_tools.create_homepage()
        self.page = api.create_page(
            "Pagina", "cms/fullwidth.html", "nl", in_navigation=True
        )
        self.content = PageContent._original_manager.get(page=self.page)
        # a draft: only drafts can be edited
        Version.objects.get_or_create(
            content_type=ContentType.objects.get_for_model(PageContent),
            object_id=self.content.pk,
            defaults={"created_by": self.user},
        )

    def _form(self):
        url = admin_reverse("cms_pagecontent_change", args=(self.content.pk,))
        return self.app.get(f"{url}?language=nl", user=self.user).forms[
            "pagecontent_form"
        ]

    def test_shows_current_settings(self):
        PagePlacement.objects.create(extended_object=self.content, in_account_menu=True)
        CommonExtension.objects.create(
            extended_object=self.page,
            access_level=AccessLevel.VERIFIED,
            menu_icon="inbox",
            menu_indicator=IndicatorChoices.inbox_new_messages,
        )

        form = self._form()

        self.assertTrue(form["in_navigation"].checked)
        self.assertTrue(form["in_account_menu"].checked)
        self.assertEqual(form["access_level"].value, str(AccessLevel.VERIFIED))
        self.assertEqual(form["menu_icon"].value, "inbox")
        self.assertEqual(form["menu_indicator"].value, "inbox_new_messages")

    def test_saves_settings(self):
        form = self._form()
        form["in_navigation"] = False
        form["in_account_menu"] = True
        form["footer_column"] = "right"
        form["in_sitemap"] = False
        form["access_level"] = str(AccessLevel.LOGGED_IN)
        form["menu_icon"] = "inbox"

        form.submit()

        self.content.refresh_from_db()
        self.assertFalse(self.content.in_navigation)
        placement = PagePlacement.objects.get(extended_object=self.content)
        self.assertTrue(placement.in_account_menu)
        self.assertEqual(placement.footer_column, "right")
        self.assertFalse(placement.in_sitemap)
        extension = CommonExtension.objects.get(extended_object=self.page)
        self.assertEqual(extension.access_level, AccessLevel.LOGGED_IN)
        self.assertEqual(extension.menu_icon, "inbox")
        self.assertTrue(extension.requires_auth)

    def test_page_title_still_saved(self):
        form = self._form()
        form["title"] = "Nieuwe titel"

        form.submit()

        self.content.refresh_from_db()
        self.assertEqual(self.content.title, "Nieuwe titel")

    def test_section_saved(self):
        form = self._form()
        form["section"] = "afspraken"

        form.submit()

        self.assertEqual(
            CommonExtension.objects.get(extended_object=self.page).section,
            "afspraken",
        )

    def test_page_with_app_cannot_stand_for_section(self):
        Page.objects.filter(pk=self.page.pk).update(application_urls="ProfileApphook")
        form = self._form()
        form["section"] = "afspraken"

        response = form.submit()

        self.assertEqual(response.status_code, 200)
        self.assertIn("section", response.context["adminform"].form.errors)
        self.assertFalse(
            CommonExtension.objects.filter(extended_object=self.page).exists()
        )

    def test_homepage_cannot_stand_for_section(self):
        Page.objects.filter(pk=self.page.pk).update(is_home=True)
        form = self._form()
        form["section"] = "afspraken"

        response = form.submit()

        self.assertEqual(response.status_code, 200)
        self.assertIn("section", response.context["adminform"].form.errors)
        self.assertFalse(
            CommonExtension.objects.filter(extended_object=self.page).exists()
        )

    def test_new_page_in_sitemap_by_default(self):
        self.assertTrue(self._form()["in_sitemap"].checked)
