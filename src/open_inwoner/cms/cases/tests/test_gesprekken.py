import json
from unittest.mock import patch
from uuid import UUID

from django.conf import settings
from django.test import override_settings
from django.urls import re_path, reverse

import requests_mock as requests_mock_module
from django_webtest import WebTest
from freezegun import freeze_time
from webtest import Upload
from zgw_consumers.api_models.constants import (
    RolOmschrijving,
    RolTypes,
    VertrouwelijkheidsAanduidingen,
)

from open_inwoner.accounts.tests.factories import DigidUserFactory
from open_inwoner.cms.cases.views import GesprekDetailView
from open_inwoner.cms.tests.urls import urlpatterns as cms_test_urlpatterns
from open_inwoner.gesprekken.client import GesprekkenClientError
from open_inwoner.gesprekken.mock import MOCK_BSN, MockGesprekkenClient
from open_inwoner.gesprekken.mock_data import (
    AUTOMATISCH_ANTWOORD,
    GESPREK_CLOSED,
    GESPREK_OPEN_AWAITING_GEMEENTE,
    GESPREK_OPEN_AWAITING_INWONER,
)
from open_inwoner.openklant.services import eSuiteVragenService
from open_inwoner.openzaak.models import OpenZaakConfig
from open_inwoner.openzaak.tests.factories import ZGWApiGroupConfigFactory
from open_inwoner.openzaak.tests.helpers import generate_oas_component_cached
from open_inwoner.openzaak.tests.shared import (
    CATALOGI_ROOT,
    DOCUMENTEN_ROOT,
    ZAKEN_ROOT,
)
from open_inwoner.utils.test import ClearCachesMixin, paginated_response

PATCHED_MIDDLEWARE = [
    m
    for m in settings.MIDDLEWARE
    if m != "open_inwoner.kvk.middleware.KvKLoginMiddleware"
]

OTHER_BSN = "900222086"

# As a CMS apphook resolves it: a regex pattern, so `gesprek_uuid` stays a str.
urlpatterns = [
    re_path(
        r"^apphook/(?P<api_group_id>[^/]+)/(?P<object_id>[^/]+)/gesprekken/"
        r"(?P<gesprek_uuid>[0-9a-f-]+)/$",
        GesprekDetailView.as_view(),
    ),
    *cms_test_urlpatterns,
]


