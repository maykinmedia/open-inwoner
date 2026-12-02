from django.test import TestCase
from django.utils.translation import gettext as _

from cms import api
from pyquery import PyQuery

from open_inwoner.cms.footer.cms_plugins import FooterPagesPlugin
from open_inwoner.cms.sitemap.cms_apps import SitemapApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.configurations.models import (
    SiteConfiguration,
    SiteConfigurationPage,
)
from open_inwoner.openklant.cms_apps import OpenklantApphook
from open_inwoner.openklant.constants import KlantenServiceType
from open_inwoner.openklant.models import ESuiteKlantConfig, KlantenSysteemConfig
from open_inwoner.openklant.tests.factories import ContactFormSubjectFactory
from open_inwoner.utils.test import ClearCachesMixin


class FooterPagesPluginTest(ClearCachesMixin, TestCase):
    def setUp(self):
        super().setUp()

        cms_tools.create_apphook_page(OpenklantApphook, title="Contactformulier")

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

    def _create_published_page(self, title):
        page = api.create_page(title, "cms/fullwidth.html", "nl")
        cms_tools.publish_page(page, "nl")
        return page

    def test_no_contactform_link_shown_in_footer_if_contactform_not_enabled(self):
        # set nothing
        klant_config = KlantenSysteemConfig.get_solo()
        self.assertFalse(klant_config.contact_registration_enabled)

        html, context = cms_tools.render_plugin(FooterPagesPlugin)

        self.assertNotIn(_("Contactformulier"), html)

    def test_sitemap_link_shown_in_footer_when_published(self):
        cms_tools.create_apphook_page(SitemapApphook, title="Overzicht van de site")

        html, context = cms_tools.render_plugin(FooterPagesPlugin)

        self.assertIn("Overzicht van de site", html)

    def test_sitemap_link_not_shown_in_footer_when_unpublished(self):
        cms_tools.create_apphook_page(
            SitemapApphook, title="Overzicht van de site", publish=False
        )

        html, context = cms_tools.render_plugin(FooterPagesPlugin)

        self.assertNotIn("Overzicht van de site", html)

    def test_sitemap_link_shown_once_when_also_in_footer_pages(self):
        page = cms_tools.create_apphook_page(
            SitemapApphook, title="Overzicht van de site"
        )
        SiteConfiguration.get_solo().cms_pages.add(page)

        html, context = cms_tools.render_plugin(FooterPagesPlugin)

        self.assertEqual(html.count(f'href="{page.get_absolute_url()}"'), 1)

    def test_contactform_link_shown_in_footer_if_contactform_enabled(self):
        self._enable_contact_form()

        html, context = cms_tools.render_plugin(FooterPagesPlugin)

        self.assertIn(_("Contactformulier"), html)

    def test_footer_order(self):
        self._enable_contact_form()
        cms_tools.create_apphook_page(SitemapApphook, title="Sitemap")
        config = SiteConfiguration.get_solo()
        privacy = SiteConfigurationPage.objects.create(
            configuration=config, cms_page=self._create_published_page("Privacy")
        )
        SiteConfigurationPage.objects.create(
            configuration=config, cms_page=self._create_published_page("Cookies")
        )
        # admin order differs from creation order
        privacy.bottom()

        html, context = cms_tools.render_plugin(FooterPagesPlugin)

        labels = [
            link.text().strip()
            for link in PyQuery(html).find(".footer__list-item a").items()
        ]
        self.assertEqual(labels, ["Contactformulier", "Cookies", "Privacy", "Sitemap"])
