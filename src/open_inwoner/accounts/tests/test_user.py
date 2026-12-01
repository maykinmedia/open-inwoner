from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils.translation import gettext as _

from open_inwoner.accounts.choices import LoginTypeChoices
from open_inwoner.accounts.emails import EmailUse
from open_inwoner.accounts.forms import CustomRegistrationForm, NecessaryUserForm
from open_inwoner.accounts.models import User
from open_inwoner.haalcentraal.api_models import (
    BRP2xPersoon,
    BRP13Persoon,
    BRP13Verblijfplaats,
    BRPDatum,
    BRPGeboorte,
    BRPNaam,
    BRPVerblijfadres,
    BRPVerblijfplaats2x,
    Waardetabel,
)
from open_inwoner.plans.tests.factories import PlanFactory
from open_inwoner.utils.hash import generate_email_from_string

from .factories import (
    DigidUserFactory,
    DigitalAddressFactory,
    UserFactory,
    eHerkenningUserFactory,
    eHerkenningVestigingUserFactory,
)

TAKEN = "This email is already taken."
DEACTIVATED = "This account has been deactivated"


@dataclass(frozen=True)
class EmailTakenSpec:
    """``<subject>.email_taken_by_other_user(value)`` should return ``taken``."""

    subject: str  # attribute name of a user in EmailUniquenessTests' fixture
    value: str
    taken: bool


@dataclass(frozen=True)
class CleanEmailSpec:
    """
    Calling ``clean()`` on a user should produce ``error`` on the email field
    (or no error when ``None``).

    ``existing`` holds UserFactory kwargs for a saved user (with its standard
    email address), or ``None`` for a new, unsaved user. ``changes`` are the
    attributes set on (or, for a new user, passed to) the user before
    ``clean()``.
    """

    description: str
    existing: dict | None
    changes: dict
    error: str | None


DIGID = {"login_type": LoginTypeChoices.digid, "bsn": "555555555"}

EMAIL_TAKEN_SPECS = (
    # Own addresses never count, regardless of capitalisation
    EmailTakenSpec("regular", "regular@example.com", False),
    EmailTakenSpec("regular", "Regular@Example.com", False),
    EmailTakenSpec("regular", "regular.secondary@example.com", False),
    # Other users' emails and additional addresses, regardless of capitalisation
    EmailTakenSpec("regular", "digid@example.com", True),
    EmailTakenSpec("regular", "EH@example.com", True),
    EmailTakenSpec("regular", "Eh.Secondary@example.com", True),
    EmailTakenSpec("digid", "Regular@example.com", True),
    EmailTakenSpec("digid", "Regular.Secondary@example.com", True),
    EmailTakenSpec("eherkenning", "regular.secondary@example.com", True),
    # DigiD and eHerkenning users may share with each other
    EmailTakenSpec("digid", "eh@example.com", False),
    EmailTakenSpec("digid", "Eh.Secondary@example.com", False),
    EmailTakenSpec("eherkenning", "Digid@example.com", False),
    # Unused and empty values
    EmailTakenSpec("regular", "free@example.com", False),
    EmailTakenSpec("regular", "", False),
)

