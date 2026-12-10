import html
import json
import uuid
from unittest import mock

from django.test import override_settings
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

import freezegun
import requests_mock
from django_webtest import WebTest
from maykin_2fa.test import disable_admin_mfa
from privates.storages import private_media_storage
from privates.test import temp_private_root
from pyquery import PyQuery
from webtest import Upload

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.openzaak.api_models import ResultaatType
from open_inwoner.openzaak.models import (
    OpenZaakConfig,
    ZaakTypeInformatieObjectTypeConfig,
    ZaakTypeResultaatTypeConfig,
    ZaakTypeStatusTypeConfig,
)

from .factories import (
    CatalogusConfigFactory,
    ServiceFactory,
    ZaakTypeConfigFactory,
    ZaakTypeInformatieObjectTypeConfigFactory,
    ZaakTypeResultaatTypeConfigFactory,
    ZaakTypeStatusTypeConfigFactory,
)


@disable_admin_mfa()
class TestZaakTypeConfigAdmin(WebTest):
    def setUp(self):
        self.user = UserFactory(is_superuser=True, is_staff=True)
        self.ztc = ZaakTypeConfigFactory()
        self.ztiotc = ZaakTypeInformatieObjectTypeConfigFactory(
            zaaktype_config=self.ztc
        )

    def test_enabling_only_ztc_succeeds(self):
        response = self.app.get(
            reverse(
                "admin:openzaak_zaaktypeconfig_change",
                kwargs={"object_id": self.ztc.id},
            ),
            user=self.user,
        )
        form = response.forms["zaaktypeconfig_form"]
        form["document_upload_enabled"] = True
        form_response = form.submit("_save")

        self.ztc.refresh_from_db()
        self.ztiotc.refresh_from_db()

        self.assertRedirects(
            form_response, reverse("admin:openzaak_zaaktypeconfig_changelist")
        )
        self.assertTrue(self.ztc.document_upload_enabled)
        self.assertFalse(self.ztiotc.document_upload_enabled)

    def test_enabling_only_ztiotc_succeeds(self):
        response = self.app.get(
            reverse(
                "admin:openzaak_zaaktypeconfig_change",
                kwargs={"object_id": self.ztc.id},
            ),
            user=self.user,
        )
        form = response.forms["zaaktypeconfig_form"]
        form["zaaktypeinformatieobjecttypeconfig_set-0-document_upload_enabled"] = True
        form_response = form.submit("_save")

        self.ztc.refresh_from_db()
        self.ztiotc.refresh_from_db()

        self.assertRedirects(
            form_response, reverse("admin:openzaak_zaaktypeconfig_changelist")
        )
        self.assertFalse(self.ztc.document_upload_enabled)
        self.assertTrue(self.ztiotc.document_upload_enabled)

    def test_enabling_both_upload_types_fails(self):
        response = self.app.get(
            reverse(
                "admin:openzaak_zaaktypeconfig_change",
                kwargs={"object_id": self.ztc.id},
            ),
            user=self.user,
        )
        form = response.forms["zaaktypeconfig_form"]
        form["document_upload_enabled"] = True
        form["zaaktypeinformatieobjecttypeconfig_set-0-document_upload_enabled"] = True
        form_response = form.submit("_save")

        expected_error = [
            _(
                "Enabling both zaaktype and zaaktypeinformatieobject upload is not allowed. Only one of them should be enabled."
            )
        ]

        self.ztc.refresh_from_db()
        self.ztiotc.refresh_from_db()

        self.assertEqual(form_response.context["errors"], expected_error)
        self.assertFalse(self.ztc.document_upload_enabled)
        self.assertFalse(self.ztiotc.document_upload_enabled)

    def test_both_can_be_disabled(self):
        response = self.app.get(
            reverse(
                "admin:openzaak_zaaktypeconfig_change",
                kwargs={"object_id": self.ztc.id},
            ),
            user=self.user,
        )
        form = response.forms["zaaktypeconfig_form"]
        form["document_upload_enabled"] = False
        form["zaaktypeinformatieobjecttypeconfig_set-0-document_upload_enabled"] = False
        form_response = form.submit("_save")

        self.ztc.refresh_from_db()
        self.ztiotc.refresh_from_db()

        self.assertRedirects(
            form_response, reverse("admin:openzaak_zaaktypeconfig_changelist")
        )
        self.assertFalse(self.ztc.document_upload_enabled)
        self.assertFalse(self.ztiotc.document_upload_enabled)

    @override_settings(ZGW_ADMIN_SHOW_ESUITE_COMPAT_NAAM=True)
    @requests_mock.Mocker()
    @mock.patch(
        "open_inwoner.openzaak.services.ZGWService.fetch_single_resultaat_type_for_service"
    )
    def test_display_esuite_compat_naam(self, m, mock_fetch):
        ZaakTypeResultaatTypeConfigFactory(
            zaaktype_config=self.ztc,
        )
        resultaat_type = ResultaatType(
            url="foo",
            zaaktype="foo",
            omschrijving="foo",
            resultaattypeomschrijving="foo",
            selectielijstklasse="foo",
            omschrijving_generiek="foo",
            toelichting="foo",
            archiefnominatie="foo",
            esuite_compat_naam="foobar",
        )
        mock_fetch.return_value = resultaat_type

        response = self.app.get(
            reverse(
                "admin:openzaak_zaaktypeconfig_change",
                kwargs={"object_id": self.ztc.id},
            ),
            user=self.user,
        )

        doc = PyQuery(response.content)
        div = doc.find("div.field-esuite_compat_naam div.readonly")[0]
        self.assertEqual(div.text, "foobar")

    @override_settings(ZGW_ADMIN_SHOW_ESUITE_COMPAT_NAAM=False)
    @requests_mock.Mocker()
    @mock.patch(
        "open_inwoner.openzaak.services.ZGWService.fetch_single_resultaat_type_for_service"
    )
    def test_esuite_compat_naam_not_fetched_when_disabled(self, m, mock_fetch):
        ZaakTypeResultaatTypeConfigFactory(
            zaaktype_config=self.ztc,
        )

        response = self.app.get(
            reverse(
                "admin:openzaak_zaaktypeconfig_change",
                kwargs={"object_id": self.ztc.id},
            ),
            user=self.user,
        )

        doc = PyQuery(response.content)
        div = doc.find("div.field-esuite_compat_naam div.readonly")[0]
        self.assertEqual(div.text, "Niet van toepassing")
        mock_fetch.assert_not_called()
        self.assertEqual(m.request_history, [])

    def test_search_by_nested_statustype_uuid(self):
        statustype_uuid = uuid.uuid4()
        ZaakTypeStatusTypeConfigFactory(
            zaaktype_config=self.ztc,
            statustype_url=f"https://example.com/statustypen/{statustype_uuid}",
        )

        response = self.app.get(
            reverse("admin:openzaak_zaaktypeconfig_changelist"),
            {"q": str(statustype_uuid)},
            user=self.user,
        )

        self.assertEqual(list(response.context["cl"].result_list), [self.ztc])

    def test_search_by_nested_resultaattype_uuid(self):
        resultaattype_uuid = uuid.uuid4()
        ZaakTypeResultaatTypeConfigFactory(
            zaaktype_config=self.ztc,
            resultaattype_url=f"https://example.com/resultaattypen/{resultaattype_uuid}",
        )

        response = self.app.get(
            reverse("admin:openzaak_zaaktypeconfig_changelist"),
            {"q": str(resultaattype_uuid)},
            user=self.user,
        )

        self.assertEqual(list(response.context["cl"].result_list), [self.ztc])

    def test_search_by_nested_informatieobjecttype_uuid(self):
        informatieobjecttype_uuid = uuid.uuid4()
        self.ztiotc.informatieobjecttype_url = (
            f"https://example.com/informatieobjecttypen/{informatieobjecttype_uuid}"
        )
        self.ztiotc.save()

        response = self.app.get(
            reverse("admin:openzaak_zaaktypeconfig_changelist"),
            {"q": str(informatieobjecttype_uuid)},
            user=self.user,
        )

        self.assertEqual(list(response.context["cl"].result_list), [self.ztc])

    def test_search_by_nested_statustype_omschrijving(self):
        ZaakTypeStatusTypeConfigFactory(
            zaaktype_config=self.ztc,
            omschrijving="In behandeling genomen",
        )

        response = self.app.get(
            reverse("admin:openzaak_zaaktypeconfig_changelist"),
            {"q": "In behandeling"},
            user=self.user,
        )

        self.assertEqual(list(response.context["cl"].result_list), [self.ztc])

    def test_search_by_nested_resultaattype_omschrijving(self):
        ZaakTypeResultaatTypeConfigFactory(
            zaaktype_config=self.ztc,
            omschrijving="Verleend",
        )

        response = self.app.get(
            reverse("admin:openzaak_zaaktypeconfig_changelist"),
            {"q": "Verleend"},
            user=self.user,
        )

        self.assertEqual(list(response.context["cl"].result_list), [self.ztc])

    def test_search_by_nested_informatieobjecttype_omschrijving(self):
        self.ztiotc.omschrijving = "Aanvraagformulier"
        self.ztiotc.save()

        response = self.app.get(
            reverse("admin:openzaak_zaaktypeconfig_changelist"),
            {"q": "Aanvraagformulier"},
            user=self.user,
        )

        self.assertEqual(list(response.context["cl"].result_list), [self.ztc])

    def test_search_by_unrelated_uuid_returns_no_results(self):
        ZaakTypeStatusTypeConfigFactory(
            zaaktype_config=self.ztc,
            statustype_url=f"https://example.com/statustypen/{uuid.uuid4()}",
        )

        response = self.app.get(
            reverse("admin:openzaak_zaaktypeconfig_changelist"),
            {"q": str(uuid.uuid4())},
            user=self.user,
        )

        self.assertEqual(list(response.context["cl"].result_list), [])

    def test_changelist_counts_related_configs_per_zaaktype(self):
        ZaakTypeInformatieObjectTypeConfigFactory(
            zaaktype_config=self.ztc, document_notification_enabled=True
        )
        ZaakTypeStatusTypeConfigFactory.create_batch(3, zaaktype_config=self.ztc)
        ZaakTypeResultaatTypeConfigFactory.create_batch(4, zaaktype_config=self.ztc)
        other_ztc = ZaakTypeConfigFactory()

        response = self.app.get(
            reverse("admin:openzaak_zaaktypeconfig_changelist"),
            user=self.user,
        )

        self.assertCountEqual(
            [
                (
                    ztc,
                    ztc.num_infotypes,
                    ztc.num_statustypes,
                    ztc.num_resulttypes,
                    ztc.has_doc_notify,
                )
                for ztc in response.context["cl"].result_list
            ],
            [(self.ztc, 2, 3, 4, True), (other_ztc, 0, 0, 0, False)],
        )

    def test_search_does_not_join_related_configs(self):
        # Regression for #3227: joining these multi-valued relations multiplied
        # rows per zaaktype and took down the database
        ZaakTypeStatusTypeConfigFactory.create_batch(2, zaaktype_config=self.ztc)
        ZaakTypeResultaatTypeConfigFactory.create_batch(2, zaaktype_config=self.ztc)

        response = self.app.get(
            reverse("admin:openzaak_zaaktypeconfig_changelist"),
            {"q": "afgerond"},
            user=self.user,
        )

        sql = str(response.context["cl"].queryset.query)
        for model in (
            ZaakTypeInformatieObjectTypeConfig,
            ZaakTypeStatusTypeConfig,
            ZaakTypeResultaatTypeConfig,
        ):
            with self.subTest(model=model):
                self.assertNotIn(f'JOIN "{model._meta.db_table}"', sql)

    def test_search_requires_every_term_to_match_any_field(self):
        self.ztc.identificatie = "ZT-106"
        self.ztc.save()
        ZaakTypeStatusTypeConfigFactory(
            zaaktype_config=self.ztc, omschrijving="Zaak afgerond"
        )
        other_ztc = ZaakTypeConfigFactory(identificatie="ZT-107")
        ZaakTypeStatusTypeConfigFactory(
            zaaktype_config=other_ztc, omschrijving="Zaak afgerond"
        )

        for search_term, expected in [
            ("afgerond", [self.ztc, other_ztc]),
            ("afgerond ZT-106", [self.ztc]),
            ('"Zaak afgerond" ZT-107', [other_ztc]),
            ("afgerond ZT-999", []),
        ]:
            with self.subTest(search_term=search_term):
                response = self.app.get(
                    reverse("admin:openzaak_zaaktypeconfig_changelist"),
                    {"q": search_term},
                    user=self.user,
                )

                self.assertCountEqual(
                    list(response.context["cl"].result_list), expected
                )

    def test_search_is_combined_with_list_filters(self):
        ZaakTypeStatusTypeConfigFactory(
            zaaktype_config=self.ztc, omschrijving="Zaak afgerond"
        )
        other_ztc = ZaakTypeConfigFactory()
        ZaakTypeStatusTypeConfigFactory(
            zaaktype_config=other_ztc, omschrijving="Zaak afgerond"
        )
        ZaakTypeInformatieObjectTypeConfigFactory(
            zaaktype_config=other_ztc, document_notification_enabled=True
        )

        response = self.app.get(
            reverse("admin:openzaak_zaaktypeconfig_changelist"),
            {"q": "afgerond", "doc_notify": "yes"},
            user=self.user,
        )

        self.assertEqual(list(response.context["cl"].result_list), [other_ztc])


