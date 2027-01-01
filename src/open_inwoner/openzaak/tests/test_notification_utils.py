from unittest import mock

from django.core import mail
from django.test import TestCase
from django.test.utils import override_settings
from django.urls import reverse

from zgw_consumers.api_models.base import factory
from zgw_consumers.api_models.constants import RolOmschrijving, RolTypes

from open_inwoner.accounts.tests.factories import (
    DigidUserFactory,
    UserFactory,
    eHerkenningUserFactory,
    eHerkenningVestigingUserFactory,
)
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.openzaak.api_models import Status, StatusType, Zaak, ZaakType
from open_inwoner.openzaak.constants import ZaakBetrokkeneRol
from open_inwoner.openzaak.notifications import (
    NotificationProcessingResult,
    _get_initiator_users_from_roles,
    _get_nnp_initiator_nnp_id_from_roles,
    _get_np_initiator_bsns_from_roles,
    send_case_update_email,
)
from open_inwoner.openzaak.tests.factories import ZGWApiGroupConfigFactory, generate_rol
from open_inwoner.openzaak.tests.shared import ZAKEN_ROOT

from .test_notification_data import MockAPIData


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class NotificationHandlerUtilsTestCase(TestCase):
    def setUp(self):
        self.api_group = ZGWApiGroupConfigFactory(
            zrc_service__api_root=ZAKEN_ROOT,
            fetch_eherkenning_zaken_with_rsin=False,
        )

    def test_send_case_update_email(self):
        config = SiteConfiguration.get_solo()
        data = MockAPIData()

        user = data.user_initiator

        zaak = factory(Zaak, data.zaak)
        zaak.zaaktype = factory(ZaakType, data.zaak_type)

        status = factory(Status, data.status_final)
        status.statustype = factory(StatusType, data.status_type_final)

        zaak.status = status

        zaak_url = reverse(
            "cases:case_detail",
            kwargs={"object_id": str(zaak.uuid), "api_group_id": self.api_group.id},
        )

        # mock `_format_zaak_identificatie`, but then continue with result of actual call
        # (test redirect for invalid BSN that passes pattern validation)
        ret_val = zaak._format_zaak_identificatie()
        with mock.patch.object(
            Zaak, "_format_zaak_identificatie"
        ) as format_identificatie:
            format_identificatie.return_value = ret_val
            send_case_update_email(
                user,
                zaak,
                "case_status_notification",
                status=status,
                api_group=self.api_group,
            )

        format_identificatie.assert_called_once()

        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, [user.email])
        self.assertIn(config.name, email.subject)

        body_html = email.alternatives[0][0]
        self.assertIn(zaak.identificatie, body_html)
        self.assertIn(zaak.zaaktype.omschrijving, body_html)
        self.assertIn(status.statustype.statustekst, body_html)
        self.assertIn(zaak_url, body_html)
        self.assertIn(config.name, body_html)

    def test_send_case_update_email__no_status(self):
        config = SiteConfiguration.get_solo()
        data = MockAPIData()

        user = data.user_initiator

        zaak = factory(Zaak, data.zaak)
        zaak.zaaktype = factory(ZaakType, data.zaak_type)

        zaak_url = reverse(
            "cases:case_detail",
            kwargs={"object_id": str(zaak.uuid), "api_group_id": self.api_group.id},
        )

        send_case_update_email(
            user, zaak, "case_document_notification", api_group=self.api_group
        )

        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, [user.email])
        self.assertIn(config.name, email.subject)

        body_html = email.alternatives[0][0]
        self.assertIn(zaak.identificatie, body_html)
        self.assertIn(zaak.zaaktype.omschrijving, body_html)
        self.assertIn(zaak_url, body_html)
        self.assertIn(config.name, body_html)

    def test_get_nnp_initiator_nnp_id_from_roles(self):
        find_rol_1 = generate_rol(
            RolTypes.niet_natuurlijk_persoon,
            {"innNnpId": "100000001"},
            RolOmschrijving.initiator,
        )
        find_rol_2 = generate_rol(
            RolTypes.niet_natuurlijk_persoon,
            {"innNnpId": "100000002"},
            RolOmschrijving.medeinitiator,
        )
        roles = [
            find_rol_1,
            find_rol_2,
            # duplicate NNP ID
            generate_rol(
                RolTypes.niet_natuurlijk_persoon,
                {"innNnpId": "100000001"},
                RolOmschrijving.medeinitiator,
            ),
            # bad type
            generate_rol(
                RolTypes.natuurlijk_persoon,
                {"innNnpId": "404000001"},
                RolOmschrijving.initiator,
            ),
            # bad description
            generate_rol(
                RolTypes.niet_natuurlijk_persoon,
                {"innNnpId": "404000002"},
                RolOmschrijving.behandelaar,
            ),
            # bad identification
            generate_rol(
                RolTypes.niet_natuurlijk_persoon,
                {"not_the_expected_field": 123},
                RolOmschrijving.initiator,
            ),
        ]
        expected = {"100000001", "100000002"}
        actual = _get_nnp_initiator_nnp_id_from_roles(roles)
        self.assertEqual(set(actual), expected)

    def test_get_np_initiator_bsns_from_roles(self):
        # roles we're interested in
        find_rol_1 = generate_rol(
            RolTypes.natuurlijk_persoon,
            {"inpBsn": "100000001"},
            RolOmschrijving.initiator,
        )
        find_rol_2 = generate_rol(
            RolTypes.natuurlijk_persoon,
            {"inpBsn": "100000002"},
            RolOmschrijving.medeinitiator,
        )
        roles = [
            find_rol_1,
            find_rol_2,
            # add some roles we're not interested in
            #
            # interested but duplicate BSN
            generate_rol(
                RolTypes.natuurlijk_persoon,
                {"inpBsn": "100000001"},
                RolOmschrijving.medeinitiator,
            ),
            # bad type
            generate_rol(
                RolTypes.vestiging,
                {"inpBsn": "404000001"},
                RolOmschrijving.initiator,
            ),
            # bad description
            generate_rol(
                RolTypes.natuurlijk_persoon,
                {"inpBsn": "404000002"},
                RolOmschrijving.behandelaar,
            ),
            # bad identification
            generate_rol(
                RolTypes.natuurlijk_persoon,
                {"not_the_expected_field": 123},
                RolOmschrijving.initiator,
            ),
        ]
        # filtered and de-duplicated
        expected = {
            "100000001",
            "100000002",
        }
        actual = _get_np_initiator_bsns_from_roles(roles)
        self.assertEqual(set(actual), expected)

    def test_get_initiator_users_from_roles(self):
        # users we're interested in
        user_1 = DigidUserFactory(
            bsn="100000001", first_name="user_1", email="user_1@example.com"
        )
        user_2 = DigidUserFactory(
            bsn="100000002", first_name="user_2", email="user_2@example.com"
        )

        # not active
        user_not_active = DigidUserFactory(
            bsn="404000003",
            is_active=False,
            first_name="not_active",
            email="user_not_active@example.com",
        )

        # bad role
        user_bad_role = DigidUserFactory(
            bsn="404000006", first_name="bad_role", email="user_bad_role@example.com"
        )

        # not part of roles
        user_not_a_role = DigidUserFactory(
            bsn="404000007",
            first_name="not_a_role",
            email="user_not_a_role@example.com",
        )

        # not a digid user
        user_no_bsn = UserFactory(
            bsn="", first_name="no_bsn", email="user_no_bsn@example.com"
        )

        # good roles
        role_1 = generate_rol(
            RolTypes.natuurlijk_persoon,
            {"inpBsn": user_1.bsn},
            RolOmschrijving.initiator,
        )
        role_2 = generate_rol(
            RolTypes.natuurlijk_persoon,
            {"inpBsn": user_2.bsn},
            RolOmschrijving.medeinitiator,
        )
        roles = [
            role_1,
            role_2,
            # add some bad roles
            generate_rol(
                RolTypes.natuurlijk_persoon,
                {"inpBsn": user_not_active.bsn},
                RolOmschrijving.initiator,
            ),
            generate_rol(
                RolTypes.natuurlijk_persoon,
                {"inpBsn": user_bad_role.bsn},
                RolOmschrijving.behandelaar,
            ),
            # duplicate with different role
            generate_rol(
                RolTypes.natuurlijk_persoon,
                {"inpBsn": user_1.bsn},
                RolOmschrijving.medeinitiator,
            ),
        ]

        # verify we have a lot of Roles with initiators & bsn's
        check_roles = _get_np_initiator_bsns_from_roles(roles)
        expected_roles = {
            user_1.bsn,
            user_2.bsn,
            user_not_active.bsn,
        }
        self.assertEqual(set(check_roles), expected_roles)

        # of all the Users with Roles only these match all conditions
        expected = {user_1, user_2}
        actual = _get_initiator_users_from_roles(roles, api_group=self.api_group)

        self.assertEqual(set(actual), expected)

    def test_get_np_initiator_bsns_from_roles__limit_access_to_role(self):
        """When limit_access_to_role is set, only roles with that omschrijving are included."""
        initiator_rol = generate_rol(
            RolTypes.natuurlijk_persoon,
            {"inpBsn": "100000001"},
            RolOmschrijving.initiator,
        )
        medeinitiator_rol = generate_rol(
            RolTypes.natuurlijk_persoon,
            {"inpBsn": "100000002"},
            RolOmschrijving.medeinitiator,
        )
        roles = [initiator_rol, medeinitiator_rol]

        actual = _get_np_initiator_bsns_from_roles(
            roles, limit_access_to_role=ZaakBetrokkeneRol.initiator
        )

        self.assertEqual(actual, ["100000001"])

    def test_get_nnp_initiator_nnp_id_from_roles__limit_access_to_role(self):
        """When limit_access_to_role is set, only roles with that omschrijving are included."""
        initiator_rol = generate_rol(
            RolTypes.niet_natuurlijk_persoon,
            {"innNnpId": "100000001"},
            RolOmschrijving.initiator,
        )
        medeinitiator_rol = generate_rol(
            RolTypes.niet_natuurlijk_persoon,
            {"innNnpId": "100000002"},
            RolOmschrijving.medeinitiator,
        )
        roles = [initiator_rol, medeinitiator_rol]

        actual = _get_nnp_initiator_nnp_id_from_roles(
            roles, limit_access_to_role=ZaakBetrokkeneRol.initiator
        )

        self.assertEqual(actual, ["100000001"])

    def test_get_initiator_users_from_roles__limit_access_to_role(self):
        """When limit_access_to_role is set, medeinitiator users are excluded."""
        user_initiator = DigidUserFactory(bsn="100000001")
        user_medeinitiator = DigidUserFactory(bsn="100000002")

        roles = [
            generate_rol(
                RolTypes.natuurlijk_persoon,
                {"inpBsn": user_initiator.bsn},
                RolOmschrijving.initiator,
            ),
            generate_rol(
                RolTypes.natuurlijk_persoon,
                {"inpBsn": user_medeinitiator.bsn},
                RolOmschrijving.medeinitiator,
            ),
        ]

        actual = _get_initiator_users_from_roles(
            roles,
            api_group=self.api_group,
            limit_access_to_role=ZaakBetrokkeneRol.initiator,
        )

        self.assertEqual(actual, [user_initiator])

    def test_get_initiator_users_from_roles__openzaak_120_params(self):
        """
        With the 1.20 parameters, eHerkenning users are matched on KvK number and
        vestigingsnummer, whether or not the group also uses the RSIN.
        """
        rsin = "857587973"
        company = eHerkenningUserFactory(kvk="68750110", rsin=rsin)
        branch = eHerkenningVestigingUserFactory(
            kvk="68750110", rsin=rsin, vestiging="000037178598"
        )
        other_branch = eHerkenningVestigingUserFactory(
            kvk="68750110", rsin=rsin, vestiging="000037178601"
        )
        # never notified: inactive, or a different company
        eHerkenningVestigingUserFactory(
            kvk="68750110", rsin=rsin, vestiging="000038509504", is_active=False
        )
        eHerkenningUserFactory(kvk="68727720", rsin="857567433")

        def rol(description=RolOmschrijving.initiator, **identificatie):
            return generate_rol(
                RolTypes.niet_natuurlijk_persoon,
                {"innNnpId": rsin, **identificatie},
                description,
            )

        branch_rol = rol(kvkNummer="68750110", vestigingsNummer="000037178598")
        other_branch_rol = rol(
            RolOmschrijving.medeinitiator,
            kvkNummer="68750110",
            vestigingsNummer="000037178601",
        )

        for label, roles, limit_access_to_role, expected in (
            ("branch", [branch_rol], "", [company, branch]),
            (
                "several branches",
                [branch_rol, other_branch_rol],
                "",
                [company, branch, other_branch],
            ),
            (
                "limited to initiator",
                [branch_rol, other_branch_rol],
                ZaakBetrokkeneRol.initiator,
                [company, branch],
            ),
            (
                "inactive branch user",
                [rol(kvkNummer="68750110", vestigingsNummer="000038509504")],
                "",
                [company],
            ),
            (
                "no vestigingsnummer",
                [rol(kvkNummer="68750110", vestigingsNummer="")],
                "",
                [company],
            ),
            ("no KvK number", [rol(kvkNummer="", vestigingsNummer="")], "", []),
            (
                "not an initiator",
                [rol(RolOmschrijving.behandelaar, kvkNummer="68750110")],
                "",
                [],
            ),
        ):
            for use_rsin in (True, False):
                with self.subTest(label, use_rsin=use_rsin):
                    api_group = ZGWApiGroupConfigFactory(
                        fetch_eherkenning_zaken_with_rsin=use_rsin,
                        fetch_eherkenning_zaken_with_openzaak_120_params=True,
                    )

                    # assertCountEqual also guards against notifying a user twice
                    self.assertCountEqual(
                        _get_initiator_users_from_roles(
                            roles,
                            api_group=api_group,
                            limit_access_to_role=limit_access_to_role,
                        ),
                        expected,
                    )


