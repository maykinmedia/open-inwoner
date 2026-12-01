from dataclasses import dataclass, field, replace

from django.test import SimpleTestCase

from open_inwoner.accounts.choices import DigitalAddressType
from open_inwoner.accounts.contact_details import Address, ContactDetails
from open_inwoner.openklant.reconcile import (
    UNCHANGED,
    Reconciliation,
    RemoteAddress,
    reconcile,
)

EMAIL = DigitalAddressType.email
PHONE = DigitalAddressType.phone

PRIMARY_EMAIL = Address(EMAIL, "me@example.com", True, id=1)
OTHER_EMAIL = Address(EMAIL, "me.other@example.com", False, id=2)
LOCAL = ContactDetails(
    login_type="digid",
    email="me@example.com",
    phonenumber="",
    addresses=(PRIMARY_EMAIL, OTHER_EMAIL),
)
# PRIMARY_EMAIL is linked, OTHER_EMAIL is not
LINKS = {1: "uuid-1"}

REMOTE_PRIMARY_EMAIL = RemoteAddress("uuid-1", EMAIL, "me@example.com", True)


@dataclass
class ReconcileSpec:
    description: str
    remote: tuple[RemoteAddress, ...]
    expected: Reconciliation
    preferred_uuid: str | None = None
    taken_emails: frozenset[str] = field(default_factory=frozenset)


SPECS = (
    ReconcileSpec(
        "nothing changed remotely",
        remote=(REMOTE_PRIMARY_EMAIL,),
        expected=Reconciliation(
            LOCAL, links={"uuid-1": PRIMARY_EMAIL}, preferred_uuid=None
        ),
    ),
    ReconcileSpec(
        "linked address gone remotely is removed, and restored as it holds the "
        "user's email",
        remote=(),
        expected=Reconciliation(
            replace(
                LOCAL,
                addresses=(OTHER_EMAIL, Address(EMAIL, "me@example.com", True)),
            ),
            links={},
            preferred_uuid=None,
            deleted=1,
            restored=1,
        ),
    ),
    ReconcileSpec(
        "linked address gone remotely isn't restored when replaced by a remote "
        "standard address",
        remote=(RemoteAddress("uuid-3", EMAIL, "new@example.com", True),),
        expected=Reconciliation(
            replace(
                LOCAL,
                email="new@example.com",
                addresses=(OTHER_EMAIL, Address(EMAIL, "new@example.com", True)),
            ),
            links={"uuid-3": Address(EMAIL, "new@example.com", True)},
            preferred_uuid=None,
            created=1,
            deleted=1,
        ),
    ),
    ReconcileSpec(
        "linked standard address takes the remote value, as does the user",
        remote=(replace(REMOTE_PRIMARY_EMAIL, value="new@example.com"),),
        expected=Reconciliation(
            replace(
                LOCAL,
                email="new@example.com",
                addresses=(
                    replace(PRIMARY_EMAIL, value="new@example.com"),
                    OTHER_EMAIL,
                ),
            ),
            links={"uuid-1": replace(PRIMARY_EMAIL, value="new@example.com")},
            preferred_uuid=None,
            updated=1,
        ),
    ),
    ReconcileSpec(
        "remote value in use by another user is skipped",
        remote=(replace(REMOTE_PRIMARY_EMAIL, value="Taken@example.com"),),
        taken_emails=frozenset({"taken@example.com"}),
        expected=Reconciliation(
            LOCAL,
            links={"uuid-1": PRIMARY_EMAIL},
            preferred_uuid=None,
            conflicts_skipped=1,
        ),
    ),
    ReconcileSpec(
        "unknown remote address with the value of an unlinked local address is "
        "linked to it; a second one is skipped",
        remote=(
            REMOTE_PRIMARY_EMAIL,
            RemoteAddress("uuid-2", EMAIL, "me.other@example.com", False),
            RemoteAddress("uuid-3", EMAIL, "me.other@example.com", False),
        ),
        expected=Reconciliation(
            LOCAL,
            links={"uuid-1": PRIMARY_EMAIL, "uuid-2": OTHER_EMAIL},
            preferred_uuid=None,
            linked=1,
        ),
    ),
    ReconcileSpec(
        "unknown remote standard address is added as primary, and taken over by "
        "the user",
        remote=(
            REMOTE_PRIMARY_EMAIL,
            RemoteAddress("uuid-4", PHONE, "0612345678", True),
        ),
        expected=Reconciliation(
            replace(
                LOCAL,
                phonenumber="0612345678",
                addresses=(*LOCAL.addresses, Address(PHONE, "0612345678", True)),
            ),
            links={
                "uuid-1": PRIMARY_EMAIL,
                "uuid-4": Address(PHONE, "0612345678", True),
            },
            preferred_uuid=None,
            created=1,
        ),
    ),
    ReconcileSpec(
        "unknown remote address in use by another user is skipped",
        remote=(
            REMOTE_PRIMARY_EMAIL,
            RemoteAddress("uuid-3", EMAIL, "taken@example.com", False),
        ),
        taken_emails=frozenset({"taken@example.com"}),
        expected=Reconciliation(
            LOCAL,
            links={"uuid-1": PRIMARY_EMAIL},
            preferred_uuid=None,
            conflicts_skipped=1,
        ),
    ),
    ReconcileSpec(
        "remote standard address becomes the primary one",
        remote=(
            replace(REMOTE_PRIMARY_EMAIL, is_standard=False),
            RemoteAddress("uuid-2", EMAIL, "me.other@example.com", True),
        ),
        expected=Reconciliation(
            replace(
                LOCAL,
                email="me.other@example.com",
                addresses=(
                    replace(PRIMARY_EMAIL, is_primary=False),
                    replace(OTHER_EMAIL, is_primary=True),
                ),
            ),
            links={
                "uuid-1": replace(PRIMARY_EMAIL, is_primary=False),
                "uuid-2": replace(OTHER_EMAIL, is_primary=True),
            },
            preferred_uuid=None,
            linked=1,
        ),
    ),
    ReconcileSpec(
        "without a remote standard address, the local primary address is kept",
        remote=(replace(REMOTE_PRIMARY_EMAIL, is_standard=False),),
        expected=Reconciliation(
            LOCAL, links={"uuid-1": PRIMARY_EMAIL}, preferred_uuid=None
        ),
    ),
    ReconcileSpec(
        "linked preferred address",
        remote=(REMOTE_PRIMARY_EMAIL,),
        preferred_uuid="uuid-1",
        expected=Reconciliation(
            LOCAL, links={"uuid-1": PRIMARY_EMAIL}, preferred_uuid="uuid-1"
        ),
    ),
    ReconcileSpec(
        "preferred address that isn't linked leaves the preferred address alone",
        remote=(REMOTE_PRIMARY_EMAIL,),
        preferred_uuid="uuid-3",
        expected=Reconciliation(
            LOCAL, links={"uuid-1": PRIMARY_EMAIL}, preferred_uuid=UNCHANGED
        ),
    ),
)


