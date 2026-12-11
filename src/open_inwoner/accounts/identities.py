"""
Typed identities of users logging in via an external identity provider, and the
functions that parse them from OIDC claims.

Parsing touches neither the database nor the request, so claim handling can be
tested with plain dicts. Resolving an identity to a user (find, link or create)
is done by the ``User.objects.*`` methods in :mod:`open_inwoner.accounts.managers`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from django.core.exceptions import SuspiciousOperation

import structlog
from glom import Path, glom
from mozilla_django_oidc_db.typing import JSONObject

from open_inwoner.utils.hash import generate_email_from_string

from .choices import LoginTypeChoices

logger = structlog.stdlib.get_logger(__name__)

IdentitySettings = Mapping[str, Sequence[str]]


def _claim(claims: JSONObject, path: Sequence[str]) -> Any:
    return glom(claims, Path(*path), default=None)


@dataclass(frozen=True)
class OIDCIdentity:
    """A user logging in via the generic (admin) OIDC provider."""

    oidc_id: str
    # The email claim as provided (possibly empty), or a generated placeholder
    # when the claim is absent.
    email: str | None


def parse_oidc_claims(claims: JSONObject, *, oidc_id: str) -> OIDCIdentity:
    """
    The OIDC id is extracted by the admin plugin using its configured claim
    mapping, so it is passed in.
    """
    email = (
        claims["email"] if "email" in claims else generate_email_from_string(oidc_id)
    )
    return OIDCIdentity(oidc_id=oidc_id, email=email)


@dataclass(frozen=True)
class DigiDIdentity:
    bsn: str

    @property
    def placeholder_email(self) -> str:
        return generate_email_from_string(self.bsn, domain="localhost")


def parse_digid_claims(
    claims: JSONObject, identity_settings: IdentitySettings
) -> DigiDIdentity:
    bsn = _claim(claims, identity_settings["bsn_claim_path"])
    if not bsn:
        raise SuspiciousOperation(
            "Claims did not include a value for the configured BSN claim"
        )
    return DigiDIdentity(bsn=bsn)


@dataclass(frozen=True)
class EHerkenningIdentity:
    # May in fact be an RSIN, see parse_eherkenning_claims()
    kvk: str
    # Empty when the login is not restricted to a branch
    vestiging: str = ""

    @property
    def placeholder_email(self) -> str:
        return generate_email_from_string(self.kvk + self.vestiging, domain="localhost")


def parse_eherkenning_claims(
    claims: JSONObject, identity_settings: IdentitySettings
) -> EHerkenningIdentity:
    kvk_or_rsin = _claim(claims, identity_settings["legal_subject_claim_path"])
    vestiging = _claim(claims, identity_settings["branch_number_claim_path"])
    identifier_type = _claim(claims, identity_settings["identifier_type_claim_path"])

    if not kvk_or_rsin:
        raise SuspiciousOperation(
            "Claims did not include a value for the configured legal subject claim"
        )

    # TODO: The user may be using a broker which provides RSIN rather than KvK,
    # a scenario for which we are not equipped. Our usual model just assumes that
    # the identifier claim is KvK, even if it's actually an RSIN. This is hard to
    # check for, because there is no fixed convention as to the naming of the OIDC
    # claims. In theory, they should match the SAML claims verbatim:
    #
    #   urn:etoegang:1.9:EntityConcernedID:KvKnr
    #   urn:etoegang:1.9:EntityConcernedID:RSIN
    #
    # But there is no guarantee this mapping will be used, so it's difficult to
    # raise confidently. Instead, for now, we log this so we can detect it early.
    #
    # The proper solution would be to directly support RSIN as the identifier, hence
    # the TODO.
    if identifier_type and "kvk" not in identifier_type.lower():
        logger.warning(
            "eHerkenning OIDC backend possibly configured to use an identifier "
            "type claim which does not point to KvK",
            identifier_type=identifier_type,
        )

    return EHerkenningIdentity(kvk=kvk_or_rsin, vestiging=vestiging or "")


@dataclass(frozen=True)
class EIDASIdentity:
    pseudo_id: str
    login_type: LoginTypeChoices
    first_name: str = ""
    last_name: str = ""
    bsn: str = ""
    company_name: str = ""
    company_id: str = ""

    @property
    def placeholder_email(self) -> str:
        return generate_email_from_string(self.pseudo_id, domain="localhost")

    def user_fields(self) -> dict[str, str]:
        """
        The user fields set from this identity, both on creation and on every
        subsequent login. Fields that don't apply to the login type are left
        alone (e.g. a person without a BSN keeps a previously stored BSN).
        """
        fields = {
            "eidas_pseudo_id": self.pseudo_id,
            "email": self.placeholder_email,
            "login_type": self.login_type,
        }
        if self.login_type == LoginTypeChoices.eidas_company:
            return fields | {
                "company_name": self.company_name,
                "eidas_company_id": self.company_id,
            }

        fields |= {"first_name": self.first_name, "last_name": self.last_name}
        if self.bsn:
            fields["bsn"] = self.bsn
        return fields


def parse_eidas_claims(
    claims: JSONObject, identity_settings: IdentitySettings
) -> EIDASIdentity:
    def claim(setting: str) -> Any:
        return _claim(claims, identity_settings[setting])

    pseudo_id = claim("legal_subject_pseudo_identifier_claim_path")
    bsn = claim("legal_subject_bsn_identifier_claim_path")
    company_name = claim("company_name_claim_path")
    company_id = claim("legal_entity_identifier_claim_path")
    first_name = claim("legal_subject_first_name_claim_path")
    family_name = claim("legal_subject_family_name_claim_path")

    logger.info("eidas_oidc_claims_received", claim_keys=list(claims.keys()))

    if not pseudo_id:
        raise SuspiciousOperation(
            "Claims did not include a value for the configured pseudo identifier claim. "
            "Pseudo identifier is required for all eIDAS authentications."
        )

    # Validate that at least one identifying claim is present (excluding pseudo_id).
    # This is mainly a matter of defensive programming: although there are required
    # attributes, these may nevertheless be missing due to e.g. missing scopes in
    # in the configuration. We catch that early and report an error.
    if not any((bsn, company_name, company_id, first_name, family_name)):
        logger.error(
            "eIDAS claims did not contain any identifying information",
            available_claim_keys=list(claims.keys()),
        )
        raise SuspiciousOperation(
            "eIDAS claims did not contain any identifying information. "
            "Expected at least one of: BSN, company name + legal entity ID, or first/family name. "
            f"Available claim keys: {', '.join(claims.keys())}. "
            f"Check the claim path configuration in the admin."
        )

    # Try company first, as the required fields are unambiguous
    if company_name or company_id:
        if not (company_name and company_id):
            raise SuspiciousOperation(
                "eIDAS company claims must include both company name and legal entity ID. "
                f"Received: company_name={'present' if company_name else 'missing'}, "
                f"legal_entity_id={'present' if company_id else 'missing'}."
            )
        return EIDASIdentity(
            pseudo_id=pseudo_id,
            login_type=LoginTypeChoices.eidas_company,
            company_name=company_name,
            company_id=company_id,
        )

    # Assume this is a person
    return EIDASIdentity(
        pseudo_id=pseudo_id,
        login_type=(
            LoginTypeChoices.eidas_person_bsn
            if bsn
            else LoginTypeChoices.eidas_person_pseudo_id
        ),
        first_name=first_name or "",
        last_name=family_name or "",
        bsn=bsn or "",
    )