class NotificationProcessingResultTestCase(TestCase):
    logger_name = "open_inwoner.openzaak.notifications"

    def test_ignore_logs_at_the_requested_level(self):
        with self.assertLogs(self.logger_name, level="ERROR") as cm:
            result = NotificationProcessingResult.ignore(
                "ignored notification: cannot retrieve zaak",
                level="error",
                zaak_url="https://zaken.nl/api/v1/zaken/1234",
            )

        self.assertTrue(result.ignored)
        self.assertEqual(result.level, "error")
        self.assertIn("cannot retrieve zaak", cm.output[0])

    def test_ignore_falls_back_to_info_for_misspelled_level(self):
        """
        A misspelled level must not raise. `getattr(logger, "eror")` would,
        and that propagates out of the handler and records the notification as
        FAILED, losing the reason it was ignored
        """
        with self.assertLogs(self.logger_name, level="INFO") as cm:
            result = NotificationProcessingResult.ignore(
                "ignored notification: cannot retrieve zaak",
                level="eror",
                zaak_url="https://zaken.nl/api/v1/zaken/1234",
            )

        # the result is still usable and still explains itself
        self.assertTrue(result.ignored)
        self.assertIn("cannot retrieve zaak", str(result))

        logged = "\n".join(cm.output)
        self.assertIn("unknown log level for notification result", logged)
        self.assertIn("cannot retrieve zaak", logged)

    def test_ignore_rejects_non_logging_attributes(self):
        """
        `bind` is a real logger attribute and callable, so a bare
        `getattr(logger, level)` would call it and drop the message entirely
        """
        with self.assertLogs(self.logger_name, level="INFO") as cm:
            NotificationProcessingResult.ignore("ignored notification", level="bind")

        logged = "\n".join(cm.output)
        self.assertIn("unknown log level for notification result", logged)
        self.assertIn("ignored notification", logged)

    def test_ignore_rejects_deprecated_warn_alias(self):
        """
        `warn` works on the logger but is the deprecated stdlib alias; we take
        canonical names only, and say so rather than downgrading silently
        """
        with self.assertLogs(self.logger_name, level="INFO") as cm:
            NotificationProcessingResult.ignore("ignored notification", level="warn")

        self.assertIn("unknown log level for notification result", "\n".join(cm.output))
