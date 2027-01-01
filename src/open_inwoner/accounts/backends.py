from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.hashers import check_password
from django.core.exceptions import SuspiciousOperation, ValidationError
from django.urls import reverse

import structlog
from axes.backends import AxesBackend
from glom import Path, glom
from mozilla_django_oidc_db.backends import OIDCAuthenticationBackend
from mozilla_django_oidc_db.constants import OIDC_ADMIN_CONFIG_IDENTIFIER
from mozilla_django_oidc_db.registry import register as registry
from mozilla_django_oidc_db.typing import JSONObject
from oath import accept_totp

from open_inwoner.accounts.eherkenning_session import EHerkenningSessionContext
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.utils.views import LogMixin

from .choices import LoginTypeChoices
from .identities import (
    DigiDIdentity,
    EHerkenningIdentity,
    EIDASIdentity,
    OIDCIdentity,
    parse_digid_claims,
    parse_eherkenning_claims,
    parse_eidas_claims,
    parse_oidc_claims,
)
from .models import User
from .oidc_plugins.constants import (
    OIDC_DIGID_IDENTIFIER,
    OIDC_EH_IDENTIFIER,
    OIDC_EIDAS_IDENTIFIER,
)

logger = structlog.stdlib.get_logger(__name__)


class UserModelEmailBackend(ModelBackend):
    """
    Authentication backend for login with email address.
    """

    def authenticate(
        self, request, username=None, password=None, user=None, token=None, **kwargs
    ):
        config = SiteConfiguration.get_solo()
        User = get_user_model()
        if username and password and not config.login_2fa_sms:
            try:
                user = User.objects.get(
                    email__iexact=username,
                    login_type=LoginTypeChoices.default,
                )
                if check_password(
                    password, user.password
                ) and self.user_can_authenticate(user):
                    return user
            except User.MultipleObjectsReturned:
                # Found multiple users with this email (shouldn't happen if we added checks)
                # Run the default password hasher once to reduce the timing
                # difference between an existing and a nonexistent user (#20760).
                User().set_password(password)
                return None
            except User.DoesNotExist:
                # No user was found, return None - triggers default login failed
                # Run the default password hasher once to reduce the timing
                # difference between an existing and a nonexistent user (#20760).
                User().set_password(password)
                return None

        # 2FA with sms verification
        if config.login_2fa_sms and user and token:
            accepted, drift = accept_totp(
                key=user.seed,
                response=token,
                period=getattr(settings, "ACCOUNTS_USER_TOKEN_EXPIRE_TIME", 300),
            )
            if not accepted:
                return None

            return user


class CustomAxesBackend(AxesBackend):
    def authenticate(self, request=None, *args, **kwargs):
        if request:
            return super().authenticate(request, *args, **kwargs)


class IdentityOIDCBackendMixin[IdentityT]:
    """
    Resolve the user of an OIDC login in three steps:

    1. :meth:`parse_claims` turns the claims into a typed identity (no side
       effects, see :mod:`open_inwoner.accounts.identities`);
    2. :meth:`get_or_create_user_for_identity` lets the user manager find, link
       or create the user;
    3. :meth:`after_login` applies request-level side effects.

    This replaces the library's filter_users_by_claims/create_user/update_user.
    """

    def parse_claims(self, claims: JSONObject) -> IdentityT:
        raise NotImplementedError

    def get_or_create_user_for_identity(self, identity: IdentityT) -> tuple[User, bool]:
        raise NotImplementedError

    def after_login(self, user: User, created: bool, claims: JSONObject) -> User:
        return user

    def get_or_create_user(self, access_token, id_token, payload):
        claims = self.get_userinfo(access_token, id_token, payload)
        if not self.verify_claims(claims):
            raise SuspiciousOperation("Claims verification failed")

        identity = self.parse_claims(claims)
        try:
            user, created = self.get_or_create_user_for_identity(identity)
        except User.MultipleObjectsReturned as exc:
            raise SuspiciousOperation("Multiple users returned") from exc
        return self.after_login(user, created, claims)


class CustomOIDCBackend(
    IdentityOIDCBackendMixin[OIDCIdentity], OIDCAuthenticationBackend
):
    def _check_candidate_backend(self) -> bool:
        if self.config.identifier != OIDC_ADMIN_CONFIG_IDENTIFIER:
            return False

        if self.request and SiteConfiguration.get_solo().openid_enabled_for_admin:
            # oidc_login_next still drives the post-login redirect: the upstream
            # OIDCAuthenticationCallbackView.success_url reads it from the session.
            self.request.session["oidc_login_next"] = reverse("admin:index")

        return super()._check_candidate_backend()

    def parse_claims(self, claims: JSONObject) -> OIDCIdentity:
        oidc_id = registry[OIDC_ADMIN_CONFIG_IDENTIFIER].get_username(claims)
        return parse_oidc_claims(claims, oidc_id=oidc_id)

    def get_or_create_user_for_identity(
        self, identity: OIDCIdentity
    ) -> tuple[User, bool]:
        return User.objects.get_or_create_oidc_user(identity)

    def after_login(self, user: User, created: bool, claims: JSONObject) -> User:
        # The library maps the configured claims to user fields, and handles
        # staff status and groups.
        return self.update_user(user, claims)

    def update_user(self, user, claims):
        # The library writes the mapped claims (by default including the email)
        # directly onto the user on every login, which would leave the standard
        # email DigitalAddress (read by the profile page and the OpenKlant
        # sync) behind. Placeholder emails are not written to it.
        old_email = user.email
        user = super().update_user(user, claims)
        if user.email != old_email and user.has_usable_email:
            user.update_email(user.email)
        return user


