# Domains of the placeholder emails generated for users that log in without
# providing an email (bsn, kvk, oidc). See User.has_usable_email.
PLACEHOLDER_EMAIL_SUFFIXES = ("@example.org", "@localhost")


def is_placeholder_email(value: str) -> bool:
    """Whether ``value`` is a generated placeholder rather than a real email."""
    return value.lower().endswith(PLACEHOLDER_EMAIL_SUFFIXES)
