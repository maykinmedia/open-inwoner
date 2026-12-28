import datetime
import hashlib
import random
import uuid
from unittest.mock import patch
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.test import TransactionTestCase
from django.test.utils import override_settings
from django.urls import reverse_lazy

import requests_mock
from django_webtest import TransactionWebTest
from furl import furl
from pyquery import PyQuery
from timeline_logger.models import TimelineLog
from zgw_consumers.api_models.constants import (
    RolOmschrijving,
    RolTypes,
    VertrouwelijkheidsAanduidingen,
)

from open_inwoner.accounts.choices import LoginTypeChoices
from open_inwoner.accounts.tests.factories import (
    UserFactory,
    eHerkenningUserFactory,
    eHerkenningVestigingUserFactory,
)
from open_inwoner.cms.cases.views.cases import CaseFilterFormOption, InnerCaseListView
from open_inwoner.openzaak.api_models import Zaak
from open_inwoner.openzaak.constants import (
    StatusIndicators,
    TypeAanvraag,
    ZaakBetrokkeneRol,
)
from open_inwoner.openzaak.models import OpenZaakConfig
from open_inwoner.utils.test import ClearCachesMixin, paginated_response
from open_inwoner.utils.tests.helpers import (
    AssertRedirectsMixin,
    AssertTimelineLogMixin,
)

from .factories import (
    CatalogusConfigFactory,
    ZaakTypeConfigFactory,
    ZaakTypeStatusTypeConfigFactory,
    ZGWApiGroupConfigFactory,
)
from .helpers import generate_oas_component_cached
from .mocks import ESuiteSubmissionData
from .shared import (
    ANOTHER_CATALOGI_ROOT,
    ANOTHER_FORMS_ROOT,
    ANOTHER_ZAKEN_ROOT,
    CATALOGI_ROOT,
    FORMS_ROOT,
    ZAKEN_ROOT,
)


class SeededUUIDGenerator:
    def __init__(self, seed_value):
        self.rng = random.Random(seed_value)
        self.current_uuid = self._generate_initial_uuid()

    def _generate_initial_uuid(self):
        random_bytes = [self.rng.randint(0, 255) for _ in range(16)]
        return uuid.UUID(bytes=bytes(random_bytes), version=4)

    def get_uuid(self):
        # Increment the UUID
        int_value = int(self.current_uuid)
        int_value += 1
        self.current_uuid = uuid.UUID(int=int_value, version=4)
        return self.current_uuid


def _md5(value: str):
    m = hashlib.md5()
    m.update(value.encode("utf-8"))
    return m.hexdigest()


# Avoid redirects through `KvKLoginMiddleware`
PATCHED_MIDDLEWARE = [
    m
    for m in settings.MIDDLEWARE
    if m != "open_inwoner.kvk.middleware.KvKLoginMiddleware"
]


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class CaseListAccessTests(AssertRedirectsMixin, ClearCachesMixin, TransactionWebTest):
    outer_url = reverse_lazy("cases:index")
    inner_url = reverse_lazy("cases:cases_content")

    def setUp(self):
        super().setUp()

        # services
        ZGWApiGroupConfigFactory(
            ztc_service__api_root=CATALOGI_ROOT,
            zrc_service__api_root=ZAKEN_ROOT,
            form_service=None,
        )

    def test_user_access_is_forbidden_when_not_logged_in_via_digid(self):
        # User's bsn is None when logged in by email (default method)
        user = UserFactory(
            first_name="",
            last_name="",
            login_type=LoginTypeChoices.default,
        )
        self.app.get(self.outer_url, user=user, status=403)

    def test_anonymous_user_has_no_access_to_zaken_page(self):
        user = AnonymousUser()

        response = self.app.get(self.outer_url, user=user)

        self.assertRedirectsLogin(response, next=self.outer_url)

    def test_bad_request_when_no_htmx_in_inner_urls(self):
        user = UserFactory(
            first_name="",
            last_name="",
            login_type=LoginTypeChoices.default,
        )

        self.app.get(self.inner_url, user=user, status=400)

    @requests_mock.Mocker()
    def test_no_zaken_are_retrieved_when_http_404(self, m):
        user = UserFactory(
            login_type=LoginTypeChoices.digid, bsn="900222086", email="john@smith.nl"
        )
        m.get(
            f"{ZAKEN_ROOT}zaken?rol__betrokkeneIdentificatie__natuurlijkPersoon__inpBsn=900222086",
            status_code=404,
        )

        response = self.app.get(
            self.inner_url, user=user, headers={"HX-Request": "true"}
        )

        self.assertListEqual(response.context.get("zaken"), [])

    @requests_mock.Mocker()
    def test_no_zaken_are_retrieved_when_http_500(self, m):
        user = UserFactory(
            login_type=LoginTypeChoices.digid, bsn="900222086", email="john@smith.nl"
        )
        m.get(
            f"{ZAKEN_ROOT}zaken?rol__betrokkeneIdentificatie__natuurlijkPersoon__inpBsn=900222086",
            status_code=500,
        )

        response = self.app.get(
            self.inner_url, user=user, headers={"HX-Request": "true"}
        )

        self.assertListEqual(response.context.get("zaken"), [])


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class OuterCaseListHxGetTests(ClearCachesMixin, TransactionWebTest):
    """The outer view has to forward the filter/search/page params to the inner view.

    The pagination links push `page` into the location bar, so a reload of the
    outer page must trigger an htmx request for that same page.
    """

    outer_url = reverse_lazy("cases:index")

    def setUp(self):
        super().setUp()

        ZGWApiGroupConfigFactory(
            ztc_service__api_root=CATALOGI_ROOT,
            zrc_service__api_root=ZAKEN_ROOT,
            form_service=None,
        )
        self.user = UserFactory(
            login_type=LoginTypeChoices.digid, bsn="900222086", email="john@smith.nl"
        )

    def _get_hxget_args(self, query: str = "") -> dict:
        url = f"{self.outer_url}?{query}" if query else self.outer_url
        response = self.app.get(url, user=self.user)
        return dict(furl(response.context["hxget"]).args)

    def test_page_is_forwarded_to_inner_view(self):
        args = self._get_hxget_args("page=5")

        self.assertEqual(args["page"], "5")

    def test_page_is_omitted_when_not_requested(self):
        args = self._get_hxget_args()

        self.assertNotIn("page", args)

    def test_page_is_forwarded_alongside_search_and_status(self):
        args = self._get_hxget_args(
            f"page=3&search=ZAAK-01&status={CaseFilterFormOption.ZAAK_OPEN.value}"
        )

        self.assertEqual(args["page"], "3")
        self.assertEqual(args["search"], "ZAAK-01")
        self.assertEqual(args["status"], CaseFilterFormOption.ZAAK_OPEN.value)


