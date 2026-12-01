from django.core.exceptions import ValidationError
from django.test import TestCase

from open_inwoner.accounts.choices import DigitalAddressType, LoginTypeChoices
from open_inwoner.accounts.identities import (
    DigiDIdentity,
    EHerkenningIdentity,
    EIDASIdentity,
    OIDCIdentity,
)
from open_inwoner.accounts.models import User

from .factories import DigidUserFactory, UserFactory, eHerkenningUserFactory


class UserManagerTests(TestCase):
    def test_create_superuser(self):
        user = User.objects.create_superuser("god@heaven.com", "praisejebus")
        self.assertIsNotNone(user.pk)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertEqual(user.email, "god@heaven.com")
        self.assertTrue(user.check_password("praisejebus"))
        self.assertNotEqual(user.password, "praisejebus")

    def test_create_user(self):
        user = User.objects.create_user("infidel")
        self.assertIsNotNone(user.pk)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.has_usable_password())


class UserQueryTests(TestCase):
    def test_having_usable_email(self):
        expected = [
            UserFactory(first_name="usable_1", email="usable@example.com"),
            UserFactory(first_name="usable_2", email="org-domain@prefix-example.org"),
        ]

        # bad
        UserFactory(first_name="placeholder", email="placeholder@example.org")
        UserFactory(first_name="empty", email="")

        actual = User.objects.having_usable_email()
        self.assertEqual(set(list(actual)), set(expected))


class TestEHerkenningManager(TestCase):
    def setUp(self):
        self.user_kvk_without_vestiging = eHerkenningUserFactory(
            kvk="12345678",
            vestiging="",
        )
        self.user_kvk_with_vestiging = eHerkenningUserFactory(
            kvk="12345678",
            vestiging="00123456789",
        )
        self.another_user_without_kvk_vestiging = eHerkenningUserFactory(
            kvk="87654321",
            vestiging="",
        )

        # Create a regular user (not eHerkenning)
        self.regular_user = UserFactory(
            kvk="12345678", vestiging="", login_type=LoginTypeChoices.default
        )

        self.manager = User.eherkenning_objects

    def test_get_queryset(self):
        """Test that get_queryset only returns eherkenning users"""
        queryset = self.manager.get_queryset()

        # Should return 3 users (all eherkenning users)
        self.assertEqual(
            list(queryset),
            [
                self.user_kvk_without_vestiging,
                self.user_kvk_with_vestiging,
                self.another_user_without_kvk_vestiging,
            ],
        )

        # The regular user should not be in the queryset
        self.assertNotIn(self.regular_user, queryset)

    def test_get_by_kvk(self):
        user = self.manager.get_by_kvk(kvk="12345678")
        self.assertEqual(user, self.user_kvk_without_vestiging)

        user = self.manager.get_by_kvk(kvk="87654321")
        self.assertEqual(user, self.another_user_without_kvk_vestiging)

        # Should raise for non-existent KVK
        with self.assertRaises(User.DoesNotExist):
            self.manager.get_by_kvk(kvk="99999999")

    def test_get_by_kvk_and_vestiging(self):
        """Test retrieving a user by both KVK and vestiging"""
        user = self.manager.get_by_kvk_and_vestiging(kvk="12345678", vestiging="")
        self.assertEqual(user, self.user_kvk_without_vestiging)

        # Test with None vestiging (should default to empty string)
        user = self.manager.get_by_kvk_and_vestiging(kvk="12345678", vestiging=None)
        self.assertEqual(user, self.user_kvk_without_vestiging)

        # Test with specific vestiging
        user = self.manager.get_by_kvk_and_vestiging(
            kvk="12345678", vestiging="00123456789"
        )
        self.assertEqual(user, self.user_kvk_with_vestiging)

        # Should raise for non-existent combination
        with self.assertRaises(User.DoesNotExist):
            self.manager.get_by_kvk_and_vestiging(
                kvk="12345678", vestiging="98765432100"
            )

    def test_filter_by_kvk_and_vestiging(self):
        """Test filtering users by KVK and vestiging"""
        # Test with KVK only, empty vestiging
        queryset = self.manager.filter_by_kvk_and_vestiging(
            kvk="12345678", vestiging=""
        )
        self.assertEqual(list(queryset), [self.user_kvk_without_vestiging])

        # Test with KVK and None vestiging (should default to empty string)
        queryset = self.manager.filter_by_kvk_and_vestiging(
            kvk="12345678", vestiging=None
        )
        self.assertEqual(list(queryset), [self.user_kvk_without_vestiging])

        # Test with KVK and specific vestiging
        queryset = self.manager.filter_by_kvk_and_vestiging(
            kvk="12345678", vestiging="00123456789"
        )
        self.assertEqual(list(queryset), [self.user_kvk_with_vestiging])

        # Test with non-existent combination (should return empty queryset)
        queryset = self.manager.filter_by_kvk_and_vestiging(
            kvk="12345678", vestiging="98765432100"
        )
        self.assertEqual(queryset.count(), 0)

    def test_create(self):
        """Test creating a new eHerkenning user"""
        # Create with KVK only (vestiging defaulting to empty string)
        new_user1 = self.manager.create(kvk="11111111")

        self.assertEqual(new_user1.login_type, LoginTypeChoices.eherkenning)
        self.assertEqual(new_user1.kvk, "11111111")
        self.assertEqual(new_user1.vestiging, "")
        self.assertEqual(new_user1.email, "user-11111111@localhost")

        # Create with both KVK and vestiging
        new_user2 = self.manager.create(kvk="22222222", vestiging="12345678901")

        self.assertEqual(new_user2.login_type, LoginTypeChoices.eherkenning)
        self.assertEqual(new_user2.kvk, "22222222")
        self.assertEqual(new_user2.vestiging, "12345678901")
        self.assertEqual(new_user2.email, "user-22222222@localhost")

        # Create with explicit None vestiging (should convert to empty string)
        new_user3 = self.manager.create(kvk="33333333", vestiging=None)

        self.assertEqual(new_user3.login_type, LoginTypeChoices.eherkenning)
        self.assertEqual(new_user3.kvk, "33333333")
        self.assertEqual(new_user3.vestiging, "")
        self.assertEqual(new_user3.email, "user-33333333@localhost")