class DigiDOIDCBackend(
    IdentityOIDCBackendMixin[DigiDIdentity], LogMixin, OIDCAuthenticationBackend
):
    def _check_candidate_backend(self) -> bool:
        # Check the identifier first: only defer to the parent (which validates
        # the plugin settings and reads `enabled`) when this config is ours.
        return (
            self.config.identifier == OIDC_DIGID_IDENTIFIER
            and super()._check_candidate_backend()
        )

    def parse_claims(self, claims: JSONObject) -> DigiDIdentity:
        return parse_digid_claims(claims, self.config.options["identity_settings"])

    def verify_claims(self, claims: JSONObject) -> bool:
        # The generic backend delegates verify_claims to the plugin, but our
        # plugins are thin (schema/callback only) and the user logic lives here.
        # Authentication may proceed iff the BSN claim is present.
        try:
            self.parse_claims(claims)
        except SuspiciousOperation:
            return False
        return True

    def get_or_create_user_for_identity(
        self, identity: DigiDIdentity
    ) -> tuple[User, bool]:
        return User.objects.get_or_create_digid_user(identity)


class EHerkenningOIDCBackend(
    IdentityOIDCBackendMixin[EHerkenningIdentity], LogMixin, OIDCAuthenticationBackend
):
    def _check_candidate_backend(self) -> bool:
        return (
            self.config.identifier == OIDC_EH_IDENTIFIER
            and super()._check_candidate_backend()
        )

    def verify_claims(self, claims: JSONObject) -> bool:
        # See DigiDOIDCBackend.verify_claims. Authentication may proceed iff the
        # legal subject (KvK/RSIN) claim is present.
        identity_settings = self.config.options["identity_settings"]
        legal_subject = glom(
            claims,
            Path(*identity_settings["legal_subject_claim_path"]),
            default=None,
        )
        return bool(legal_subject)

    def parse_claims(self, claims: JSONObject) -> EHerkenningIdentity:
        return parse_eherkenning_claims(
            claims, self.config.options["identity_settings"]
        )

    def get_or_create_user_for_identity(
        self, identity: EHerkenningIdentity
    ) -> tuple[User, bool]:
        return User.objects.get_or_create_eherkenning_user(identity)

    def after_login(self, user: User, created: bool, claims: JSONObject) -> User:
        session_context = EHerkenningSessionContext(self.request)
        session_context.persist_eherkenning_state_for_user(
            user=user,
            # If a branch claim was provided, mark the session as restricted and
            # set the branchs selection flag to done so we skip the selection form.
            is_branch_restricted=bool(user.vestiging),
            initial_branch_selection_done=bool(user.vestiging),
        )
        self.log_system_action(
            f"Successful OIDC eHerkenning login for kvk/rsin={user.kvk} and "
            f"vestiging={user.vestiging}"
        )
        return user


class EIDASOIDCBackend(
    IdentityOIDCBackendMixin[EIDASIdentity], LogMixin, OIDCAuthenticationBackend
):
    def _check_candidate_backend(self) -> bool:
        return (
            self.config.identifier == OIDC_EIDAS_IDENTIFIER
            and super()._check_candidate_backend()
        )

    def verify_claims(self, claims: JSONObject) -> bool:
        # See DigiDOIDCBackend.verify_claims. Authentication may proceed iff the
        # pseudo identifier claim (required for all eIDAS logins) is present.
        identity_settings = self.config.options["identity_settings"]
        pseudo_id = glom(
            claims,
            Path(*identity_settings["legal_subject_pseudo_identifier_claim_path"]),
            default=None,
        )
        return bool(pseudo_id)

    def parse_claims(self, claims: JSONObject) -> EIDASIdentity:
        return parse_eidas_claims(claims, self.config.options["identity_settings"])

    def get_or_create_user_for_identity(
        self, identity: EIDASIdentity
    ) -> tuple[User, bool]:
        try:
            return User.objects.update_or_create_eidas_user(identity)
        except ValidationError as exc:
            raise SuspiciousOperation(
                "Unable to update user due to a validation error"
            ) from exc
