from datetime import datetime
from unittest.mock import patch

from django.test import override_settings, tag

from playwright.sync_api import Page, expect
from zgw_consumers.constants import APITypes

from open_inwoner.accounts.tests.factories import DigidUserFactory
from open_inwoner.cms.tests import cms_tools
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.mijn_afval.api_models import (
    AfvalContainer,
    AfvalContainerLocatie,
    AfvalLediging,
    AfvalProfiel,
    Klant,
)
from open_inwoner.mijn_afval.clients import OpenAfvalAPIClient
from open_inwoner.mijn_afval.cms.cms_apps import MijnAfvalApphook
from open_inwoner.mijn_afval.models import MijnAfvalConfig
from open_inwoner.openzaak.tests.factories import ServiceFactory
from open_inwoner.utils.test import ClearCachesMixin
from open_inwoner.utils.tests.playwright import PlaywrightSyncLiveServerTestCase
from open_inwoner.utils.vite import ViteAppClient

ACCORDION_PROPS_ERROR = "[web-component:oip-accordion] invalid props"
TABLE_PROPS_ERROR = "[web-component:oip-table] invalid props"
PARAGRAPH_PROPS_ERROR = "[web-component:nl-paragraph] invalid props"

# What the template renders for the first address, and an invalid value for it,
# as a template bug would render it
VALID_INITIAL_OPEN = 'initial-open="true"'
INVALID_INITIAL_OPEN = 'initial-open="yes"'

# The paragraph in the heading of the first address, and the same paragraph
# with a purpose that doesn't exist
PARAGRAPH = "<nl-paragraph>Totaal afgelopen periode:"
INVALID_PURPOSE_PARAGRAPH = '<nl-paragraph purpose="intro">Totaal afgelopen periode:'

# The start of the table data of the first address, as `json_script` renders it,
# and the same data with `columns` renamed, as a change in the view would render it
TABLE_DATA_START = (
    '<script id="table-container-loc-1" type="application/json">'
    '{"caption": "Container: GFT - PUB-loc-1", "columns":'
)
RENAMED_COLUMNS_TABLE_DATA_START = TABLE_DATA_START.replace('"columns"', '"cols"')


def make_afval_profiel(bsn: str) -> AfvalProfiel:
    """An afval profiel with two addresses, so the page has two accordions."""
    addresses = {
        "loc-1": "Dorpsstraat 12 [1234AB AMSTERDAM]",
        "loc-2": "Kerkweg 45 [5678CD UTRECHT]",
    }
    return AfvalProfiel(
        klant=Klant(id="klant-1", bsn=bsn, naam="Test User", totaal_kosten=2.0),
        containers=[
            AfvalContainer(
                id=f"container-{location_id}",
                public_container_id=f"PUB-{location_id}",
                afval_type="GFT",
                is_verzamelcontainer=False,
                heeft_sleutel=False,
                totaal_gewicht=10.0,
                totaal_kosten=1.0,
            )
            for location_id in addresses
        ],
        container_locaties=[
            AfvalContainerLocatie(
                id=location_id, adres=adres, totaal_gewicht=10.0, totaal_kosten=1.0
            )
            for location_id, adres in addresses.items()
        ],
        ledigingen=[
            AfvalLediging(
                id=f"lediging-{location_id}",
                container_location=location_id,
                klant="klant-1",
                container=f"container-{location_id}",
                gewicht=10.0,
                geleegd_op=datetime(2024, 1, 15, 10, 0),
                kosten=1.0,
            )
            for location_id in addresses
        ],
    )


ACCORDIONS = "article.afval-object > oip-accordion"
TABLES = "article.afval-object oip-table"