def snapshot(user: User, *fields: str) -> dict:
    user.refresh_from_db()
    return {field: getattr(user, field) for field in fields}


def addresses(user: User) -> list[tuple]:
    return list(
        user.digital_addresses.values_list(
            "type", "value", "is_standard_for_type", "login_type"
        )
    )


class CreateExternalUserTests(TestCase):
    def test_real_email_gets_standard_digital_address(self):
        user = User.objects.create_external_user(
            email="jane@example.com", login_type=LoginTypeChoices.oidc, oidc_id="1"
        )

        self.assertFalse(user.has_usable_password())
        self.assertEqual(
            addresses(user),
            [
                (
                    DigitalAddressType.email,
                    "jane@example.com",
                    True,
                    LoginTypeChoices.oidc,
                )
            ],
        )

    def test_placeholder_or_empty_email_gets_no_digital_address(self):
        for email in ("generated@example.org", "generated@localhost", "", None):
            with self.subTest(email=email):
                user = User.objects.create_external_user(
                    email=email, login_type=LoginTypeChoices.oidc, oidc_id=str(email)
                )

                self.assertEqual(addresses(user), [])

    def test_saml_managers_create_external_users(self):
        digid_user = User.digid_objects.digid_create("123456782")
        eherkenning_user = User.eherkenning_objects.create(kvk="12345678")

        for user in (digid_user, eherkenning_user):
            with self.subTest(user.login_type):
                self.assertFalse(user.has_usable_password())
                self.assertEqual(addresses(user), [])