CLEAN_EMAIL_SPECS = (
    # New users are always validated
    CleanEmailSpec("new user, free email", None, {"email": "free@example.com"}, None),
    CleanEmailSpec(
        "new user, other user's email",
        None,
        {"email": "Regular@example.com"},
        TAKEN,
    ),
    CleanEmailSpec(
        "new user, other user's additional address",
        None,
        {"email": "Regular.Secondary@example.com"},
        TAKEN,
    ),
    CleanEmailSpec(
        "new DigiD user, DigiD user's email",
        None,
        {"email": "Digid@example.com", **DIGID},
        None,
    ),
    CleanEmailSpec(
        "new DigiD user, email of deactivated account with same BSN",
        None,
        {"email": "Deactivated@example.com", **DIGID, "bsn": "123456782"},
        DEACTIVATED,
    ),
    # Existing users are only validated when email or login type changes
    CleanEmailSpec(
        "existing user, unchanged email with legacy case-variant duplicate",
        {"email": "LEGACY@example.com"},
        {"first_name": "Changed"},
        None,
    ),
    CleanEmailSpec(
        "existing user, capitalisation of own email",
        {"email": "me@example.com"},
        {"email": "Me@Example.com"},
        None,
    ),
    CleanEmailSpec(
        "existing user, other user's email",
        {"email": "me@example.com"},
        {"email": "Regular@example.com"},
        TAKEN,
    ),
    CleanEmailSpec(
        "existing user, other user's additional address",
        {"email": "me@example.com"},
        {"email": "regular.secondary@example.com"},
        TAKEN,
    ),
    CleanEmailSpec(
        "existing DigiD user, eHerkenning user's email",
        {"email": "me@example.com", **DIGID},
        {"email": "EH@example.com"},
        None,
    ),
    CleanEmailSpec(
        "existing DigiD user, regular user's email",
        {"email": "me@example.com", **DIGID},
        {"email": "Regular@example.com"},
        TAKEN,
    ),
    CleanEmailSpec(
        "existing DigiD user sharing email, unchanged",
        {"email": "Digid@example.com", **DIGID},
        {"first_name": "Changed"},
        None,
    ),
    CleanEmailSpec(
        "existing DigiD user sharing email, becomes regular user",
        {"email": "Digid@example.com", **DIGID},
        {"login_type": LoginTypeChoices.default},
        TAKEN,
    ),
)


@contextmanager
def rolled_back():
    """Run the block in a transaction that is always rolled back."""
    with transaction.atomic():
        yield
        transaction.set_rollback(True)


def clean_errors(user: User) -> dict[str, list[str]]:
    try:
        user.clean()
    except ValidationError as exc:
        return exc.message_dict
    return {}


class EmailUniquenessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.regular = UserFactory(email="regular@example.com")
        DigitalAddressFactory(user=cls.regular, value="regular.secondary@example.com")
        cls.digid = DigidUserFactory(email="digid@example.com", bsn="111222333")
        cls.eherkenning = eHerkenningUserFactory(email="eh@example.com")
        DigitalAddressFactory(
            user=cls.eherkenning,
            value="eh.secondary@example.com",
            login_type=LoginTypeChoices.eherkenning,
        )
        DigidUserFactory(
            email="deactivated@example.com", bsn="123456782", is_active=False
        )
        UserFactory(email="legacy@example.com")
        UserFactory(email="")

    def test_email_taken_by_other_user(self):
        for spec in EMAIL_TAKEN_SPECS:
            with self.subTest(subject=spec.subject, value=spec.value):
                subject = getattr(self, spec.subject)

                self.assertEqual(
                    subject.email_taken_by_other_user(spec.value), spec.taken
                )

    def test_emails_taken_by_other_users(self):
        self.assertEqual(
            self.regular.emails_taken_by_other_users(
                [
                    "Digid@example.com",
                    "EH.Secondary@example.com",
                    "Regular@example.com",
                    "free@example.com",
                    "",
                ]
            ),
            frozenset({"digid@example.com", "eh.secondary@example.com"}),
        )

    def test_email_uses(self):
        self.assertCountEqual(
            User.email_uses(["Regular.Secondary@example.com", "EH@example.com", ""]),
            [
                EmailUse(
                    "regular.secondary@example.com",
                    self.regular.pk,
                    LoginTypeChoices.default,
                    is_user_email=False,
                    bsn=self.regular.bsn,
                ),
                EmailUse(
                    "eh@example.com",
                    self.eherkenning.pk,
                    LoginTypeChoices.eherkenning,
                    is_user_email=True,
                    bsn=self.eherkenning.bsn,
                ),
            ],
        )

    def test_clean_validates_email(self):
        for spec in CLEAN_EMAIL_SPECS:
            with self.subTest(spec.description), rolled_back():
                if spec.existing is None:
                    user = User(**spec.changes)
                else:
                    user = UserFactory(**spec.existing)
                    user.update_email(user.email)
                    for name, value in spec.changes.items():
                        setattr(user, name, value)

                self.assertEqual(
                    clean_errors(user),
                    {"email": [_(spec.error)]} if spec.error else {},
                )


