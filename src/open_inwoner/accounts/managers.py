from typing import TYPE_CHECKING

from django.contrib.auth.models import BaseUserManager
from django.db import transaction
from django.db.models import Q, QuerySet

import structlog
from digid_eherkenning.managers import BaseDigidManager, BaseeHerkenningManager

from open_inwoner.utils.hash import generate_email_from_string

from .choices import LoginTypeChoices
from .identities import DigiDIdentity, EHerkenningIdentity, EIDASIdentity, OIDCIdentity
from .query import UserQuerySet

if TYPE_CHECKING:
    from .models import User

logger = structlog.stdlib.get_logger(__name__)


class DigidManager(BaseDigidManager):
    def get_queryset(self):
        return super().get_queryset().filter(login_type=LoginTypeChoices.digid)

    def get_by_bsn(self, bsn):
        return self.get_queryset().get(bsn=bsn)

    def digid_create(self, bsn, **kwargs):
        return self.model.objects.create_external_user(
            email=generate_email_from_string(bsn),
            login_type=LoginTypeChoices.digid,
            bsn=bsn,
        )


class eHerkenningManager(BaseeHerkenningManager):
    def get_queryset(self):
        return super().get_queryset().filter(login_type=LoginTypeChoices.eherkenning)

    def get_by_kvk(self, kvk: str):
        return self.get_by_kvk_and_vestiging(kvk=kvk, vestiging=None)

    def get_by_kvk_and_vestiging(self, *, kvk: str, vestiging: str | None = None):
        vestiging = vestiging or ""
        return self.get_queryset().get(kvk=kvk, vestiging__exact=vestiging)

    def filter_by_kvk_and_vestiging(self, *, kvk: str, vestiging: str | None = None):
        vestiging = vestiging or ""
        return self.get_queryset().filter(kvk=kvk, vestiging__exact=vestiging)

    def create(self, *, kvk: str, vestiging: str | None = None):
        return self.model.objects.create_external_user(
            email=f"user-{kvk}@localhost",
            login_type=LoginTypeChoices.eherkenning,
            kvk=kvk,
            vestiging=vestiging or "",
        )


class UserManager(BaseUserManager.from_queryset(UserQuerySet)):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        """
        Creates and saves a User with the given email and password.
        """
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, password, **extra_fields)

    @transaction.atomic
    def create_external_user(
        self, *, email: str | None, login_type: str, **fields
    ) -> "User":
        """
        Create a user that logs in via an external identity provider.

        All such users are created here, so that they consistently get an
        unusable password and, when their email is real (not a generated
        placeholder), the standard email DigitalAddress that the profile page
        and the OpenKlant sync read from.
        """
        user = self.create_user(email, login_type=login_type, **fields)
        if user.has_usable_email:
            user.update_email(user.email)
        return user

    def _get_single(self, queryset: QuerySet) -> "User | None":
        """The only user in ``queryset``, or None; raises if there are more."""
        users = list(queryset[:2])
        if len(users) > 1:
            raise self.model.MultipleObjectsReturned(
                "Multiple users match the identity"
            )
        return users[0] if users else None

    def get_or_create_oidc_user(self, identity: OIDCIdentity) -> tuple["User", bool]:
        if user := self._get_single(self.filter(oidc_id__iexact=identity.oidc_id)):
            return user, False

        # An existing email/password account with the same email is taken over
        if identity.email and (
            user := self.filter(
                email__iexact=identity.email,
                login_type=LoginTypeChoices.default,
                is_active=True,
            ).first()
        ):
            logger.debug(
                "Linking existing user to OIDC",
                oidc_id=identity.oidc_id,
                email=identity.email,
            )
            user.link_to_oidc(identity.oidc_id)
            return user, False

        logger.debug("Creating OIDC user", oidc_id=identity.oidc_id)
        user = self.create_external_user(
            email=identity.email,
            login_type=LoginTypeChoices.oidc,
            oidc_id=identity.oidc_id,
        )
        return user, True

    def get_or_create_digid_user(self, identity: DigiDIdentity) -> tuple["User", bool]:
        if user := self._get_single(self.filter(bsn__iexact=identity.bsn)):
            return user, False

        logger.debug("Creating DigiD user")
        user = self.create_external_user(
            email=identity.placeholder_email,
            login_type=LoginTypeChoices.digid,
            bsn=identity.bsn,
        )
        return user, True

    def get_or_create_eherkenning_user(
        self, identity: EHerkenningIdentity
    ) -> tuple["User", bool]:
        if user := self._get_single(
            self.model.eherkenning_objects.filter_by_kvk_and_vestiging(
                kvk=identity.kvk, vestiging=identity.vestiging
            )
        ):
            return user, False

        user = self.create_external_user(
            email=identity.placeholder_email,
            login_type=LoginTypeChoices.eherkenning,
            kvk=identity.kvk,
            vestiging=identity.vestiging,
        )
        return user, True

    def update_or_create_eidas_user(
        self, identity: EIDASIdentity
    ) -> tuple["User", bool]:
        """
        Raises ValidationError (leaving the stored user unchanged) if the
        identity's values are not valid for an existing user.
        """
        fields = identity.user_fields()
        user = self._get_single(self.filter(eidas_pseudo_id=identity.pseudo_id))
        if user is None:
            logger.info("Creating new eIDAS user", pseudo_id=identity.pseudo_id)
            return self.create_external_user(**fields), True

        for name, value in fields.items():
            setattr(user, name, value)
        user.full_clean()
        logger.info("Updating eIDAS user", pseudo_id=identity.pseudo_id)
        user.save()
        return user, False


class ActionQueryset(QuerySet):
    def visible(self):
        return self.filter(is_deleted=False)

    def connected(self, user):
        return self.filter(Q(created_by=user) | Q(is_for=user)).distinct()