@disable_admin_mfa()
@temp_private_root()
@freezegun.freeze_time("2024-08-14 17:50:01")
@override_settings(CELERY_TASK_ALWAYS_EAGER=True)
class TestCatalogusConfigExportAdmin(WebTest):
    csrf_checks = False

    def setUp(self):
        self.user = UserFactory(is_superuser=True, is_staff=True)
        self.service = ServiceFactory(slug="service-1")
        self.catalogus = CatalogusConfigFactory(
            url="https://foo.maykinmedia.nl",
            domein="DM",
            rsin="123456789",
            service=self.service,
        )
        self.mock_file = Upload("dump.json", b"foobar", "application/json")

    def test_export_action_returns_correct_export(self):
        response = self.app.post(
            reverse(
                "admin:openzaak_catalogusconfig_changelist",
            ),
            {
                "action": "export_catalogus_configs",
                "_selected_action": [self.catalogus.id],
            },
            user=self.user,
        )

        self.assertEqual(
            response.content_disposition,
            'attachment; filename="zgw-catalogi-export.json"',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [json.loads(row) for row in response.text.split("\n")[:-1]],
            [
                {
                    "model": "openzaak.catalogusconfig",
                    "fields": {
                        "url": "https://foo.maykinmedia.nl",
                        "domein": "DM",
                        "rsin": "123456789",
                        "service": ["service-1"],
                    },
                },
            ],
            msg="Response should be valid JSONL matching the input object",
        )

    def test_import_flow_reports_success(self) -> None:
        service = ServiceFactory.create(slug="service-0")
        CatalogusConfigFactory.create(
            url="https://foo.0.maykinmedia.nl",
            domein="DM-0",
            rsin="123456789",
            service=service,
        )
        import_lines = [
            b'{"model": "openzaak.catalogusconfig", "fields": {"url": "https://foo.0.maykinmedia.nl", "domein": "DM-0", "rsin": "123456789", "service": ["service-0"]}}',
        ]
        import_line = b"\n".join(import_lines)
        mock_file = Upload("dump.json", import_line, "application/json")

        form = self.app.get(
            reverse(
                "admin:upload_catalogus_import_file",
            ),
            user=self.user,
        ).form
        form["zgw_export_file"] = mock_file

        response = form.submit().follow()

        messages = [str(msg) for msg in response.context["messages"]]
        self.assertEqual(
            messages,
            ["1 item(s) in totaal verwerkt, met 0 falende rij(en)."],
        )
        self.assertFalse(
            private_media_storage.exists("zgw_import_dump_2024-08-14-17-50-01.jsonl"),
            msg="File should always be deleted regardless of success or failure",
        )
        self.assertEqual(
            response.request.path,
            reverse(
                "admin:openzaak_catalogusconfig_changelist",
            ),
        )

    @mock.patch(
        "open_inwoner.openzaak.import_export.ZGWConfigImport.import_from_jsonl_file_in_django_storage"
    )
    def test_import_flow_errors_reports_failure_to_user(self, m) -> None:
        m.side_effect = Exception("something went wrong")
        form = self.app.get(
            reverse(
                "admin:upload_catalogus_import_file",
            ),
            user=self.user,
        ).form
        form["zgw_export_file"] = self.mock_file

        response = form.submit()

        self.assertEqual(m.call_count, 1)
        self.assertEqual(m.call_args[0][0], "zgw_import_dump_2024-08-14-17-50-01.json")
        self.assertIs(m.call_args[0][1], private_media_storage)

        messages = [str(msg) for msg in response.context["messages"]]
        self.assertEqual(
            messages,
            [
                _(
                    "We were unable to process your upload. Please regenerate the file and try again."
                )
            ],
        )
        self.assertFalse(
            private_media_storage.exists("zgw_import_dump_2024-08-14-17-50-01.json"),
            msg="File should always be deleted regardless of success or failure",
        )
        self.assertEqual(
            response.request.path,
            reverse(
                "admin:upload_catalogus_import_file",
            ),
        )

    def test_import_flow_reports_errors(self) -> None:
        import_lines = [
            b'{"model": "openzaak.catalogusconfig", "fields": {"url": "https://foo.0.maykinmedia.nl", "domein": "DM-0", "rsin": "123456789", "service": ["service-0"]}}',
            b'{"model": "openzaak.zaaktypeconfig", "fields": {"urls": "[\\"https://foo.0.maykinmedia.nl\\"]", "catalogus": ["DM-0", "123456789"], "identificatie": "ztc-id-a-0", "omschrijving": "zaaktypeconfig", "notify_status_changes": false, "description": "", "external_document_upload_url": "", "document_upload_enabled": true, "contact_form_enabled": false, "contact_subject_code": "", "relevante_zaakperiode": null, "zaken_visible_from": null}}',
            b'{"model": "openzaak.zaaktypeinformatieobjecttypeconfig", "fields": {"zaaktype_config": ["ztc-id-a-0", "DM-0", "123456789"], "informatieobjecttype_url": "http://foo.0.maykinmedia.nl", "omschrijving": "informatieobject", "zaaktype_uuids": "[]", "document_upload_enabled": true, "document_notification_enabled": true}}',
            b'{"model": "openzaak.zaaktypestatustypeconfig", "fields": {"zaaktype_config": ["ztc-id-a-0", "DM-0", "123456789"], "statustype_url": "https://foo.0.maykinmedia.nl", "omschrijving": "status omschrijving", "statustekst": "statustekst nieuw", "zaaktype_uuids": "[]", "status_indicator": "", "status_indicator_text": "", "document_upload_description": "", "description": "status", "notify_status_change": true, "action_required": false, "document_upload_enabled": true, "call_to_action_url": "", "call_to_action_text": "", "case_link_text": ""}}',
            b'{"model": "openzaak.zaaktyperesultaattypeconfig", "fields": {"zaaktype_config": ["ztc-id-a-0", "DM-0", "123456789"], "resultaattype_url": "https://foo.0.maykinmedia.nl", "omschrijving": "resultaat", "zaaktype_uuids": "[]", "description": "description new"}}',
            b'{"model": "openzaak.zaaktypestatustypeconfig", "fields": {"zaaktype_config": ["ztc-id-a-0", "DM-0", "123456789"], "statustype_url": "https://foo.0.maykinmedia.nl", "omschrijving": "bogus", "statustekst": "bogus", "zaaktype_uuids": "[]", "status_indicator": "", "status_indicator_text": "", "document_upload_description": "", "description": "status", "notify_status_change": true, "action_required": false, "document_upload_enabled": true, "call_to_action_url": "", "call_to_action_text": "", "case_link_text": ""}}',
        ]
        import_line = b"\n".join(import_lines)
        mock_file = Upload("dump.json", import_line, "application/json")

        form = self.app.get(
            reverse(
                "admin:upload_catalogus_import_file",
            ),
            user=self.user,
        ).form
        form["zgw_export_file"] = mock_file

        response = form.submit().follow()

        messages = [html.unescape(str(msg)) for msg in response.context["messages"]]
        self.assertEqual(len(messages), 2)
        self.assertEqual(
            "6 item(s) in totaal verwerkt, met 6 falende rij(en).",
            messages[0],
        )
        self.assertIn(
            "ZaakTypeConfig not found in target environment: Identificatie = 'ztc-id-a-0', "
            "Catalogus domein = 'DM-0', Catalogus rsin = '123456789'",
            messages[1],
        )
        self.assertIn(
            "ZaakTypeStatusTypeConfig not found in target environment: omschrijving = 'bogus', "
            "ZaakTypeConfig identificatie = 'ztc-id-a-0'",
            messages[1],
        )
        self.assertIn(
            "ZaakTypeStatusTypeConfig not found in target environment: omschrijving = 'bogus', ZaakTypeConfig "
            "identificatie = 'ztc-id-a-0'",
            messages[1],
        )
        self.assertIn(
            "ZaakTypeInformatieObjectTypeConfig not found in target environment: omschrijving = 'informatieobject', "
            "ZaakTypeConfig identificatie = 'ztc-id-a-0'",
            messages[1],
        )
        self.assertIn(
            "CatalogusConfig not found in target environment: Domein = 'DM-0', Rsin = '123456789'",
            messages[1],
        )
        self.assertIn(
            "ZaakTypeResultaatTypeConfig not found in target environment: omschrijving = 'resultaat', "
            "ZaakTypeConfig identificatie = 'ztc-id-a-0'",
            messages[1],
        )

    def test_import_flow_reports_partial_errors(self) -> None:
        service = ServiceFactory.create(slug="service-0")
        CatalogusConfigFactory.create(
            url="https://foo.0.maykinmedia.nl",
            domein="DM-0",
            rsin="123456789",
            service=service,
        )
        import_lines = [
            b'{"model": "openzaak.catalogusconfig", "fields": {"url": "https://foo.0.maykinmedia.nl", "domein": "DM-0", "rsin": "123456789", "service": ["service-0"]}}',
            b'{"model": "openzaak.zaaktypeconfig", "fields": {"urls": "[\\"https://foo.0.maykinmedia.nl\\"]", "catalogus": ["DM-0", "123456789"], "identificatie": "ztc-id-a-0", "omschrijving": "zaaktypeconfig", "notify_status_changes": false, "description": "", "external_document_upload_url": "", "document_upload_enabled": true, "contact_form_enabled": false, "contact_subject_code": "", "relevante_zaakperiode": null, "zaken_visible_from": null}}',
        ]
        import_line = b"\n".join(import_lines)
        mock_file = Upload("dump.json", import_line, "application/json")

        form = self.app.get(
            reverse(
                "admin:upload_catalogus_import_file",
            ),
            user=self.user,
        ).form
        form["zgw_export_file"] = mock_file

        response = form.submit().follow()

        messages = [html.unescape(str(msg)) for msg in response.context["messages"]]
        self.assertEqual(len(messages), 2)
        self.assertEqual(
            "2 item(s) in totaal verwerkt, met 1 falende rij(en).",
            messages[0],
        )
        self.assertEqual(
            "Het was niet mogelijk om de volgene items te importeren:<div><p> - ZaakTypeConfig not found in target environment: Identificatie = 'ztc-id-a-0', Catalogus domein = 'DM-0', Catalogus rsin = '123456789'</p></div>",
            messages[1],
        )

    def test_import_view_requires_change_permission(self):
        user_without_permission = UserFactory(is_staff=True)

        response = self.app.get(
            reverse("admin:upload_catalogus_import_file"),
            user=user_without_permission,
            expect_errors=True,
        )

        self.assertEqual(response.status_code, 403)