class CaseListMocks:
    def __init__(
        self,
        *,
        zaken_root: str,
        catalogi_root: str,
        user,
        eherkenning_user,
        eherkenning_user_vestiging,
    ):
        self.zaken_root = zaken_root
        self.catalogi_root = catalogi_root
        self.user = user
        self.eherkenning_user = eherkenning_user
        uuid_generator = SeededUUIDGenerator(zaken_root + catalogi_root)
        self.eherkenning_user_vestiging = eherkenning_user_vestiging or None

        catalogus_url = f"{catalogi_root}catalogussen/{uuid_generator.get_uuid()}"

        self.zaaktype = generate_oas_component_cached(
            "ztc",
            "schemas/ZaakType",
            url=f"{catalogi_root}zaaktypen/{uuid_generator.get_uuid()}",
            omschrijving="Applying for a cup of coffee",
            identificatie=f"ZAAK-2022-{_md5(zaken_root)}",
            catalogus=catalogus_url,
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
            indicatieInternOfExtern="extern",
        )
        self.zaak_type_intern = generate_oas_component_cached(
            "ztc",
            "schemas/ZaakType",
            url=f"{catalogi_root}zaaktypen/{uuid_generator.get_uuid()}",
            omschrijving="Applying for an internal cup of coffee for employees",
            catalogus=catalogus_url,
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
            indicatieInternOfExtern="intern",
        )

        initial_statustype_id = str(uuid_generator.get_uuid())
        self.status_type_initial = generate_oas_component_cached(
            "ztc",
            "schemas/StatusType",
            uuid=initial_statustype_id,
            url=f"{catalogi_root}statustypen/{initial_statustype_id}",
            zaaktype=self.zaaktype["url"],
            omschrijving="Initial request",
            statustekst="",
            volgnummer=1,
            isEindstatus=False,
        )
        statustype_finish_id = str(uuid_generator.get_uuid())
        self.status_type_finish = generate_oas_component_cached(
            "ztc",
            "schemas/StatusType",
            uuid=statustype_finish_id,
            url=f"{catalogi_root}statustypen/{statustype_finish_id}",
            zaaktype=self.zaaktype["url"],
            omschrijving="Finish",
            statustekst="Statustekst finish",
            volgnummer=2,
            isEindstatus=True,
        )
        resultaat_type_id = str(uuid_generator.get_uuid())
        self.resultaat_type = generate_oas_component_cached(
            "ztc",
            "schemas/ResultaatType",
            uuid=resultaat_type_id,
            url=f"{catalogi_root}resultaattypen/{resultaat_type_id}",
            zaaktype=self.zaaktype["url"],
            omschrijving="Eindresultaat",
            resultaattypeomschrijving="test1",
            selectielijstklasse="ABC",
        )

        self.catalogus_config = CatalogusConfigFactory.create(
            url=self.zaaktype["catalogus"]
        )
        self.zaaktype_config1 = ZaakTypeConfigFactory.create(
            urls=[self.zaaktype["url"]],
            identificatie=self.zaaktype["identificatie"],
            catalogus=self.catalogus_config,
        )
        self.zt_statustype_config1 = ZaakTypeStatusTypeConfigFactory.create(
            zaaktype_config=self.zaaktype_config1,
            statustype_url=self.status_type_initial["url"],
            status_indicator=StatusIndicators.warning,
            status_indicator_text="U moet documenten toevoegen",
            description="Lorem ipsum dolor sit amet",
            call_to_action_url="https://example.com",
            call_to_action_text="Click me",
        )

        zaak1_id = str(uuid_generator.get_uuid())
        self.zaak1 = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            url=f"{zaken_root}zaken/{zaak1_id}",
            uuid=zaak1_id,
            zaaktype=self.zaaktype["url"],
            identificatie=f"ZAAK-2022-{_md5(zaak1_id)}",
            omschrijving="Coffee zaak 1",
            startdatum="2022-01-02",
            einddatum=None,
            status=f"{zaken_root}statussen/3da89990-c7fc-476a-ad13-c9023450083c",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
        )
        self.status1 = generate_oas_component_cached(
            "zrc",
            "schemas/Status",
            url=self.zaak1["status"],
            zaak=self.zaak1["url"],
            statustype=self.status_type_initial["url"],
            datumStatusGezet="2021-01-12",
            statustoelichting="",
        )
        self.zaak2 = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            url=f"{zaken_root}zaken/e4d469b9-6666-4bdd-bf42-b53445298102",
            uuid="e4d469b9-6666-4bdd-bf42-b53445298102",
            zaaktype=self.zaaktype["url"],
            identificatie="0014ESUITE66392022",
            omschrijving="Coffee zaak 2",
            startdatum="2022-01-12",
            einddatum=None,
            status=f"{zaken_root}statussen/3da81560-c7fc-476a-ad13-beu760sle929",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
        )
        self.status2 = generate_oas_component_cached(
            "zrc",
            "schemas/Status",
            url=self.zaak2["status"],
            zaak=self.zaak2["url"],
            statustype=self.status_type_initial["url"],
            datumStatusGezet="2021-03-12",
            statustoelichting="",
        )

        self.zaak_result = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            url=f"{zaken_root}zaken/e4d469b9-6666-4bdd-bf42-b53445298123",
            uuid="e4d469b9-6666-4bdd-bf42-b53445298123",
            zaaktype=self.zaaktype["url"],
            identificatie="0014ESUITE43212022",
            omschrijving="Result zaak",
            startdatum="2020-01-01",
            einddatum="2022-01-13",
            status=f"{zaken_root}statussen/3da81560-c7fc-476a-ad13-beu760sle929",
            resultaat=f"{zaken_root}resultaten/3da81560-c7fc-476a-ad13-beu760sle929",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
        )
        self.result = generate_oas_component_cached(
            "zrc",
            "schemas/Resultaat",
            uuid="a44153aa-ad2c-6a07-be75-15add5113",
            url=self.zaak_result["resultaat"],
            resultaattype=self.resultaat_type["url"],
            zaak=self.zaak_result["url"],
            toelichting="resultaat toelichting",
        )

        self.zaak_eherkenning1 = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            url=f"{zaken_root}zaken/bf558d78-280d-4723-b8e8-2b6179cd74e3",
            uuid="bf558d78-280d-4723-b8e8-2b6179cd74e3",
            zaaktype=self.zaaktype["url"],
            identificatie="ZAAK-2022-0000000003",
            omschrijving="Coffee zaak 3",
            startdatum="2022-01-02",
            einddatum=None,
            status=f"{zaken_root}statussen/3da89990-c7fc-476a-ad13-c9023450083c",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
        )
        self.zaak_eherkenning2 = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            url=f"{zaken_root}zaken/ff5026c8-5d1f-4bd2-a069-58d4bf75ec8c",
            uuid="ff5026c8-5d1f-4bd2-a069-58d4bf75ec8c",
            zaaktype=self.zaaktype["url"],
            identificatie="ZAAK-2022-0000000004",
            omschrijving="Coffee zaak 4",
            startdatum="2022-02-02",
            einddatum=None,
            status=f"{zaken_root}statussen/3da89990-c7fc-476a-ad13-c9023450083c",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
        )
        # closed
        self.zaak3 = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            url=f"{zaken_root}zaken/6f8de38f-85ea-42d3-978c-845a033335a7",
            uuid="6f8de38f-85ea-42d3-978c-845a033335a7",
            zaaktype=self.zaaktype["url"],
            identificatie="ZAAK-2022-0001000003",
            omschrijving="Coffee zaak closed",
            startdatum="2021-07-26",
            einddatum="2022-01-16",
            status=f"{zaken_root}statussen/98659876-bbb3-476a-ad13-n3nvcght758js",
            resultaat=f"{zaken_root}resultaten/3da81560-c7fc-476a-ad13-beu760sle929",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
        )
        self.status3 = generate_oas_component_cached(
            "zrc",
            "schemas/Status",
            url=self.zaak3["status"],
            zaak=self.zaak3["url"],
            statustype=self.status_type_finish["url"],
            datumStatusGezet="2021-03-15",
            statustoelichting="",
        )
        # not visible
        zaak_intern_id = str(uuid_generator.get_uuid())
        self.zaak_intern = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            url=f"{zaken_root}zaken/d8bbdeb7-770f-4ca9-b1ea-77b4ee0bf67d",
            uuid="d8bbdeb7-770f-4ca9-b1ea-77b4730bf67d",
            zaaktype=self.zaak_type_intern["url"],
            identificatie="ZAAK-2022-0000000009",
            omschrijving="Intern zaak",
            startdatum="2022-01-02",
            einddatum=None,
            status=f"{zaken_root}statussen/3da89990-c7fc-476a-ad13-c90234500333",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
        )
        self.status_intern = generate_oas_component_cached(
            "zrc",
            "schemas/Status",
            url=self.zaak_intern["status"],
            zaak=self.zaak_intern["url"],
            statustype=self.status_type_initial["url"],
            datumStatusGezet="2021-01-12",
            statustoelichting="",
        )
        self.submission = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            url=f"{zaken_root}zaken/d8bbdeb7-770f-4ca9-b1ea-77b4ee0bf67d",
            uuid="c8yudeb7-490f-2cw9-h8wa-44h9830bf67d",
            naam="mysub",
            datum_laatste_wijziging="2023-10-10",
        )

    def _setUpMocks(self, m):
        m.get(
            furl(f"{self.zaken_root}zaken")
            .add(
                {
                    "rol__betrokkeneIdentificatie__natuurlijkPersoon__inpBsn": self.user.bsn,
                    "maximaleVertrouwelijkheidaanduiding": VertrouwelijkheidsAanduidingen.beperkt_openbaar,
                }
            )
            .url,
            json=paginated_response(
                [self.zaak1, self.zaak2, self.zaak3, self.zaak_intern, self.zaak_result]
            ),
        )
        m.get(
            furl(f"{self.zaken_root}zaken")
            .add(
                {
                    "rol__betrokkeneIdentificatie__natuurlijkPersoon__inpBsn": self.user.bsn,
                    "maximaleVertrouwelijkheidaanduiding": VertrouwelijkheidsAanduidingen.beperkt_openbaar,
                    "rol__omschrijvingGeneriek": ZaakBetrokkeneRol.initiator,
                }
            )
            .url,
            json=paginated_response([self.zaak1]),
        )
        for identifier in [self.eherkenning_user.kvk, self.eherkenning_user.rsin]:
            m.get(
                furl(f"{self.zaken_root}zaken")
                .add(
                    {
                        "rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__innNnpId": identifier,
                        "maximaleVertrouwelijkheidaanduiding": VertrouwelijkheidsAanduidingen.beperkt_openbaar,
                    }
                )
                .url,
                json=paginated_response(
                    [self.zaak_eherkenning1, self.zaak_eherkenning2]
                ),
            )
            m.get(
                furl(f"{self.zaken_root}zaken")
                .add(
                    {
                        "maximaleVertrouwelijkheidaanduiding": VertrouwelijkheidsAanduidingen.beperkt_openbaar,
                        "rol__betrokkeneIdentificatie__vestiging__vestigingsNummer": self.eherkenning_user_vestiging.vestiging,
                        "rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__innNnpId": identifier,
                    }
                )
                .url,
                json=paginated_response([self.zaak_eherkenning1]),
            )

        for resource in [
            self.zaaktype,
            self.status_type_initial,
            self.status_type_finish,
            self.resultaat_type,
            self.result,
            self.status1,
            self.status2,
            self.status3,
            self.zaak_intern,
            self.status_intern,
            self.zaak_type_intern,
        ]:
            m.get(resource["url"], json=resource)


