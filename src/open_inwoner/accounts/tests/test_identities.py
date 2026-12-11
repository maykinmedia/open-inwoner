from dataclasses import dataclass
from typing import Any

from django.core.exceptions import SuspiciousOperation
from django.test import SimpleTestCase

from open_inwoner.accounts.choices import LoginTypeChoices
from open_inwoner.accounts.identities import (
    DigiDIdentity,
    EHerkenningIdentity,
    EIDASIdentity,
    OIDCIdentity,
    parse_digid_claims,
    parse_eherkenning_claims,
    parse_eidas_claims,
    parse_oidc_claims,
)
from open_inwoner.utils.hash import generate_email_from_string

from .oidc_factories import EIDAS_IDENTITY_SETTINGS

DIGID_IDENTITY_SETTINGS = {"bsn_claim_path": ["bsn"]}
EHERKENNING_IDENTITY_SETTINGS = {
    "identifier_type_claim_path": ["name_qualifier"],
    "legal_subject_claim_path": ["kvk"],
    "branch_number_claim_path": ["vestiging"],
}


@dataclass(frozen=True)
class ParseSpec:
    """Parsing ``claims`` should return ``expected``, or raise with ``error`` in
    its message."""

    description: str
    claims: dict[str, Any]
    expected: Any = None
    error: str | None = None


class ParseSpecMixin:
    def assertParses(self, parse, specs: tuple[ParseSpec, ...]):
        for spec in specs:
            with self.subTest(spec.description):
                if spec.error is None:
                    self.assertEqual(parse(spec.claims), spec.expected)
                else:
                    with self.assertRaises(SuspiciousOperation) as cm:
                        parse(spec.claims)
                    self.assertIn(spec.error, str(cm.exception))


class ParseOIDCClaimsTests(SimpleTestCase):
    def test_parse(self):
        specs = (
            ("email claim", {"email": "jane@example.com"}, "jane@example.com"),
            ("empty email claim is kept", {"email": ""}, ""),
            (
                "missing email claim gives placeholder",
                {},
                generate_email_from_string("sub-1"),
            ),
        )
        for description, claims, email in specs:
            with self.subTest(description):
                self.assertEqual(
                    parse_oidc_claims(claims, oidc_id="sub-1"),
                    OIDCIdentity(oidc_id="sub-1", email=email),
                )


class ParseDigiDClaimsTests(ParseSpecMixin, SimpleTestCase):
    def test_parse(self):
        self.assertParses(
            lambda claims: parse_digid_claims(claims, DIGID_IDENTITY_SETTINGS),
            (
                ParseSpec("bsn", {"bsn": "123456782"}, DigiDIdentity("123456782")),
                ParseSpec("missing bsn", {}, error="BSN claim"),
                ParseSpec("empty bsn", {"bsn": ""}, error="BSN claim"),
            ),
        )

    def test_placeholder_email(self):
        self.assertEqual(
            DigiDIdentity("123456782").placeholder_email,
            generate_email_from_string("123456782", domain="localhost"),
        )


class ParseEHerkenningClaimsTests(ParseSpecMixin, SimpleTestCase):
    def test_parse(self):
        self.assertParses(
            lambda claims: parse_eherkenning_claims(
                claims, EHERKENNING_IDENTITY_SETTINGS
            ),
            (
                ParseSpec(
                    "kvk only", {"kvk": "12345678"}, EHerkenningIdentity("12345678")
                ),
                ParseSpec(
                    "kvk and vestiging",
                    {"kvk": "12345678", "vestiging": "123456789012"},
                    EHerkenningIdentity("12345678", "123456789012"),
                ),
                ParseSpec(
                    "empty vestiging",
                    {"kvk": "12345678", "vestiging": None},
                    EHerkenningIdentity("12345678"),
                ),
                ParseSpec("missing kvk", {"vestiging": "1"}, error="legal subject"),
            ),
        )

    def test_placeholder_email(self):
        self.assertEqual(
            EHerkenningIdentity("12345678", "123456789012").placeholder_email,
            generate_email_from_string("12345678123456789012", domain="localhost"),
        )