@tag("e2e")
@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class AfvalProfielE2ETestCase(ClearCachesMixin, PlaywrightSyncLiveServerTestCase):
    """
    A logged in user with an afval profiel of two addresses. The page renders
    per address an `<oip-accordion>`, with the boolean prop `initial-open`
    written by Django as "true" (first address) or "false", around an
    `<oip-table>` per container, with its data in a JSON script tag.
    """

    def setUp(self):
        super().setUp()

        # Always test the built bundle: a running Vite dev server has
        # `import.meta.env.DEV` set, which makes props validation strict
        # regardless of the FRONTEND_STRICT_VALIDATION setting.
        dev_server = patch.object(
            ViteAppClient, "_is_dev_server_running", lambda self: False
        )
        dev_server.start()
        self.addCleanup(dev_server.stop)

        cms_tools.create_homepage()
        cms_tools.create_apphook_page(MijnAfvalApphook)

        # keep the cookie banner from covering the accordions
        config = SiteConfiguration.get_solo()
        config.cookie_info_text = ""
        config.save()

        afval_config = MijnAfvalConfig.get_solo()
        afval_config.openafval_service = ServiceFactory(api_type=APITypes.orc)
        afval_config.save()

        self.user = DigidUserFactory(bsn="900222086")
        self.user_login_state = self.get_user_bsn_login_state(self.user)

        get_afval_profiel = patch.object(
            OpenAfvalAPIClient,
            "get_afval_profiel",
            return_value=make_afval_profiel(self.user.bsn),
        )
        get_afval_profiel.start()
        self.addCleanup(get_afval_profiel.stop)

    def open_afval_profiel(self, *, replace_html: tuple[str, str] = None) -> Page:
        """
        Open the afval profiel page and wait until its web components are
        loaded, optionally with a change to the HTML (see replace_html()).
        """
        page = self.get_context(storage_state=self.user_login_state).new_page()
        url = self.live_reverse("mijn_afval:afval-profiel")
        if replace_html:
            self.replace_html(page, url, *replace_html)
        page.goto(url)
        self.wait_for_web_components(page)
        return page


@override_settings(FRONTEND_STRICT_VALIDATION=True)
class AfvalProfielPlaywrightTests(AfvalProfielE2ETestCase):
    """
    The page as Django renders it, with strict props validation: any invalid
    props or data would make it fail.
    """

    def setUp(self):
        super().setUp()
        self.page = self.open_afval_profiel()

    def test_no_web_component_has_invalid_props(self):
        self.assertIs(self.page.evaluate("window.STRICT_VALIDATION"), True)
        self.assertEqual(self.get_web_component_props_errors(self.page), ([], []))

    def test_accordions_parse_initial_open(self):
        accordions = self.page.locator(ACCORDIONS)
        first_details = accordions.nth(0).locator("details")
        second_details = accordions.nth(1).locator("details")

        with self.subTest("initial-open='true' renders an open accordion"):
            expect(first_details).to_have_attribute("open", "")

        with self.subTest("initial-open='false' renders a closed accordion"):
            # without parsing, the non-empty string "false" would open it
            expect(second_details).to_have_count(1)
            self.assertIsNone(second_details.get_attribute("open"))

        with self.subTest("a closed accordion opens on click"):
            accordions.nth(1).locator("summary").click()
            expect(second_details).to_have_attribute("open", "")

    def test_tables_render_table_data(self):
        table = self.page.locator(TABLES).nth(0)

        with self.subTest("caption and headers"):
            expect(table.locator("caption")).to_have_text("Container: GFT - PUB-loc-1")
            expect(table.locator("th")).to_have_text(
                ["Datum ophalen", "Tijd ophalen", "Gewicht (kg)", "Bedrag (€)"]
            )

        with self.subTest("a row per lediging"):
            rows = table.locator("tbody tr")
            expect(rows).to_have_count(1)
            expect(rows.nth(0).locator("td").nth(1)).to_have_text("10:00")
            expect(rows.nth(0).locator("td").nth(3)).to_have_text("€ 1,00")

        with self.subTest("footer spans footerColSpan columns"):
            footer_cell = table.locator("tfoot td").nth(0)
            expect(footer_cell).to_have_text("Totaal")
            expect(footer_cell).to_have_attribute("colspan", "2")