@disable_admin_mfa()
class TestZaakTypeConfigImportAdmin(WebTest):
    def test_import_view_requires_change_permission(self):
        user_without_permission = UserFactory(is_staff=True)

        response = self.app.get(
            reverse("admin:upload_zaaktype_import_file"),
            user=user_without_permission,
            expect_errors=True,
        )

        self.assertEqual(response.status_code, 403)


@disable_admin_mfa()
class TestOpenZaakConfigAdmin(WebTest):
    def setUp(self):
        self.user = UserFactory(is_superuser=True, is_staff=True)
        self.form = self.app.get(
            reverse("admin:openzaak_openzaakconfig_change"), user=self.user
        ).forms["openzaakconfig_form"]
        # django-jsonform requires JS to work properly and with Webtest the default
        # value for ArrayFields is an empty string, causing it to crash when trying to
        # parse that value as JSON
        self.form["allowed_file_extensions"] = json.dumps(
            OpenZaakConfig.get_solo().allowed_file_extensions
        )

    def test_document_visible_statuses_can_be_saved_as_empty_list(self):
        """An empty `document_visible_statuses` is valid and means all statuses
        are visible (see `test_utils.test_is_info_object_visible_custom_statuses`),
        so the admin form must allow saving it as such."""
        config = OpenZaakConfig.get_solo()
        self.assertNotEqual(config.document_visible_statuses, [])

        self.form["document_visible_statuses"] = "[]"
        response = self.form.submit()

        self.assertEqual(response.status_code, 302)

        config.refresh_from_db()
        self.assertEqual(config.document_visible_statuses, [])

    def test_allowed_file_extensions_are_normalized(self):
        self.form["allowed_file_extensions"] = json.dumps(
            [".pdf", " DOCX ", ".Txt", "pdf", "."]
        )
        self.form["document_visible_statuses"] = "[]"
        response = self.form.submit()

        self.assertEqual(response.status_code, 302)

        config = OpenZaakConfig.get_solo()
        self.assertEqual(config.allowed_file_extensions, ["pdf", "docx", "txt"])