class GetOrCreateOIDCUserTests(TestCase):
    FIELDS = ("oidc_id", "email", "login_type")

    def test_existing_oidc_user_is_found_case_insensitively(self):
        existing = UserFactory(oidc_id="Sub-1", login_type=LoginTypeChoices.oidc)

        user, created = User.objects.get_or_create_oidc_user(
            OIDCIdentity(oidc_id="sub-1", email="other@example.com")
        )

        self.assertEqual((user, created), (existing, False))

    def test_active_email_user_with_same_email_is_linked(self):
        existing = UserFactory(email="jane@example.com")
        existing.update_email(existing.email)

        user, created = User.objects.get_or_create_oidc_user(
            OIDCIdentity(oidc_id="sub-1", email="Jane@Example.com")
        )

        self.assertEqual((user, created), (existing, False))
        self.assertEqual(
            snapshot(user, *self.FIELDS),
            {
                "oidc_id": "sub-1",
                "email": "jane@example.com",
                "login_type": LoginTypeChoices.oidc,
            },
        )
        self.assertFalse(user.has_usable_password())
        self.assertEqual(
            addresses(user),
            [
                (
                    DigitalAddressType.email,
                    "jane@example.com",
                    True,
                    LoginTypeChoices.oidc,
                )
            ],
        )

    def test_users_that_are_not_linked(self):
        specs = (
            ("inactive email user", {"is_active": False}),
            ("DigiD user", {"login_type": LoginTypeChoices.digid, "bsn": "1"}),
        )
        for description, kwargs in specs:
            with self.subTest(description):
                existing = UserFactory(email=f"{description}@example.com", **kwargs)

                user, created = User.objects.get_or_create_oidc_user(
                    OIDCIdentity(oidc_id=description, email=existing.email)
                )

                self.assertTrue(created)
                self.assertNotEqual(user, existing)

    def test_new_user_is_created(self):
        user, created = User.objects.get_or_create_oidc_user(
            OIDCIdentity(oidc_id="sub-1", email="jane@example.com")
        )

        self.assertTrue(created)
        self.assertEqual(
            snapshot(user, *self.FIELDS),
            {
                "oidc_id": "sub-1",
                "email": "jane@example.com",
                "login_type": LoginTypeChoices.oidc,
            },
        )
        self.assertFalse(user.has_usable_password())
        self.assertEqual(
            addresses(user),
            [
                (
                    DigitalAddressType.email,
                    "jane@example.com",
                    True,
                    LoginTypeChoices.oidc,
                )
            ],
        )


class GetOrCreateDigiDUserTests(TestCase):
    def test_existing_user_is_found_by_bsn(self):
        existing = DigidUserFactory(bsn="123456782")

        self.assertEqual(
            User.objects.get_or_create_digid_user(DigiDIdentity("123456782")),
            (existing, False),
        )

    def test_new_user_is_created(self):
        identity = DigiDIdentity("123456782")

        user, created = User.objects.get_or_create_digid_user(identity)

        self.assertTrue(created)
        self.assertEqual(
            snapshot(user, "bsn", "email", "login_type"),
            {
                "bsn": "123456782",
                "email": identity.placeholder_email,
                "login_type": LoginTypeChoices.digid,
            },
        )
        self.assertFalse(user.has_usable_password())
        self.assertEqual(addresses(user), [])

    def test_multiple_users_with_bsn_raise(self):
        DigidUserFactory(bsn="123456782")
        DigidUserFactory(bsn="123456782")

        with self.assertRaises(User.MultipleObjectsReturned):
            User.objects.get_or_create_digid_user(DigiDIdentity("123456782"))


class GetOrCreateEHerkenningUserTests(TestCase):
    def test_existing_users_are_found_by_kvk_and_vestiging(self):
        kvk_user = eHerkenningUserFactory(kvk="12345678", vestiging="")
        vestiging_user = eHerkenningUserFactory(
            kvk="12345678", vestiging="123456789012"
        )

        specs = (
            (EHerkenningIdentity("12345678"), kvk_user),
            (EHerkenningIdentity("12345678", "123456789012"), vestiging_user),
        )
        for identity, expected in specs:
            with self.subTest(identity):
                self.assertEqual(
                    User.objects.get_or_create_eherkenning_user(identity),
                    (expected, False),
                )

    def test_new_user_is_created(self):
        eHerkenningUserFactory(kvk="12345678", vestiging="")
        identity = EHerkenningIdentity("12345678", "123456789012")

        user, created = User.objects.get_or_create_eherkenning_user(identity)

        self.assertTrue(created)
        self.assertEqual(
            snapshot(user, "kvk", "vestiging", "email", "login_type"),
            {
                "kvk": "12345678",
                "vestiging": "123456789012",
                "email": identity.placeholder_email,
                "login_type": LoginTypeChoices.eherkenning,
            },
        )
        self.assertFalse(user.has_usable_password())


