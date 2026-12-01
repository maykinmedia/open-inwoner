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