class ParseEIDASClaimsTests(ParseSpecMixin, SimpleTestCase):
    def test_parse(self):
        self.assertParses(
            lambda claims: parse_eidas_claims(claims, EIDAS_IDENTITY_SETTINGS),
            (
                # Persons
                ParseSpec(
                    "person with bsn",
                    {
                        "pseudo_id": "p",
                        "bsn": "123456789",
                        "first_name": "John",
                        "family_name": "Doe",
                    },
                    EIDASIdentity(
                        pseudo_id="p",
                        login_type=LoginTypeChoices.eidas_person_bsn,
                        first_name="John",
                        last_name="Doe",
                        bsn="123456789",
                    ),
                ),
                ParseSpec(
                    "person without bsn",
                    {"pseudo_id": "p", "first_name": "Jane", "family_name": "Smith"},
                    EIDASIdentity(
                        pseudo_id="p",
                        login_type=LoginTypeChoices.eidas_person_pseudo_id,
                        first_name="Jane",
                        last_name="Smith",
                    ),
                ),
                ParseSpec(
                    "person without first name",
                    {"pseudo_id": "p", "family_name": "Doe"},
                    EIDASIdentity(
                        pseudo_id="p",
                        login_type=LoginTypeChoices.eidas_person_pseudo_id,
                        last_name="Doe",
                    ),
                ),
                ParseSpec(
                    "person without family name",
                    {"pseudo_id": "p", "first_name": "John"},
                    EIDASIdentity(
                        pseudo_id="p",
                        login_type=LoginTypeChoices.eidas_person_pseudo_id,
                        first_name="John",
                    ),
                ),
                # Companies
                ParseSpec(
                    "company",
                    {
                        "pseudo_id": "p",
                        "company_name": "Acme",
                        "legal_entity": "NL123456789B01",
                    },
                    EIDASIdentity(
                        pseudo_id="p",
                        login_type=LoginTypeChoices.eidas_company,
                        company_name="Acme",
                        company_id="NL123456789B01",
                    ),
                ),
                ParseSpec(
                    "company claims take precedence over person claims",
                    {
                        "pseudo_id": "p",
                        "company_name": "Acme",
                        "legal_entity": "12345678",
                        "first_name": "John",
                        "family_name": "Doe",
                        "bsn": "987654321",
                    },
                    EIDASIdentity(
                        pseudo_id="p",
                        login_type=LoginTypeChoices.eidas_company,
                        company_name="Acme",
                        company_id="12345678",
                    ),
                ),
                # Invalid claims
                ParseSpec("empty claims", {}, error="pseudo identifier"),
                ParseSpec(
                    "missing pseudo id",
                    {"first_name": "John", "family_name": "Doe"},
                    error="pseudo identifier",
                ),
                ParseSpec(
                    "only pseudo id",
                    {"pseudo_id": "p"},
                    error="identifying information",
                ),
                ParseSpec(
                    "company name without legal entity",
                    {"pseudo_id": "p", "company_name": "Acme"},
                    error="company_name=present, legal_entity_id=missing",
                ),
                ParseSpec(
                    "legal entity without company name",
                    {"pseudo_id": "p", "legal_entity": "12345678"},
                    error="company_name=missing, legal_entity_id=present",
                ),
            ),
        )

    def test_parse_with_nested_claim_paths(self):
        identity_settings = EIDAS_IDENTITY_SETTINGS | {
            "legal_subject_pseudo_identifier_claim_path": ["nested", "pseudo", "id"],
            "legal_subject_first_name_claim_path": ["person", "firstName"],
            "legal_subject_family_name_claim_path": ["person", "familyName"],
        }
        claims = {
            "nested": {"pseudo": {"id": "nested-pseudo-id"}},
            "person": {"firstName": "John", "familyName": "Doe"},
        }

        self.assertEqual(
            parse_eidas_claims(claims, identity_settings),
            EIDASIdentity(
                pseudo_id="nested-pseudo-id",
                login_type=LoginTypeChoices.eidas_person_pseudo_id,
                first_name="John",
                last_name="Doe",
            ),
        )

    def test_user_fields(self):
        email = generate_email_from_string("p", domain="localhost")
        specs = (
            (
                EIDASIdentity(
                    pseudo_id="p",
                    login_type=LoginTypeChoices.eidas_person_bsn,
                    first_name="John",
                    last_name="Doe",
                    bsn="123456789",
                ),
                {
                    "eidas_pseudo_id": "p",
                    "email": email,
                    "login_type": LoginTypeChoices.eidas_person_bsn,
                    "first_name": "John",
                    "last_name": "Doe",
                    "bsn": "123456789",
                },
            ),
            # Without a BSN, a previously stored BSN is left alone
            (
                EIDASIdentity(
                    pseudo_id="p",
                    login_type=LoginTypeChoices.eidas_person_pseudo_id,
                    first_name="Jane",
                ),
                {
                    "eidas_pseudo_id": "p",
                    "email": email,
                    "login_type": LoginTypeChoices.eidas_person_pseudo_id,
                    "first_name": "Jane",
                    "last_name": "",
                },
            ),
            # Person fields are left alone for companies
            (
                EIDASIdentity(
                    pseudo_id="p",
                    login_type=LoginTypeChoices.eidas_company,
                    company_name="Acme",
                    company_id="12345678",
                ),
                {
                    "eidas_pseudo_id": "p",
                    "email": email,
                    "login_type": LoginTypeChoices.eidas_company,
                    "company_name": "Acme",
                    "eidas_company_id": "12345678",
                },
            ),
        )
        for identity, expected in specs:
            with self.subTest(identity.login_type):
                self.assertEqual(identity.user_fields(), expected)