class UpdateOrCreateEIDASUserTests(TestCase):
    FIELDS = (
        "eidas_pseudo_id",
        "email",
        "login_type",
        "first_name",
        "last_name",
        "bsn",
        "company_name",
        "eidas_company_id",
    )

    def test_new_users_are_created(self):
        specs = (
            EIDASIdentity(
                pseudo_id="person-bsn",
                login_type=LoginTypeChoices.eidas_person_bsn,
                first_name="John",
                last_name="Doe",
                bsn="123456789",
            ),
            EIDASIdentity(
                pseudo_id="person",
                login_type=LoginTypeChoices.eidas_person_pseudo_id,
                first_name="Jane",
            ),
            EIDASIdentity(
                pseudo_id="company",
                login_type=LoginTypeChoices.eidas_company,
                company_name="Acme",
                company_id="NL123456789B01",
            ),
        )
        for identity in specs:
            with self.subTest(identity.pseudo_id):
                user, created = User.objects.update_or_create_eidas_user(identity)

                self.assertTrue(created)
                self.assertEqual(
                    snapshot(user, *self.FIELDS),
                    {
                        "eidas_pseudo_id": identity.pseudo_id,
                        "email": identity.placeholder_email,
                        "login_type": identity.login_type,
                        "first_name": identity.first_name,
                        "last_name": identity.last_name,
                        "bsn": identity.bsn,
                        "company_name": identity.company_name,
                        "eidas_company_id": identity.company_id,
                    },
                )
                self.assertFalse(user.has_usable_password())

    def test_existing_person_is_updated(self):
        existing = UserFactory(
            eidas_pseudo_id="p",
            login_type=LoginTypeChoices.eidas_person_pseudo_id,
            first_name="Old",
            last_name="Name",
        )
        identity = EIDASIdentity(
            pseudo_id="p",
            login_type=LoginTypeChoices.eidas_person_bsn,
            first_name="New",
            last_name="Name",
            bsn="675153128",
        )

        user, created = User.objects.update_or_create_eidas_user(identity)

        self.assertEqual((user, created), (existing, False))
        self.assertEqual(
            snapshot(user, "first_name", "last_name", "bsn", "login_type"),
            {
                "first_name": "New",
                "last_name": "Name",
                "bsn": "675153128",
                "login_type": LoginTypeChoices.eidas_person_bsn,
            },
        )

    def test_existing_company_is_updated(self):
        existing = UserFactory(
            eidas_pseudo_id="c",
            login_type=LoginTypeChoices.eidas_company,
            company_name="Old Company",
        )
        identity = EIDASIdentity(
            pseudo_id="c",
            login_type=LoginTypeChoices.eidas_company,
            company_name="New Company",
            company_id="99999999",
        )

        user, created = User.objects.update_or_create_eidas_user(identity)

        self.assertEqual((user, created), (existing, False))
        self.assertEqual(
            snapshot(user, "company_name", "eidas_company_id", "login_type"),
            {
                "company_name": "New Company",
                "eidas_company_id": "99999999",
                "login_type": LoginTypeChoices.eidas_company,
            },
        )

    def test_invalid_update_raises_and_leaves_user_unchanged(self):
        existing = UserFactory(
            eidas_pseudo_id="p",
            login_type=LoginTypeChoices.eidas_person_pseudo_id,
            first_name="Original",
        )
        identity = EIDASIdentity(
            pseudo_id="p",
            login_type=LoginTypeChoices.eidas_person_pseudo_id,
            first_name="X" * 1024,  # exceeds max_length
        )

        with self.assertRaises(ValidationError):
            User.objects.update_or_create_eidas_user(identity)

        self.assertEqual(snapshot(existing, "first_name"), {"first_name": "Original"})