class UserTests(TestCase):
    def test_get_full_name(self):
        user = User(first_name="Foo", infix="de", last_name="Bar")
        self.assertEqual(user.get_full_name(), "Foo de Bar")

        user = User(first_name="Foo", infix="", last_name="Bar")
        self.assertEqual(user.get_full_name(), "Foo Bar")

        user = User(first_name="", infix="de", last_name="Bar")
        self.assertEqual(user.get_full_name(), "de Bar")

        user = User(first_name="", infix="", last_name="Bar")
        self.assertEqual(user.get_full_name(), "Bar")

        # use display_name instead of first_name
        user = User(first_name="Foo", infix="de", last_name="Bar")
        self.assertEqual(user.get_full_name(), "Foo de Bar")

        # spaces everywhere
        user = User(first_name="Foo", infix="de", last_name="Bar")
        self.assertEqual(user.get_full_name(), "Foo de Bar")

        user = User(
            first_name="  ",
            infix="  ",
            last_name="  ",
            email="foo@bar.nl",
        )
        self.assertEqual(user.get_full_name(), "")

    def test_require_necessary_fields(self):
        user = UserFactory()
        self.assertFalse(user.require_necessary_fields())

    def test_require_necessary_fields_digid(self):
        user = UserFactory(login_type=LoginTypeChoices.digid, email="john@smith.nl")
        self.assertFalse(user.require_necessary_fields())

    def test_require_necessary_fields_digid_no_first_name(self):
        user = UserFactory(login_type=LoginTypeChoices.digid, first_name="")
        self.assertTrue(user.require_necessary_fields())

    def test_require_necessary_fields_digid_no_last_name(self):
        user = UserFactory(login_type=LoginTypeChoices.digid, last_name="")
        self.assertTrue(user.require_necessary_fields())

    def test_require_necessary_fields_digid_openinwoner_email(self):
        bsn = "123456789"
        oip_email = generate_email_from_string(bsn)
        user = UserFactory(login_type=LoginTypeChoices.digid, bsn=bsn, email=oip_email)
        self.assertTrue(user.require_necessary_fields())

    def test_require_necessary_fields_oidc(self):
        user = UserFactory(
            login_type=LoginTypeChoices.oidc, email="test@maykinmedia.nl"
        )
        self.assertFalse(user.require_necessary_fields())

    def test_require_necessary_fields_oidc_no_email(self):
        user = UserFactory(login_type=LoginTypeChoices.oidc, email="")
        self.assertTrue(user.require_necessary_fields())

    def test_require_necessary_fields_oidc_openinwoner_email(self):
        user = UserFactory(
            login_type=LoginTypeChoices.oidc, email="test@example.org", oidc_id="test"
        )
        self.assertTrue(user.require_necessary_fields())

    def test_has_usable_email(self):
        user_ok1 = UserFactory(email="foo@bar.baz")
        self.assertTrue(user_ok1.has_usable_email)

        user_ok2 = UserFactory(email="test@example.com")
        self.assertTrue(user_ok2.has_usable_email)

        self.assertFalse(UserFactory(email="").has_usable_email)

        # @example.org is used as placeholder
        self.assertFalse(UserFactory(email="test@example.org").has_usable_email)

        # @localhost occurs in some old code
        self.assertFalse(UserFactory(email="test@localhost").has_usable_email)

        actual = set(User.objects.having_usable_email())
        self.assertEqual(actual, {user_ok1, user_ok2})

    def test_plan_contact_new_count_methods(self):
        owner = UserFactory()
        plan_1 = PlanFactory(created_by=owner)
        plan_2 = PlanFactory(created_by=owner)

        user = UserFactory()
        self.assertEqual(0, user.get_plan_contact_new_count())

        plan_1.plan_contacts.add(user)
        self.assertEqual(1, user.get_plan_contact_new_count())

        plan_2.plan_contacts.add(user)
        self.assertEqual(2, user.get_plan_contact_new_count())

        user.clear_plan_contact_new_count()
        self.assertEqual(0, user.get_plan_contact_new_count())

    def test_clean_validates_preferred_address_when_email_unchanged(self):
        # The email checks are skipped for an unchanged email; the other
        # checks in clean() must still run.
        user = UserFactory()
        user.preferred_address = DigitalAddressFactory(user=UserFactory())

        with self.assertRaises(ValidationError) as cm:
            user.clean()

        self.assertEqual(
            cm.exception.message_dict,
            {
                "preferred_address": [
                    _("The preferred address must belong to this user.")
                ]
            },
        )

    def test_update_email_replaces_case_variant_of_non_standard_address(self):
        user = UserFactory(email="old@example.com")
        DigitalAddressFactory(user=user, value="New@Example.com")

        user.update_email("new@example.com")

        self.assertEqual(
            list(user.digital_addresses.values_list("value", "is_standard_for_type")),
            [("new@example.com", True)],
        )

    def test_registration_form_rejects_email_used_by_other_user(self):
        UserFactory(email="jane@example.com")
        DigitalAddressFactory(value="jane.secondary@example.com")

        for email in ("Jane@Example.com", "Jane.Secondary@example.com"):
            with self.subTest(email):
                form = CustomRegistrationForm(
                    data={
                        "email": email,
                        "first_name": "Jane",
                        "last_name": "Doe",
                        "password1": "Abc123!@#",
                        "password2": "Abc123!@#",
                    }
                )

                self.assertEqual(
                    form.errors, {"email": [_("This email is already taken.")]}
                )

    def test_necessary_fields_form_rejects_email_used_by_other_user(self):
        UserFactory(email="jane@example.com")
        DigitalAddressFactory(value="jane.secondary@example.com")
        user = UserFactory()

        for email in ("Jane@Example.com", "Jane.Secondary@example.com"):
            with self.subTest(email):
                form = NecessaryUserForm(
                    user=user,
                    instance=user,
                    data={"email": email, "first_name": "John", "last_name": "Doe"},
                )

                self.assertEqual(
                    form.errors, {"email": [_("This email is already taken.")]}
                )

    def test_eherkenning_user_requires_kvk(self):
        with self.assertRaises(IntegrityError):
            UserFactory(login_type=LoginTypeChoices.eherkenning, kvk="")

    def test_vestiging_validation_must_be_11_digits(self):
        for invalid_vestiging in tuple(str("1" * i) for i in range(1, 11)):
            with self.subTest(invalid_vestiging):
                user = eHerkenningVestigingUserFactory(vestiging=invalid_vestiging)
                with self.assertRaises(ValidationError):
                    user.full_clean()

    def test_vestiging_validation_must_be_numeric(self):
        for invalid_vestiging in tuple(str(c * 11) for c in ("a", "-", " ")):
            with self.subTest(invalid_vestiging):
                user = eHerkenningVestigingUserFactory(vestiging=invalid_vestiging)
                with self.assertRaises(ValidationError):
                    user.full_clean()

    def test_vestiging_requires_kvk(self):
        with self.assertRaises(IntegrityError):
            eHerkenningVestigingUserFactory(kvk="", vestiging="123456789012")

    def test_vestiging_can_be_empty(self):
        user = UserFactory(kvk="12345678", vestiging="")
        self.assertTrue(user)

    def test_vestiging_must_be_unique_per_kvk(self):
        eHerkenningVestigingUserFactory(vestiging="123456789012")
        with self.assertRaises(IntegrityError):
            eHerkenningVestigingUserFactory(vestiging="123456789012")

    def test_kvk_without_vestiging_must_be_unique(self):
        eHerkenningVestigingUserFactory(kvk="12345678", vestiging="")
        with self.assertRaises(IntegrityError):
            eHerkenningVestigingUserFactory(kvk="12345678", vestiging="")

    def test_get_logout_url_returns_correct_option_for_login_type(self):
        test_cases = [
            (
                LoginTypeChoices.digid,
                {"bsn": "123456782"},
                reverse("digid_oidc:logout"),
            ),
            (
                LoginTypeChoices.eherkenning,
                {"kvk": "12345678"},
                reverse("eherkenning_oidc:logout"),
            ),
            (LoginTypeChoices.oidc, {}, reverse("oidc_logout")),
            (
                LoginTypeChoices.eidas_person_bsn,
                {"bsn": "123456789", "eidas_pseudo_id": "test_eidas_bsn"},
                reverse("eidas_oidc:logout"),
            ),
            (
                LoginTypeChoices.eidas_person_pseudo_id,
                {"eidas_pseudo_id": "test_eidas_pseudo"},
                reverse("eidas_oidc:logout"),
            ),
            (
                LoginTypeChoices.eidas_company,
                {
                    "kvk": "12345678",
                    "eidas_pseudo_id": "test_eidas_company",
                    "eidas_company_id": "test_company_id",
                },
                reverse("eidas_oidc:logout"),
            ),
            (LoginTypeChoices.default, {}, reverse("logout")),
        ]

        for login_type, extra_kwargs, expected_url in test_cases:
            with self.subTest(login_type=login_type):
                user = UserFactory(login_type=login_type, **extra_kwargs)
                self.assertEqual(user.get_logout_url(), expected_url)