class AfvalProfielInvalidPropsPlaywrightTests(AfvalProfielE2ETestCase):
    """
    The page with invalid props or data, as a template or view bug would render
    them. Each test opens the page itself: the setting and the change to the
    HTML are what the tests are about.
    """

    @override_settings(FRONTEND_STRICT_VALIDATION=True)
    def test_invalid_props_throw_when_strict(self):
        page = self.open_afval_profiel(
            replace_html=(VALID_INITIAL_OPEN, INVALID_INITIAL_OPEN)
        )

        thrown, _logged = self.get_web_component_props_errors(page)
        self.assertEqual(len(thrown), 1, thrown)
        self.assertIn(ACCORDION_PROPS_ERROR, thrown[0])
        self.assertIn("initialOpen", thrown[0])

        # the invalid accordion is not rendered, the valid one is
        accordions = page.locator(ACCORDIONS)
        expect(accordions.nth(0).locator("details")).to_have_count(0)
        expect(accordions.nth(1).locator("details")).to_have_count(1)

    @override_settings(FRONTEND_STRICT_VALIDATION=False)
    def test_invalid_props_are_logged_when_not_strict(self):
        page = self.open_afval_profiel(
            replace_html=(VALID_INITIAL_OPEN, INVALID_INITIAL_OPEN)
        )

        self.assertFalse(page.evaluate("window.STRICT_VALIDATION"))

        thrown, logged = self.get_web_component_props_errors(page)
        self.assertEqual(thrown, [])
        self.assertEqual(len(logged), 1, logged)
        self.assertIn(ACCORDION_PROPS_ERROR, logged[0])

        # the page keeps working: the accordion renders with the raw value,
        # and the truthy string "yes" opens it
        expect(page.locator(ACCORDIONS).nth(0).locator("details")).to_have_attribute(
            "open", ""
        )

    @override_settings(FRONTEND_STRICT_VALIDATION=True)
    def test_invalid_table_data_throws_when_strict(self):
        page = self.open_afval_profiel(
            replace_html=(TABLE_DATA_START, RENAMED_COLUMNS_TABLE_DATA_START)
        )

        thrown, _logged = self.get_web_component_props_errors(page)
        self.assertEqual(len(thrown), 1, thrown)
        self.assertIn(TABLE_PROPS_ERROR, thrown[0])
        self.assertIn("columns", thrown[0])

        # the table with invalid data is not rendered, the other one is
        tables = page.locator(TABLES)
        expect(tables.nth(0).locator("table")).to_have_count(0)
        expect(tables.nth(1).locator("table")).to_have_count(1)

    @override_settings(FRONTEND_STRICT_VALIDATION=True)
    def test_invalid_paragraph_purpose_throws_when_strict(self):
        page = self.open_afval_profiel(
            replace_html=(PARAGRAPH, INVALID_PURPOSE_PARAGRAPH)
        )

        thrown, _logged = self.get_web_component_props_errors(page)
        self.assertEqual(len(thrown), 1, thrown)
        self.assertIn(PARAGRAPH_PROPS_ERROR, thrown[0])
        self.assertIn("purpose", thrown[0])

    @override_settings(FRONTEND_STRICT_VALIDATION=False)
    def test_invalid_table_data_is_logged_when_not_strict(self):
        page = self.open_afval_profiel(
            replace_html=(TABLE_DATA_START, RENAMED_COLUMNS_TABLE_DATA_START)
        )

        thrown, logged = self.get_web_component_props_errors(page)
        self.assertEqual(thrown, [])
        self.assertEqual(len(logged), 1, logged)
        self.assertIn(TABLE_PROPS_ERROR, logged[0])

        # the page keeps working: the table without columns renders nothing,
        # the other one renders as usual
        tables = page.locator(TABLES)
        expect(tables.nth(0).locator("table")).to_have_count(0)
        expect(tables.nth(1).locator("table")).to_have_count(1)
