from dataclasses import replace

from django.test import SimpleTestCase

from open_inwoner.accounts.choices import DigitalAddressType
from open_inwoner.accounts.contact_details import (
    Address,
    AddressAdded,
    AddressChanged,
    AddressRemoved,
    ContactDetails,
    EmailVerificationLost,
    FlatValueChanged,
    changes,
    check_invariants,
    clear_primary,
    replace_addresses,
    set_primary,
)

EMAIL = DigitalAddressType.email
PHONE = DigitalAddressType.phone

PRIMARY_EMAIL = Address(EMAIL, "me@example.com", True, id=1)
OTHER_EMAIL = Address(EMAIL, "me.other@example.com", False, id=2)
PRIMARY_PHONE = Address(PHONE, "0612345678", True, id=3)
OTHER_PHONE = Address(PHONE, "0611111111", False, id=4)

DETAILS = ContactDetails(
    login_type="default",
    email="me@example.com",
    phonenumber="0612345678",
    addresses=(PRIMARY_EMAIL, OTHER_EMAIL, PRIMARY_PHONE, OTHER_PHONE),
)


class SetPrimaryTests(SimpleTestCase):
    def test_set_primary(self):
        specs = (
            (
                "new email updates the primary address in place",
                set_primary(DETAILS, EMAIL, "new@example.com"),
                replace(
                    DETAILS,
                    email="new@example.com",
                    addresses=(
                        replace(PRIMARY_EMAIL, value="new@example.com"),
                        OTHER_EMAIL,
                        PRIMARY_PHONE,
                        OTHER_PHONE,
                    ),
                ),
            ),
            (
                "additional address with the same email (any case) is removed",
                set_primary(DETAILS, EMAIL, "Me.Other@Example.com"),
                replace(
                    DETAILS,
                    email="Me.Other@Example.com",
                    addresses=(
                        replace(PRIMARY_EMAIL, value="Me.Other@Example.com"),
                        PRIMARY_PHONE,
                        OTHER_PHONE,
                    ),
                ),
            ),
            (
                "additional phone number with the same value is removed",
                set_primary(DETAILS, PHONE, "0611111111"),
                replace(
                    DETAILS,
                    phonenumber="0611111111",
                    addresses=(
                        PRIMARY_EMAIL,
                        OTHER_EMAIL,
                        replace(PRIMARY_PHONE, value="0611111111"),
                    ),
                ),
            ),
            (
                "without a primary address, one is added",
                set_primary(
                    replace(DETAILS, addresses=(OTHER_EMAIL,)),
                    EMAIL,
                    "new@example.com",
                ),
                replace(
                    DETAILS,
                    email="new@example.com",
                    addresses=(OTHER_EMAIL, Address(EMAIL, "new@example.com", True)),
                ),
            ),
        )
        for description, actual, expected in specs:
            with self.subTest(description):
                self.assertEqual(actual, expected)


class ClearPrimaryTests(SimpleTestCase):
    def test_clear_primary(self):
        self.assertEqual(
            clear_primary(DETAILS, PHONE),
            replace(
                DETAILS,
                phonenumber="",
                addresses=(PRIMARY_EMAIL, OTHER_EMAIL, OTHER_PHONE),
            ),
        )


class ReplaceAddressesTests(SimpleTestCase):
    def test_replace_addresses(self):
        swapped = (
            replace(OTHER_EMAIL, is_primary=True),
            replace(PRIMARY_EMAIL, is_primary=False),
        )
        specs = (
            (
                "flat field follows the new primary address",
                replace_addresses(DETAILS, EMAIL, swapped),
                replace(
                    DETAILS,
                    email="me.other@example.com",
                    addresses=(PRIMARY_PHONE, OTHER_PHONE, *swapped),
                ),
            ),
            (
                "without a primary address, the flat field is left alone",
                replace_addresses(DETAILS, PHONE, ()),
                replace(DETAILS, addresses=(PRIMARY_EMAIL, OTHER_EMAIL)),
            ),
        )
        for description, actual, expected in specs:
            with self.subTest(description):
                self.assertEqual(actual, expected)

    def test_addresses_of_another_type_are_rejected(self):
        with self.assertRaises(ValueError):
            replace_addresses(DETAILS, EMAIL, (PRIMARY_PHONE,))


