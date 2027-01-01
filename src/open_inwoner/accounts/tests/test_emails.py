from django.test import SimpleTestCase

from open_inwoner.accounts.choices import LoginTypeChoices
from open_inwoner.accounts.emails import (
    EmailProblem,
    EmailUse,
    email_problem,
    is_email_taken,
)

DEFAULT = LoginTypeChoices.default
DIGID = LoginTypeChoices.digid
EHERKENNING = LoginTypeChoices.eherkenning
OIDC = LoginTypeChoices.oidc

ME = 1
OTHER = 2


class IsEmailTakenTests(SimpleTestCase):
    def test_is_email_taken(self):
        def use(user_id, login_type, *, is_user_email=True):
            return EmailUse("Some@Example.com", user_id, login_type, is_user_email)

        # (description, login type of the user, uses of some@example.com, taken)
        specs = (
            ("unused", DEFAULT, (), False),
            ("own email", DEFAULT, (use(ME, DEFAULT),), False),
            ("other user's email", DEFAULT, (use(OTHER, DEFAULT),), True),
            (
                "other user's additional address",
                DEFAULT,
                (use(OTHER, DEFAULT, is_user_email=False),),
                True,
            ),
            (
                "DigiD user, eHerkenning user's email",
                DIGID,
                (use(OTHER, EHERKENNING),),
                False,
            ),
            (
                "eHerkenning user, DigiD user's email",
                EHERKENNING,
                (use(OTHER, DIGID),),
                False,
            ),
            ("DigiD user, regular user's email", DIGID, (use(OTHER, DEFAULT),), True),
            ("regular user, DigiD user's email", DEFAULT, (use(OTHER, DIGID),), True),
            ("OIDC user, OIDC user's email", OIDC, (use(OTHER, OIDC),), True),
            (
                "DigiD user, shared with DigiD and regular user",
                DIGID,
                (use(OTHER, DIGID), use(3, DEFAULT)),
                True,
            ),
        )
        for description, login_type, uses, taken in specs:
            with self.subTest(description):
                self.assertEqual(
                    is_email_taken(
                        "some@example.COM", user_id=ME, login_type=login_type, uses=uses
                    ),
                    taken,
                )

    def test_other_email_or_empty_value_is_not_taken(self):
        uses = (EmailUse("other@example.com", OTHER, DEFAULT, True),)
        for value in ("some@example.com", ""):
            with self.subTest(value=value):
                self.assertFalse(
                    is_email_taken(value, user_id=ME, login_type=DEFAULT, uses=uses)
                )

    def test_any_use_is_by_another_user_for_a_new_user(self):
        self.assertTrue(
            is_email_taken(
                "some@example.com",
                user_id=None,
                login_type=DEFAULT,
                uses=(EmailUse("some@example.com", OTHER, DEFAULT, True),),
            )
        )


class EmailProblemTests(SimpleTestCase):
    def test_email_problem(self):
        bsn = "123456782"

        def deactivated(**kwargs):
            return EmailUse(
                **{
                    "email": "some@example.com",
                    "user_id": OTHER,
                    "login_type": DIGID,
                    "is_user_email": True,
                    "is_active": False,
                    "bsn": bsn,
                    **kwargs,
                }
            )

        # (description, bsn of the user, uses of some@example.com, problem)
        specs = (
            ("unused", bsn, (), None),
            (
                "taken",
                bsn,
                (deactivated(login_type=DEFAULT, is_active=True),),
                EmailProblem.TAKEN,
            ),
            (
                "email of deactivated account with same BSN",
                bsn,
                (deactivated(),),
                EmailProblem.DEACTIVATED,
            ),
            (
                "deactivated account with same BSN takes precedence",
                bsn,
                (deactivated(login_type=DEFAULT),),
                EmailProblem.DEACTIVATED,
            ),
            ("deactivated account with other BSN", "111222333", (deactivated(),), None),
            ("user without BSN", "", (deactivated(bsn=""),), None),
            (
                "additional address of deactivated account",
                bsn,
                (deactivated(is_user_email=False),),
                None,
            ),
            ("active account with same BSN", bsn, (deactivated(is_active=True),), None),
            ("own deactivated account", bsn, (deactivated(user_id=ME),), None),
        )
        for description, user_bsn, uses, problem in specs:
            with self.subTest(description):
                self.assertEqual(
                    email_problem(
                        "Some@Example.com",
                        user_id=ME,
                        login_type=DIGID,
                        bsn=user_bsn,
                        uses=uses,
                    ),
                    problem,
                )