@requests_mock_module.Mocker()
@patch.object(
    eSuiteVragenService,
    "retrieve_objectcontactmomenten_for_zaak",
    autospec=True,
    return_value=[],
)
@override_settings(
    ROOT_URLCONF="open_inwoner.cms.tests.urls",
    MIDDLEWARE=PATCHED_MIDDLEWARE,
    ENABLE_MIJN_GESPREKKEN=True,
)
class GesprekkenTests(ClearCachesMixin, WebTest):
    def setUp(self):
        super().setUp()

        self.user = DigidUserFactory(
            bsn=MOCK_BSN, first_name="Jan", infix="", last_name="Jansen"
        )
        self.other_user = DigidUserFactory(bsn=OTHER_BSN)
        self.api_group = ZGWApiGroupConfigFactory(
            zrc_service__api_root=ZAKEN_ROOT,
            ztc_service__api_root=CATALOGI_ROOT,
            drc_service__api_root=DOCUMENTEN_ROOT,
            form_service=None,
        )
        oz_config = OpenZaakConfig.get_solo()
        oz_config.zaak_max_confidentiality = (
            VertrouwelijkheidsAanduidingen.beperkt_openbaar
        )
        oz_config.save()

        self.zaak = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            uuid="aaaaaaaa-0000-0000-0000-000000000001",
            url=f"{ZAKEN_ROOT}zaken/aaaaaaaa-0000-0000-0000-000000000001",
            zaaktype=f"{CATALOGI_ROOT}zaaktypen/0caa29cb-0167-426f-8dc1-88bebd7c8804",
            identificatie="ZAAK-2026-0000000001",
            omschrijving="Omgevingsvergunning",
            startdatum="2026-11-01",
            einddatum=None,
            status=f"{ZAKEN_ROOT}statussen/3da89990-c7fc-476a-ad13-aaa000000001",
            resultaat=f"{ZAKEN_ROOT}resultaten/a44153aa-ad2c-6a07-be75-aaa000000001",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
        )
        self.zaaktype = generate_oas_component_cached(
            "ztc",
            "schemas/ZaakType",
            uuid="0caa29cb-0167-426f-8dc1-88bebd7c8804",
            url=self.zaak["zaaktype"],
            identificatie="ZAAKTYPE-2020-0000000001",
            omschrijving="Omgevingsvergunning",
            catalogus=f"{CATALOGI_ROOT}catalogussen/1b643db-81bb-d71bd5a2317a",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
            indicatieInternOfExtern="extern",
        )
        self.statustype = generate_oas_component_cached(
            "ztc",
            "schemas/StatusType",
            url=f"{CATALOGI_ROOT}statustypen/e3798107-ab27-4c3c-977d-744516671fe4",
            zaaktype=self.zaaktype["url"],
            catalogus=f"{CATALOGI_ROOT}catalogussen/1b643db-81bb-d71bd5a2317a",
            omschrijving="Ontvangen",
            omschrijvingGeneriek="Ontvangen",
            statustekst="",
            volgnummer=1,
            isEindstatus=False,
        )
        self.status = generate_oas_component_cached(
            "zrc",
            "schemas/Status",
            url=self.zaak["status"],
            zaak=self.zaak["url"],
            statustype=self.statustype["url"],
            datumStatusGezet="2026-11-01",
            statustoelichting="",
        )
        self.resultaattype = generate_oas_component_cached(
            "ztc",
            "schemas/ResultaatType",
            url=f"{CATALOGI_ROOT}resultaattypen/b1a268dd-4322-47bb-a930-b83066b4a32c",
            zaaktype=self.zaaktype["url"],
            omschrijving="Short description",
            resultaattypeomschrijving="http://example.com",
            selectielijstklasse="http://example.com",
            naam="Result description",
        )
        self.resultaat = generate_oas_component_cached(
            "zrc",
            "schemas/Resultaat",
            url=self.zaak["resultaat"],
            resultaattype=self.resultaattype["url"],
            zaak=self.zaak["url"],
            toelichting="",
        )
        self.rollen = [
            generate_oas_component_cached(
                "zrc",
                "schemas/Rol",
                url=f"{ZAKEN_ROOT}rollen/f33153aa-ad2c-4a07-ae75-15add589100{n}",
                omschrijvingGeneriek=RolOmschrijving.initiator,
                betrokkeneType=RolTypes.natuurlijk_persoon,
                betrokkeneIdentificatie={
                    "inpBsn": bsn,
                    "voornamen": "Jan",
                    "voorvoegselGeslachtsnaam": "",
                    "geslachtsnaam": "Jansen",
                },
            )
            for n, bsn in enumerate([MOCK_BSN, OTHER_BSN])
        ]

        self.case_url = reverse(
            "cases:case_detail",
            kwargs={"api_group_id": self.api_group.id, "object_id": self.zaak["uuid"]},
        )
        self.case_content_url = reverse(
            "cases:case_detail_content",
            kwargs={"api_group_id": self.api_group.id, "object_id": self.zaak["uuid"]},
        )

    def _register_mocks(self, m):
        for resource in [
            self.zaak,
            self.zaaktype,
            self.status,
            self.statustype,
            self.resultaat,
            self.resultaattype,
        ]:
            m.get(resource["url"], json=resource)
        m.get(
            f"{CATALOGI_ROOT}statustypen?zaaktype={self.zaak['zaaktype']}",
            json=paginated_response([self.statustype]),
        )
        m.get(
            f"{ZAKEN_ROOT}rollen?zaak={self.zaak['url']}",
            json=paginated_response(self.rollen),
        )
        m.get(
            f"{ZAKEN_ROOT}zaakinformatieobjecten?zaak={self.zaak['url']}",
            json=[],
        )
        m.get(
            f"{ZAKEN_ROOT}statussen?zaak={self.zaak['url']}",
            json=paginated_response([self.status]),
        )

    def _gesprek_url(self, uuid) -> str:
        return reverse(
            "cases:gesprek_detail",
            kwargs={
                "api_group_id": self.api_group.id,
                "object_id": self.zaak["uuid"],
                "gesprek_uuid": uuid,
            },
        )

    def _bijlage_url(self, gesprek_uuid, info_uuid) -> str:
        return reverse(
            "cases:gesprek_attachment_download",
            kwargs={
                "api_group_id": self.api_group.id,
                "object_id": self.zaak["uuid"],
                "gesprek_uuid": gesprek_uuid,
                "info_id": info_uuid,
            },
        )

    @staticmethod
    def _script_data(response, element_id):
        return json.loads(response.html.find("script", id=element_id).string)

    def test_case_detail_lists_gesprekken(self, m, mock_questions):
        self._register_mocks(m)

        response = self.app.get(self.case_content_url, user=self.user)

        self.assertIn(["#gesprekken", "Mijn Gesprekken"], response.context["anchors"])
        self.assertEqual(
            self._script_data(response, "gesprekken-data"),
            [
                {
                    "url": self._gesprek_url(GESPREK_OPEN_AWAITING_GEMEENTE),
                    "onderwerp": "Vraag over de situatietekening",
                    "status": "open",
                    "awaiting": "gemeente",
                    "startedAt": "2026-12-07T09:12:00Z",
                    "endedAt": None,
                },
                {
                    "url": self._gesprek_url(GESPREK_OPEN_AWAITING_INWONER),
                    "onderwerp": "Planning van de werkzaamheden",
                    "status": "open",
                    "awaiting": "inwoner",
                    "startedAt": "2026-12-02T14:30:00Z",
                    "endedAt": None,
                },
                {
                    "url": self._gesprek_url(GESPREK_CLOSED),
                    "onderwerp": "Ondertekening aanvraagformulier",
                    "status": "closed",
                    "awaiting": None,
                    "startedAt": "2026-11-12T08:40:00Z",
                    "endedAt": "2026-11-17T12:05:00Z",
                },
            ],
        )

    def test_case_detail_without_gesprekken(self, m, mock_questions):
        self._register_mocks(m)

        response = self.app.get(self.case_content_url, user=self.other_user)

        self.assertEqual(self._script_data(response, "gesprekken-data"), [])
        self.assertContains(response, "Er zijn geen gesprekken over deze zaak.")

    @override_settings(ENABLE_MIJN_GESPREKKEN=False)
    def test_case_detail_when_switched_off(self, m, mock_questions):
        self._register_mocks(m)

        response = self.app.get(self.case_content_url, user=self.user)

        self.assertFalse(response.context["gesprekken_enabled"])
        self.assertIsNone(response.html.find(id="gesprekken"))

    @patch.object(
        MockGesprekkenClient,
        "lijst_gesprekken",
        side_effect=GesprekkenClientError("unreachable"),
    )
    def test_case_detail_when_gesprekken_fail(self, m, mock_questions, mock_lijst):
        self._register_mocks(m)

        response = self.app.get(self.case_content_url, user=self.user)

        self.assertIsNone(response.context["gesprekken"])
        self.assertIn(
            "Uw gesprekken kunnen op dit moment niet worden geladen.",
            response.html.find(id="gesprekken").text,
        )

    def test_gesprek_detail(self, m, mock_questions):
        self._register_mocks(m)

        response = self.app.get(
            self._gesprek_url(GESPREK_OPEN_AWAITING_INWONER), user=self.user
        )

        self.assertEqual(
            self._script_data(response, "gesprek-data"),
            {
                "onderwerp": "Planning van de werkzaamheden",
                "status": "open",
                "awaiting": "inwoner",
                "startedAt": "2026-12-02T14:30:00Z",
                "endedAt": None,
                "zaak": {
                    "title": "Omgevingsvergunning",
                    "identification": "ZAAK-2026-0000000001",
                    "url": self.case_url,
                },
                "bijdragen": [
                    {
                        "uuid": "b11d0000-0000-4000-8000-000000000003",
                        "text": (
                            "Beste heer Jansen,\n\n"
                            "Voor de beoordeling van uw aanvraag willen we graag "
                            "weten wanneer u met de werkzaamheden wilt beginnen. "
                            "Kunt u ook een foto van de huidige situatie "
                            "meesturen?\n\n"
                            "Met vriendelijke groet,\n"
                            "Petra de Vries"
                        ),
                        "sentAt": "2026-12-02T14:30:00Z",
                        "isAutomatic": False,
                        "verzender": {
                            "name": "Petra de Vries",
                            "isOwn": False,
                        },
                        "bijlagen": [],
                    },
                    {
                        "uuid": "b11d0000-0000-4000-8000-000000000004",
                        "text": (
                            "We willen begin maart beginnen. "
                            "Ik heb twee foto's bijgevoegd."
                        ),
                        "sentAt": "2026-12-03T19:47:00Z",
                        "isAutomatic": False,
                        "verzender": {
                            "name": "Jan Jansen",
                            "isOwn": True,
                        },
                        "bijlagen": [
                            {
                                "title": "Voorgevel",
                                "filename": "voorgevel.jpg",
                                "size": 2457600,
                                "downloadUrl": self._bijlage_url(
                                    GESPREK_OPEN_AWAITING_INWONER,
                                    "d0c00000-0000-4000-8000-000000000001",
                                ),
                            },
                            {
                                "title": "Achtertuin",
                                "filename": "achtertuin.jpg",
                                "size": 1843200,
                                "downloadUrl": self._bijlage_url(
                                    GESPREK_OPEN_AWAITING_INWONER,
                                    "d0c00000-0000-4000-8000-000000000002",
                                ),
                            },
                        ],
                    },
                    {
                        "uuid": "b11d0000-0000-4000-8000-000000000005",
                        "text": (
                            "Dank u wel. Plaatst de aannemer ook een container op de "
                            "stoep? Dan heeft u daarvoor een aparte ontheffing nodig."
                        ),
                        "sentAt": "2026-12-08T10:05:00Z",
                        "isAutomatic": False,
                        "verzender": {
                            "name": "Petra de Vries",
                            "isOwn": False,
                        },
                        "bijlagen": [],
                    },
                ],
            },
        )
        self.assertEqual(
            response.context["page_title"],
            "Planning van de werkzaamheden - Omgevingsvergunning",
        )

    def test_gesprek_detail_of_user_without_gesprekken(self, m, mock_questions):
        self._register_mocks(m)

        self.app.get(
            self._gesprek_url(GESPREK_OPEN_AWAITING_INWONER),
            user=self.other_user,
            status=404,
        )

    def test_unknown_gesprek_detail(self, m, mock_questions):
        self._register_mocks(m)

        self.app.get(
            self._gesprek_url("00000000-0000-4000-8000-000000000000"),
            user=self.user,
            status=404,
        )

    @override_settings(ENABLE_MIJN_GESPREKKEN=False)
    def test_gesprek_detail_when_switched_off(self, m, mock_questions):
        self._register_mocks(m)

        self.app.get(
            self._gesprek_url(GESPREK_OPEN_AWAITING_INWONER),
            user=self.user,
            status=404,
        )

        # Turned away before CaseAccessMixin calls the Zaken API.
        self.assertEqual(m.request_history, [])

    @freeze_time("2026-12-09T10:00:00Z")
    @patch(
        "open_inwoner.gesprekken.mock.uuid4",
        side_effect=[UUID(int=n) for n in range(1, 10)],
    )
    def test_start_gesprek(self, m, mock_questions, mock_uuid4):
        self._register_mocks(m)
        form = self.app.get(self.case_content_url, user=self.user).forms[
            "gesprek-start"
        ]
        form.action = reverse(
            "cases:gesprek_start",
            kwargs={"api_group_id": self.api_group.id, "object_id": self.zaak["uuid"]},
        )
        form["subject"] = "Status van mijn zaak"
        form["text"] = "Wat is de status?"
        form["file"] = Upload("foto.jpg", b"jpeg", "image/jpeg")

        response = form.submit(headers={"HX-Request": "true"})

        gesprek_url = self._gesprek_url(UUID(int=2))
        self.assertEqual(response.headers["HX-Redirect"], gesprek_url)
        response = self.app.get(gesprek_url, user=self.user)
        self.assertEqual(
            self._script_data(response, "gesprek-data"),
            {
                "onderwerp": "Status van mijn zaak",
                "status": "open",
                "awaiting": "gemeente",
                "startedAt": "2026-12-09T10:00:00Z",
                "endedAt": None,
                "zaak": {
                    "title": "Omgevingsvergunning",
                    "identification": "ZAAK-2026-0000000001",
                    "url": self.case_url,
                },
                "bijdragen": [
                    {
                        "uuid": str(UUID(int=6)),
                        "text": "Wat is de status?",
                        "sentAt": "2026-12-09T10:00:00Z",
                        "isAutomatic": False,
                        "verzender": {
                            "name": "Jan Jansen",
                            "isOwn": True,
                        },
                        "bijlagen": [
                            {
                                "title": "foto.jpg",
                                "filename": "foto.jpg",
                                "size": 4,
                                "downloadUrl": self._bijlage_url(
                                    UUID(int=2), UUID(int=1)
                                ),
                            }
                        ],
                    },
                    {
                        "uuid": str(UUID(int=7)),
                        "text": AUTOMATISCH_ANTWOORD,
                        "sentAt": "2026-12-09T10:00:00Z",
                        "isAutomatic": True,
                        "verzender": {
                            "name": "Gemeente Voorbeeld",
                            "isOwn": False,
                        },
                        "bijlagen": [],
                    },
                ],
            },
        )
        self.assertEqual(
            [
                g["url"]
                for g in self._script_data(
                    self.app.get(self.case_content_url, user=self.user),
                    "gesprekken-data",
                )
            ],
            [
                self._gesprek_url(UUID(int=2)),
                self._gesprek_url(GESPREK_OPEN_AWAITING_GEMEENTE),
                self._gesprek_url(GESPREK_OPEN_AWAITING_INWONER),
                self._gesprek_url(GESPREK_CLOSED),
            ],
        )

    def test_start_gesprek_invalid(self, m, mock_questions):
        self._register_mocks(m)
        form = self.app.get(self.case_content_url, user=self.user).forms[
            "gesprek-start"
        ]
        form.action = reverse(
            "cases:gesprek_start",
            kwargs={"api_group_id": self.api_group.id, "object_id": self.zaak["uuid"]},
        )
        form["file"] = Upload("virus.exe", b"MZ", "application/octet-stream")

        response = form.submit(headers={"HX-Request": "true"})

        self.assertTemplateUsed(response, "pages/cases/gesprekken/start_form.html")
        self.assertEqual(
            sorted(response.context["form"].errors), ["file", "subject", "text"]
        )

    def test_start_gesprek_when_switched_off(self, m, mock_questions):
        self._register_mocks(m)
        # Off, there is no form to take the CSRF token from: render it first.
        form = self.app.get(self.case_content_url, user=self.user).forms[
            "gesprek-start"
        ]
        form.action = reverse(
            "cases:gesprek_start",
            kwargs={"api_group_id": self.api_group.id, "object_id": self.zaak["uuid"]},
        )
        form["subject"] = "Vraag"
        form["text"] = "Een vraag."

        requests_before = len(m.request_history)

        with override_settings(ENABLE_MIJN_GESPREKKEN=False):
            form.submit(headers={"HX-Request": "true"}, status=404)

        # Turned away before CaseAccessMixin calls the Zaken API.
        self.assertEqual(m.request_history[requests_before:], [])

    @freeze_time("2026-12-09T10:00:00Z")
    @patch(
        "open_inwoner.gesprekken.mock.uuid4",
        side_effect=[UUID(int=n) for n in range(1, 10)],
    )
    def test_reply_to_gesprek(self, m, mock_questions, mock_uuid4):
        self._register_mocks(m)
        url = self._gesprek_url(GESPREK_OPEN_AWAITING_INWONER)
        form = self.app.get(url, user=self.user).forms["gesprek-reply"]
        form["text"] = "Nee, er komt geen container."

        response = form.submit().follow()

        data = self._script_data(response, "gesprek-data")
        self.assertEqual(
            (data["awaiting"], data["bijdragen"][-1]),
            (
                "gemeente",
                {
                    "uuid": str(UUID(int=1)),
                    "text": "Nee, er komt geen container.",
                    "sentAt": "2026-12-09T10:00:00Z",
                    "isAutomatic": False,
                    "verzender": {
                        "name": "Jan Jansen",
                        "isOwn": True,
                    },
                    "bijlagen": [],
                },
            ),
        )

    @freeze_time("2026-12-09T10:00:00Z")
    @patch(
        "open_inwoner.gesprekken.mock.uuid4",
        side_effect=[UUID(int=n) for n in range(1, 10)],
    )
    def test_reply_to_gesprek_with_htmx(self, m, mock_questions, mock_uuid4):
        self._register_mocks(m)
        url = self._gesprek_url(GESPREK_OPEN_AWAITING_INWONER)
        form = self.app.get(url, user=self.user).forms["gesprek-reply"]
        form["text"] = "Nee, er komt geen container."

        response = form.submit(headers={"HX-Request": "true"})

        # The partial for #gesprek-detail, with the new bijdrage and an empty form.
        data = self._script_data(response, "gesprek-data")
        self.assertEqual(
            (
                response.status_code,
                response.html.find("html"),
                data["awaiting"],
                data["bijdragen"][-1]["uuid"],
                response.forms["gesprek-reply"]["text"].value,
            ),
            (200, None, "gemeente", str(UUID(int=1)), ""),
        )

    def test_invalid_reply_with_htmx(self, m, mock_questions):
        self._register_mocks(m)
        url = self._gesprek_url(GESPREK_OPEN_AWAITING_INWONER)
        form = self.app.get(url, user=self.user).forms["gesprek-reply"]

        response = form.submit(headers={"HX-Request": "true"})

        self.assertEqual(
            (
                response.status_code,
                response.html.find("html"),
                list(response.context["form"].errors),
                len(self._script_data(response, "gesprek-data")["bijdragen"]),
            ),
            (200, None, ["text"], 3),
        )

    @patch.object(
        MockGesprekkenClient,
        "lijst_gesprekken",
        side_effect=GesprekkenClientError("unreachable"),
    )
    def test_gesprek_detail_when_gesprekken_fail(self, m, mock_questions, mock_lijst):
        self._register_mocks(m)

        self.app.get(
            self._gesprek_url(GESPREK_OPEN_AWAITING_INWONER),
            user=self.user,
            status=503,
        )

    def test_closed_gesprek_has_no_reply_form(self, m, mock_questions):
        self._register_mocks(m)

        response = self.app.get(self._gesprek_url(GESPREK_CLOSED), user=self.user)

        self.assertNotIn("gesprek-reply", response.forms)

    @override_settings(ROOT_URLCONF=__name__)
    def test_gesprek_detail_through_regex_pattern(self, m, mock_questions):
        self._register_mocks(m)

        response = self.app.get(
            f"/apphook/{self.api_group.id}/{self.zaak['uuid']}/gesprekken/"
            f"{GESPREK_OPEN_AWAITING_INWONER}/",
            user=self.user,
        )

        self.assertEqual(
            self._script_data(response, "gesprek-data")["onderwerp"],
            "Planning van de werkzaamheden",
        )

    def _htmx_headers(self) -> dict[str, str]:
        """As htmx sends them: the CSRF token from `<body hx-headers>`."""
        page = self.app.get(
            self._gesprek_url(GESPREK_OPEN_AWAITING_INWONER), user=self.user
        )
        return {**json.loads(page.html.body["hx-headers"]), "HX-Request": "true"}

    def _gelezen_url(self, gesprek_uuid) -> str:
        return reverse(
            "cases:gesprek_gelezen",
            kwargs={
                "api_group_id": self.api_group.id,
                "object_id": self.zaak["uuid"],
                "gesprek_uuid": gesprek_uuid,
            },
        )

    def _mark_read(self, gesprek_uuid, bijdrage, *, status, headers=None):
        return self.app.post(
            self._gelezen_url(gesprek_uuid),
            params={} if bijdrage is None else {"bijdrage": str(bijdrage)},
            headers=headers or self._htmx_headers(),
            user=self.user,
            status=status,
        )

    @patch.object(
        MockGesprekkenClient, "markeer_gespreksbijdrage_gelezen", autospec=True
    )
    def test_mark_read(self, m, mock_questions, mock_gelezen):
        self._register_mocks(m)

        response = self._mark_read(
            GESPREK_OPEN_AWAITING_INWONER,
            "b11d0000-0000-4000-8000-000000000003",
            status=204,
        )

        self.assertEqual(
            (response.body, [call.args[1] for call in mock_gelezen.call_args_list]),
            (b"", [UUID("b11d0000-0000-4000-8000-000000000003")]),
        )

    def test_mark_read_bad_request(self, m, mock_questions):
        self._register_mocks(m)

        for name, bijdrage in [("none", None), ("not a uuid", "drie")]:
            with self.subTest(name):
                self._mark_read(GESPREK_OPEN_AWAITING_INWONER, bijdrage, status=400)

    def test_mark_read_not_found(self, m, mock_questions):
        self._register_mocks(m)
        bijdrage = "b11d0000-0000-4000-8000-000000000003"

        for name, gesprek in [
            ("unknown gesprek", UUID(int=0)),
            ("bijdrage of another gesprek", GESPREK_CLOSED),
        ]:
            with self.subTest(name):
                self._mark_read(gesprek, bijdrage, status=404)

    def test_mark_read_when_switched_off(self, m, mock_questions):
        self._register_mocks(m)
        headers = self._htmx_headers()
        requests_before = len(m.request_history)

        with override_settings(ENABLE_MIJN_GESPREKKEN=False):
            self._mark_read(
                GESPREK_OPEN_AWAITING_INWONER,
                "b11d0000-0000-4000-8000-000000000003",
                status=404,
                headers=headers,
            )

        # Turned away before CaseAccessMixin calls the Zaken API.
        self.assertEqual(m.request_history[requests_before:], [])

    @patch.object(
        MockGesprekkenClient,
        "markeer_gespreksbijdrage_gelezen",
        autospec=True,
        side_effect=GesprekkenClientError("unreachable"),
    )
    def test_mark_read_when_gesprekken_fail(self, m, mock_questions, mock_gelezen):
        self._register_mocks(m)

        self._mark_read(
            GESPREK_OPEN_AWAITING_INWONER,
            "b11d0000-0000-4000-8000-000000000003",
            status=503,
        )

    def _register_attachment_mocks(self, m, *, linked: bool = True):
        content = b"%PDF-1.7 situatietekening"
        info_object = generate_oas_component_cached(
            "drc",
            "schemas/EnkelvoudigInformatieObject",
            uuid="d0c00000-0000-4000-8000-000000000001",
            url=(
                f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/"
                "d0c00000-0000-4000-8000-000000000001"
            ),
            inhoud=(
                f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/"
                "d0c00000-0000-4000-8000-000000000001/download"
            ),
            status="definitief",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
            formaat="application/pdf",
            bestandsnaam="situatietekening.pdf",
            bestandsomvang=len(content),
        )
        zaak_info_object = generate_oas_component_cached(
            "zrc",
            "schemas/ZaakInformatieObject",
            url=f"{ZAKEN_ROOT}zaakinformatieobjecten/e55153aa-ad2c-4a07-ae75-15add57d6",
            informatieobject=info_object["url"],
            zaak=self.zaak["url"],
        )
        m.get(info_object["url"], json=info_object)
        m.get(info_object["inhoud"], content=content)
        m.get(
            f"{ZAKEN_ROOT}zaakinformatieobjecten?zaak={self.zaak['url']}"
            f"&informatieobject={info_object['url']}",
            json=[zaak_info_object] if linked else [],
        )
        return info_object, content

    def _attachment_url(self, info_object) -> str:
        return self._bijlage_url(GESPREK_OPEN_AWAITING_INWONER, info_object["uuid"])

    def test_download_attachment(self, m, mock_questions):
        self._register_mocks(m)
        info_object, content = self._register_attachment_mocks(m)

        response = self.app.get(self._attachment_url(info_object), user=self.user)

        self.assertEqual(
            (
                response.headers["Content-Type"],
                response.headers["Content-Disposition"],
                response.body,
            ),
            (
                "application/pdf",
                'attachment; filename="situatietekening.pdf"',
                content,
            ),
        )

    def test_download_attachment_not_linked_to_zaak(self, m, mock_questions):
        self._register_mocks(m)
        info_object, _ = self._register_attachment_mocks(m, linked=False)

        self.app.get(self._attachment_url(info_object), user=self.user, status=403)

    @override_settings(ENABLE_MIJN_GESPREKKEN=False)
    def test_download_attachment_when_switched_off(self, m, mock_questions):
        self._register_mocks(m)
        info_object, _ = self._register_attachment_mocks(m)

        self.app.get(self._attachment_url(info_object), user=self.user, status=404)

        # Turned away before CaseAccessMixin calls the Zaken API.
        self.assertEqual(m.request_history, [])