_PERSOON_NAAM = BRPNaam(
    voornamen="Merel",
    voorvoegsel="de",
    geslachtsnaam="Kooyman",
    voorletters="M.",
)
_PERSOON_GEBOORTE = BRPGeboorte(
    datum=BRPDatum(datum=date(1982, 4, 10)),
    plaats=Waardetabel(omschrijving="Leerdam"),
)


class PopulateFromBRPTests(TestCase):
    def setUp(self):
        self.user = UserFactory(login_type=LoginTypeChoices.digid, bsn="999993847")

    def test_update_from_brp_data_v1_3(self):
        persoon = BRP13Persoon(
            naam=_PERSOON_NAAM,
            geslachtsaanduiding="vrouw",
            geboorte=_PERSOON_GEBOORTE,
            verblijfplaats=BRP13Verblijfplaats(
                straat="King Olivereiland",
                huisnummer=64,
                huisletter="A",
                huisnummertoevoeging="bis",
                woonplaats="'s-Gravenhage",
                postcode="2551JV",
                land=Waardetabel(omschrijving="Nederland"),
            ),
        )

        self.user.update_from_brp_data(persoon)

        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Merel")
        self.assertEqual(self.user.infix, "de")
        self.assertEqual(self.user.last_name, "Kooyman")
        self.assertEqual(self.user.street, "King Olivereiland")
        self.assertEqual(self.user.housenumber, "64A bis")
        self.assertEqual(self.user.city, "'s-Gravenhage")
        self.assertTrue(self.user.is_prepopulated)

    def test_update_from_brp_data_v2x(self):
        persoon = BRP2xPersoon(
            naam=_PERSOON_NAAM,
            geslacht=Waardetabel(omschrijving="vrouw"),
            geboorte=_PERSOON_GEBOORTE,
            verblijfplaats=BRPVerblijfplaats2x(
                verblijfadres=BRPVerblijfadres(
                    officieleStraatnaam="King Olivereiland",
                    huisnummer=64,
                    huisletter="A",
                    huisnummertoevoeging="bis",
                    woonplaats="'s-Gravenhage",
                    postcode="2551JV",
                )
            ),
        )

        self.user.update_from_brp_data(persoon)

        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Merel")
        self.assertEqual(self.user.infix, "de")
        self.assertEqual(self.user.last_name, "Kooyman")
        self.assertEqual(self.user.street, "King Olivereiland")
        self.assertEqual(self.user.housenumber, "64A bis")
        self.assertEqual(self.user.city, "'s-Gravenhage")
        self.assertTrue(self.user.is_prepopulated)

    def test_update_from_brp_data_raises_on_unknown_type(self):
        with self.assertRaises(ValueError):
            self.user.update_from_brp_data(object())
