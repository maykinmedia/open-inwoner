import gzip
from contextlib import contextmanager
from datetime import date
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.test.utils import override_settings
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

import requests
import requests_mock
from django_webtest import TransactionWebTest
from privates.test import temp_private_root
from structlog.testing import capture_logs
from timeline_logger.models import TimelineLog
from zgw_consumers.api_models.constants import (
    RolOmschrijving,
    RolTypes,
    VertrouwelijkheidsAanduidingen,
)
from zgw_consumers.constants import AuthTypes

from open_inwoner.accounts.choices import LoginTypeChoices
from open_inwoner.accounts.tests.factories import (
    DigidUserFactory,
    UserFactory,
    eHerkenningUserFactory,
)
from open_inwoner.cms.cases.metrics import case_document_download_refusals
from open_inwoner.components.file_item import FileItem
from open_inwoner.openzaak.clients import build_documenten_clients, build_zaken_clients
from open_inwoner.openzaak.exceptions import ZgwAPIClientError, ZgwAPIServerError
from open_inwoner.openzaak.models import OpenZaakConfig
from open_inwoner.utils.test import ClearCachesMixin, paginated_response

from .factories import (
    CertificateFactory,
    ZaakTypeConfigFactory,
    ZaakTypeInformatieObjectTypeConfigFactory,
    ZGWApiGroupConfigFactory,
)
from .helpers import generate_oas_component_cached
from .shared import (
    ANOTHER_CATALOGI_ROOT,
    ANOTHER_DOCUMENTEN_ROOT,
    ANOTHER_ZAKEN_ROOT,
    CATALOGI_ROOT,
    DOCUMENTEN_ROOT,
    ZAKEN_ROOT,
)


def get_temporary_text_file():
    io = BytesIO(b"some content")
    text_file = InMemoryUploadedFile(
        io, None, "foo.txt", "plain/text", len(io.getvalue()), None
    )
    text_file.seek(0)
    return text_file


@contextmanager
def capture_download_logs():
    # capture_logs() also picks up unrelated logs, e.g. the request logs
    download_logs = []
    with capture_logs() as logs:
        yield download_logs
    download_logs.extend(
        log for log in logs if log["event"].startswith("case_download_document_")
    )


