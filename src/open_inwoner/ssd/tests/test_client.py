from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase

import requests_mock
from lxml import etree
from requests.exceptions import ConnectionError

from open_inwoner.ssd.client import (
    REQUEST_TIMEOUT,
    JaaropgaveClient,
    UitkeringClient,
)
from open_inwoner.ssd.exceptions import SSDClientException

from .factories import ConcreteSSDClient, SSDConfigFactory

FILES_DIR = Path(__file__).parent.resolve() / "files"


@patch("open_inwoner.ssd.client.SSDBaseClient._make_request_body", return_value="")
class SSDClientRequestInterfaceTest(TestCase):
    @requests_mock.Mocker()
    def test_tsl_with_server_cert(self, mock_request_body, mock_request):
        ssd_client = ConcreteSSDClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service",
            service__with_server_cert=True,
        )

        mock_request.post("https://example.com/soap-service")

        context = {"bsn": "dummy", "period": "dummy"}
        ssd_client.templated_request(**context)

        self.assertEqual(
            mock_request.last_request.verify,
            ssd_client.config.service.server_certificate.public_certificate.path,
        )

    @requests_mock.Mocker()
    def test_tsl_without_server_cert(self, mock_request_body, mock_request):
        ssd_client = ConcreteSSDClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service",
            service__with_client_cert=True,
            service__with_server_cert=False,
        )

        mock_request.post("https://example.com/soap-service")

        context = {"bsn": "dummy", "period": "dummy"}
        ssd_client.templated_request(**context)

        self.assertEqual(mock_request.last_request.verify, True)

    @requests_mock.Mocker()
    def test_tls_no_client_cert(self, mock_request_body, mock_request):
        ssd_client = ConcreteSSDClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service",
            service__with_client_cert=False,
            service__with_server_cert=False,
        )

        mock_request.post("https://example.com/soap-service")

        context = {"bsn": "dummy", "period": "dummy"}
        ssd_client.templated_request(**context)

        self.assertIsNone(mock_request.last_request.cert)

    @requests_mock.Mocker()
    def test_tsl_client_public_cert_missing(self, mock_request_body, mock_request):
        ssd_client = ConcreteSSDClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service",
            service__with_client_cert=True,
            service__client_certificate__public_certificate="",
            service__with_server_cert=False,
        )

        mock_request.post("https://example.com/soap-service")

        context = {"bsn": "dummy", "period": "dummy"}
        ssd_client.templated_request(**context)

        self.assertIsNone(mock_request.last_request.cert)

    @requests_mock.Mocker()
    def test_tsl_client_public_cert_only(self, mock_request_body, mock_request):
        ssd_client = ConcreteSSDClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service",
            service__with_client_cert=True,
            service__client_certificate__with_private_key=False,
            service__with_server_cert=False,
        )

        mock_request.post("https://example.com/soap-service")

        context = {"bsn": "dummy", "period": "dummy"}
        ssd_client.templated_request(**context)

        self.assertEqual(
            mock_request.last_request.cert,
            ssd_client.config.service.client_certificate.public_certificate.path,
        )

    @requests_mock.Mocker()
    def test_tsl_client_cert_and_private_key(self, mock_request_body, mock_request):
        ssd_client = ConcreteSSDClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service",
            service__with_client_cert=True,
            service__client_certificate__with_private_key=True,
            service__with_server_cert=False,
        )

        mock_request.post("https://example.com/soap-service")

        context = {"bsn": "dummy", "period": "dummy"}
        ssd_client.templated_request(**context)

        self.assertEqual(
            mock_request.last_request.cert,
            (
                ssd_client.config.service.client_certificate.public_certificate.path,
                ssd_client.config.service.client_certificate.private_key.path,
            ),
        )

    @patch("open_inwoner.ssd.client.requests.post", side_effect=ConnectionError)
    def test_requests_exception(self, mock_request_body, mock_request_post):
        ssd_client = ConcreteSSDClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service",
        )

        context = {"bsn": "dummy", "period": "dummy"}

        with self.assertRaises(SSDClientException):
            ssd_client.templated_request(**context)

    def test_missing_ssd_service_returns_none(self, mock_request_body):
        ssd_client = ConcreteSSDClient()
        ssd_client.config = SSDConfigFactory.build(service=None)

        with self.assertRaises(ImproperlyConfigured):
            ssd_client.templated_request(bsn="dummy", period="dummy")