@requests_mock.Mocker()
@override_settings(
    ROOT_URLCONF="open_inwoner.cms.tests.urls",
    MIDDLEWARE=PATCHED_MIDDLEWARE,
)
class CaseListViewTests(AssertTimelineLogMixin, ClearCachesMixin, TransactionTestCase):
    inner_url = reverse_lazy("cases:cases_content")
    maxDiff = None

    def setUp(self):
        super().setUp()

        self.user = UserFactory(
            login_type=LoginTypeChoices.digid, bsn="900222086", email="johm@smith.nl"
        )
        self.eidas_bsn_user = UserFactory(
            login_type=LoginTypeChoices.eidas_person_bsn,
            bsn="900222086",
            eidas_pseudo_id="pseudo-id-1",
        )
        self.eherkenning_user = eHerkenningUserFactory.create(
            kvk="12345678",
            rsin="123456789",
            login_type=LoginTypeChoices.eherkenning,
        )
        self.eherkenning_user_vestiging = eHerkenningVestigingUserFactory.create(
            kvk="12345678",
            rsin="123456789",
            vestiging="987654321",
            login_type=LoginTypeChoices.eherkenning,
        )

        # openzaak config
        self.config = OpenZaakConfig.get_solo()
        self.config.zaak_max_confidentiality = (
            VertrouwelijkheidsAanduidingen.beperkt_openbaar
        )
        self.config.save()

        # services
        self.mocks = []
        self.roots = (
            (ZAKEN_ROOT, CATALOGI_ROOT),
            (ANOTHER_ZAKEN_ROOT, ANOTHER_CATALOGI_ROOT),
        )
        self.api_groups = []
        for zaken_root, catalogi_root in self.roots:
            self.api_groups.append(
                ZGWApiGroupConfigFactory(
                    zrc_service__api_root=zaken_root,
                    ztc_service__api_root=catalogi_root,
                    form_service=None,
                    fetch_eherkenning_zaken_with_rsin=False,
                )
            )
            self.mocks.append(
                CaseListMocks(
                    zaken_root=zaken_root,
                    catalogi_root=catalogi_root,
                    user=self.user,
                    eherkenning_user=self.eherkenning_user,
                    eherkenning_user_vestiging=self.eherkenning_user_vestiging,
                )
            )

    def test_list_zaken(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        # Added for https://taiga.maykinmedia.nl/project/open-inwoner/task/1904
        # In eSuite it is possible to reuse a StatusType for multiple ZaakTypen, which
        # led to errors when retrieving the ZaakTypeStatusTypeConfig. This duplicate
        # config is added to verify that that issue was solved
        for mock in self.mocks:
            ZaakTypeStatusTypeConfigFactory.create(
                statustype_url=mock.status_type_initial["url"],
                status_indicator=StatusIndicators.warning,
                status_indicator_text="U moet documenten toevoegen",
                description="Lorem ipsum dolor sit amet",
                call_to_action_url="https://example.com",
                call_to_action_text="duplicate",
            )

        self.client.force_login(user=self.user)
        response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

        # The sort order is: startdatum desc, then api_group index as tiebreaker.
        # Zaken with the same date are interleaved across api groups.
        # Dates: zaak2=2022-01-12, zaak1=2022-01-02, zaak3=2021-07-26, zaak_result=2020-01-01
        expected_zaken = []
        for i, mock in enumerate(self.mocks):
            expected_zaken.append(
                {
                    "uuid": mock.zaak2["uuid"],
                    "start_date": datetime.date.fromisoformat(mock.zaak2["startdatum"]),
                    "end_date": None,
                    "identification": mock.zaak2["identificatie"],
                    "description": mock.zaaktype["omschrijving"],
                    "current_status": mock.status_type_initial["omschrijving"],
                    "result": "",
                    "zaaktype_config": mock.zaaktype_config1,
                    "statustype_config": mock.zt_statustype_config1,
                    "type_aanvraag": TypeAanvraag.ZAAK.value,
                    "api_group": self.api_groups[i],
                }
            )
        for i, mock in enumerate(self.mocks):
            expected_zaken.append(
                {
                    "uuid": mock.zaak1["uuid"],
                    "start_date": datetime.date.fromisoformat(mock.zaak1["startdatum"]),
                    "end_date": None,
                    "identification": mock.zaak1["identificatie"],
                    "description": mock.zaaktype["omschrijving"],
                    "current_status": mock.status_type_initial["omschrijving"],
                    "result": "",
                    "zaaktype_config": mock.zaaktype_config1,
                    "statustype_config": mock.zt_statustype_config1,
                    "type_aanvraag": TypeAanvraag.ZAAK.value,
                    "api_group": self.api_groups[i],
                }
            )
        for i, mock in enumerate(self.mocks):
            expected_zaken.append(
                {
                    "uuid": mock.zaak3["uuid"],
                    "start_date": datetime.date.fromisoformat(mock.zaak3["startdatum"]),
                    "end_date": datetime.date.fromisoformat(mock.zaak3["einddatum"]),
                    "identification": mock.zaak3["identificatie"],
                    "description": mock.zaaktype["omschrijving"],
                    "current_status": mock.status_type_finish["statustekst"],
                    "result": mock.resultaat_type["omschrijving"],
                    "zaaktype_config": mock.zaaktype_config1,
                    "statustype_config": None,
                    "type_aanvraag": TypeAanvraag.ZAAK.value,
                    "api_group": self.api_groups[i],
                }
            )
        for i, mock in enumerate(self.mocks):
            expected_zaken.append(
                {
                    "uuid": mock.zaak_result["uuid"],
                    "start_date": datetime.date.fromisoformat(
                        mock.zaak_result["startdatum"]
                    ),
                    "end_date": datetime.date(2022, 1, 13),
                    "identification": mock.zaak_result["identificatie"],
                    "description": mock.zaaktype["omschrijving"],
                    "current_status": mock.status_type_initial["omschrijving"],
                    "result": mock.resultaat_type["omschrijving"],
                    "zaaktype_config": mock.zaaktype_config1,
                    "statustype_config": mock.zt_statustype_config1,
                    "type_aanvraag": TypeAanvraag.ZAAK.value,
                    "api_group": self.api_groups[i],
                }
            )

        zaken = response.context["zaken"]

        self.assertListEqual(response.context["zaken"], expected_zaken)
        # don't show internal zaken
        for mock in self.mocks:
            self.assertNotContains(response, mock.zaak_intern["omschrijving"])
            self.assertNotContains(response, text=mock.zaak_intern["identificatie"])

        # check zaken request query parameters
        for zaken_root in ("zaken.nl", "andere-zaken.nl"):
            list_zaken_req = [
                req
                for req in m.request_history
                if req.hostname == zaken_root and req.path == "/api/v1/zaken"
            ][0]
            self.assertEqual(len(list_zaken_req.qs), 2)
            self.assertEqual(
                list_zaken_req.qs,
                {
                    "rol__betrokkeneidentificatie__natuurlijkpersoon__inpbsn": [
                        self.user.bsn
                    ],
                    "maximalevertrouwelijkheidaanduiding": [
                        VertrouwelijkheidsAanduidingen.beperkt_openbaar
                    ],
                },
            )

        # zaak filter form is disabled by default
        self.assertFalse(response.context.get("filter_form_enabled"))

        # check status/result label
        doc = PyQuery(response.content)

        status_labels = doc.find(".list-item__caption:Contains('Status')")
        result_labels = doc.find(".list-item__caption:Contains('Resultaat')")

        self.assertEqual(len(status_labels), 4)
        self.assertEqual(len(result_labels), 4)

    def test_status_row_is_hidden_for_zaak_without_status(self, m):
        config = OpenZaakConfig.get_solo()
        config.show_cases_without_status = True
        config.save()

        mock = self.mocks[0]
        mock.zaak1 = {**mock.zaak1, "status": None}
        for _mock in self.mocks:
            _mock._setUpMocks(m)

        self.client.force_login(user=self.user)
        response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

        doc = PyQuery(response.content.decode())

        def get_captions(zaak):
            card = doc(f"a.card[href*='{zaak['uuid']}']").eq(0)
            self.assertEqual(len(card), 1)
            return [el.text_content().strip() for el in card(".list-item__caption")]

        self.assertNotIn("Status", get_captions(mock.zaak1))
        self.assertIn("Status", get_captions(mock.zaak2))

    def test_digid_user_and_eidas_bsn_user_receive_same_zaken(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        # Get zaken for DigiD user
        self.client.force_login(user=self.user)
        digid_response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")
        digid_zaken = digid_response.context["zaken"]

        # Get zaken for eIDAS BSN user (same BSN)
        self.client.force_login(user=self.eidas_bsn_user)
        eidas_response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")
        eidas_zaken = eidas_response.context["zaken"]

        self.assertEqual(
            digid_zaken,
            eidas_zaken,
            msg="DigiD and EIDAS BSN users should receive exactly the same zaken",
        )

    def test_filter_widget_is_controlled_by_zaken_filter_enabled(self, m):
        self.client.force_login(user=self.user)

        for flag in True, False:
            with self.subTest(f"zaken_filter_enabled={flag}"):
                self.config.zaken_filter_enabled = flag
                self.config.save()

                response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

                self.assertEqual(response.context.get("filter_form_enabled"), flag)

                doc = PyQuery(response.rendered_content)
                self.assertEqual(len(doc.find("#filterBar")), 1 if flag else 0)

    @staticmethod
    def _encode_statuses(
        status_or_statuses: CaseFilterFormOption | list[CaseFilterFormOption],
    ):
        statuses = (
            [status_or_statuses]
            if isinstance(status_or_statuses, CaseFilterFormOption)
            else status_or_statuses
        )
        parts = [urlencode({"status": status.value}) for status in statuses]
        return "&".join(parts)

    def test_filter_zaken_simple(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        self.config.zaken_filter_enabled = True
        self.config.save()

        self.client.force_login(user=self.user)
        inner_url = f"{reverse_lazy('cases:cases_content')}?{self._encode_statuses(CaseFilterFormOption.ZAAK_OPEN)}"

        response = self.client.get(inner_url, HTTP_HX_REQUEST="true")

        # check zaken
        zaken = response.context["zaken"]

        self.assertEqual(len(zaken), 4)
        for zaak in zaken:
            self.assertIsNone(zaak["end_date"])

    def test_filter_zaken_multiple(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        self.config.zaken_filter_enabled = True
        self.config.save()

        self.client.force_login(user=self.user)
        filter_param = self._encode_statuses(
            [CaseFilterFormOption.ZAAK_AFGEROND, CaseFilterFormOption.FORMULIER]
        )
        inner_url = f"{reverse_lazy('cases:cases_content')}?{filter_param}"

        response = self.client.get(inner_url, HTTP_HX_REQUEST="true")

        # check zaak
        zaken = response.context["zaken"]

        self.assertEqual(len(zaken), 4)
        for zaak in zaken:
            self.assertIsNotNone(zaak["end_date"])

    def test_list_zaken_for_eherkenning_user(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        for fetch_eherkenning_zaken_with_rsin in [True, False]:
            with self.subTest(
                fetch_eherkenning_zaken_with_rsin=fetch_eherkenning_zaken_with_rsin
            ):
                for group in self.api_groups:
                    group.fetch_eherkenning_zaken_with_rsin = (
                        fetch_eherkenning_zaken_with_rsin
                    )
                    group.save()

                m.reset_mock()

                self.client.force_login(user=self.eherkenning_user)
                response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

                # The sort order is: startdatum desc, then api_group index as tiebreaker.
                # Dates: zaak_eherkenning2=2022-02-02, zaak_eherkenning1=2022-01-02
                expected_zaken = []
                for i, mock in enumerate(self.mocks):
                    expected_zaken.append(
                        {
                            "uuid": mock.zaak_eherkenning2["uuid"],
                            "start_date": datetime.date.fromisoformat(
                                mock.zaak_eherkenning2["startdatum"]
                            ),
                            "end_date": None,
                            "identification": mock.zaak_eherkenning2["identificatie"],
                            "description": mock.zaaktype["omschrijving"],
                            "current_status": mock.status_type_initial["omschrijving"],
                            "result": "",
                            "zaaktype_config": mock.zaaktype_config1,
                            "statustype_config": mock.zt_statustype_config1,
                            "type_aanvraag": TypeAanvraag.ZAAK.value,
                            "api_group": self.api_groups[i],
                        }
                    )
                for i, mock in enumerate(self.mocks):
                    expected_zaken.append(
                        {
                            "uuid": mock.zaak_eherkenning1["uuid"],
                            "start_date": datetime.date.fromisoformat(
                                mock.zaak_eherkenning1["startdatum"]
                            ),
                            "end_date": None,
                            "identification": mock.zaak_eherkenning1["identificatie"],
                            "description": mock.zaaktype["omschrijving"],
                            "current_status": mock.status_type_initial["omschrijving"],
                            "result": "",
                            "zaaktype_config": mock.zaaktype_config1,
                            "statustype_config": mock.zt_statustype_config1,
                            "type_aanvraag": TypeAanvraag.ZAAK.value,
                            "api_group": self.api_groups[i],
                        }
                    )

                self.assertListEqual(response.context["zaken"], expected_zaken)

                for mock in self.mocks:
                    # don't show internal zaken
                    self.assertNotContains(response, mock.zaak_intern["omschrijving"])
                    self.assertNotContains(response, mock.zaak_intern["identificatie"])

                # check zaken request query parameters
                for zaken_root in ("zaken.nl", "andere-zaken.nl"):
                    list_zaken_req = [
                        req
                        for req in m.request_history
                        if req.hostname == zaken_root and req.path == "/api/v1/zaken"
                    ][0]
                    identifier = (
                        self.eherkenning_user.rsin
                        if fetch_eherkenning_zaken_with_rsin
                        else self.eherkenning_user.kvk
                    )

                    self.assertEqual(len(list_zaken_req.qs), 2)
                    self.assertEqual(
                        list_zaken_req.qs,
                        {
                            "rol__betrokkeneidentificatie__nietnatuurlijkpersoon__innnnpid": [
                                identifier
                            ],
                            "maximalevertrouwelijkheidaanduiding": [
                                VertrouwelijkheidsAanduidingen.beperkt_openbaar
                            ],
                        },
                    )

    def test_use_openzaak_120_params_flag_varies_query_params_for_eherkenning_users(
        self, m
    ):
        for mock in self.mocks:
            mock._setUpMocks(m)

        test_users = [
            ("kvk_only", self.eherkenning_user),
            ("vestiging", self.eherkenning_user_vestiging),
        ]

        for user_type, user in test_users:
            for use_openzaak_120_params in [False, True]:
                with self.subTest(
                    user_type=user_type, use_openzaak_120_params=use_openzaak_120_params
                ):
                    # Set the flag for all API groups
                    for group in self.api_groups:
                        group.fetch_eherkenning_zaken_with_openzaak_120_params = (
                            use_openzaak_120_params
                        )
                        group.save()

                    # Register additional mocks for OpenZaak 1.20+ parameters
                    if use_openzaak_120_params:
                        for group in self.api_groups:
                            if user.vestiging:
                                m.get(
                                    furl(group.zrc_service.api_root + "zaken")
                                    .add(
                                        {
                                            "maximaleVertrouwelijkheidaanduiding": VertrouwelijkheidsAanduidingen.beperkt_openbaar,
                                            "rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__vestigingsNummer": user.vestiging,
                                            "rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__kvkNummer": user.kvk,
                                        }
                                    )
                                    .url,
                                    json={"results": []},
                                )
                            else:
                                m.get(
                                    furl(group.zrc_service.api_root + "zaken")
                                    .add(
                                        {
                                            "maximaleVertrouwelijkheidaanduiding": VertrouwelijkheidsAanduidingen.beperkt_openbaar,
                                            "rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__kvkNummer": user.kvk,
                                        }
                                    )
                                    .url,
                                    json={"results": []},
                                )

                    m.reset_mock()

                    # Clear caches to ensure fresh requests for each subtest
                    cache.clear()

                    self.client.force_login(user=user)
                    self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

                    used_qs = [
                        dict(furl(req.url).args)
                        for req in m.request_history
                        if req.path == "/api/v1/zaken" and req.method == "GET"
                    ]

                    # Build expected QS based on user type and flag
                    if use_openzaak_120_params:
                        if user.vestiging:
                            expected_qs = {
                                "maximaleVertrouwelijkheidaanduiding": VertrouwelijkheidsAanduidingen.beperkt_openbaar,
                                "rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__vestigingsNummer": user.vestiging,
                                "rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__kvkNummer": user.kvk,
                            }
                        else:
                            expected_qs = {
                                "maximaleVertrouwelijkheidaanduiding": VertrouwelijkheidsAanduidingen.beperkt_openbaar,
                                "rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__kvkNummer": user.kvk,
                            }
                    else:
                        if user.vestiging:
                            expected_qs = {
                                "maximaleVertrouwelijkheidaanduiding": VertrouwelijkheidsAanduidingen.beperkt_openbaar,
                                "rol__betrokkeneIdentificatie__vestiging__vestigingsNummer": user.vestiging,
                                "rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__innNnpId": user.kvk,
                            }
                        else:
                            expected_qs = {
                                "maximaleVertrouwelijkheidaanduiding": VertrouwelijkheidsAanduidingen.beperkt_openbaar,
                                "rol__betrokkeneIdentificatie__nietNatuurlijkPersoon__innNnpId": user.kvk,
                            }

                    # One request per API group, all with same params
                    self.assertEqual(len(used_qs), len(self.api_groups))
                    for qs in used_qs:
                        self.assertEqual(qs, expected_qs)

    def test_list_zaken_for_kvk_user_with_vestigingsnummer(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        self.client.force_login(user=self.eherkenning_user_vestiging)

        m.reset_mock()

        response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")
        expected_zaken = [
            {
                "uuid": mock.zaak_eherkenning1["uuid"],
                "start_date": datetime.date.fromisoformat(
                    mock.zaak_eherkenning1["startdatum"]
                ),
                "end_date": None,
                "identification": mock.zaak_eherkenning1["identificatie"],
                "description": mock.zaaktype["omschrijving"],
                "current_status": mock.status_type_initial["omschrijving"],
                "result": "",
                "zaaktype_config": mock.zaaktype_config1,
                "statustype_config": mock.zt_statustype_config1,
                "type_aanvraag": TypeAanvraag.ZAAK.value,
                "api_group": self.api_groups[i],
            }
            for i, mock in enumerate(self.mocks)
        ]
        self.assertListEqual(
            response.context["zaken"],
            expected_zaken,
        )
        for mock in self.mocks:
            # don't show internal zaken
            self.assertNotContains(response, mock.zaak_intern["omschrijving"])
            self.assertNotContains(response, mock.zaak_intern["identificatie"])

        # check zaken request query parameters
        for zaken_root in ("zaken.nl", "andere-zaken.nl"):
            list_zaken_req = [
                req
                for req in m.request_history
                if req.hostname == zaken_root and req.path == "/api/v1/zaken"
            ][0]

            self.assertEqual(len(list_zaken_req.qs), 3)
            self.assertEqual(
                list_zaken_req.qs,
                {
                    "maximalevertrouwelijkheidaanduiding": [
                        VertrouwelijkheidsAanduidingen.beperkt_openbaar
                    ],
                    "rol__betrokkeneidentificatie__vestiging__vestigingsnummer": [
                        self.eherkenning_user_vestiging.vestiging
                    ],
                    "rol__betrokkeneidentificatie__nietnatuurlijkpersoon__innnnpid": [
                        self.eherkenning_user_vestiging.kvk
                    ],
                },
            )

    def test_list_zaken_for_rsin_user_with_vestigingsnummer(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        for group in self.api_groups:
            group.fetch_eherkenning_zaken_with_rsin = True
            group.save()

        self.client.force_login(user=self.eherkenning_user_vestiging)

        m.reset_mock()

        response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

        expected_zaken = [
            {
                "uuid": mock.zaak_eherkenning1["uuid"],
                "start_date": datetime.date.fromisoformat(
                    mock.zaak_eherkenning1["startdatum"]
                ),
                "end_date": None,
                "identification": mock.zaak_eherkenning1["identificatie"],
                "description": mock.zaaktype["omschrijving"],
                "current_status": mock.status_type_initial["omschrijving"],
                "result": "",
                "zaaktype_config": mock.zaaktype_config1,
                "statustype_config": mock.zt_statustype_config1,
                "type_aanvraag": TypeAanvraag.ZAAK.value,
                "api_group": self.api_groups[i],
            }
            for i, mock in enumerate(self.mocks)
        ]
        self.assertListEqual(
            response.context["zaken"],
            expected_zaken,
        )
        for mock in self.mocks:
            # don't show internal zaken
            self.assertNotContains(response, mock.zaak_intern["omschrijving"])
            self.assertNotContains(response, mock.zaak_intern["identificatie"])

        # check zaken request query parameters
        for zaken_root in ("zaken.nl", "andere-zaken.nl"):
            list_zaken_req = [
                req
                for req in m.request_history
                if req.hostname == zaken_root and req.path == "/api/v1/zaken"
            ][0]

            self.assertEqual(len(list_zaken_req.qs), 3)
            self.assertEqual(
                list_zaken_req.qs,
                {
                    "maximalevertrouwelijkheidaanduiding": [
                        VertrouwelijkheidsAanduidingen.beperkt_openbaar
                    ],
                    "rol__betrokkeneidentificatie__vestiging__vestigingsnummer": [
                        self.eherkenning_user_vestiging.vestiging
                    ],
                    "rol__betrokkeneidentificatie__nietnatuurlijkpersoon__innnnpid": [
                        self.eherkenning_user_vestiging.rsin
                    ],
                },
            )

    def test_list_zaken_for_eherkenning_user_missing_rsin(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        for group in self.api_groups:
            group.fetch_eherkenning_zaken_with_rsin = True
            group.save()

        self.eherkenning_user.rsin = ""
        self.eherkenning_user.save()

        m.reset_mock()

        self.client.force_login(user=self.eherkenning_user)
        response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

        self.assertListEqual(response.context["zaken"], [])
        for mock in self.mocks:
            # don't show internal zaken
            self.assertNotContains(response, mock.zaak_intern["omschrijving"])
            self.assertNotContains(response, mock.zaak_intern["identificatie"])

        for zaken_root in ("zaken.nl", "andere-zaken.nl"):
            # check zaken request query parameters
            list_zaken_req = [
                req
                for req in m.request_history
                if req.hostname == zaken_root and req.path == "/api/v1/zaken"
            ]
            self.assertEqual(len(list_zaken_req), 0)

    def test_list_zaken_for_initiator_only(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        self.config.limit_user_visible_cases_to_role = ZaakBetrokkeneRol.initiator
        self.config.save()

        # Added for https://taiga.maykinmedia.nl/project/open-inwoner/task/1904
        # In eSuite it is possible to reuse a StatusType for multiple ZaakTypen, which
        # led to errors when retrieving the ZaakTypeStatusTypeConfig. This duplicate
        # config is added to verify that that issue was solved
        for mock in self.mocks:
            ZaakTypeStatusTypeConfigFactory.create(
                statustype_url=mock.status_type_initial["url"],
                status_indicator=StatusIndicators.warning,
                status_indicator_text="U moet documenten toevoegen",
                description="Lorem ipsum dolor sit amet",
                call_to_action_url="https://example.com",
                call_to_action_text="duplicate",
            )

        self.client.force_login(user=self.user)
        response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

        expected_zaken = []
        for i, mock in enumerate(self.mocks):
            expected_zaken.extend(
                [
                    {
                        "uuid": mock.zaak1["uuid"],
                        "start_date": datetime.date.fromisoformat(
                            mock.zaak1["startdatum"]
                        ),
                        "end_date": None,
                        "identification": mock.zaak1["identificatie"],
                        "description": mock.zaaktype["omschrijving"],
                        "current_status": mock.status_type_initial["omschrijving"],
                        "result": "",
                        "zaaktype_config": mock.zaaktype_config1,
                        "statustype_config": mock.zt_statustype_config1,
                        "type_aanvraag": TypeAanvraag.ZAAK.value,
                        "api_group": self.api_groups[i],
                    }
                ]
            )

        self.assertListEqual(response.context["zaken"], expected_zaken)

        # check zaken request query parameters
        for zaken_root in ("zaken.nl", "andere-zaken.nl"):
            list_zaken_req = [
                req
                for req in m.request_history
                if req.hostname == zaken_root and req.path == "/api/v1/zaken"
            ][0]
            self.assertEqual(
                list_zaken_req.qs,
                {
                    "rol__betrokkeneidentificatie__natuurlijkpersoon__inpbsn": [
                        self.user.bsn
                    ],
                    "maximalevertrouwelijkheidaanduiding": [
                        VertrouwelijkheidsAanduidingen.beperkt_openbaar
                    ],
                    "rol__omschrijvinggeneriek": [ZaakBetrokkeneRol.initiator],
                },
            )

    def test_format_zaak_identificatie(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        config = OpenZaakConfig.get_solo()
        self.client.force_login(user=self.user)

        with self.subTest("formatting enabled"):
            config.reformat_esuite_zaak_identificatie = True
            config.save()

            response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

            for mock in self.mocks:
                for e_suite_case in (
                    zaak
                    for zaak in response.context["zaken"]
                    if zaak["uuid"] == mock.zaak2["uuid"]
                ):
                    self.assertEqual(e_suite_case["identification"], "6639-2022")

        with self.subTest("formatting disabled"):
            config.reformat_esuite_zaak_identificatie = False
            config.save()

            response = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

            for mock in self.mocks:
                for e_suite_case in (
                    zaak
                    for zaak in response.context["zaken"]
                    if zaak["uuid"] == mock.zaak2["uuid"]
                ):
                    self.assertEqual(
                        e_suite_case["identification"], "0014ESUITE66392022"
                    )

    def test_reformat_esuite_zaak_identificatie(self, m):
        tests = [
            ("0014ESUITE66392022", "6639-2022"),
            ("4321ESUITE00011991", "0001-1991"),
            ("4321ESUITE123456781991", "12345678-1991"),
            ("12345678", "12345678"),
            ("aaaaaa1234", "aaaaaa1234"),
        ]

        for value, expected in tests:
            with self.subTest(value=value, expected=expected):
                actual = Zaak._reformat_esuite_zaak_identificatie(value)
                self.assertEqual(actual, expected)

    def test_list_zaken_logs_displayed_case_ids(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        self.client.force_login(user=self.user)
        self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

        # check access logs for displayed zaken
        logs = list(TimelineLog.objects.all())

        zaak_log = [
            l
            for l in logs
            for mock in self.mocks
            if mock.zaak1["identificatie"] in l.extra_data["message"]
        ]
        self.assertEqual(len(zaak_log), 2)
        self.assertTrue(all(l.user == self.user for l in zaak_log))
        self.assertTrue(all(l.content_object == self.user for l in zaak_log))

        zaak_log = [
            l
            for l in logs
            for mock in self.mocks
            if mock.zaak2["identificatie"] in l.extra_data["message"]
        ]
        self.assertEqual(len(zaak_log), 2)
        self.assertTrue(all(l.user == self.user for l in zaak_log))
        self.assertTrue(all(l.content_object == self.user for l in zaak_log))

        # no logs for internal, hence non-displayed zaken
        for log in logs:
            for mock in self.mocks:
                self.assertNotIn(
                    mock.zaak_intern["identificatie"], log.extra_data["message"]
                )

    @patch.object(InnerCaseListView, "paginate_by", 4)
    def test_list_zaken_paginated(self, m):
        """
        With paginate_by=4 and 8 total zaken (4 per api group), zaken from both
        groups are interleaved globally by startdatum (desc), with api_group index
        as tiebreaker. Page 1 gets the 4 newest, page 2 gets the 4 oldest.
        """
        for mock in self.mocks:
            mock._setUpMocks(m)

        self.client.force_login(user=self.user)
        response_1 = self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

        mock0, mock1 = self.mocks

        # Page 1: zaak2 (2022-01-12) and zaak1 (2022-01-02) from both groups
        expected_page1 = [
            {
                "uuid": self.mocks[0].zaak2["uuid"],
                "start_date": datetime.date.fromisoformat(
                    self.mocks[0].zaak2["startdatum"]
                ),
                "end_date": None,
                "identification": self.mocks[0].zaak2["identificatie"],
                "description": self.mocks[0].zaaktype["omschrijving"],
                "current_status": self.mocks[0].status_type_initial["omschrijving"],
                "result": "",
                "zaaktype_config": self.mocks[0].zaaktype_config1,
                "statustype_config": self.mocks[0].zt_statustype_config1,
                "type_aanvraag": TypeAanvraag.ZAAK.value,
                "api_group": self.api_groups[0],
            },
            {
                "uuid": mock1.zaak2["uuid"],
                "start_date": datetime.date.fromisoformat(mock1.zaak2["startdatum"]),
                "end_date": None,
                "identification": mock1.zaak2["identificatie"],
                "description": mock1.zaaktype["omschrijving"],
                "current_status": mock1.status_type_initial["omschrijving"],
                "result": "",
                "zaaktype_config": mock1.zaaktype_config1,
                "statustype_config": mock1.zt_statustype_config1,
                "type_aanvraag": TypeAanvraag.ZAAK.value,
                "api_group": self.api_groups[1],
            },
            {
                "uuid": self.mocks[0].zaak1["uuid"],
                "start_date": datetime.date.fromisoformat(
                    self.mocks[0].zaak1["startdatum"]
                ),
                "end_date": None,
                "identification": self.mocks[0].zaak1["identificatie"],
                "description": self.mocks[0].zaaktype["omschrijving"],
                "current_status": self.mocks[0].status_type_initial["omschrijving"],
                "result": "",
                "zaaktype_config": self.mocks[0].zaaktype_config1,
                "statustype_config": self.mocks[0].zt_statustype_config1,
                "type_aanvraag": TypeAanvraag.ZAAK.value,
                "api_group": self.api_groups[0],
            },
            {
                "uuid": mock1.zaak1["uuid"],
                "start_date": datetime.date.fromisoformat(mock1.zaak1["startdatum"]),
                "end_date": None,
                "identification": mock1.zaak1["identificatie"],
                "description": mock1.zaaktype["omschrijving"],
                "current_status": mock1.status_type_initial["omschrijving"],
                "result": "",
                "zaaktype_config": mock1.zaaktype_config1,
                "statustype_config": mock1.zt_statustype_config1,
                "type_aanvraag": TypeAanvraag.ZAAK.value,
                "api_group": self.api_groups[1],
            },
        ]

        self.assertListEqual(response_1.context.get("zaken"), expected_page1)
        self.assertContains(response_1, "?page=2")

        # Page 2: zaak3 (2021-07-26) and zaak_result (2020-01-01) from both groups
        next_page = f"{self.inner_url}?page=2"
        response_2 = self.client.get(next_page, HTTP_HX_REQUEST="true")

        expected_page2 = [
            {
                "uuid": mock0.zaak3["uuid"],
                "start_date": datetime.date.fromisoformat(mock0.zaak3["startdatum"]),
                "end_date": datetime.date.fromisoformat(mock0.zaak3["einddatum"]),
                "identification": mock0.zaak3["identificatie"],
                "description": mock0.zaaktype["omschrijving"],
                "current_status": mock0.status_type_finish["statustekst"],
                "result": mock0.resultaat_type["omschrijving"],
                "zaaktype_config": mock0.zaaktype_config1,
                "statustype_config": None,
                "type_aanvraag": TypeAanvraag.ZAAK.value,
                "api_group": self.api_groups[0],
            },
            {
                "uuid": mock1.zaak3["uuid"],
                "start_date": datetime.date.fromisoformat(mock1.zaak3["startdatum"]),
                "end_date": datetime.date.fromisoformat(mock1.zaak3["einddatum"]),
                "identification": mock1.zaak3["identificatie"],
                "description": mock1.zaaktype["omschrijving"],
                "current_status": mock1.status_type_finish["statustekst"],
                "result": mock1.resultaat_type["omschrijving"],
                "zaaktype_config": mock1.zaaktype_config1,
                "statustype_config": None,
                "type_aanvraag": TypeAanvraag.ZAAK.value,
                "api_group": self.api_groups[1],
            },
            {
                "uuid": mock0.zaak_result["uuid"],
                "start_date": datetime.date.fromisoformat(
                    mock0.zaak_result["startdatum"]
                ),
                "end_date": datetime.date(2022, 1, 13),
                "identification": mock0.zaak_result["identificatie"],
                "description": mock0.zaaktype["omschrijving"],
                "current_status": mock0.status_type_initial["omschrijving"],
                "result": mock0.resultaat_type["omschrijving"],
                "zaaktype_config": mock0.zaaktype_config1,
                "statustype_config": mock0.zt_statustype_config1,
                "type_aanvraag": TypeAanvraag.ZAAK.value,
                "api_group": self.api_groups[0],
            },
            {
                "uuid": mock1.zaak_result["uuid"],
                "start_date": datetime.date.fromisoformat(
                    mock1.zaak_result["startdatum"]
                ),
                "end_date": datetime.date(2022, 1, 13),
                "identification": mock1.zaak_result["identificatie"],
                "description": mock1.zaaktype["omschrijving"],
                "current_status": mock1.status_type_initial["omschrijving"],
                "result": mock1.resultaat_type["omschrijving"],
                "zaaktype_config": mock1.zaaktype_config1,
                "statustype_config": mock1.zt_statustype_config1,
                "type_aanvraag": TypeAanvraag.ZAAK.value,
                "api_group": self.api_groups[1],
            },
        ]

        self.assertListEqual(response_2.context.get("zaken"), expected_page2)
        self.assertContains(response_2, "?page=1")

    @patch.object(InnerCaseListView, "paginate_by", 4)
    def test_list_zaken_paginated_logs_displayed_case_ids(self, m):
        for mock in self.mocks:
            mock._setUpMocks(m)

        self.client.force_login(user=self.user)

        with self.subTest("page 1"):
            url = self.inner_url + "?page=1"
            response = self.client.get(url, HTTP_HX_REQUEST="true")

            expected_uuids = [
                self.mocks[0].zaak2["uuid"],
                self.mocks[1].zaak2["uuid"],
                self.mocks[0].zaak1["uuid"],
                self.mocks[1].zaak1["uuid"],
            ]
            self.assertListEqual(
                [c["uuid"] for c in response.context.get("zaken")], expected_uuids
            )

            expected_identifications = [
                self.mocks[0].zaak2["identificatie"],
                self.mocks[1].zaak2["identificatie"],
                self.mocks[0].zaak1["identificatie"],
                self.mocks[1].zaak1["identificatie"],
            ]
            self.assertTimelineLog(
                f"Zaken bekeken: {', '.join(expected_identifications)}"
            )

            TimelineLog.objects.all().delete()

        # Page 2: zaak3 (2021-07-26) and zaak_result (2020-01-01) from both groups, interleaved
        with self.subTest("page 2"):
            url = self.inner_url + "?page=2"
            response = self.client.get(url, HTTP_HX_REQUEST="true")

            expected_uuids = [
                self.mocks[0].zaak3["uuid"],
                self.mocks[1].zaak3["uuid"],
                self.mocks[0].zaak_result["uuid"],
                self.mocks[1].zaak_result["uuid"],
            ]
            self.assertListEqual(
                [c["uuid"] for c in response.context.get("zaken")], expected_uuids
            )

            expected_identifications = [
                self.mocks[0].zaak3["identificatie"],
                self.mocks[1].zaak3["identificatie"],
                self.mocks[0].zaak_result["identificatie"],
                self.mocks[1].zaak_result["identificatie"],
            ]
            self.assertTimelineLog(
                f"Zaken bekeken: {', '.join(expected_identifications)}"
            )

            TimelineLog.objects.all().delete()


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class FormulierTest(TransactionWebTest):
    inner_url = reverse_lazy("cases:cases_content")

    def setUp(self):
        ZGWApiGroupConfigFactory(
            zrc_service__api_root=ZAKEN_ROOT,
            form_service__api_root=FORMS_ROOT,
            fetch_eherkenning_zaken_with_rsin=False,
        )
        ZGWApiGroupConfigFactory(
            zrc_service__api_root=ANOTHER_ZAKEN_ROOT,
            form_service__api_root=ANOTHER_FORMS_ROOT,
            fetch_eherkenning_zaken_with_rsin=False,
        )

    @requests_mock.Mocker()
    def test_get_formulieren_by_bsn(self, m):
        digid_user = UserFactory(
            login_type=LoginTypeChoices.digid, bsn="900222086", email="john@smith.nl"
        )
        data = ESuiteSubmissionData(
            zaken_root=ZAKEN_ROOT, forms_root=FORMS_ROOT, user=digid_user
        ).install_digid_mocks(m)
        data_alt = ESuiteSubmissionData(
            zaken_root=ANOTHER_ZAKEN_ROOT,
            forms_root=ANOTHER_FORMS_ROOT,
            user=digid_user,
        ).install_digid_mocks(m)

        response = self.app.get(
            self.inner_url, user=digid_user, headers={"HX-Request": "true"}
        )

        zaken = response.context["zaken"]

        self.assertEqual(len(zaken), 3)

        # submission zaken are sorted in reverse by `last modified`
        self.assertEqual(zaken[0]["url"], data_alt.submission_3["url"])
        self.assertEqual(zaken[0]["uuid"], data_alt.submission_3["uuid"])
        self.assertEqual(zaken[0]["naam"], data_alt.submission_3["naam"])
        self.assertEqual(zaken[0]["vervolg_link"], data_alt.submission_3["vervolgLink"])
        self.assertEqual(
            zaken[0]["datum_laatste_wijziging"].strftime("%Y-%m-%dT%H:%M:%S.%f%z"),
            data_alt.submission_3["datumLaatsteWijziging"],
        )
        # Verify case_type is "Formulier"
        self.assertEqual(zaken[0]["type_aanvraag"], "Formulier")

        self.assertEqual(zaken[1]["url"], data.submission_2["url"])
        self.assertEqual(zaken[1]["uuid"], data.submission_2["uuid"])
        self.assertEqual(zaken[1]["naam"], data.submission_2["naam"])
        self.assertEqual(zaken[1]["vervolg_link"], data.submission_2["vervolgLink"])
        self.assertEqual(
            zaken[1]["datum_laatste_wijziging"].strftime("%Y-%m-%dT%H:%M:%S.%f%z"),
            data.submission_2["datumLaatsteWijziging"],
        )
        # Verify case_type
        self.assertEqual(zaken[1]["type_aanvraag"], "Formulier")

        # Verify the HTML contains the formulier-specific text
        self.assertIn("Formulier afronden", response.text)
        self.assertIn("Nog niet afgerond formulier", response.text)

    @requests_mock.Mocker()
    @patch("open_inwoner.kvk.middleware.KvKLoginMiddleware.requires_redirect")
    def test_get_formulieren_by_kvk(self, m, mock_kvk_redirect):
        mock_kvk_redirect.return_value = False

        user = UserFactory(login_type=LoginTypeChoices.eherkenning, kvk="68750110")
        data = ESuiteSubmissionData(
            zaken_root=ZAKEN_ROOT, forms_root=FORMS_ROOT, user=user
        ).install_eherkenning_mocks(m)
        data_alt = ESuiteSubmissionData(
            zaken_root=ANOTHER_ZAKEN_ROOT, forms_root=ANOTHER_FORMS_ROOT, user=user
        ).install_eherkenning_mocks(m)

        response = self.app.get(
            self.inner_url, user=user, headers={"HX-Request": "true"}
        )

        zaken = response.context["zaken"]

        self.assertEqual(len(zaken), 3)

        # submission zaken are sorted in reverse by `last modified`
        self.assertEqual(zaken[0]["url"], data_alt.submission_3["url"])
        self.assertEqual(zaken[0]["uuid"], data_alt.submission_3["uuid"])
        self.assertEqual(zaken[0]["naam"], data_alt.submission_3["naam"])
        self.assertEqual(zaken[0]["vervolg_link"], data_alt.submission_3["vervolgLink"])
        self.assertEqual(
            zaken[0]["datum_laatste_wijziging"].strftime("%Y-%m-%dT%H:%M:%S.%f%z"),
            data_alt.submission_3["datumLaatsteWijziging"],
        )

        self.assertEqual(zaken[1]["url"], data.submission_2["url"])
        self.assertEqual(zaken[1]["uuid"], data.submission_2["uuid"])
        self.assertEqual(zaken[1]["naam"], data.submission_2["naam"])
        self.assertEqual(zaken[1]["vervolg_link"], data.submission_2["vervolgLink"])
        self.assertEqual(
            zaken[1]["datum_laatste_wijziging"].strftime("%Y-%m-%dT%H:%M:%S.%f%z"),
            data.submission_2["datumLaatsteWijziging"],
        )


@requests_mock.Mocker()
@override_settings(
    ROOT_URLCONF="open_inwoner.cms.tests.urls",
    MIDDLEWARE=PATCHED_MIDDLEWARE,
)
class CaseListSearchAccessTest(ClearCachesMixin, TransactionTestCase):
    """
    Searching on an exact zaaknummer must not disclose a zaak the user has no
    (sufficient) rol on.

    Regression tests for the metadata leak found during triage of #2659: the search
    box on the case list relied entirely on the API-level `rol__omschrijvingGeneriek`
    filter, which eSuite is known to ignore.
    """

    inner_url = reverse_lazy("cases:cases_content")
    maxDiff = None

    def setUp(self):
        super().setUp()

        self.user = UserFactory(
            login_type=LoginTypeChoices.digid, bsn="900222086", email="john@smith.nl"
        )

        self.config = OpenZaakConfig.get_solo()
        self.config.zaak_max_confidentiality = (
            VertrouwelijkheidsAanduidingen.beperkt_openbaar
        )
        self.config.limit_user_visible_cases_to_role = ZaakBetrokkeneRol.initiator
        self.config.save()

        self.api_group = ZGWApiGroupConfigFactory(
            zrc_service__api_root=ZAKEN_ROOT,
            ztc_service__api_root=CATALOGI_ROOT,
            form_service=None,
            fetch_eherkenning_zaken_with_rsin=False,
        )
        self.mocks = CaseListMocks(
            zaken_root=ZAKEN_ROOT,
            catalogi_root=CATALOGI_ROOT,
            user=self.user,
            eherkenning_user=eHerkenningUserFactory.create(
                kvk="12345678",
                rsin="123456789",
                login_type=LoginTypeChoices.eherkenning,
            ),
            eherkenning_user_vestiging=None,
        )
        self.zaak = self.mocks.zaak1
        self.search_term = self.zaak["identificatie"]

    def _mock_search(self, m):
        params = {
            "rol__betrokkeneIdentificatie__natuurlijkPersoon__inpBsn": self.user.bsn,
            "maximaleVertrouwelijkheidaanduiding": (
                VertrouwelijkheidsAanduidingen.beperkt_openbaar
            ),
            "identificatie": self.search_term,
        }
        if self.config.limit_user_visible_cases_to_role:
            params["rol__omschrijvingGeneriek"] = (
                self.config.limit_user_visible_cases_to_role
            )

        m.get(
            furl(f"{ZAKEN_ROOT}zaken").add(params).url,
            json=paginated_response([self.zaak]),
        )
        for resource in [
            self.mocks.zaaktype,
            self.mocks.status_type_initial,
            self.mocks.status_type_finish,
            self.mocks.status1,
        ]:
            m.get(resource["url"], json=resource)

    def _mock_rollen(self, m, omschrijving_generiek: str | None):
        rollen = []
        if omschrijving_generiek is not None:
            rollen.append(
                generate_oas_component_cached(
                    "zrc",
                    "schemas/Rol",
                    url=f"{ZAKEN_ROOT}rollen/bbbbbbbb-0000-4000-8000-000000000001",
                    zaak=self.zaak["url"],
                    omschrijvingGeneriek=omschrijving_generiek,
                    betrokkeneType=RolTypes.natuurlijk_persoon,
                    betrokkeneIdentificatie={"inpBsn": self.user.bsn},
                )
            )
        m.get(
            f"{ZAKEN_ROOT}rollen?zaak={self.zaak['url']}",
            json=paginated_response(rollen),
        )

    def _search(self):
        self.client.force_login(user=self.user)
        return self.client.get(
            f"{self.inner_url}?search={self.search_term}", HTTP_HX_REQUEST="true"
        )

    def test_search_shows_zaak_when_user_has_matching_rol(self, m):
        self._mock_search(m)
        self._mock_rollen(m, RolOmschrijving.initiator)

        response = self._search()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["zaken"]), 1)
        self.assertEqual(
            response.context["zaken"][0]["identification"], self.search_term
        )

    def test_search_hides_zaak_when_rol_does_not_match_limit(self, m):
        """The reported leak: metadata must not be rendered for a non-initiator."""
        self._mock_search(m)
        self._mock_rollen(m, RolOmschrijving.belanghebbende)

        response = self._search()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["zaken"], [])
        # note the identificatie itself is echoed back in the search input, so we
        # assert on the metadata that would only appear via a rendered result
        self.assertNotContains(response, self.zaak["omschrijving"])

    def test_search_hides_zaak_when_user_has_no_rol(self, m):
        self._mock_search(m)
        self._mock_rollen(m, None)

        response = self._search()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["zaken"], [])
        self.assertNotContains(response, self.zaak["omschrijving"])

    def test_search_hides_zaak_when_rollen_fetch_fails(self, m):
        """Fail closed, and do so inside search_zaken rather than erroring the page."""
        self._mock_search(m)
        m.get(f"{ZAKEN_ROOT}rollen?zaak={self.zaak['url']}", status_code=500)

        response = self._search()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["zaken"], [])
        self.assertNotContains(response, self.zaak["omschrijving"])
        # the view swallows unhandled errors into `fetch_error`, so its absence
        # proves the failure was handled inside `search_zaken`
        self.assertFalse(response.context.get("fetch_error", False))


@requests_mock.Mocker()
@override_settings(
    ROOT_URLCONF="open_inwoner.cms.tests.urls",
    MIDDLEWARE=PATCHED_MIDDLEWARE,
)
class CaseListVisibleFromDateTest(ClearCachesMixin, TransactionTestCase):
    """
    A zaaktype may configure a date before which its zaken are hidden from users.

    Filtering happens server-side in `_is_zaak_visible`, so older zaken are absent
    from the case list rather than merely hidden in the template.
    """

    inner_url = reverse_lazy("cases:cases_content")
    maxDiff = None

    def setUp(self):
        super().setUp()

        self.user = UserFactory(
            login_type=LoginTypeChoices.digid, bsn="900222086", email="john@smith.nl"
        )

        self.config = OpenZaakConfig.get_solo()
        self.config.zaak_max_confidentiality = (
            VertrouwelijkheidsAanduidingen.beperkt_openbaar
        )
        self.config.save()

        self.api_group = ZGWApiGroupConfigFactory(
            zrc_service__api_root=ZAKEN_ROOT,
            ztc_service__api_root=CATALOGI_ROOT,
            form_service=None,
            fetch_eherkenning_zaken_with_rsin=False,
        )
        self.mocks = CaseListMocks(
            zaken_root=ZAKEN_ROOT,
            catalogi_root=CATALOGI_ROOT,
            user=self.user,
            eherkenning_user=eHerkenningUserFactory.create(
                kvk="12345678",
                rsin="123456789",
                login_type=LoginTypeChoices.eherkenning,
            ),
            eherkenning_user_vestiging=eHerkenningVestigingUserFactory.create(
                kvk="12345678",
                rsin="123456789",
                vestiging="987654321",
                login_type=LoginTypeChoices.eherkenning,
            ),
        )

    def _get_case_list(self, m):
        self.mocks._setUpMocks(m)
        self.client.force_login(user=self.user)
        return self.client.get(self.inner_url, HTTP_HX_REQUEST="true")

    @staticmethod
    def _identifications(response) -> set[str]:
        return {zaak["identification"] for zaak in response.context["zaken"]}

    def test_all_zaken_shown_when_no_date_configured(self, m):
        """Scenario 1: without a date the existing behaviour is unchanged."""
        self.assertIsNone(self.mocks.zaaktype_config1.zaken_visible_from)

        response = self._get_case_list(m)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self._identifications(response),
            {
                self.mocks.zaak1["identificatie"],
                self.mocks.zaak2["identificatie"],
                self.mocks.zaak3["identificatie"],
                self.mocks.zaak_result["identificatie"],
            },
        )

    def test_only_zaken_on_or_after_configured_date_are_shown(self, m):
        """Scenarios 2 and 3: the date splits the same set of zaken."""
        # zaak1=2022-01-02 and zaak2=2022-01-12 are on or after the date,
        # zaak3=2021-07-26 and zaak_result=2020-01-01 precede it
        self.mocks.zaaktype_config1.zaken_visible_from = datetime.date(2022, 1, 2)
        self.mocks.zaaktype_config1.save()

        response = self._get_case_list(m)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self._identifications(response),
            {
                self.mocks.zaak1["identificatie"],
                self.mocks.zaak2["identificatie"],
            },
        )
        self.assertNotContains(response, self.mocks.zaak3["omschrijving"])
        self.assertNotContains(response, self.mocks.zaak_result["omschrijving"])

    def test_no_zaken_shown_when_date_is_after_all_zaken(self, m):
        self.mocks.zaaktype_config1.zaken_visible_from = datetime.date(2030, 1, 1)
        self.mocks.zaaktype_config1.save()

        response = self._get_case_list(m)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["zaken"], [])