@temp_private_root()
@requests_mock.Mocker()
@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class TestDocumentDownloadUpload(ClearCachesMixin, TransactionWebTest):
    def setUp(self):
        super().setUp()

        self.user = UserFactory(
            login_type=LoginTypeChoices.digid, bsn="900222086", email="johm@smith.nl"
        )
        self.api_group = ZGWApiGroupConfigFactory(
            ztc_service__api_root=CATALOGI_ROOT,
            zrc_service__api_root=ZAKEN_ROOT,
            drc_service__api_root=DOCUMENTEN_ROOT,
            form_service=None,
        )
        self.api_group_alt = ZGWApiGroupConfigFactory(
            ztc_service__api_root=ANOTHER_CATALOGI_ROOT,
            zrc_service__api_root=ANOTHER_ZAKEN_ROOT,
            drc_service__api_root=ANOTHER_DOCUMENTEN_ROOT,
            form_service=None,
        )
        (self.zaken_client, self.other_zaken_client) = build_zaken_clients()

        self.config = OpenZaakConfig.get_solo()
        self.config.document_max_confidentiality = (
            VertrouwelijkheidsAanduidingen.beperkt_openbaar
        )
        self.config.zaak_max_confidentiality = (
            VertrouwelijkheidsAanduidingen.beperkt_openbaar
        )
        self.config.save()

        self.zaak = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            uuid="d8bbdeb7-770f-4ca9-b1ea-77b4730bf67d",
            url=f"{ZAKEN_ROOT}zaken/d8bbdeb7-770f-4ca9-b1ea-77b4730bf67d",
            zaaktype=f"{CATALOGI_ROOT}zaaktypen/0caa29cb-0167-426f-8dc1-88bebd7c8804",
            identificatie="ZAAK-2022-0000000024",
            omschrijving="Zaak naar aanleiding van ingezonden formulier",
            startdatum="2022-01-02",
            einddatum=None,
            status=f"{ZAKEN_ROOT}statussen/3da89990-c7fc-476a-ad13-c9023450083c",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
            bronorganisatie="123456782",
        )
        self.zaaktype = generate_oas_component_cached(
            "ztc",
            "schemas/ZaakType",
            url=self.zaak["zaaktype"],
            uuid="0caa29cb-0167-426f-8dc1-88bebd7c8804",
            omschrijving="Coffee zaaktype",
            catalogus=f"{CATALOGI_ROOT}catalogussen/1b643db-81bb-d71bd5a2317a",
            # openbaar and extern
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
            indicatieInternOfExtern="extern",
        )
        self.zaak_informatie_object = generate_oas_component_cached(
            "zrc",
            "schemas/ZaakInformatieObject",
            url=f"{ZAKEN_ROOT}zaakinformatieobjecten/e55153aa-ad2c-4a07-ae75-15add57d6",
            informatieobject=f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/014c38fe-b010-4412-881c-3000032fb812",
            zaak=self.zaak["url"],
            aardRelatieWeergave="some content",
            titel="",
            beschrijving="",
            registratiedatum="2021-01-12",
        )
        self.user_role = generate_oas_component_cached(
            "zrc",
            "schemas/Rol",
            url=f"{ZAKEN_ROOT}rollen/f33153aa-ad2c-4a07-ae75-15add5891",
            omschrijvingGeneriek=RolOmschrijving.initiator,
            betrokkeneType=RolTypes.natuurlijk_persoon,
            betrokkeneIdentificatie={
                "inpBsn": "900222086",
                "voornamen": "Foo Bar",
                "voorvoegselGeslachtsnaam": "van der",
                "geslachtsnaam": "Bazz",
            },
        )
        self.not_our_user_role = generate_oas_component_cached(
            "zrc",
            "schemas/Rol",
            url=f"{ZAKEN_ROOT}rollen/aa353aa-ad2c-4a07-ae75-15add5822",
            omschrijvingGeneriek=RolOmschrijving.behandelaar,
            betrokkeneType=RolTypes.natuurlijk_persoon,
            betrokkeneIdentificatie={
                "inpBsn": "123456789",
                "voornamen": "Somebody",
                "geslachtsnaam": "Else",
            },
        )
        self.informatie_object_content = b"my document content"
        self.informatie_object = generate_oas_component_cached(
            "drc",
            "schemas/EnkelvoudigInformatieObject",
            uuid="014c38fe-b010-4412-881c-3000032fb812",
            url=self.zaak_informatie_object["informatieobject"],
            inhoud=f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/014c38fe-b010-4412-881c-3000032fb812/download",
            informatieobjecttype=f"{CATALOGI_ROOT}informatieobjecttype/014c38fe-b010-4412-881c-3000032fb321",
            status="definitief",
            indicatieGebruiksrecht=False,
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
            formaat="text/plain",
            bestandsnaam="my_document.txt",
            bestandsomvang=len(self.informatie_object_content),
            bronorganisatie="1233456782",
            creatiedatum=date.today().strftime("%Y-%m-%d"),
            titel="",
            auteur="Open Inwoner Platform",
        )
        self.informatie_object_file = FileItem(
            name="",
            extension="txt",
            size=len(self.informatie_object_content),
            url=reverse(
                "cases:document_download",
                kwargs={
                    "object_id": self.zaak["uuid"],
                    "info_id": self.informatie_object["uuid"],
                    "api_group_id": self.api_group.id,
                },
            ),
            is_image=False,
        )

        #
        # additional mocks for testing different backends
        #
        self.zaak_alt = generate_oas_component_cached(
            "zrc",
            "schemas/Zaak",
            uuid="d8bbdeb7-770f-4ca9-b1ea-77b4730bf67d",
            url=f"{ANOTHER_ZAKEN_ROOT}zaken/d8bbdeb7-770f-4ca9-b1ea-77b4730bf67d",
            zaaktype=f"{ANOTHER_CATALOGI_ROOT}zaaktypen/0caa29cb-0167-426f-8dc1-88bebd7c8804",
            identificatie="ZAAK-2022-0000000024",
            omschrijving="Zaak naar aanleiding van ingezonden formulier",
            startdatum="2022-01-02",
            einddatum=None,
            status=f"{ANOTHER_ZAKEN_ROOT}statussen/3da89990-c7fc-476a-ad13-c9023450083c",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
            bronorganisatie="123456782",
        )
        self.zaaktype_alt = generate_oas_component_cached(
            "ztc",
            "schemas/ZaakType",
            url=self.zaak_alt["zaaktype"],
            uuid="0caa29cb-0167-426f-8dc1-88bebd7c8804",
            omschrijving="Coffee zaaktype",
            catalogus=f"{ANOTHER_CATALOGI_ROOT}catalogussen/1b643db-81bb-d71bd5a2317a",
            # openbaar and extern
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
            indicatieInternOfExtern="extern",
        )
        self.zaak_informatie_object_alt = generate_oas_component_cached(
            "zrc",
            "schemas/ZaakInformatieObject",
            url=f"{ANOTHER_ZAKEN_ROOT}zaakinformatieobjecten/e55153aa-ad2c-4a07-ae75-15add57d6",
            informatieobject=f"{ANOTHER_DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/90ce7081-9ae6-429a-b42f-61f90c19003f",
            zaak=self.zaak["url"],
            aardRelatieWeergave="some content",
            titel="",
            beschrijving="",
            registratiedatum="2021-01-12",
        )
        self.user_role_alt = generate_oas_component_cached(
            "zrc",
            "schemas/Rol",
            url=f"{ANOTHER_ZAKEN_ROOT}rollen/f33153aa-ad2c-4a07-ae75-15add5891",
            omschrijvingGeneriek=RolOmschrijving.initiator,
            betrokkeneType=RolTypes.natuurlijk_persoon,
            betrokkeneIdentificatie={
                "inpBsn": "900222086",
                "voornamen": "Foo Bar",
                "voorvoegselGeslachtsnaam": "van der",
                "geslachtsnaam": "Bazz",
            },
        )
        self.informatie_object_content_alt = b"my alternative document content"
        self.informatie_object_alt = generate_oas_component_cached(
            "drc",
            "schemas/EnkelvoudigInformatieObject",
            uuid="90ce7081-9ae6-429a-b42f-61f90c19003f",
            url=self.zaak_informatie_object_alt["informatieobject"],
            inhoud=f"{ANOTHER_DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/90ce7081-9ae6-429a-b42f-61f90c19003f/download",
            informatieobjecttype=f"{ANOTHER_CATALOGI_ROOT}informatieobjecttype/014c38fe-b010-4412-881c-3000032fb321",
            status="definitief",
            indicatieGebruiksrecht=False,
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
            formaat="text/plain",
            bestandsnaam="my_alt_document.txt",
            bestandsomvang=len(self.informatie_object_content_alt),
            bronorganisatie="1233456782",
            creatiedatum=date.today().strftime("%Y-%m-%d"),
            titel="",
            auteur="Open Inwoner Platform",
        )
        self.informatie_object_file_alt = FileItem(
            name="",
            extension="txt",
            size=len(self.informatie_object_content_alt),
            url=reverse(
                "cases:document_download",
                kwargs={
                    "object_id": self.zaak_alt["uuid"],
                    "info_id": self.informatie_object_alt["uuid"],
                    "api_group_id": self.api_group_alt.id,
                },
            ),
            is_image=False,
        )
        self.zaak_informatie_object_alt = generate_oas_component_cached(
            "zrc",
            "schemas/ZaakInformatieObject",
            url=f"{ANOTHER_ZAKEN_ROOT}zaakinformatieobjecten/e55153aa-ad2c-4a07-ae75-15add57d6",
            informatieobject=f"{ANOTHER_DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/90ce7081-9ae6-429a-b42f-61f90c19003f",
            zaak=self.zaak_alt["url"],
            aardRelatieWeergave="some content",
            titel="",
            beschrijving="",
            registratiedatum="2021-01-12",
        )

    def _setUpAccessMocks(self, m):
        # the minimal mocks needed to be able to access the information object
        m.get(self.zaak["url"], json=self.zaak)
        m.get(
            f"{ZAKEN_ROOT}rollen?zaak={self.zaak['url']}",
            json=paginated_response([self.user_role, self.not_our_user_role]),
        )
        m.get(self.zaaktype["url"], json=self.zaaktype)
        m.get(
            f"{ZAKEN_ROOT}zaakinformatieobjecten?zaak={self.zaak['url']}&informatieobject={self.informatie_object['url']}",
            # note the real API doesn't return a paginated_response here
            json=[self.zaak_informatie_object],
        )

    def _setUpMocks(self, m):
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], json=self.informatie_object)
        m.get(self.informatie_object["inhoud"], content=self.informatie_object_content)
        m.post(
            f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten",
            status_code=201,
            json=self.informatie_object,
        )
        m.get(
            f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten",
            status_code=201,
            json=self.informatie_object,
        )
        m.post(
            f"{ZAKEN_ROOT}zaakinformatieobjecten",
            status_code=201,
            json=self.zaak_informatie_object,
        )

    def _setUpAdditionalMocks(self, m):
        # access mocks
        m.get(self.zaak_alt["url"], json=self.zaak_alt)
        m.get(
            f"{ANOTHER_ZAKEN_ROOT}rollen?zaak={self.zaak_alt['url']}",
            json=paginated_response([self.user_role_alt]),
        )
        m.get(self.zaaktype_alt["url"], json=self.zaaktype_alt)

        m.get(
            f"{ANOTHER_ZAKEN_ROOT}zaakinformatieobjecten?zaak={self.zaak_alt['url']}"
            f"&informatieobject={self.informatie_object_alt['url']}",
            # note the real API doesn't return a paginated_response here
            json=[self.zaak_informatie_object_alt],
        )

        #
        m.get(self.informatie_object_alt["url"], json=self.informatie_object_alt)
        m.get(
            self.informatie_object_alt["inhoud"],
            content=self.informatie_object_content_alt,
        )
        m.post(
            f"{ANOTHER_DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten",
            status_code=201,
            json=self.informatie_object_alt,
        )
        m.post(
            f"{ANOTHER_ZAKEN_ROOT}zaakinformatieobjecten",
            status_code=201,
            json=self.zaak_informatie_object_alt,
        )

    def test_document_content_is_retrieved_when_user_logged_in_via_digid(self, m):
        self._setUpMocks(m)
        url = reverse(
            "cases:document_download",
            kwargs={
                "object_id": self.zaak["uuid"],
                "info_id": self.informatie_object["uuid"],
                "api_group_id": self.api_group.id,
            },
        )
        response = self.app.get(url, user=self.user)

        self.assertEqual(response.body, self.informatie_object_content)
        self.assertIn("Content-Disposition", response.headers)
        self.assertEqual(
            response.headers["Content-Disposition"],
            'attachment; filename="my_document.txt"',
        )
        self.assertIn("Content-Type", response.headers)
        self.assertEqual(response.headers["Content-Type"], "text/plain")
        self.assertIn("Content-Length", response.headers)
        self.assertEqual(
            response.headers["Content-Length"], str(len(self.informatie_object_content))
        )

    def test_document_download_falls_back_to_octet_stream_for_invalid_format(self, m):
        url = reverse(
            "cases:document_download",
            kwargs={
                "object_id": self.zaak["uuid"],
                "info_id": self.informatie_object["uuid"],
                "api_group_id": self.api_group.id,
            },
        )
        for formaat, expected_content_type in (
            ("text/plain; charset=utf-8", "text/plain; charset=utf-8"),
            ("", "application/octet-stream"),
            ("txt", "application/octet-stream"),
            ("Platte tekst", "application/octet-stream"),
            ("text/plain\r\nX-Injected: 1", "application/octet-stream"),
            ("text/plain\n; x", "application/octet-stream"),
            ("text/plain; a\rX-Injected: 1", "application/octet-stream"),
            ("text/plain; naam=€", "application/octet-stream"),
            ("text/plain; a=\x00", "application/octet-stream"),
            (" application/pdf ", "application/pdf"),
            ("APPLICATION/PDF", "APPLICATION/PDF"),
        ):
            with self.subTest(formaat=formaat):
                # the informatieobject is cached between requests
                self.clear_caches()
                self.informatie_object["formaat"] = formaat
                self._setUpMocks(m)

                response = self.app.get(url, user=self.user)

                self.assertEqual(
                    response.headers["Content-Type"], expected_content_type
                )

    def test_document_download_escapes_filename_in_content_disposition(self, m):
        url = reverse(
            "cases:document_download",
            kwargs={
                "object_id": self.zaak["uuid"],
                "info_id": self.informatie_object["uuid"],
                "api_group_id": self.api_group.id,
            },
        )
        for bestandsnaam, expected_content_disposition in (
            ("my document.txt", 'attachment; filename="my document.txt"'),
            ('my "document".txt', 'attachment; filename="my \\"document\\".txt"'),
            # not latin-1: Django would MIME-encode the whole header value
            ("brief €.txt", "attachment; filename*=utf-8''brief%20%E2%82%AC.txt"),
            ("brief é.txt", "attachment; filename*=utf-8''brief%20%C3%A9.txt"),
            ("my\ndocument.txt", "attachment; filename*=utf-8''my%0Adocument.txt"),
            ("", "attachment"),
        ):
            with self.subTest(bestandsnaam=bestandsnaam):
                # the informatieobject is cached between requests
                self.clear_caches()
                self.informatie_object["bestandsnaam"] = bestandsnaam
                self._setUpMocks(m)

                response = self.app.get(url, user=self.user)

                self.assertEqual(
                    response.headers["Content-Disposition"],
                    expected_content_disposition,
                )

    def test_document_retrieval_logs_case_identification_and_file(self, m):
        self._setUpMocks(m)
        url = reverse(
            "cases:document_download",
            kwargs={
                "object_id": self.zaak["uuid"],
                "info_id": self.informatie_object["uuid"],
                "api_group_id": self.api_group.id,
            },
        )
        self.app.get(url, user=self.user)

        log = TimelineLog.objects.last()
        self.assertEqual(log.user, self.user)
        self.assertEqual(log.content_object, self.user)
        expected = _("Document van zaak gedownload {case}: {filename}").format(
            case=self.zaak["identificatie"],
            filename=self.informatie_object["bestandsnaam"],
        )
        self.assertEqual(log.extra_data["message"], expected)

    @patch.object(case_document_download_refusals, "add")
    def test_document_content_with_bad_status_is_http_403(self, m, mock_refusals):
        self._setUpAccessMocks(m)

        info_object = generate_oas_component_cached(
            "drc",
            "schemas/EnkelvoudigInformatieObject",
            uuid="014c38fe-b010-4412-881c-3000032fb812",
            url=f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/014c38fe-b010-4412-881c-3000032fb812",
            informatieobjecttype=f"{CATALOGI_ROOT}informatieobjecttype/014c38fe-b010-4412-881c-3000032fb321",
            # bad status
            status="archief",
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.openbaar,
        )
        m.get(info_object["url"], json=info_object)
        url = reverse(
            "cases:document_download",
            kwargs={
                "object_id": self.zaak["uuid"],
                "info_id": info_object["uuid"],
                "api_group_id": self.api_group.id,
            },
        )
        with capture_download_logs() as logs:
            self.app.get(url, user=self.user, status=403)

        self.assertEqual(
            logs,
            [
                {
                    "event": "case_download_document_not_visible",
                    "log_level": "info",
                    "case_uuid": self.zaak["uuid"],
                    "info_object_uuid": info_object["uuid"],
                    "info_object_status": "archief",
                    "info_object_confidentiality": VertrouwelijkheidsAanduidingen.openbaar,
                    "document_visible_statuses": self.config.document_visible_statuses,
                    "document_max_confidentiality": self.config.document_max_confidentiality,
                }
            ],
        )
        mock_refusals.assert_called_once_with(1, {"reason": "not_visible"})

    def test_document_content_with_bad_confidentiality_is_http_403(self, m):
        self._setUpAccessMocks(m)

        info_object = generate_oas_component_cached(
            "drc",
            "schemas/EnkelvoudigInformatieObject",
            uuid="014c38fe-b010-4412-881c-3000032fb812",
            url=f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/014c38fe-b010-4412-881c-3000032fb812",
            informatieobjecttype=f"{CATALOGI_ROOT}informatieobjecttype/014c38fe-b010-4412-881c-3000032fb321",
            status="definitief",
            # bad confidentiality
            vertrouwelijkheidaanduiding=VertrouwelijkheidsAanduidingen.geheim,
        )
        m.get(info_object["url"], json=info_object)
        url = reverse(
            "cases:document_download",
            kwargs={
                "object_id": self.zaak["uuid"],
                "info_id": info_object["uuid"],
                "api_group_id": self.api_group.id,
            },
        )
        self.app.get(url, user=self.user, status=403)

    def test_response_is_http_403_when_not_logged_in_via_digid(self, m):
        self._setUpMocks(m)
        user = UserFactory(
            first_name="",
            last_name="",
            login_type=LoginTypeChoices.default,
        )
        self.app.get(self.informatie_object_file.url, user=user, status=403)

    def test_anonymous_user_has_no_access_to_download_page(self, m):
        self._setUpMocks(m)
        user = AnonymousUser()
        self.app.get(self.informatie_object_file.url, user=user, status=403)

    def test_no_data_is_retrieved_when_case_object_http_404(self, m):
        m.get(self.zaak["url"], status_code=404)

        self.app.get(self.informatie_object_file.url, user=self.user, status=404)

    def test_no_data_is_retrieved_when_no_related_roles_are_found_for_user_bsn(self, m):
        m.get(self.zaak["url"], json=self.zaak)
        m.get(
            f"{ZAKEN_ROOT}rollen?zaak={self.zaak['url']}",
            # no roles for our user found
            json=paginated_response([self.not_our_user_role]),
        )
        self.app.get(self.informatie_object_file.url, user=self.user, status=404)

    def test_no_data_is_retrieved_when_zaaktype_is_internal(self, m):
        m.get(self.zaak["url"], json=self.zaak)
        m.get(
            f"{ZAKEN_ROOT}rollen?zaak={self.zaak['url']}",
            # no roles for our user found
            json=paginated_response([self.user_role]),
        )
        zaaktype_intern = generate_oas_component_cached(
            "ztc",
            "schemas/ZaakType",
            url=self.zaak["zaaktype"],
            indicatieInternOfExtern="intern",
        )
        m.get(self.zaaktype["url"], json=zaaktype_intern)
        self.app.get(self.informatie_object_file.url, user=self.user, status=404)

    @patch.object(case_document_download_refusals, "add")
    def test_no_data_is_retrieved_when_no_matching_case_info_object_is_found(
        self, m, mock_refusals
    ):
        m.get(self.zaak["url"], json=self.zaak)
        m.get(
            f"{ZAKEN_ROOT}rollen?zaak={self.zaak['url']}",
            json=paginated_response([self.user_role, self.not_our_user_role]),
        )
        m.get(self.zaaktype["url"], json=self.zaaktype)
        m.get(self.informatie_object["url"], json=self.informatie_object)
        m.get(
            f"{ZAKEN_ROOT}zaakinformatieobjecten?zaak={self.zaak['url']}&informatieobject={self.informatie_object['url']}",
            # no case info objects found
            json=[],
        )
        with capture_download_logs() as logs:
            self.app.get(self.informatie_object_file.url, user=self.user, status=403)

        self.assertEqual(
            logs,
            [
                {
                    "event": "case_download_document_not_linked_to_case",
                    "log_level": "info",
                    "case_uuid": self.zaak["uuid"],
                    "info_object_uuid": self.informatie_object["uuid"],
                }
            ],
        )
        mock_refusals.assert_called_once_with(1, {"reason": "not_linked_to_case"})

    def test_no_data_is_retrieved_when_backend_ignores_info_object_filter(self, m):
        m.get(self.zaak["url"], json=self.zaak)
        m.get(
            f"{ZAKEN_ROOT}rollen?zaak={self.zaak['url']}",
            json=paginated_response([self.user_role, self.not_our_user_role]),
        )
        m.get(self.zaaktype["url"], json=self.zaaktype)
        m.get(self.informatie_object["url"], json=self.informatie_object)
        m.get(self.informatie_object["inhoud"], content=self.informatie_object_content)
        unrelated_zaak_info_object = {
            **self.zaak_informatie_object,
            "informatieobject": f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        }
        m.get(
            f"{ZAKEN_ROOT}zaakinformatieobjecten?zaak={self.zaak['url']}&informatieobject={self.informatie_object['url']}",
            # the zaak has a link, but to a different document
            json=[unrelated_zaak_info_object],
        )

        self.app.get(self.informatie_object_file.url, user=self.user, status=403)
        self.assertFalse(
            any(
                req.url == self.informatie_object["inhoud"] for req in m.request_history
            )
        )

    @patch.object(case_document_download_refusals, "add")
    def test_no_data_is_retrieved_when_info_object_http_404(self, m, mock_refusals):
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], status_code=404)

        with capture_download_logs() as logs:
            self.app.get(self.informatie_object_file.url, user=self.user, status=404)

        self.assertEqual(
            logs,
            [
                {
                    "event": "case_download_document_fetch_failed",
                    "log_level": "warning",
                    "case_uuid": self.zaak["uuid"],
                    "info_object_uuid": self.informatie_object["uuid"],
                    "error_type": "ZgwAPIClientError",
                    "status_code": 404,
                }
            ],
        )
        mock_refusals.assert_called_once_with(1, {"reason": "fetch_failed"})

    @patch.object(case_document_download_refusals, "add")
    def test_redirects_to_case_when_info_object_http_500(self, m, mock_refusals):
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], status_code=500)

        with capture_download_logs() as logs:
            response = self.app.get(
                self.informatie_object_file.url,
                user=self.user,
                status=302,
                auto_follow=False,
            )

        self.assertEqual(
            response.location, f"/cases/{self.api_group.id}/{self.zaak['uuid']}/status/"
        )

        self.assertEqual(
            logs,
            [
                {
                    "event": "case_download_document_fetch_failed",
                    "log_level": "error",
                    "case_uuid": self.zaak["uuid"],
                    "info_object_uuid": self.informatie_object["uuid"],
                    "error_type": "ZgwAPIServerError",
                    "status_code": 500,
                }
            ],
        )
        mock_refusals.assert_called_once_with(1, {"reason": "fetch_failed"})

    @patch.object(case_document_download_refusals, "add")
    def test_no_data_is_retrieved_when_document_download_data_http_404(
        self, m, mock_refusals
    ):
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], json=self.informatie_object)
        m.get(self.informatie_object["inhoud"], status_code=404)

        self.app.get(self.informatie_object_file.url, user=self.user, status=404)

        mock_refusals.assert_called_once_with(1, {"reason": "content_fetch_failed"})

    @patch.object(case_document_download_refusals, "add")
    def test_redirects_to_case_when_document_download_data_http_500(
        self, m, mock_refusals
    ):
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], json=self.informatie_object)
        m.get(self.informatie_object["inhoud"], status_code=500)

        response = self.app.get(
            self.informatie_object_file.url,
            user=self.user,
            status=302,
            auto_follow=False,
        )

        self.assertEqual(
            response.location, f"/cases/{self.api_group.id}/{self.zaak['uuid']}/status/"
        )
        mock_refusals.assert_called_once_with(1, {"reason": "content_fetch_failed"})

    @patch.object(case_document_download_refusals, "add")
    def test_redirects_to_case_when_document_download_data_network_error(
        self, m, mock_refusals
    ):
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], json=self.informatie_object)
        m.get(
            self.informatie_object["inhoud"],
            exc=requests.exceptions.ConnectTimeout("connect timed out"),
        )

        with capture_download_logs() as logs:
            response = self.app.get(
                self.informatie_object_file.url,
                user=self.user,
                status=302,
                auto_follow=False,
            )

        self.assertEqual(
            response.location, f"/cases/{self.api_group.id}/{self.zaak['uuid']}/status/"
        )
        self.assertEqual(
            [str(message) for message in response.follow().context["messages"]],
            [
                "Het document kon tijdelijk niet worden gedownload. "
                "Probeer het later opnieuw."
            ],
        )
        # no status_code, as there was no HTTP response
        self.assertEqual(
            logs,
            [
                {
                    "event": "case_download_document_content_fetch_failed",
                    "log_level": "error",
                    "case_uuid": self.zaak["uuid"],
                    "info_object_uuid": self.informatie_object["uuid"],
                    "error_type": "ZgwAPINetworkError",
                }
            ],
        )
        mock_refusals.assert_called_once_with(1, {"reason": "content_fetch_failed"})

    @patch.object(case_document_download_refusals, "add")
    def test_successful_download_is_not_counted_as_refused(self, m, mock_refusals):
        self._setUpMocks(m)

        with capture_download_logs() as logs:
            self.app.get(self.informatie_object_file.url, user=self.user)

        self.assertEqual(logs, [])
        mock_refusals.assert_not_called()

    @patch.object(case_document_download_refusals, "add")
    def test_document_download_with_size_mismatch_shows_error(self, m, mock_refusals):
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], json=self.informatie_object)
        # body size differs from informatie_object["bestandsomvang"], triggering the mismatch
        content_wrong_length = b"wrong content"
        m.get(
            self.informatie_object["inhoud"],
            content=content_wrong_length,
            headers={"Content-Length": str(len(content_wrong_length))},
        )

        response = self.app.get(
            self.informatie_object_file.url,
            user=self.user,
            status=302,
            auto_follow=False,
        )

        expected_redirect = f"/cases/{self.api_group.id}/{self.zaak['uuid']}/status/"
        self.assertEqual(response.location, expected_redirect)

        # Follow the redirect to access messages
        response_redirect = response.follow()
        messages = [str(message) for message in response_redirect.context["messages"]]
        self.assertIn(
            "Het document kon niet worden gedownload vanwege een fout in de gegevens.",
            messages,
        )
        mock_refusals.assert_called_once_with(1, {"reason": "size_mismatch"})

    def test_document_download_missing_bestandsomvang_still_returns_file(self, m):
        informatie_object_no_size = {**self.informatie_object, "bestandsomvang": None}
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], json=informatie_object_no_size)
        m.get(
            self.informatie_object["inhoud"],
            content=self.informatie_object_content,
            headers={"Content-Length": str(len(self.informatie_object_content))},
        )

        response = self.app.get(self.informatie_object_file.url, user=self.user)

        self.assertEqual(response.body, self.informatie_object_content)
        self.assertEqual(
            response.headers["Content-Length"], str(len(self.informatie_object_content))
        )

    def test_document_download_gzip_encoded_returns_decoded_file(self, m):
        # Content-Length of a gzip encoded response is the compressed size, which
        # differs from bestandsomvang even though the decoded file is complete
        content = b"my document content " * 100
        compressed = gzip.compress(content)
        self._setUpAccessMocks(m)
        m.get(
            self.informatie_object["url"],
            json={**self.informatie_object, "bestandsomvang": len(content)},
        )
        m.get(
            self.informatie_object["inhoud"],
            content=compressed,
            headers={
                "Content-Encoding": "gzip",
                "Content-Length": str(len(compressed)),
            },
        )

        response = self.app.get(self.informatie_object_file.url, user=self.user)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.body, content)
        self.assertEqual(response.headers["Content-Length"], str(len(content)))

    def test_document_download_gzip_encoded_with_size_mismatch_shows_error(self, m):
        content = b"wrong content"
        compressed = gzip.compress(content)
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], json=self.informatie_object)
        m.get(
            self.informatie_object["inhoud"],
            content=compressed,
            headers={
                "Content-Encoding": "gzip",
                "Content-Length": str(len(compressed)),
            },
        )

        response = self.app.get(
            self.informatie_object_file.url,
            user=self.user,
            status=302,
            auto_follow=False,
        )

        self.assertEqual(
            response.location, f"/cases/{self.api_group.id}/{self.zaak['uuid']}/status/"
        )

    def test_document_download_chunked_with_size_mismatch_shows_error(self, m):
        # without a Content-Length header (chunked transfer) the size is still checked
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], json=self.informatie_object)
        m.get(self.informatie_object["inhoud"], content=b"wrong content")

        response = self.app.get(
            self.informatie_object_file.url,
            user=self.user,
            status=302,
            auto_follow=False,
        )

        self.assertEqual(
            response.location, f"/cases/{self.api_group.id}/{self.zaak['uuid']}/status/"
        )

    def test_document_download_missing_content_length_header_still_returns_file(
        self, m
    ):
        self._setUpAccessMocks(m)
        m.get(self.informatie_object["url"], json=self.informatie_object)
        m.get(
            self.informatie_object["inhoud"],
            content=self.informatie_object_content,
        )

        response = self.app.get(self.informatie_object_file.url, user=self.user)

        self.assertEqual(response.body, self.informatie_object_content)

    def test_document_download_request_uses_service_credentials(self, m):
        server = CertificateFactory(label="server", cert_only=True)
        client = CertificateFactory(label="client", key_pair=True)

        self.api_group.drc_service.server_certificate = server
        self.api_group.drc_service.client_certificate = client

        self.api_group.drc_service.client_id = "abc123"
        self.api_group.drc_service.secret = "secret"
        self.api_group.drc_service.auth_type = AuthTypes.zgw
        self.api_group.drc_service.save()

        m.get(self.informatie_object["inhoud"], content=self.informatie_object_content)

        (documenten_client, _) = build_documenten_clients()
        documenten_client.download_document(self.informatie_object["inhoud"])

        req = m.request_history[0]
        self.assertEqual(req.verify, server.public_certificate.path)
        self.assertEqual(req.cert[0], client.public_certificate.path)
        self.assertEqual(req.cert[1], client.private_key.path)
        self.assertIn("Bearer ", req.headers["Authorization"])

    def test_document_is_uploaded(self, m):
        self._setUpMocks(m)

        zaak_type_config = ZaakTypeConfigFactory(
            identificatie=self.zaaktype["identificatie"]
        )
        zaak_type_iotc = ZaakTypeInformatieObjectTypeConfigFactory(
            zaaktype_config=zaak_type_config,
            informatieobjecttype_url=self.informatie_object["url"],
            zaaktype_uuids=[self.zaaktype["uuid"]],
            document_upload_enabled=True,
        )
        file = get_temporary_text_file()
        title = "my_document"

        (documenten_client, _) = build_documenten_clients()
        created_document = documenten_client.upload_document(
            self.user, file, title, zaak_type_iotc.id, self.zaak["bronorganisatie"]
        )

        self.assertEqual(created_document, self.informatie_object)

        post_body = m.last_request.json()
        self.assertEqual(post_body["formaat"], "text/plain")

    def test_document_upload_format_is_derived_from_extension(self, m):
        self._setUpMocks(m)

        zaak_type_config = ZaakTypeConfigFactory(
            identificatie=self.zaaktype["identificatie"]
        )
        zaak_type_iotc = ZaakTypeInformatieObjectTypeConfigFactory(
            zaaktype_config=zaak_type_config,
            informatieobjecttype_url=self.informatie_object["url"],
            zaaktype_uuids=[self.zaaktype["uuid"]],
            document_upload_enabled=True,
        )
        (documenten_client, _) = build_documenten_clients()

        for filename, content_type, expected_format in (
            ("evil.png", "text/html", "image/png"),
            ("evil.png", "image/svg+xml", "image/png"),
            ("no_extension", "text/html", "application/octet-stream"),
        ):
            with self.subTest(filename=filename, content_type=content_type):
                io = BytesIO(b"<svg></svg>")
                file = InMemoryUploadedFile(
                    io, None, filename, content_type, len(io.getvalue()), None
                )

                documenten_client.upload_document(
                    self.user,
                    file,
                    "my_document",
                    zaak_type_iotc.id,
                    self.zaak["bronorganisatie"],
                )

                post_body = m.last_request.json()
                self.assertEqual(post_body["formaat"], expected_format)

    def test_document_upload_author_is_valid(self, m):
        self._setUpMocks(m)
        (documenten_client, _) = build_documenten_clients()

        no_name = {"first_name": "", "infix": "", "last_name": ""}
        for description, user, expected_author in (
            (
                "digid",
                DigidUserFactory.build(first_name="Jan", infix="de", last_name="Vries"),
                "Jan de Vries",
            ),
            ("digid without name", DigidUserFactory.build(**no_name), "Onbekend"),
            (
                "digid with blank name",
                DigidUserFactory.build(first_name=" ", infix=" ", last_name=" "),
                "Onbekend",
            ),
            (
                "digid with long name",
                DigidUserFactory.build(
                    first_name="a" * 150, infix="", last_name="b" * 150
                ),
                "a" * 150 + " " + "b" * 49,
            ),
            (
                "eherkenning",
                eHerkenningUserFactory.build(**no_name, company_name="Bakkerij BV"),
                "Bakkerij BV",
            ),
            (
                "eherkenning without company name",
                eHerkenningUserFactory.build(**no_name, company_name=""),
                "Onbekend",
            ),
        ):
            with self.subTest(description):
                documenten_client.upload_document(
                    user,
                    get_temporary_text_file(),
                    "my_document",
                    self.informatie_object["informatieobjecttype"],
                    self.zaak["bronorganisatie"],
                )

                self.assertEqual(m.last_request.json()["auteur"], expected_author)

    def test_document_upload_multiple_backends(self, m):
        self._setUpMocks(m)
        self._setUpAdditionalMocks(m)

        zaak_type_config = ZaakTypeConfigFactory(
            identificatie=self.zaaktype["identificatie"]
        )
        zaak_type_iotc = ZaakTypeInformatieObjectTypeConfigFactory(
            zaaktype_config=zaak_type_config,
            informatieobjecttype_url=self.informatie_object["url"],
            zaaktype_uuids=[self.zaaktype["uuid"]],
            document_upload_enabled=True,
        )
        file = get_temporary_text_file()
        title = "my_document"

        client, client_alt = build_documenten_clients()

        # upload with first documenten backend
        documenten_client = client
        created_document = documenten_client.upload_document(
            self.user, file, title, zaak_type_iotc.id, self.zaak["bronorganisatie"]
        )

        self.assertEqual(created_document["uuid"], self.informatie_object["uuid"])

        # upload with second documenten backend
        documenten_client = client_alt
        created_document = documenten_client.upload_document(
            self.user, file, title, zaak_type_iotc.id, self.zaak_alt["bronorganisatie"]
        )

        self.assertEqual(created_document["uuid"], self.informatie_object_alt["uuid"])

    def test_document_download_multiple_backends(self, m):
        self._setUpMocks(m)
        self._setUpAdditionalMocks(m)

        # download with first documenten backend
        response = self.app.get(self.informatie_object_file.url, user=self.user)

        self.assertEqual(response.body, self.informatie_object_content)
        self.assertIn("Content-Disposition", response.headers)
        self.assertEqual(
            response.headers["Content-Disposition"],
            'attachment; filename="my_document.txt"',
        )
        self.assertIn("Content-Type", response.headers)
        self.assertEqual(response.headers["Content-Type"], "text/plain")
        self.assertIn("Content-Length", response.headers)
        self.assertEqual(
            response.headers["Content-Length"], str(len(self.informatie_object_content))
        )

        # download with second documenten backend
        response = self.app.get(self.informatie_object_file_alt.url, user=self.user)

        self.assertEqual(response.body, self.informatie_object_content_alt)
        self.assertIn("Content-Disposition", response.headers)
        self.assertEqual(
            response.headers["Content-Disposition"],
            'attachment; filename="my_alt_document.txt"',
        )
        self.assertIn("Content-Type", response.headers)
        self.assertEqual(response.headers["Content-Type"], "text/plain")
        self.assertIn("Content-Length", response.headers)
        self.assertEqual(
            response.headers["Content-Length"],
            str(len(self.informatie_object_content_alt)),
        )

    def test_document_response_is_none_when_http_404(self, m):
        self._setUpMocks(m)

        zaak_type_config = ZaakTypeConfigFactory(
            identificatie=self.zaaktype["identificatie"]
        )
        zaak_type_iotc = ZaakTypeInformatieObjectTypeConfigFactory(
            zaaktype_config=zaak_type_config,
            informatieobjecttype_url=self.informatie_object["url"],
            zaaktype_uuids=[self.zaaktype["uuid"]],
            document_upload_enabled=True,
        )
        file = get_temporary_text_file()
        title = "my_document"

        m.post(f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten", status_code=404)
        (documenten_client, _) = build_documenten_clients()

        with self.assertRaises(ZgwAPIClientError):
            documenten_client.upload_document(
                self.user, file, title, zaak_type_iotc.id, self.zaak["bronorganisatie"]
            )

    def test_document_response_is_none_when_http_500(self, m):
        self._setUpMocks(m)

        zaak_type_config = ZaakTypeConfigFactory(
            identificatie=self.zaaktype["identificatie"]
        )
        zaak_type_iotc = ZaakTypeInformatieObjectTypeConfigFactory(
            zaaktype_config=zaak_type_config,
            informatieobjecttype_url=self.informatie_object["url"],
            zaaktype_uuids=[self.zaaktype["uuid"]],
            document_upload_enabled=True,
        )
        file = get_temporary_text_file()
        title = "my_document"

        m.post(f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten", status_code=500)
        (documenten_client, _) = build_documenten_clients()

        with self.assertRaises(ZgwAPIServerError):
            documenten_client.upload_document(
                self.user, file, title, zaak_type_iotc.id, self.zaak["bronorganisatie"]
            )

    def test_document_case_relationship_is_created(self, m):
        self._setUpMocks(m)

        created_relationship = self.zaken_client.connect_case_with_document(
            self.zaak["url"], self.informatie_object["url"]
        )

        self.assertEqual(created_relationship, self.zaak_informatie_object)

    def test_document_case_relationship_is_not_created_when_http_400(self, m):
        self._setUpMocks(m)

        m.post(
            f"{ZAKEN_ROOT}zaakinformatieobjecten",
            status_code=400,
        )

        with self.assertRaises(ZgwAPIClientError):
            self.zaken_client.connect_case_with_document(
                self.zaak["url"], self.informatie_object["url"]
            )

    def test_document_case_relationship_is_not_created_when_http_500(self, m):
        self._setUpMocks(m)

        m.post(
            f"{ZAKEN_ROOT}zaakinformatieobjecten",
            status_code=500,
        )

        with self.assertRaises(ZgwAPIServerError):
            self.zaken_client.connect_case_with_document(
                self.zaak["url"], self.informatie_object["url"]
            )