class UitkeringClientTest(TestCase):
    @requests_mock.Mocker()
    def test_request_status_not_ok(self, mock_request):
        ssd_client = UitkeringClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service/",
        )

        for code in [300, 400, 500]:
            with self.subTest(code=code):
                mock_request.post(
                    "https://example.com/soap-service/maandspecificatie/",
                    status_code=code,
                )
                with self.assertRaises(SSDClientException):
                    ssd_client.get_reports(
                        bsn="12345",
                        report_date="198507",
                    )

    @patch("django.utils.timezone.localtime", return_value=datetime(2023, 7, 12, 11, 0))
    @requests_mock.Mocker()
    def test_request_body(self, mock_datetime, mock_request):
        ssd_client = UitkeringClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service/",
        )

        mock_request.post("https://example.com/soap-service/maandspecificatie/")

        # error due to missing response content; we only test the request body
        with self.assertRaises(SSDClientException):
            ssd_client.get_reports(
                bsn="12345",
                report_date="198507",
            )

        # get request body and parse XML
        body = mock_request.last_request.body
        root = etree.fromstring(body)

        # check content
        self.assertEqual(
            root.find(".//{http://www.w3.org/2005/08/addressing}Action").text,
            "http://www.centric.nl/GWS/Diensten/UitkeringsSpecificatieClient-v0600/UitkeringsSpecificatieInfo",
        )
        self.assertEqual(root.findtext(".//ApplicatieNaam"), "Open Inwoner")
        self.assertEqual(root.findtext(".//ApplicatieInformatie"), "Open Inwoner")
        for elem in root.findall(".//Gemeentecode"):
            self.assertEqual(elem.text, "1234")
        self.assertEqual(
            root.findtext(".//DatTijdAanmaakRequest"), "2023-07-12T11:00:00"
        )
        self.assertEqual(root.findtext(".//BurgerServiceNr"), "12345")
        self.assertEqual(root.findtext(".//Periodenummer"), "198507")


class JaaropgaveClientTest(TestCase):
    @requests_mock.Mocker()
    def test_request_status_not_ok(self, mock_request):
        ssd_client = JaaropgaveClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service/",
        )

        for code in [300, 400, 500]:
            with self.subTest(code=code):
                mock_request.post(
                    "https://example.com/soap-service/jaaropgave/",
                    status_code=code,
                )
                with self.assertRaises(SSDClientException):
                    ssd_client.get_reports(
                        bsn="12345",
                        report_date="198507",
                    )

    @patch("django.utils.timezone.localtime", return_value=datetime(2023, 7, 12, 11, 0))
    @requests_mock.Mocker()
    def test_request_body(self, mock_datetime, mock_request):
        ssd_client = JaaropgaveClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service/",
        )

        mock_request.post("https://example.com/soap-service/jaaropgave/")

        # error due to missing response content; we only test the request body
        with self.assertRaises(SSDClientException):
            ssd_client.get_reports(
                bsn="12345",
                report_date="1985",
            )

        # get request body and parse XML
        body = mock_request.last_request.body
        root = etree.fromstring(body)

        self.assertEqual(
            root.find(".//{http://www.w3.org/2005/08/addressing}Action").text,
            "http://www.centric.nl/GWS/Diensten/JaarOpgaveClient-v0400/JaarOpgaveInfo",
        )
        self.assertEqual(root.findtext(".//ApplicatieNaam"), "Open Inwoner")
        self.assertEqual(root.findtext(".//ApplicatieInformatie"), "Open Inwoner")
        for elem in root.findall(".//Gemeentecode"):
            self.assertEqual(elem.text, "1234")
        self.assertEqual(
            root.findtext(".//DatTijdAanmaakRequest"), "2023-07-12T11:00:00"
        )
        self.assertEqual(root.findtext(".//BurgerServiceNr"), "12345")
        self.assertEqual(root.findtext(".//Dienstjaar"), "1985")


class HasReportsTest(TestCase):
    @requests_mock.Mocker()
    def test_reports_found_or_not(self, mock_request):
        for client_class, endpoint, files in (
            (
                UitkeringClient,
                "maandspecificatie/",
                ("uitkering_response_basic.xml", "uitkering_empty_body.xml"),
            ),
            (
                JaaropgaveClient,
                "jaaropgave/",
                ("jaaropgave_response.xml", "jaaropgave_empty_body.xml"),
            ),
        ):
            ssd_client = client_class()
            ssd_client.config = SSDConfigFactory.build(
                service__url="https://example.com/soap-service/"
            )
            for file_name, expected in zip(files, (True, False), strict=True):
                with self.subTest(client=client_class.__name__, file=file_name):
                    mock_request.post(
                        f"https://example.com/soap-service/{endpoint}",
                        content=(FILES_DIR / file_name).read_bytes(),
                    )

                    self.assertIs(ssd_client.has_reports("12345", "2023"), expected)

    @requests_mock.Mocker()
    def test_failure_raises(self, mock_request):
        ssd_client = UitkeringClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service/"
        )
        mock_request.post(
            "https://example.com/soap-service/maandspecificatie/", status_code=500
        )

        with self.assertRaises(SSDClientException):
            ssd_client.has_reports("12345", "202301")

    @requests_mock.Mocker()
    def test_request_has_timeout(self, mock_request):
        ssd_client = UitkeringClient()
        ssd_client.config = SSDConfigFactory.build(
            service__url="https://example.com/soap-service/"
        )
        mock_request.post(
            "https://example.com/soap-service/maandspecificatie/",
            content=(FILES_DIR / "uitkering_empty_body.xml").read_bytes(),
        )

        ssd_client.has_reports("12345", "202301")

        self.assertEqual(mock_request.last_request.timeout, REQUEST_TIMEOUT)
