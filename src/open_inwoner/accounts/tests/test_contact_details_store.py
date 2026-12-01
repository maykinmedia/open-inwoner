from dataclasses import replace

from django.test import TestCase

from open_inwoner.accounts import contact_details_store
from open_inwoner.accounts.choices import DigitalAddressType, LoginTypeChoices
from open_inwoner.accounts.contact_details import (
    Address,
    AddressChanged,
    AddressRemoved,
    ContactDetails,
    EmailVerificationLost,
    FlatValueChanged,
    check_invariants,
    replace_addresses,
    set_primary,
)
from open_inwoner.accounts.models import User

from .factories import DigitalAddressFactory, UserFactory

EMAIL = DigitalAddressType.email
PHONE = DigitalAddressType.phone


def stored_rows(user: User) -> list[tuple]:
    return list(
        user.digital_addresses.order_by("pk").values_list(
            "pk", "type", "value", "is_standard_for_type", "login_type"
        )
    )


def assert_contact_details_consistent(testcase: TestCase, user: User) -> None:
    """The stored contact details of ``user`` follow all rules."""
    testcase.assertEqual(check_invariants(contact_details_store.load(user)), ())
    testcase.assertFalse(
        user.digital_addresses.exclude(login_type=user.login_type).exists()
    )


class ContactDetailsStoreTests(TestCase):
    def setUp(self):
        self.user = UserFactory(email="me@example.com", phonenumber="0612345678")
        self.primary_email = DigitalAddressFactory(
            user=self.user, value="me@example.com", is_standard_for_type=True
        )
        self.other_email = DigitalAddressFactory(
            user=self.user, value="me.other@example.com"
        )

    def test_load(self):
        self.assertEqual(
            contact_details_store.load(self.user),
            ContactDetails(
                login_type=LoginTypeChoices.default,
                email="me@example.com",
                phonenumber="0612345678",
                addresses=(
                    Address(EMAIL, "me@example.com", True, id=self.primary_email.pk),
                    Address(
                        EMAIL, "me.other@example.com", False, id=self.other_email.pk
                    ),
                ),
            ),
        )

    def test_set_primary_updates_rows_and_user(self):
        contact_details_store.update(
            self.user, lambda d: set_primary(d, EMAIL, "new@example.com")
        )
        contact_details_store.update(
            self.user, lambda d: set_primary(d, PHONE, "0611111111")
        )

        self.user.refresh_from_db()
        self.assertEqual(
            (self.user.email, self.user.phonenumber),
            ("new@example.com", "0611111111"),
        )
        rows = stored_rows(self.user)
        self.assertEqual(
            rows[:2],
            [
                (
                    self.primary_email.pk,
                    EMAIL,
                    "new@example.com",
                    True,
                    LoginTypeChoices.default,
                ),
                (
                    self.other_email.pk,
                    EMAIL,
                    "me.other@example.com",
                    False,
                    LoginTypeChoices.default,
                ),
            ],
        )
        self.assertEqual(
            rows[2][1:], (PHONE, "0611111111", True, LoginTypeChoices.default)
        )
        assert_contact_details_consistent(self, self.user)

    def test_swapping_primary_keeps_rows(self):
        # Demotion has to be written before promotion (one primary per type)
        contact_details_store.update(
            self.user,
            lambda d: replace_addresses(
                d,
                EMAIL,
                (
                    replace(d.addresses[0], is_primary=False),
                    replace(d.addresses[1], is_primary=True),
                ),
            ),
        )

        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "me.other@example.com")
        self.assertEqual(
            stored_rows(self.user),
            [
                (
                    self.primary_email.pk,
                    EMAIL,
                    "me@example.com",
                    False,
                    LoginTypeChoices.default,
                ),
                (
                    self.other_email.pk,
                    EMAIL,
                    "me.other@example.com",
                    True,
                    LoginTypeChoices.default,
                ),
            ],
        )

    def test_value_of_removed_address_can_be_reused_in_same_update(self):
        # Deletion has to be written before the update (unique value per user)
        contact_details_store.update(
            self.user,
            lambda d: replace_addresses(
                d, EMAIL, (replace(d.addresses[0], value="me.other@example.com"),)
            ),
        )

        self.assertEqual(
            stored_rows(self.user),
            [
                (
                    self.primary_email.pk,
                    EMAIL,
                    "me.other@example.com",
                    True,
                    LoginTypeChoices.default,
                )
            ],
        )

    def test_login_type_of_rows_follows_user(self):
        User.objects.filter(pk=self.user.pk).update(login_type=LoginTypeChoices.oidc)

        self.user.sync_digital_addresses_login_type()

        self.assertEqual(
            {row[-1] for row in stored_rows(self.user)}, {LoginTypeChoices.oidc}
        )
        self.assertEqual(self.user.login_type, LoginTypeChoices.oidc)

    def test_update_email_on_user(self):
        self.user.update_email("Me.Other@Example.com")

        self.assertEqual(self.user.email, "Me.Other@Example.com")
        self.assertEqual(
            stored_rows(self.user),
            [
                (
                    self.primary_email.pk,
                    EMAIL,
                    "Me.Other@Example.com",
                    True,
                    LoginTypeChoices.default,
                )
            ],
        )

    def test_update_returns_what_changed(self):
        User.objects.filter(pk=self.user.pk).update(verified_email="me@example.com")

        events = contact_details_store.update(
            self.user, lambda d: set_primary(d, EMAIL, "me.other@example.com")
        )

        self.assertEqual(
            events,
            (
                AddressRemoved(
                    Address(
                        EMAIL, "me.other@example.com", False, id=self.other_email.pk
                    )
                ),
                AddressChanged(
                    Address(EMAIL, "me@example.com", True, id=self.primary_email.pk),
                    Address(
                        EMAIL, "me.other@example.com", True, id=self.primary_email.pk
                    ),
                ),
                FlatValueChanged(EMAIL, "me@example.com", "me.other@example.com"),
                EmailVerificationLost("me@example.com", "me.other@example.com"),
            ),
        )
        self.assertFalse(self.user.has_verified_email())
