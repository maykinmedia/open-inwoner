from django.test import TestCase
from django.utils.translation import gettext as _

from cms import api
from cms.models import PageContent
from cms.utils.placeholder import rescan_placeholders_for_obj
from djangocms_versioning.models import Version
from pyquery import PyQuery

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.extensions.models import CommonExtension, PagePlacement
from open_inwoner.cms.footer.cms_plugins import CMSFlatPagePlugin, FooterPagesPlugin
from open_inwoner.cms.sitemap.cms_apps import SitemapApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.openklant.cms_apps import OpenklantApphook
from open_inwoner.openklant.constants import KlantenServiceType
from open_inwoner.openklant.models import ESuiteKlantConfig, KlantenSysteemConfig
from open_inwoner.openklant.tests.factories import ContactFormSubjectFactory
from open_inwoner.utils.test import ClearCachesMixin


class FooterPagesPluginTest(ClearCachesMixin, TestCase):
    def setUp(self):
        super().setUp()

        self.contact_form = cms_tools.create_apphook_page(
            OpenklantApphook, title="Contactformulier"
        )
        cms_tools.place_in_footer(self.contact_form)

        # clear esuite_config
        esuite_config = ESuiteKlantConfig.get_solo()
        esuite_config.klanten_service = None
        esuite_config.contactmomenten_service = None
        esuite_config.register_bronorganisatie_rsin = ""
        esuite_config.register_type = ""
        esuite_config.register_employee_id = ""
        esuite_config.save()

    def _enable_contact_form(self):
        klant_config = KlantenSysteemConfig.get_solo()
        klant_config.primary_backend = KlantenServiceType.ESUITE.value
        klant_config.register_contact_email = "example@example.com"
        klant_config.save()
        ContactFormSubjectFactory(esuite_config=ESuiteKlantConfig.get_solo())

        self.assertTrue(klant_config.contact_registration_enabled)

    def _create_published_page(self, title, column="left", **kwargs):
        page = api.create_page(title, "cms/fullwidth.html", "nl", **kwargs)
        cms_tools.publish_page(page, "nl")
        if column:
            cms_tools.place_in_footer(page, column)
        return page

    def _render(self, column="left", **kwargs):
        html, context = cms_tools.render_plugin(
            FooterPagesPlugin,
            placeholder=cms_tools.get_static_alias_placeholder(f"footer_{column}"),
            **kwargs,
        )
        return html

    def _labels(self, html):
        if not html.strip():
            return []
        return [
            link.text().strip()
            for link in PyQuery(html).find(".footer__list-item a").items()
        ]

    def test_no_contactform_link_shown_in_footer_if_contactform_not_enabled(self):
        # set nothing
        klant_config = KlantenSysteemConfig.get_solo()
        self.assertFalse(klant_config.contact_registration_enabled)

        self.assertNotIn(_("Contactformulier"), self._render())

    def test_contactform_link_shown_in_footer_if_contactform_enabled(self):
        self._enable_contact_form()

        self.assertIn(_("Contactformulier"), self._render())

    def test_sitemap_link_shown_in_footer_when_published(self):
        page = cms_tools.create_apphook_page(
            SitemapApphook, title="Overzicht van de site"
        )
        cms_tools.place_in_footer(page)

        self.assertIn("Overzicht van de site", self._render())

    def test_sitemap_link_not_shown_in_footer_when_unpublished(self):
        page = cms_tools.create_apphook_page(
            SitemapApphook, title="Overzicht van de site", publish=False
        )
        cms_tools.place_in_footer(page)

        self.assertNotIn("Overzicht van de site", self._render())

    def test_lists_pages_of_its_own_column(self):
        self._create_published_page("Privacy", "left")
        self._create_published_page("Cookies", "right")
        self._create_published_page("Over ons", column=None)

        self.assertEqual(self._labels(self._render("left")), ["Privacy"])
        self.assertEqual(self._labels(self._render("right")), ["Cookies"])
        self.assertEqual(self._labels(self._render("center")), [])

    def test_lists_nothing_outside_footer(self):
        self._create_published_page("Privacy", "left")

        html, context = cms_tools.render_plugin(FooterPagesPlugin)

        self.assertNotIn("Privacy", html)

    def test_page_tree_order(self):
        self._enable_contact_form()
        home = self._create_published_page("Home", column=None, reverse_id="home")
        privacy = self._create_published_page("Privacy", parent=home)
        self._create_published_page("Cookies", parent=home)
        # moved to after Cookies in the page tree
        privacy.move_page(home, position="last-child")

        self.assertEqual(
            self._labels(self._render()), ["Contactformulier", "Cookies", "Privacy"]
        )

    def test_pages_the_user_may_not_open_left_out(self):
        page = self._create_published_page("Alleen ingelogd")
        CommonExtension.objects.create(
            extended_object=page, access_level=AccessLevel.LOGGED_IN
        )

        self.assertNotIn("Alleen ingelogd", self._render())

    def test_placement_in_draft_not_shown(self):
        page = self._create_published_page("Privacy", column=None)
        published = PageContent._original_manager.get(page=page)
        draft = (
            Version.objects.get_for_content(published)
            .copy(UserFactory(is_staff=True))
            .content
        )
        PagePlacement.objects.create(extended_object=draft, footer_column="left")

        self.assertNotIn("Privacy", self._render())


class CMSFlatPagePluginTest(TestCase):
    def test_heading_is_page_title(self):
        page = api.create_page(
            "Privacyverklaring", "cms/cms_flatpage_template.html", "nl"
        )
        content = PageContent._original_manager.get(page=page)
        api.add_plugin(
            next(
                placeholder
                for placeholder in rescan_placeholders_for_obj(content).values()
                if placeholder.slot == "content"
            ),
            CMSFlatPagePlugin,
            "nl",
            title="Oude titel",
        )
        cms_tools.publish_page(page, "nl")

        doc = PyQuery(self.client.get(page.get_absolute_url()).content)

        self.assertEqual(doc.find("h1").text(), "Privacyverklaring")