class CheckInvariantsTests(SimpleTestCase):
    def test_check_invariants(self):
        specs = (
            ("consistent", DETAILS, ()),
            (
                "two primary addresses",
                replace(
                    DETAILS,
                    addresses=(PRIMARY_EMAIL, replace(OTHER_EMAIL, is_primary=True)),
                    phonenumber="",
                ),
                ("email: more than one primary address",),
            ),
            (
                "same email twice, ignoring case",
                replace(
                    DETAILS,
                    addresses=(
                        PRIMARY_EMAIL,
                        replace(OTHER_EMAIL, value="Me@Example.com"),
                    ),
                    phonenumber="",
                ),
                ("email: the same address is listed more than once",),
            ),
            (
                "primary address differs from the user",
                replace(DETAILS, email="other@example.com"),
                ("email: the primary address differs from the user",),
            ),
            (
                "user's phone number without primary address",
                replace(DETAILS, addresses=(PRIMARY_EMAIL,)),
                ("phone: the user's value has no primary address",),
            ),
            (
                "placeholder email doesn't need a primary address",
                ContactDetails(
                    login_type="digid", email="generated@example.org", phonenumber=""
                ),
                (),
            ),
        )
        for description, details, expected in specs:
            with self.subTest(description):
                self.assertEqual(check_invariants(details), expected)


class ChangesTests(SimpleTestCase):
    def test_changes(self):
        verified = replace(DETAILS, verified_email="Me@Example.com")
        specs = (
            ("nothing changed", DETAILS, DETAILS, ()),
            (
                "new primary email (in place) replaces the additional one",
                DETAILS,
                set_primary(DETAILS, EMAIL, "me.other@example.com"),
                (
                    AddressRemoved(OTHER_EMAIL),
                    AddressChanged(
                        PRIMARY_EMAIL,
                        replace(PRIMARY_EMAIL, value="me.other@example.com"),
                    ),
                    FlatValueChanged(EMAIL, "me@example.com", "me.other@example.com"),
                ),
            ),
            (
                "added phone number",
                replace(DETAILS, phonenumber="", addresses=(PRIMARY_EMAIL,)),
                set_primary(
                    replace(DETAILS, phonenumber="", addresses=(PRIMARY_EMAIL,)),
                    PHONE,
                    "0612345678",
                ),
                (
                    AddressAdded(Address(PHONE, "0612345678", True)),
                    FlatValueChanged(PHONE, "", "0612345678"),
                ),
            ),
            (
                "verified email changed",
                verified,
                set_primary(verified, EMAIL, "new@example.com"),
                (
                    AddressChanged(
                        PRIMARY_EMAIL, replace(PRIMARY_EMAIL, value="new@example.com")
                    ),
                    FlatValueChanged(EMAIL, "me@example.com", "new@example.com"),
                    EmailVerificationLost("Me@Example.com", "new@example.com"),
                ),
            ),
            (
                "verified email changed in capitalisation only",
                verified,
                set_primary(verified, EMAIL, "ME@example.com"),
                (
                    AddressChanged(
                        PRIMARY_EMAIL, replace(PRIMARY_EMAIL, value="ME@example.com")
                    ),
                    FlatValueChanged(EMAIL, "me@example.com", "ME@example.com"),
                ),
            ),
        )
        for description, old, new, expected in specs:
            with self.subTest(description):
                self.assertEqual(changes(old, new), expected)

    def test_unknown_address_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            changes(
                DETAILS,
                replace(
                    DETAILS,
                    addresses=(*DETAILS.addresses, replace(OTHER_EMAIL, id=99)),
                ),
            )
