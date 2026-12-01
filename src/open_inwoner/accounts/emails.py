"""
The rules for users' email addresses, as pure functions.

Whether an email is taken is decided over the uses of that email fetched up
front (see ``User.email_uses``), so the rules can be applied to many values
with one query, and tested without a database.
"""

import enum
from collections.abc import Iterable
from dataclasses import dataclass

from .choices import LoginTypeChoices

# Domains of the placeholder emails generated for users that log in without
# providing an email (bsn, kvk, oidc). See User.has_usable_email.
PLACEHOLDER_EMAIL_SUFFIXES = ("@example.org", "@localhost")


def is_placeholder_email(value: str) -> bool:
    """Whether ``value`` is a generated placeholder rather than a real email."""
    return value.lower().endswith(PLACEHOLDER_EMAIL_SUFFIXES)


def is_verified_email(email: str, verified_email: str) -> bool:
    """
    Whether ``email`` was verified (``verified_email`` being the address the
    verification was done for). Email addresses are treated as
    case-insensitive (as for login and uniqueness), so a change in
    capitalisation keeps the verification.
    """
    return verified_email != "" and email.lower() == verified_email.lower()


# Users with these login types may share an email with each other (but not with
# users of another login type).
EMAIL_SHAREABLE_LOGIN_TYPES = (LoginTypeChoices.digid, LoginTypeChoices.eherkenning)


def email_key(value: str) -> str:
    """The value emails are compared by: they are case-insensitive."""
    return value.lower()


@dataclass(frozen=True)
class EmailUse:
    """An email of a user: its ``User.email`` or an email DigitalAddress."""

    email: str
    user_id: int
    # Of the user, not the denormalised one of a DigitalAddress
    login_type: str
    # Whether this is the user's ``User.email`` (the email it logs in with)
    is_user_email: bool
    is_active: bool = True
    bsn: str = ""


def may_share_email(login_type: str, other_login_type: str) -> bool:
    return (
        login_type in EMAIL_SHAREABLE_LOGIN_TYPES
        and other_login_type in EMAIL_SHAREABLE_LOGIN_TYPES
    )


def _uses_by_others(
    value: str, user_id: int | None, uses: Iterable[EmailUse]
) -> list[EmailUse]:
    key = email_key(value)
    return [u for u in uses if email_key(u.email) == key and u.user_id != user_id]


def is_email_taken(
    value: str, *, user_id: int | None, login_type: str, uses: Iterable[EmailUse]
) -> bool:
    """
    Whether ``value`` is already in use by another user than ``user_id`` (None
    for a new user) with ``login_type``, ignoring capitalisation.

    Users with a login type in ``EMAIL_SHAREABLE_LOGIN_TYPES`` may share an
    email with each other, but never with a user of another login type. Users
    of any other login type may not share an email with anyone.
    """
    return bool(value) and any(
        not may_share_email(login_type, use.login_type)
        for use in _uses_by_others(value, user_id, uses)
    )


class EmailProblem(enum.Enum):
    TAKEN = "taken"
    DEACTIVATED = "deactivated"


def email_problem(
    value: str,
    *,
    user_id: int | None,
    login_type: str,
    bsn: str,
    uses: Iterable[EmailUse],
) -> EmailProblem | None:
    """
    Whether a user may take ``value`` as its email (see ``is_email_taken``).

    An email that a deactivated account with the same BSN logs in with is
    rejected as such, so the user can be told so.
    """
    uses = tuple(uses)
    if bsn and any(
        use.is_user_email and use.bsn == bsn and not use.is_active
        for use in _uses_by_others(value, user_id, uses)
    ):
        return EmailProblem.DEACTIVATED
    if is_email_taken(value, user_id=user_id, login_type=login_type, uses=uses):
        return EmailProblem.TAKEN
    return None