class ReconcileTests(SimpleTestCase):
    def test_reconcile(self):
        for spec in SPECS:
            with self.subTest(spec.description):
                self.assertEqual(
                    reconcile(
                        LOCAL,
                        spec.remote,
                        links=LINKS,
                        preferred_uuid=spec.preferred_uuid,
                        taken_emails=spec.taken_emails,
                    ),
                    spec.expected,
                )


class RemoteAddressTests(SimpleTestCase):
    def test_from_digitaal_adres(self):
        def adres(soort, is_standaard):
            return {
                "uuid": "uuid-1",
                "soortDigitaalAdres": soort,
                "adres": "value",
                "isStandaardAdres": is_standaard,
            }

        specs = (
            ("email", True, RemoteAddress("uuid-1", EMAIL, "value", True)),
            ("telefoonnummer", True, RemoteAddress("uuid-1", PHONE, "value", True)),
            ("overig", False, RemoteAddress("uuid-1", PHONE, "value", False)),
            # Only email addresses and phone numbers can be a standard address
            ("overig", True, RemoteAddress("uuid-1", PHONE, "value", False)),
        )
        for soort, is_standaard, expected in specs:
            with self.subTest(soort=soort, is_standaard=is_standaard):
                self.assertEqual(
                    RemoteAddress.from_digitaal_adres(adres(soort, is_standaard)),
                    expected,
                )
