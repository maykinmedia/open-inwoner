import concurrent.futures
import contextlib
import datetime
import enum
import re
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import (
    Callable,
    Iterable,
    Literal,
    NotRequired,
    Protocol,
    Self,
    Sequence,
    assert_never,
    cast,
)

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

import glom
import structlog
from openklant_client import OpenKlantClient
from openklant_client.exceptions import NotFound as OK2NotFound
from openklant_client.types.common import ForeignKeyRef
from openklant_client.types.resources.betrokkene import (
    Betrokkene,
    BetrokkeneCreateData,
    CreateContactnaam,
)
from openklant_client.types.resources.digitaal_adres import (
    DigitaalAdres,
    DigitaalAdresCreateData,
    DigitaalAdresPartialUpdateData,
)
from openklant_client.types.resources.interne_taak import InterneTaak
from openklant_client.types.resources.klant_contact import (
    KlantContact,
    ListKlantContactParams,
)
from openklant_client.types.resources.onderwerp_object import (
    OnderwerpObject,
)
from openklant_client.types.resources.partij import (
    CreatePartijPersoonData,
    PartialUpdatePartijData,
    Partij,
    PartijListParams,
)
from openklant_client.types.resources.partij_identificator import PartijIdentificator
from pydantic import (
    BaseModel,
    ConfigDict,
    TypeAdapter,
    ValidationError,
    field_validator,
)
from typing_extensions import TypedDict
from zgw_consumers.client import build_client as build_zgw_client
from zgw_consumers.concurrent import parallel
from zgw_consumers.models.services import Service as ServiceConfig
from zgw_consumers.utils import pagination_helper

from open_inwoner.accounts.choices import DigitalAddressType, NotificationChannelChoice
from open_inwoner.accounts.models import DigitalAddress, User, is_placeholder_email
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.openklant import metrics as openklant_metrics
from open_inwoner.openklant.api_models import (
    ContactMoment,
    ContactMomentCreateData,
    Klant,
    KlantContactMoment,
    KlantContactRol,
    KlantWritePayload,
    ObjectContactMoment,
)
from open_inwoner.openklant.clients import (
    ContactmomentenClient,
    KlantAPIClient,
    KlantenClient,
    build_contactmomenten_client,
    build_klanten_client,
)
from open_inwoner.openklant.constants import (
    InterneTaakStatus,
    KlantenServiceType,
    Status,
)
from open_inwoner.openklant.conversations import (
    CONVERSATION_EXPAND,
    ConversationGraph,
    OpenKlantConversationFetcher,
    expanded_onderwerp_objecten,
    parent_klantcontact_uuid,
    parent_uuid_from_expand,
    referenced_object_id,
)
from open_inwoner.openklant.exceptions import KlantAPIError
from open_inwoner.openklant.models import (
    ContactFormSubject,
    DigitaalAdresOpenKlantMapping,
    ESuiteKlantConfig,
    KlantContactMomentAnswer,
    OpenKlant2Config,
)
from open_inwoner.openklant.types import InboundOpenklantSyncResult
from open_inwoner.openzaak.api_models import Zaak
from open_inwoner.openzaak.models import ZGWApiGroupConfig
from open_inwoner.openzaak.services import ZGWService
from open_inwoner.utils.hash import create_sha256_hash
from open_inwoner.utils.logentry import system_action
from open_inwoner.utils.time import instance_is_new
from open_inwoner.utils.url import uuid_from_url
from open_inwoner.utils.views import LogMixin

logger = structlog.stdlib.get_logger(__name__)


def _normalize_phone(phone: str) -> str:
    """Strip formatting; convert leading '+' to '00' (API requires 00-prefix, not +)."""
    stripped = re.sub(r"[^0-9+]", "", phone.strip())
    if stripped.startswith("+"):
        stripped = "00" + stripped[1:]
    return stripped


def _normalize_email(email: str) -> str:
    return email.strip().lower()


DEFAULT_BETROKKENE_ORGANISATIENAAM = "Open Inwoner Platform"


def organisatienaam_for_partij(partij: Partij) -> str:
    """The organisatie's current name, for a betrokkene; others get the default."""
    if partij["soortPartij"] == "organisatie":
        return partij["partijIdentificatie"]["naam"]

    return DEFAULT_BETROKKENE_ORGANISATIENAAM


def contactnaam_for_partij(partij: Partij) -> CreateContactnaam | None:
    """The partij's current name, for a betrokkene; organisaties have none."""
    if partij["soortPartij"] == "organisatie":
        return None

    contactnaam = partij["partijIdentificatie"].get("contactnaam")
    if not contactnaam:
        return None

    return CreateContactnaam(
        voorletters=contactnaam["voorletters"],
        voornaam=contactnaam["voornaam"],
        voorvoegselAchternaam=contactnaam["voorvoegselAchternaam"],
        achternaam=contactnaam["achternaam"],
    )


def esuite_answers(contactmoment: ContactMoment) -> list["Answer"]:
    """The answers on an eSuite contactmoment, of which there is at most one.

    eSuite records the answer in a single `antwoord` field, so unlike OpenKlant2 it
    cannot hold a conversation. The list keeps the two backends on one shape.
    """
    if not contactmoment.antwoord:
        return []

    return [
        {
            "text": contactmoment.antwoord,
            "uuid": contactmoment.uuid,
            "registered_date": None,
        }
    ]


def contactmoment_has_new_answer(
    contactmoment: ContactMoment,
    local_kcm_mapping: dict[str, KlantContactMomentAnswer] | None = None,
) -> bool:
    is_new = instance_is_new(
        contactmoment,
        "registratiedatum",
        timedelta(days=settings.CONTACTMOMENT_NEW_DAYS),
    )
    if local_kcm_mapping:
        last_seen = getattr(
            local_kcm_mapping.get(contactmoment.url), "last_seen_answer_uuid", None
        )
        # eSuite holds one answer per contactmoment, so having seen that contactmoment
        # is having seen its answer. The comparison is the same one the Klanten API
        # backend makes, where a question can collect several answers.
        already_seen = str(last_seen) == str(contactmoment.uuid)
    else:
        # In the detail view, this is automatically true
        already_seen = True
    return bool(contactmoment.antwoord) and is_new and not already_seen


class BsnFetchParam(TypedDict):
    user_bsn: str


class OrgFetchParam(TypedDict):
    user_kvk_or_rsin: str
    vestigingsnummer: NotRequired[str]


FetchParameters = BsnFetchParam | OrgFetchParam


@dataclass(frozen=True)
class ZaakWithApiGroup:
    zaak: Zaak
    api_group: ZGWApiGroupConfig


class Answer(TypedDict):
    text: str
    # What identifies this answer, and so what says whether the citizen has already
    # read it: the klantcontact it was registered as for the Klanten API, and the
    # contactmoment it belongs to for eSuite, which holds exactly one answer per
    # contactmoment and gives it no identity of its own.
    uuid: uuid.UUID
    # None for eSuite, whose `antwoord` carries no date of its own.
    registered_date: datetime.datetime | None


class Question(TypedDict):
    identification: str
    api_source_url: str  # points to contactmoment or klantcontact url
    api_source_uuid: uuid.UUID  # points to contactmoment or klantcontact uuid
    subject: str
    question_text: str
    # Every answer the question collected, newest first. A conversation can run to
    # several: a tussenbericht adds to what the municipality said before rather than
    # replacing it, so showing only the most recent would hide the substantive reply.
    answers: list[Answer]
    registered_date: datetime.datetime
    status: str
    channel: str
    new_answer_available: bool
    api_service: KlantenServiceType


QuestionValidator = TypeAdapter(Question)


# The pinned open-klant-client does not declare `pageSize`, which is a global
# pagination parameter rather than a per-resource filter. The TypedDict is an
# annotation only, so the parameter reaches the wire regardless; this subclass just
# keeps type checking honest.
class PagedKlantContactParams(ListKlantContactParams, total=False):
    pageSize: int


@dataclass
class QuestionsResult:
    questions: list[Question]
    # Set when the backing data could not be retrieved in full, so callers can tell
    # the user they are looking at less than they have.
    is_incomplete: bool = False


class KlantenService(Protocol):
    service_config: ServiceConfig

    def get_fetch_parameters(
        self,
        user: User | None = None,
    ) -> FetchParameters | None:
        """
        Determine the parameters used to perform Klanten/Contactmomenten fetches
        """
        if not user:
            return None

        if user.bsn:
            return {"user_bsn": user.bsn}
        elif user.kvk:
            kvk_or_rsin = user.kvk
            if getattr(self.config, "use_rsin_for_innNnpId_query_parameter", None):
                kvk_or_rsin = user.rsin

            if user.vestiging:
                return {
                    "user_kvk_or_rsin": kvk_or_rsin,
                    "vestigingsnummer": user.vestiging,
                }

            return {"user_kvk_or_rsin": kvk_or_rsin}

        return None


class eSuiteKlantenService(
    KlantenService,
):
    config: ESuiteKlantConfig
    client: KlantAPIClient
    service_config: ServiceConfig

    def __init__(self, config: ESuiteKlantConfig | None = None):
        self.config = cast(ESuiteKlantConfig, config or ESuiteKlantConfig.get_solo())
        if not self.config:
            raise ImproperlyConfigured(
                "eSuiteKlantenService instance needs a configuration"
            )

        if not self.config.klanten_service:
            raise ImproperlyConfigured(
                "eSuiteKlantenService instance needs a service configuration"
            )

        self.service_config = self.config.klanten_service
        self.client = build_zgw_client(
            service=self.service_config, client_factory=KlantAPIClient
        )
        if not self.client:
            raise ImproperlyConfigured("eSuiteKlantenService instance needs a client")

    def get_or_create_klant(
        self, fetch_params: FetchParameters, user: User
    ) -> tuple[Klant | None, bool]:
        if klant := self.retrieve_klant(**fetch_params):
            msg = "retrieved klant for user"
            created = False
        else:
            klant = self.create_klant(**fetch_params)
            msg = f"created klant ({klant.klantnummer}) for user"
            created = True

        system_action(msg, content_object=user)
        return klant, created

    def retrieve_klant(
        self,
        user_bsn: str | None = None,
        user_kvk_or_rsin: str | None = None,
        *,
        vestigingsnummer: str | None = None,
    ):
        klanten = None
        # this is technically a search operation and could return multiple records
        if user_bsn:
            klanten = self._retrieve_klanten_for_bsn(user_bsn)
        elif user_kvk_or_rsin:
            klanten = self._retrieve_klanten_for_kvk_or_rsin(
                user_kvk_or_rsin, vestigingsnummer=vestigingsnummer
            )

        return klanten[0] if klanten else None

    def _retrieve_klanten_for_bsn(self, user_bsn: str) -> list[Klant]:
        response = self.client.get(
            "klanten",
            params={"subjectNatuurlijkPersoon__inpBsn": user_bsn},
        )
        self.client.raise_for_status(response)
        data = self.client.parse_json(response)
        all_data = list(pagination_helper(self.client, data))
        return self.client.factory(Klant, all_data)

    def _retrieve_klanten_for_kvk_or_rsin(
        self, user_kvk_or_rsin: str, *, vestigingsnummer=None
    ) -> list[Klant]:
        params = {}
        if vestigingsnummer:
            params["subjectVestiging__vestigingsNummer"] = vestigingsnummer
        if user_kvk_or_rsin:
            params["subjectNietNatuurlijkPersoon__innNnpId"] = user_kvk_or_rsin

        response = self.client.get("klanten", params=params)
        self.client.raise_for_status(response)
        data = self.client.parse_json(response)
        all_data = list(pagination_helper(self.client, data))
        return self.client.factory(Klant, all_data)

    def create_klant(
        self,
        user_bsn: str | None = None,
        user_kvk_or_rsin: str | None = None,
        vestigingsnummer: str | None = None,
        *,
        data: KlantWritePayload | None = None,
    ) -> Klant | None:
        if user_bsn and user_kvk_or_rsin:
            raise ValueError(
                "Specify either `user_bsn` or `user_kvk_or_rsin` with optional "
                "`vestigingsnummer`"
            )

        if vestigingsnummer and not user_kvk_or_rsin:
            raise ValueError(
                "You must specify `user_kvk_or_rsin` if `vestigingsnummer` is set"
            )

        payload = {}

        # Include writable attributes, if provided
        if data:
            payload.update(data)

        if user_bsn:
            payload = payload | {"subjectIdentificatie": {"inpBsn": user_bsn}}
        elif user_kvk_or_rsin:
            identificatie = {"subjectIdentificatie": {"innNnpId": user_kvk_or_rsin}}
            if vestigingsnummer:
                identificatie["subjectIdentificatie"]["vestigingsNummer"] = (
                    vestigingsnummer
                )
            payload = payload | identificatie

        response = self.client.post("klanten", json=payload)
        self.client.raise_for_status(response)
        response_data = self.client.parse_json(response)
        return self.client.factory(Klant, response_data)

    def update_user_from_klant(self, klant: Klant, user: User):
        changed_fields: list[str] = []

        with transaction.atomic():
            if (
                klant.emailadres
                # A difference in capitalisation only is not a change
                and klant.emailadres.lower() != user.email.lower()
                and not user.email_taken_by_other_user(klant.emailadres)
            ):
                user.update_email(klant.emailadres)
                changed_fields.append("email")

            config = SiteConfiguration.get_solo()
            if config.enable_notification_channel_choice:
                if (
                    klant.toestemming_zaak_notificaties_alleen_digitaal is True
                    and user.case_notification_channel
                    != NotificationChannelChoice.digital_only
                ):
                    user.case_notification_channel = (
                        NotificationChannelChoice.digital_only
                    )
                    user.save(update_fields=["case_notification_channel"])
                    changed_fields.append("case_notification_channel")
                elif (
                    klant.toestemming_zaak_notificaties_alleen_digitaal is False
                    and user.case_notification_channel
                    != NotificationChannelChoice.digital_and_post
                ):
                    user.case_notification_channel = (
                        NotificationChannelChoice.digital_and_post
                    )
                    user.save(update_fields=["case_notification_channel"])
                    changed_fields.append("case_notification_channel")
                else:
                    # This is a guard against the scenario where a deployment is
                    # configured to use an older version of the klanten backend (that
                    # is, one that lacks the toestemmingZaakNotificatiesAlleenDigitaal
                    # field). In such a scenario, the enable_notification_channel_choice
                    # flag really shouldn't be set until the update has completed, but
                    # we suspect this is rare. But to validate that assumption, we log
                    # an error so we can remedy this in case we're wrong.
                    logger.error(
                        "SiteConfig.enable_notification_channel_choice should not be set if"
                        " toestemmingZaakNotificatiesAlleenDigitaal is not available from the klanten backend"
                    )

            phone_primary = klant.telefoonnummer
            phone_alternative = klant.telefoonnummer_alternatief

            if phone_primary and phone_primary != user.phonenumber:
                user.update_phonenumber(phone_primary)
                changed_fields.append("phonenumber")

            # eSuite supports at most one alternative phone number. Reconcile the
            # local non-standard phone DA to match: create, replace, or delete.
            desired_alternative = (
                phone_alternative
                if phone_alternative and phone_alternative != phone_primary
                else ""
            )
            if desired_alternative != user.phonenumber_alternative:
                user.digital_addresses.filter(
                    type=DigitalAddressType.phone, is_standard_for_type=False
                ).delete()
                if desired_alternative:
                    user.digital_addresses.create(
                        type=DigitalAddressType.phone,
                        value=desired_alternative,
                        login_type=user.login_type,
                        is_standard_for_type=False,
                    )
                changed_fields.append("phonenumber_alternative")

            if changed_fields:
                system_action(
                    f"updated user from klant API with fields: {', '.join(sorted(changed_fields))}",
                    content_object=user,
                )

        # Push-back: if eSuite has no email, push the local standard email DA there
        # (unless it is a generated placeholder).
        if not klant.emailadres:
            local_standard_email = user.digital_addresses.filter(
                type=DigitalAddressType.email, is_standard_for_type=True
            ).first()
            if local_standard_email and not is_placeholder_email(
                local_standard_email.value
            ):
                self.partial_update_klant(
                    klant, {"emailadres": local_standard_email.value}
                )
                system_action(
                    "pushed standard email to eSuite klant",
                    content_object=user,
                )

    def partial_update_klant(self, klant: Klant, update_data) -> Klant:
        response = self.client.patch(url=klant.url, json=update_data)
        self.client.raise_for_status(response)
        data = self.client.parse_json(response)
        return self.client.factory(Klant, data)

    def update_klant_from_user(
        self,
        klant: Klant,
        user: User,
        update_fields: (
            Sequence[
                Literal[
                    "telefoonnummer",
                    "telefoonnummerAlternatief",
                    "emailadres",
                    "toestemmingZaakNotificatiesAlleenDigitaal",
                ]
            ]
            | None
        ) = None,
    ):
        valid_update_fields = {
            "telefoonnummer",
            "telefoonnummerAlternatief",
            "emailadres",
            "toestemmingZaakNotificatiesAlleenDigitaal",
        }

        if update_fields:
            for field in update_fields:
                if field not in valid_update_fields:
                    raise ValueError(f"{field} is not a valid entry for update_fields")

        update_data: KlantWritePayload = {
            "emailadres": user.email or None,
            "telefoonnummer": user.phonenumber or None,
            "telefoonnummerAlternatief": user.phonenumber_alternative or None,
            "toestemmingZaakNotificatiesAlleenDigitaal": user.case_notification_channel
            == NotificationChannelChoice.digital_only,
        }

        the_keys = set(update_data.keys())
        if update_fields and set(update_fields) != valid_update_fields:
            for field in the_keys:
                if field not in update_fields:
                    del update_data[field]

        # Never overwrite the klant's email with a generated placeholder
        if is_placeholder_email(user.email):
            update_data.pop("emailadres", None)

        klant = self.partial_update_klant(klant, update_data)
        system_action(
            f"patched klant from user profile edit with fields: {', '.join(sorted(update_data.keys()))}",
            user=user,
        )
        return klant


# Contactmoment resolution is IO-bound, so the worker count is not tied to CPU count.
# Kept modest to avoid hammering eSuite, which is the constrained side.
_DEFAULT_CONTACTMOMENT_WORKERS = 8

# The klantinteracties API returns 100 rows per page by default and accepts at
# most 500. Without a kanaal filter this listing spans every interaction the
# partij was a betrokkene on, across all channels and all time, so the default
# page size is easier to exceed than it used to be.
_KLANTCONTACTEN_PAGE_SIZE = 500


class KlantContactMomentSkipReason(enum.Enum):
    RESOLUTION_FAILED = "resolution_failed"
    TIMEOUT = "timeout"


@dataclass
class SkippedKlantContactMoment:
    kcm_url: str
    reason: KlantContactMomentSkipReason


@dataclass
class KlantContactMomentenResult:
    klantcontactmomenten: list[KlantContactMoment]
    skipped: list[SkippedKlantContactMoment]
    # Set when the klantcontactmomenten list call itself failed, so `skipped` cannot
    # enumerate what is missing: without that response we do not know the urls.
    list_fetch_failed: bool = False

    @property
    def is_incomplete(self) -> bool:
        """Whether results are incomplete in a way that is worth reporting.

        A contactmoment that timed out may well resolve on a later attempt, and a
        failed list call hides an unknown number of entries. Both mean the user is
        looking at less than they have.
        """
        return self.list_fetch_failed or bool(self.skipped)


class eSuiteVragenService(KlantenService):
    config: ESuiteKlantConfig

    def __init__(self, config: ESuiteKlantConfig | None = None):
        self.config = config or ESuiteKlantConfig.get_solo()
        if not self.config:
            raise ImproperlyConfigured(
                "eSuiteVragenService instance needs a configuration"
            )

        self.service_config = self.config.contactmomenten_service
        if not self.service_config:
            raise ImproperlyConfigured(
                "eSuiteVragenService instance needs a servivce configuration"
            )

        self.client = build_zgw_client(
            service=self.service_config, client_factory=KlantAPIClient
        )
        if not self.client:
            raise ImproperlyConfigured("eSuiteVragenService instance needs a client")

    #
    # contactmomenten
    #
    def retrieve_contactmoment(self, url) -> ContactMoment:
        response = self.client.get(url)
        self.client.raise_for_status(response)
        data = self.client.parse_json(response)
        return self.client.factory(ContactMoment, data)

    def create_contactmoment(
        self,
        data: ContactMomentCreateData,
        *,
        klant: Klant | None = None,
        rol: str | None = KlantContactRol.BELANGHEBBENDE,
    ) -> ContactMoment:
        response = self.client.post("contactmomenten", json=data)
        self.client.raise_for_status(response)
        raw_data = self.client.parse_json(response)
        contactmoment = self.client.factory(ContactMoment, raw_data)

        if klant:
            # relate contact to klant though a klantcontactmoment
            response = self.client.post(
                "klantcontactmomenten",
                json={
                    "klant": klant.url,
                    "contactmoment": contactmoment.url,
                    "verzendBevestigingsmail": self.config.send_klantcontact_confirmation_email,
                    "rol": rol,
                },
            )
            self.client.raise_for_status(response)

            # The contact form's own success redirect lands back on "Mijn vragen",
            # so the klant's cached klantcontactmomenten listing must not serve the
            # snapshot from before this question existed.
            if contactmomenten_client := build_contactmomenten_client():
                contactmomenten_client.list_klantcontactmomenten_for_klant.invalidate(
                    contactmomenten_client, klant.url
                )

        return contactmoment

    #
    # objectcontactmomenten
    #
    def retrieve_objectcontactmoment(
        self, contactmoment: ContactMoment, object_type: str
    ) -> ObjectContactMoment | None:
        ocms = self.retrieve_objectcontactmomenten_for_object_type(
            contactmoment, object_type
        )
        if ocms:
            return ocms[0]

    def retrieve_objectcontactmomenten_for_object_type(
        self, contactmoment: ContactMoment, object_type: str
    ) -> list[ObjectContactMoment]:
        moments = self.retrieve_objectcontactmomenten_for_contactmoment(contactmoment)

        # eSuite doesn't implement a `object_type` query parameter
        ret = [moment for moment in moments if moment.object_type == object_type]

        return ret

    def create_objectcontactmoment(
        self,
        contactmoment: ContactMoment,
        zaak: Zaak,
        object_type: str = "zaak",
    ) -> ObjectContactMoment:
        response = self.client.post(
            "objectcontactmomenten",
            json={
                "contactmoment": contactmoment.url,
                "object": zaak.url,
                "objectType": object_type,
            },
        )
        self.client.raise_for_status(response)
        data = self.client.parse_json(response)
        return self.client.factory(ObjectContactMoment, data)

    def retrieve_objectcontactmomenten_for_zaak(
        self, zaak: Zaak
    ) -> list[ObjectContactMoment]:
        response = self.client.get("objectcontactmomenten", params={"object": zaak.url})
        self.client.raise_for_status(response)
        data = self.client.parse_json(response)
        all_data = list(pagination_helper(self.client, data))
        object_contact_momenten = self.client.factory(ObjectContactMoment, all_data)

        # resolve linked resources
        contactmoment_mapping = {}
        for ocm in object_contact_momenten:
            if not ocm.object == zaak.url:
                raise ValueError("objectcontactmoment not linked to zaak")

            ocm.object = zaak

            contactmoment_url = ocm.contactmoment
            if contactmoment_url in contactmoment_mapping:
                ocm.contactmoment = contactmoment_mapping[contactmoment_url]
            else:
                ocm.contactmoment = self.retrieve_contactmoment(contactmoment_url)
                contactmoment_mapping[contactmoment_url] = ocm.contactmoment

        return object_contact_momenten

    def retrieve_objectcontactmomenten_for_contactmoment(
        self, contactmoment: ContactMoment
    ) -> list[ObjectContactMoment]:
        response = self.client.get(
            "objectcontactmomenten", params={"contactmoment": contactmoment.url}
        )
        self.client.raise_for_status(response)
        data = self.client.parse_json(response)
        all_data = list(pagination_helper(self.client, data))
        object_contact_momenten = self.client.factory(ObjectContactMoment, all_data)

        # Do not rely on the backend to apply the 'contactmoment' filter: a backend
        # that ignores it would link the question to objects (e.g. a zaak) of another
        # contactmoment. Match on UUID rather than URL, so a different hostname or
        # gateway in the stored URL does not break the link.
        contactmoment_uuid = uuid_from_url(contactmoment.url)
        linked = [
            ocm
            for ocm in object_contact_momenten
            if contactmoment_uuid is not None
            and uuid_from_url(
                ocm.contactmoment
                if isinstance(ocm.contactmoment, str)
                else ocm.contactmoment.url
            )
            == contactmoment_uuid
        ]
        if len(linked) != len(object_contact_momenten):
            logger.warning(
                "objectcontactmomenten returned links of other contactmomenten, "
                "the backend ignored the contactmoment filter",
                contactmoment_url=contactmoment.url,
            )
        return linked

    #
    # klantcontactmomenten
    #
    @staticmethod
    def _list_klantcontactmomenten_for_klant(
        client: ContactmomentenClient, klant: Klant
    ) -> tuple[list[KlantContactMoment], bool]:
        """List one klant's klantcontactmomenten, reporting failure instead of raising.

        Shared by the full resolve (`fetch_klantcontactmomenten`), the detail-page
        lookup (`fetch_klantcontactmoment`), and the login cache warm-up: all three
        need the unresolved listing before deciding what, if anything, to resolve, and
        all three share one cache entry because the pagination bound lives on the
        client rather than being passed per call. Caught broadly rather than just
        `KlantAPIError`: a data-invariant `ValueError` (mismatched klant) means this
        klant's listing failed just as much as an HTTP error would.
        """
        try:
            return (
                client.list_klantcontactmomenten_for_klant(klant.url),
                False,
            )
        except Exception:
            logger.exception(
                "Failed to list klantcontactmomenten for klant", klant_url=klant.url
            )
            return [], True

    def retrieve_klantcontactmomenten_for_klant(
        self, klant: Klant
    ) -> KlantContactMomentenResult:
        """List a klant's klantcontactmomenten and resolve their contactmomenten."""
        client = build_contactmomenten_client()
        if client is None:
            return KlantContactMomentenResult(
                klantcontactmomenten=[], skipped=[], list_fetch_failed=True
            )

        kcms, list_failed = self._list_klantcontactmomenten_for_klant(client, klant)
        result = self._resolve_contactmomenten(kcms)
        if list_failed:
            result.list_fetch_failed = True
        return result

    def _resolve_contactmomenten(
        self, kcms: list[KlantContactMoment]
    ) -> KlantContactMomentenResult:
        """Replace each klantcontactmoment's contactmoment URL with the full resource.

        eSuite offers no bulk endpoint, so every contactmoment costs its own request.
        Doing that sequentially dominates the response time of the "Mijn vragen"
        pages, so the requests are spread over a pool of workers instead, following
        the same per-item submit + `as_completed(timeout=...)` pattern `ZGWService`
        uses for resolving zaken in parallel.

        Contactmomenten that cannot be retrieved are reported as skipped rather than
        failing the whole page: an incomplete list the user is warned about beats no
        list at all.
        """
        if not kcms:
            return KlantContactMomentenResult(klantcontactmomenten=[], skipped=[])

        max_workers = (
            self.config.contactmoment_num_workers or _DEFAULT_CONTACTMOMENT_WORKERS
        )

        future_to_kcm: dict[concurrent.futures.Future, KlantContactMoment] = {}
        remaining: dict[int, int] = {}
        failed_ids: set[int] = set()

        # Each worker gets its own client because requests.Session is not
        # thread-safe. Built here rather than inside the worker: building one reads
        # the config from the database, and a worker thread cannot see rows written
        # by an as yet uncommitted transaction on the calling thread.
        with parallel(max_workers=max_workers) as executor:
            for kcm in kcms:
                remaining[id(kcm)] = 1
                future = executor.submit(
                    self._resolve_single_contactmoment,
                    kcm,
                    build_contactmomenten_client(),
                )
                future_to_kcm[future] = kcm

            try:
                for future in concurrent.futures.as_completed(
                    future_to_kcm, timeout=self.config.contactmoment_fetch_timeout
                ):
                    kcm = future_to_kcm[future]
                    remaining[id(kcm)] -= 1
                    try:
                        future.result()
                    except Exception:
                        failed_ids.add(id(kcm))
            except concurrent.futures.TimeoutError:
                logger.warning("Timed out resolving contactmomenten", exc_info=True)

        resolved: list[KlantContactMoment] = []
        skipped: list[SkippedKlantContactMoment] = []
        for kcm in kcms:
            kid = id(kcm)
            if remaining[kid] != 0:
                skipped.append(
                    SkippedKlantContactMoment(
                        kcm_url=kcm.contactmoment,
                        reason=KlantContactMomentSkipReason.TIMEOUT,
                    )
                )
            elif kid in failed_ids:
                skipped.append(
                    SkippedKlantContactMoment(
                        kcm_url=kcm.contactmoment,
                        reason=KlantContactMomentSkipReason.RESOLUTION_FAILED,
                    )
                )
            else:
                resolved.append(kcm)

        return KlantContactMomentenResult(
            klantcontactmomenten=resolved, skipped=skipped
        )

    @staticmethod
    def _resolve_single_contactmoment(
        kcm: KlantContactMoment, client: ContactmomentenClient | None
    ) -> None:
        """Resolve one klantcontactmoment's contactmoment url in a worker thread.

        Runs no queries of its own: the client is built by the caller.
        """
        if client is None:
            raise KlantAPIError("No contactmomenten client configured")

        contactmoment_url = kcm.contactmoment
        try:
            kcm.contactmoment = client.retrieve_contactmoment(contactmoment_url)
        except Exception:
            logger.exception(
                "Failed to resolve contactmoment",
                contactmoment_url=contactmoment_url,
            )
            raise

    @staticmethod
    def _get_subject_mapping() -> dict[str, str]:
        """Map every e-suite subject code to its configured OIP subject.

        Built once per listing; resolving it per contactmoment costs a query per row.
        Where several OIP subjects share an e-suite code the first by `order` wins,
        matching the ordering on `ContactFormSubject`.
        """
        mapping: dict[str, str] = {}
        duplicated_codes: set[str] = set()

        for code, subject in ContactFormSubject.objects.exclude(
            esuite_subject_code__isnull=True
        ).values_list("esuite_subject_code", "subject"):
            if code in mapping:
                duplicated_codes.add(code)
                continue
            mapping[code] = subject

        if duplicated_codes:
            logger.warning(
                "Multiple OIP subjects mapped to the same e-suite subject code; "
                "using the first one",
                esuite_subject_codes=sorted(duplicated_codes),
            )

        return mapping

    @staticmethod
    def _get_kcm_subject(
        kcm: KlantContactMoment,
        subject_mapping: dict[str, str],
    ) -> str | None:
        """
        Determine the subject (`onderwerp`) of a `KlantContactMoment.contactmoment`:
            1. replace e-suite subject code with corresponding OIP configured subject or
            2. return the first OIP subject if multiple subjects are mapped to the same
               e-suite code or
            3. return the the e-suite subject code if no mapping exists
        """
        esuite_subject_code = getattr(kcm.contactmoment, "onderwerp", "")

        if (subject := subject_mapping.get(esuite_subject_code)) is not None:
            return subject

        logger.warning(
            "Could not determine OIP subject for contactmoment; falling back on e-suite subject code ('onderwerp')",
            contactmoment_url=kcm.contactmoment.url,
        )
        return esuite_subject_code

    def contactmoment_has_new_answer(
        self,
        contactmoment: ContactMoment,
        local_kcm_mapping: dict[str, KlantContactMomentAnswer] | None = None,
    ) -> bool:
        return contactmoment_has_new_answer(
            contactmoment,
            local_kcm_mapping,
        )

    @staticmethod
    def get_kcm_answer_mapping(
        contactmomenten: list[ContactMoment],
        user: User,
    ) -> dict[str, KlantContactMomentAnswer]:
        return KlantContactMomentAnswer.objects.get_or_create_mapping(
            user, [contactmoment.url for contactmoment in contactmomenten]
        )

    def _build_question_dto(
        self,
        kcm: KlantContactMoment,
        local_kcm_mapping: dict[str, KlantContactMomentAnswer] | None = None,
        subject_mapping: dict[str, str] | None = None,
    ) -> Question:
        if isinstance(kcm.contactmoment, str):
            raise ValueError("Received unresolved contactmoment")

        if subject_mapping is None:
            subject_mapping = self._get_subject_mapping()

        question_data = {
            "identification": kcm.contactmoment.identificatie,
            "url": reverse(
                "cases:contactmoment_detail",
                kwargs={
                    "api_service": KlantenServiceType.ESUITE.value,
                    "kcm_uuid": kcm.uuid,
                },
            ),
            "api_source_url": kcm.contactmoment.url,
            "api_source_uuid": kcm.contactmoment.uuid,
            "subject": self._get_kcm_subject(kcm, subject_mapping) or "",
            "question_text": kcm.contactmoment.tekst,
            "answers": esuite_answers(kcm.contactmoment),
            "registered_date": datetime.datetime.fromisoformat(
                kcm.contactmoment.registratiedatum.isoformat()
            ),
            "status": str(Status.safe_label(kcm.contactmoment.status, _("Onbekend"))),
            "channel": kcm.contactmoment.kanaal,
            "new_answer_available": self.contactmoment_has_new_answer(
                kcm.contactmoment, local_kcm_mapping=local_kcm_mapping
            ),
            "api_service": KlantenServiceType.ESUITE,
        }
        return QuestionValidator.validate_python(question_data)

    @staticmethod
    def _retrieve_klanten(
        klanten_client: KlantenClient,
        user_bsn: str | None,
        user_kvk_or_rsin: str | None,
        vestigingsnummer: str | None,
    ) -> list[Klant]:
        if user_bsn:
            return klanten_client.retrieve_klanten_for_bsn(user_bsn)
        return klanten_client.retrieve_klanten_for_kvk_or_rsin(
            user_kvk_or_rsin, vestigingsnummer=vestigingsnummer
        )

    def fetch_klantcontactmomenten(
        self,
        user_bsn: str | None = None,
        user_kvk_or_rsin: str | None = None,
        vestigingsnummer: str | None = None,
    ) -> KlantContactMomentenResult:
        if not user_bsn and not user_kvk_or_rsin:
            return KlantContactMomentenResult(klantcontactmomenten=[], skipped=[])

        klanten_client = build_klanten_client()
        if klanten_client is None:
            return KlantContactMomentenResult(
                klantcontactmomenten=[], skipped=[], list_fetch_failed=True
            )

        klanten = self._retrieve_klanten(
            klanten_client, user_bsn, user_kvk_or_rsin, vestigingsnummer
        )

        kcms: list[KlantContactMoment] = []
        skipped: list[SkippedKlantContactMoment] = []
        list_fetch_failed = False
        for klant in klanten:
            result = self.retrieve_klantcontactmomenten_for_klant(klant)
            kcms.extend(result.klantcontactmomenten)
            skipped.extend(result.skipped)
            list_fetch_failed = list_fetch_failed or result.list_fetch_failed

        # combine sorting for moments of all klanten for a bsn
        kcms.sort(key=lambda kcm: kcm.contactmoment.registratiedatum, reverse=True)

        return KlantContactMomentenResult(
            klantcontactmomenten=kcms,
            skipped=skipped,
            list_fetch_failed=list_fetch_failed,
        )

    def fetch_klantcontactmoment(
        self,
        kcm_uuid: str,
        user_bsn: str | None = None,
        user_kvk_or_rsin: str | None = None,
        vestigingsnummer: str | None = None,
    ) -> KlantContactMoment | None:
        """Retrieve a single klantcontactmoment, resolving only its own contactmoment.

        The list variant resolves every klantcontactmoment for the user because it
        needs to show them all; this one only needs one, so it lists (cheap: one
        request per klant, no resolution) and resolves the single match instead of
        reusing `fetch_klantcontactmomenten`.
        """
        if not user_bsn and not user_kvk_or_rsin:
            return None

        klanten_client = build_klanten_client()
        contactmomenten_client = build_contactmomenten_client()
        if klanten_client is None or contactmomenten_client is None:
            return None

        klanten = self._retrieve_klanten(
            klanten_client, user_bsn, user_kvk_or_rsin, vestigingsnummer
        )

        for klant in klanten:
            kcms, _ = self._list_klantcontactmomenten_for_klant(
                contactmomenten_client, klant
            )
            for kcm in kcms:
                if kcm_uuid != str(kcm.uuid):
                    continue
                try:
                    kcm.contactmoment = contactmomenten_client.retrieve_contactmoment(
                        kcm.contactmoment
                    )
                except KlantAPIError:
                    logger.exception(
                        "Failed to resolve contactmoment", kcm_uuid=kcm_uuid
                    )
                    return None
                return kcm

        return None

    def warm_klantcontactmomenten_cache(
        self,
        user_bsn: str | None = None,
        user_kvk_or_rsin: str | None = None,
        vestigingsnummer: str | None = None,
    ) -> None:
        """Populate the klantcontactmomenten listing cache for a user's klant(en).

        Called from the login cache warm-up task, off the request cycle, so that by
        the time the user opens "Mijn vragen" the listing is already cached.
        Deliberately does not resolve any contactmoment: a page view bounds itself to
        one page's worth of resolutions, but a warm-up has no such boundary, so
        resolving here would turn one login into one request per question ever asked.
        """
        if not user_bsn and not user_kvk_or_rsin:
            return

        klanten_client = build_klanten_client()
        contactmomenten_client = build_contactmomenten_client()
        if klanten_client is None or contactmomenten_client is None:
            return

        klanten = self._retrieve_klanten(
            klanten_client, user_bsn, user_kvk_or_rsin, vestigingsnummer
        )
        for klant in klanten:
            self._list_klantcontactmomenten_for_klant(contactmomenten_client, klant)

    def list_questions(
        self, fetch_params: FetchParameters, user: User
    ) -> QuestionsResult:
        result = self.fetch_klantcontactmomenten(**fetch_params)
        kcms = result.klantcontactmomenten

        klant_config = ESuiteKlantConfig.get_solo()
        if exclude_range := klant_config.exclude_contactmoment_kanalen:
            kcms = [
                item
                for item in kcms
                if glom.glom(item, "contactmoment.kanaal") not in exclude_range
            ]

        # Both mappings cover the whole page, so they are resolved once here rather
        # than per contactmoment.
        local_kcm_mapping = self.get_kcm_answer_mapping(
            [kcm.contactmoment for kcm in kcms], user
        )
        subject_mapping = self._get_subject_mapping()

        contactmomenten = [
            self._build_question_dto(
                kcm,
                local_kcm_mapping=local_kcm_mapping,
                subject_mapping=subject_mapping,
            )
            for kcm in kcms
        ]
        return QuestionsResult(
            questions=contactmomenten, is_incomplete=result.is_incomplete
        )

    def retrieve_question(
        self, fetch_params: FetchParameters, question_uuid: str, user: User
    ) -> tuple[Question | None, ZaakWithApiGroup | None]:
        if not (kcm := self.fetch_klantcontactmoment(question_uuid, **fetch_params)):
            return None, None

        zaak_with_api_group: ZaakWithApiGroup | None = None
        try:
            ocm = self.retrieve_objectcontactmoment(kcm.contactmoment, "zaak")
        except KlantAPIError:
            logger.warning(
                "Failed to retrieve objectcontactmoment for contactmoment",
                contactmoment_url=kcm.contactmoment.url,
            )
            ocm = None
        if ocm and ocm.object_type == "zaak":
            zaak_url = ocm.object
            try:
                api_group = ZGWApiGroupConfig.objects.resolve_group_from_hints(
                    url=zaak_url
                )
            except ZGWApiGroupConfig.DoesNotExist:
                logger.error(
                    "Unable to find matched contactmomenten zaak in any zgw backend"
                )
            else:
                zaak = ZGWService().fetch_zaak_by_url(zaak_url, api_group)
                if zaak:
                    zaak_with_api_group = ZaakWithApiGroup(
                        zaak=zaak, api_group=api_group
                    )

        return self._build_question_dto(kcm), zaak_with_api_group

    def list_questions_for_zaak(self, zaak: Zaak, user: User) -> list[Question]:
        # fetch klantcontactmomenten for filtering
        fetch_params = self.get_fetch_parameters(user)
        # Only used to filter the zaak's contactmomenten down to the user's own; an
        # incomplete fetch can hide a question here, which the caller cannot express.
        klantcontactmomenten = self.fetch_klantcontactmomenten(
            **fetch_params
        ).klantcontactmomenten
        relevant_contactmomenten_urls = {
            kcm.contactmoment.url for kcm in klantcontactmomenten
        }

        # fetch contactmomenten for zaak, filter out those not attched to a klant
        objectcontactmomenten = self.retrieve_objectcontactmomenten_for_zaak(zaak)
        contactmomenten: list[ContactMoment] = []
        for ocm in objectcontactmomenten:
            contactmoment: ContactMoment | None = getattr(ocm, "contactmoment", None)
            if contactmoment and contactmoment.url in relevant_contactmomenten_urls:
                contactmomenten.append(contactmoment)

        contactmomenten.sort(key=lambda q: q.registratiedatum, reverse=True)

        if exclude_range := self.config.exclude_contactmoment_kanalen:
            contactmomenten = [
                item
                for item in contactmomenten
                if glom.glom(item, "kanaal") not in exclude_range
            ]

        kcm_answer_mapping = self.get_kcm_answer_mapping(contactmomenten, user)
        questions: list[Question] = []
        for contactmoment in contactmomenten:
            new_answer_available = contactmoment_has_new_answer(
                contactmoment, kcm_answer_mapping
            )
            questions.append(
                dict(
                    identification=contactmoment.identificatie,
                    api_source_url=contactmoment.url,
                    api_source_uuid=contactmoment.uuid,
                    zaak_detail_url=zaak.url,
                    subject=contactmoment.onderwerp,
                    question_text=contactmoment.tekst,
                    answers=esuite_answers(contactmoment),
                    registered_date=contactmoment.registratiedatum,
                    status=contactmoment.status,
                    channel=contactmoment.kanaal,
                    new_answer_available=new_answer_available,
                    api_service=KlantenServiceType.ESUITE,
                )
            )

        return [QuestionValidator.validate_python(q) for q in questions]


@dataclass(frozen=True)
class OpenKlant2Answer:
    answer: str
    answer_kcm_uuid: str
    nummer: str
    plaatsgevonden_op: datetime.datetime

    # metadata
    viewed: bool = False

    @classmethod
    def from_klantcontact(cls, klantcontact: KlantContact) -> Self:
        if klantcontact["inhoud"] is None:
            raise ValueError("Klantcontact did not contain any content in `inhoud`")

        return cls(
            answer=klantcontact["inhoud"],
            answer_kcm_uuid=klantcontact["uuid"],
            nummer=klantcontact["nummer"],
            plaatsgevonden_op=datetime.datetime.fromisoformat(
                klantcontact["plaatsgevondenOp"]
            ),
        )


class OpenKlant2Question(BaseModel):
    url: str
    question: str
    question_kcm_uuid: str
    onderwerp: str
    kanaal: str
    taal: str
    nummer: str
    plaatsgevonden_op: datetime.datetime

    # List of answers, sorted by datetime (newest first)
    answers: list[OpenKlant2Answer] = []

    # The status of every interne taak on the question and its reactions, which is
    # what says whether the municipality considers the question dealt with.
    interne_taak_statuses: tuple[str, ...] = ()

    # The zaak the question was asked about, read off the onderwerpobjecten the
    # listing already expanded, so the detail page needs no request of its own.
    zaak_uuid: str | None = None

    model_config = ConfigDict(arbitrary_types_allowed=True, frozen=True)

    @field_validator("answers")
    @classmethod
    def sort_answers_by_datetime(
        cls, answers: list[OpenKlant2Answer]
    ) -> list[OpenKlant2Answer]:
        """
        Ensure answers are always sorted by datetime (newest first), with nummer as
        secondary sort key.

        This validator guarantees that regardless of how an OpenKlant2Question object
        is created, the answers list will be properly sorted.
        """
        if not answers:
            return answers

        return sorted(
            answers,
            key=lambda a: (a.plaatsgevonden_op, a.nummer),
            reverse=True,
        )

    @classmethod
    def from_klantcontact_and_answers(
        cls,
        klantcontact: KlantContact,
        answers: list[OpenKlant2Answer] | None = None,
        interne_taak_statuses: tuple[str, ...] = (),
        zaak_uuid: str | None = None,
    ) -> Self:
        return cls(
            interne_taak_statuses=interne_taak_statuses,
            zaak_uuid=zaak_uuid,
            # `inhoud` is nullable, and a klantcontact registered by an employee can
            # come in without it. Refusing to build the question would take its
            # reactions with it, so an empty question beats no question at all.
            question=klantcontact["inhoud"] or "",
            question_kcm_uuid=klantcontact["uuid"],
            onderwerp=klantcontact["onderwerp"],
            kanaal=klantcontact["kanaal"],
            taal=klantcontact["taal"],
            nummer=klantcontact["nummer"],
            plaatsgevonden_op=datetime.datetime.fromisoformat(
                klantcontact["plaatsgevondenOp"]
            ),
            answers=answers or [],
            url=klantcontact["url"],
        )

    @property
    def answer(self) -> OpenKlant2Answer | None:
        """Return the newest/latest answer (first in the sorted list), or None if no answers."""
        return self.answers[0] if self.answers else None

    @property
    def is_afgehandeld(self) -> bool:
        """Whether every interne taak this conversation raised has been dealt with.

        At least one taak has to exist: a question nobody ever raised a taak for is
        not thereby finished. And every one of them has to be done, so that a
        question does not read as finished while a follow-up taak for a tussenbericht
        is still open.

        Tested for `verwerkt` rather than against `te_verwerken`, which is the same
        thing today because those are the only two statuses. Should a third appear,
        this errs towards leaving a question open rather than telling a citizen their
        question is closed when it is not.
        """
        return bool(self.interne_taak_statuses) and all(
            status == InterneTaakStatus.verwerkt
            for status in self.interne_taak_statuses
        )


class OpenKlant2Service(
    LogMixin,
    KlantenService,
):
    config: OpenKlant2Config
    client: OpenKlantClient

    def __init__(self, config: OpenKlant2Config | None = None):
        self.config = config or OpenKlant2Config.get_solo()
        if not self.config.service:
            raise ImproperlyConfigured("No openklant2 Service object configured")

        self.client = self.build_client()

        if mijn_vragen_actor := getattr(config, "mijn_vragen_actor", None):
            self.mijn_vragen_actor = (
                uuid.UUID(mijn_vragen_actor)
                if isinstance(mijn_vragen_actor, str)
                else mijn_vragen_actor
            )

    def build_client(self) -> OpenKlantClient:
        """Build a client for the configured service.

        Called once per worker by the conversation walk as well as here, because
        `requests.Session` is not thread safe and a worker cannot share `self.client`.
        Reading the service configuration is what keeps this on the calling thread: a
        worker cannot see rows written by an as yet uncommitted transaction here.
        """
        return build_zgw_client(
            service=self.config.service, client_factory=OpenKlantClient
        )

    def find_partij_for_params(self, params: PartijListParams) -> Partij | None:
        """Find a single partij, using only the listing.

        The listing already returns the full partij representation, so retrieving it
        again by uuid costs a second request for a response we already have. No caller
        reads the partij's `_expand`, which is the only thing the retrieval could add,
        and this lookup sits in front of every klantinteracties page.
        """
        resp = self.client.partij.list(params=params)

        if (count := resp["count"]) > 0:
            if count > 1:
                # TODO: Is this a use-case? The API seems to allow this
                logger.error("Multiple personen found in Openklant2 for a single BSN")

            return resp["results"][0]

        return None

    @staticmethod
    def _bsn_list_param(bsn: str) -> PartijListParams:
        return {
            "partijIdentificator__codeSoortObjectId": "bsn",
            "partijIdentificator__codeRegister": "brp",
            "partijIdentificator__codeObjecttype": "natuurlijk_persoon",
            "partijIdentificator__objectId": bsn,
            "soortPartij": "persoon",
        }

    @staticmethod
    def _kvk_list_param(kvk: str) -> PartijListParams:
        return {
            "partijIdentificator__codeSoortObjectId": "kvk_nummer",
            "partijIdentificator__codeRegister": "hr",
            "partijIdentificator__codeObjecttype": "niet_natuurlijk_persoon",
            "partijIdentificator__objectId": kvk,
            "soortPartij": "organisatie",
        }

    def find_persoon_for_bsn(self, bsn: str) -> Partij | None:
        return self.find_partij_for_params(params=self._bsn_list_param(bsn))

    def find_organisatie_for_kvk_and_vestiging(
        self,
        *,
        kvk: str,
        vestigingsnummer: str | None = None,
    ) -> Partij | None:
        parent_kvk_results = list(
            self.client.partij_identificator.list_iter(
                params={
                    "partijIdentificatorCodeSoortObjectId": "kvk_nummer",
                    "partijIdentificatorCodeRegister": "hr",
                    "partijIdentificatorCodeObjecttype": "niet_natuurlijk_persoon",
                    "partijIdentificatorObjectId": kvk,
                }
            )
        )
        if not parent_kvk_results:
            return None

        kvk_pi: PartijIdentificator
        kvk_pi_count = len(parent_kvk_results)

        if kvk_pi_count == 0:
            return None

        kvk_pi = parent_kvk_results[0]
        if kvk_pi_count > 1:
            logger.error(
                "Unexpectedly found Partij Identificatoren for single kvk, defaulting to first option",
                pi_count=kvk_pi_count,
                kvk=kvk,
                selected_uuid=kvk_pi["uuid"],
            )

        # Return the kvk partij if no vestiging
        if not vestigingsnummer:
            if not (kvk_partij_ref := kvk_pi["identificeerdePartij"]):
                # The PI exists, but not a Partij for the legal entity
                return None

            return self.client.partij.retrieve(kvk_partij_ref["uuid"])

        # Bit convoluted: find all PIs for a vestiging, then cross-reference to the kvk
        # pi for the parent
        try:
            vestiging_pi = next(
                result
                for result in self.client.partij_identificator.list_iter(
                    params={
                        "partijIdentificatorCodeSoortObjectId": "vestigingsnummer",
                        "partijIdentificatorCodeRegister": "hr",
                        "partijIdentificatorCodeObjecttype": "vestiging",
                        "partijIdentificatorObjectId": vestigingsnummer,
                    }
                )
                if result["subIdentificatorVan"]
                and result["subIdentificatorVan"]["uuid"] == kvk_pi["uuid"]
            )
        except StopIteration:
            return None

        if not vestiging_pi["identificeerdePartij"]:
            logger.warning(
                "Found a Partij Identificator for vestiging without a linked Partij",
                object_id=vestiging_pi["partijIdentificator"]["objectId"],
            )
            return None

        return self.client.partij.retrieve(vestiging_pi["identificeerdePartij"]["uuid"])

    def get_partij_for_user(self, user: User) -> Partij | None:
        if user.kvk:
            return self.find_organisatie_for_kvk_and_vestiging(
                kvk=user.kvk,
                vestigingsnummer=user.vestiging,
            )

        if user.bsn:
            return self.find_persoon_for_bsn(user.bsn)

        return None

    def _partij_uuid_cache_key(self, user: User) -> str:
        # The bsn/kvk is hashed rather than used directly: cache keys turn up in
        # logs and monitoring, and these identify a citizen.
        identity = create_sha256_hash(
            f"{user.bsn}|{user.kvk}|{user.vestiging}", salt=settings.SECRET_KEY
        )
        return f"{self.config.service.api_root}:partij_uuid:{identity}"

    def resolve_partij_uuid(
        self, user: User, lookup: Callable[[], Partij | None]
    ) -> str | None:
        """Resolve a user's partij uuid, remembering it between requests.

        Every klantinteracties page starts by resolving the user's partij, and that
        costs a request before any of the work the page is actually for. The mapping
        from a user to their partij does not change once it exists, so it is worth
        caching, but only the uuid is: the partij representation is written back to
        from the profile pages, and serving a stale copy of it would risk patching
        over a change the user just made.

        A miss (or a disabled cache) falls through to `lookup`, which is what decides
        whether a missing partij should be created.
        """
        key = self._partij_uuid_cache_key(user)
        if cached := cache.get(key):
            return cached

        if not (partij := lookup()):
            # Not cached: a partij that does not exist yet is precisely the case the
            # next request should retry rather than take our word for.
            return None

        cache.set(key, partij["uuid"], self.config.partij_cache_timeout or 0)
        return partij["uuid"]

    def get_or_create_partij_for_user(self, user: User) -> tuple[Partij | None, bool]:
        partij = None
        created = False

        if user.kvk:
            # User has KVK, create/find organisatie
            organisatie = self.find_organisatie_for_kvk_and_vestiging(
                kvk=user.kvk,
                vestigingsnummer=user.vestiging,
            )

            if not organisatie:
                organisatie = self.client.partij.create_organisatie(
                    data={
                        "digitaleAdressen": None,
                        "voorkeursDigitaalAdres": None,
                        "rekeningnummers": None,
                        "voorkeursRekeningnummer": None,
                        "indicatieGeheimhouding": False,
                        "indicatieActief": True,
                        "voorkeurstaal": "nld",
                        "soortPartij": "organisatie",
                        "partijIdentificatie": {
                            "naam": user.company_name,
                        },
                    }
                )
                created = True

                try:
                    try:
                        # Check for an existing entity-only PI (e.g. where
                        # subIdentificatorVan is not set)
                        kvk_pi = next(
                            pi
                            for pi in self.client.partij_identificator.list_iter(
                                params={
                                    "partijIdentificatorCodeSoortObjectId": "kvk_nummer",
                                    "partijIdentificatorCodeRegister": "hr",
                                    "partijIdentificatorCodeObjecttype": "niet_natuurlijk_persoon",
                                    "partijIdentificatorObjectId": user.kvk,
                                }
                            )
                            if not pi["subIdentificatorVan"]
                        )
                    except StopIteration:
                        kvk_pi = self.client.partij_identificator.create(
                            data={
                                "identificeerdePartij": {"uuid": organisatie["uuid"]},
                                "partijIdentificator": {
                                    "codeObjecttype": "niet_natuurlijk_persoon",
                                    "codeSoortObjectId": "kvk_nummer",
                                    "objectId": user.kvk,
                                    "codeRegister": "hr",
                                },
                            }
                        )

                    if user.vestiging:
                        try:
                            next(
                                pi
                                for pi in self.client.partij_identificator.list_iter(
                                    params={
                                        "partijIdentificatorCodeSoortObjectId": "vestigingsnummer",
                                        "partijIdentificatorCodeRegister": "hr",
                                        "partijIdentificatorCodeObjecttype": "vestiging",
                                        "partijIdentificatorObjectId": user.vestiging,
                                    }
                                )
                                if pi["subIdentificatorVan"]
                                and pi["subIdentificatorVan"]["uuid"] == kvk_pi["uuid"]
                            )
                        except StopIteration:
                            self.client.partij_identificator.create(
                                data={
                                    "identificeerdePartij": {
                                        "uuid": organisatie["uuid"]
                                    },
                                    "subIdentificatorVan": {
                                        "uuid": kvk_pi["uuid"],
                                    },
                                    "partijIdentificator": {
                                        "codeObjecttype": "vestiging",
                                        "codeSoortObjectId": "vestigingsnummer",
                                        "objectId": user.vestiging,
                                        "codeRegister": "hr",
                                    },
                                }
                            )
                except Exception:
                    logger.exception("Unable to register identificatoren for partij")

            partij = organisatie

        else:
            # No KVK, always create/find persoon (regardless of BSN)
            if user.bsn:  # noqa: SIM108
                # Try to find existing persoon by BSN
                persoon = self.find_persoon_for_bsn(user.bsn)
            else:
                # No BSN, can't find existing persoon
                persoon = None

            if not persoon:
                # Create new persoon
                partij_data = {
                    "digitaleAdressen": None,
                    "voorkeursDigitaalAdres": None,
                    "rekeningnummers": None,
                    "voorkeursRekeningnummer": None,
                    "indicatieGeheimhouding": False,
                    "indicatieActief": True,
                    "voorkeurstaal": "nld",
                    "soortPartij": "persoon",
                    "partijIdentificatie": {
                        "contactnaam": {
                            "voornaam": user.first_name,
                            "achternaam": user.last_name,
                            "voorletters": "",
                            "voorvoegselAchternaam": "",
                        },
                    },
                }

                # Only add identificatoren if user has BSN
                if user.bsn:
                    partij_data["partijIdentificatoren"] = [
                        {
                            "partijIdentificator": {
                                "codeObjecttype": "natuurlijk_persoon",
                                "codeSoortObjectId": "bsn",
                                "objectId": user.bsn,
                                "codeRegister": "brp",
                            }
                        }
                    ]

                persoon = self.client.partij.create_persoon(
                    data=cast(CreatePartijPersoonData, partij_data)
                )
                created = True

            partij = persoon

        msg = (
            f"{'created' if created else 'retrieved'} partij {partij['uuid']} for user"
        )
        system_action(msg, content_object=user)

        return partij, created

    def _retrieve_digitale_addressen(
        self,
        subject_type: Literal["partij", "betrokkene"],
        uuid: str,
    ) -> list[DigitaalAdres]:
        if subject_type == "partij":
            paginated_data = self.client.digitaal_adres.list(
                params={"verstrektDoorPartij__uuid": uuid}
            )
        else:
            paginated_data = self.client.digitaal_adres.list(
                params={"verstrektDoorBetrokkene__uuid": uuid}
            )

        digitale_adressen = list(pagination_helper(self.client, paginated_data))

        return digitale_adressen

    def retrieve_digitale_addressen_for_partij(
        self, partij_uuid: str
    ) -> list[DigitaalAdres]:
        return self._retrieve_digitale_addressen("partij", uuid=partij_uuid)

    def retrieve_digitale_addressen_for_betrokkene(
        self, betrokkene_uuid: str
    ) -> list[DigitaalAdres]:
        return self._retrieve_digitale_addressen("betrokkene", uuid=betrokkene_uuid)

    def _filter_digitale_addressen(
        self,
        subject_type: Literal["partij", "betrokkene"],
        uuid: str,
        *,
        soort_digital_adres: Literal["email", "telefoonnummer"],
        adressen: Iterable[DigitaalAdres] | None = None,
    ) -> list[DigitaalAdres]:
        if adressen is None:
            match subject_type:
                case "partij":
                    adressen = self.retrieve_digitale_addressen_for_partij(uuid)
                case "betrokkene":
                    adressen = self.retrieve_digitale_addressen_for_betrokkene(uuid)
                case _:
                    assert_never(subject_type)

        return [
            digitaal_adres
            for digitaal_adres in adressen
            if digitaal_adres["soortDigitaalAdres"] == soort_digital_adres
        ]

    def filter_digitale_addressen_for_partij(
        self,
        partij_uuid: str,
        *,
        soort_digital_adres: Literal["email", "telefoonnummer"],
        adressen: Iterable[DigitaalAdres] | None = None,
    ) -> list[DigitaalAdres]:
        return self._filter_digitale_addressen(
            "partij",
            uuid=partij_uuid,
            soort_digital_adres=soort_digital_adres,
            adressen=adressen,
        )

    def filter_digitale_addressen_for_betrokkene(
        self,
        betrokkene_uuid: str,
        *,
        soort_digital_adres: Literal["email", "telefoonnummer"],
        adressen: Iterable[DigitaalAdres] | None = None,
    ) -> list[DigitaalAdres]:
        return self._filter_digitale_addressen(
            "betrokkene",
            uuid=betrokkene_uuid,
            soort_digital_adres=soort_digital_adres,
            adressen=adressen,
        )

    def _get_or_create_digitaal_adres(
        self,
        subject_type: Literal["partij", "betrokkene"],
        uuid: str,
        soort_adres: Literal["email", "telefoonnummer"],
        adres: str,
        is_standaard_adres: bool | None = None,
        adressen: list[DigitaalAdres] | None = None,
    ) -> tuple[DigitaalAdres, bool]:
        match soort_adres:
            case "telefoonnummer":
                normalize = _normalize_phone
            case "email":
                normalize = _normalize_email
            case _:
                assert_never(soort_adres)
        adres = normalize(adres)

        digitale_adressen = self._filter_digitale_addressen(
            subject_type=subject_type,
            uuid=uuid,
            soort_digital_adres=soort_adres,
            adressen=adressen,
        )
        for digitaal_adres in digitale_adressen:
            if normalize(digitaal_adres["adres"]) == adres:
                if (
                    is_standaard_adres is True
                    and not digitaal_adres["isStandaardAdres"]
                ):
                    updated = self.client.digitaal_adres.partial_update(
                        digitaal_adres["uuid"],
                        data=DigitaalAdresPartialUpdateData(isStandaardAdres=True),
                    )
                    return updated, False
                return digitaal_adres, False

        if subject_type == "partij":
            adres_data = DigitaalAdresCreateData(
                adres=adres,
                soortDigitaalAdres=soort_adres,
                isStandaardAdres=is_standaard_adres or False,
                omschrijving="OIP profiel",
                verstrektDoorPartij={"uuid": uuid},
                verstrektDoorBetrokkene=None,
            )
        else:
            adres_data = DigitaalAdresCreateData(
                adres=adres,
                soortDigitaalAdres=soort_adres,
                isStandaardAdres=is_standaard_adres or False,
                omschrijving="OIP profiel",
                verstrektDoorBetrokkene={"uuid": uuid},
                verstrektDoorPartij=None,
            )

        return self.client.digitaal_adres.create(data=adres_data), True

    def get_or_create_digitaal_adres_for_partij(
        self,
        partij_uuid: str,
        soort_adres: Literal["email", "telefoonnummer"],
        adres: str,
        is_standaard_adres: bool | None = None,
        adressen: list[DigitaalAdres] | None = None,
    ) -> tuple[DigitaalAdres, bool]:
        return self._get_or_create_digitaal_adres(
            "partij",
            uuid=partij_uuid,
            soort_adres=soort_adres,
            adres=adres,
            is_standaard_adres=is_standaard_adres,
            adressen=adressen,
        )

    def get_or_create_digitaal_adres_for_betrokkene(
        self,
        betrokkene_uuid: str,
        soort_adres: Literal["email", "telefoonnummer"],
        adres: str,
        is_standaard_adres: bool | None = None,
        adressen: list[DigitaalAdres] | None = None,
    ) -> tuple[DigitaalAdres, bool]:
        return self._get_or_create_digitaal_adres(
            "betrokkene",
            uuid=betrokkene_uuid,
            soort_adres=soort_adres,
            adres=adres,
            is_standaard_adres=is_standaard_adres,
            adressen=adressen,
        )

    def update_user_from_partij(
        self, partij: Partij, user: User
    ) -> InboundOpenklantSyncResult:
        """
        Pull the digital addresses (and preferred address) of `partij` into
        the local `DigitalAddress` rows for `user`.

        OpenKlant is treated as the source of truth: addresses present remotely
        are created or updated locally (and mapped via UUID), while previously
        mapped addresses that are no longer present remotely are deleted
        locally. The flat `user.email`/`user.phonenumber` fields are kept in
        sync from the respective standard address, except that `user.email` is
        never overwritten with a value already in use by another user.

        Exception: if OpenKlant has no standard email address (zero email
        addresses, or addresses present but none marked isStandaardAdres),
        the local standard email DigitalAddress is pushed back to OpenKlant.

        Returns an InboundOpenklantSyncResult summarising what changed. The
        result is also used to drive audit logging and OTEL metrics, and is
        suitable as an async task return value if the sync is ever offloaded.
        """
        partij_uuid = partij["uuid"]
        remote_adressen = self.retrieve_digitale_addressen_for_partij(partij_uuid)
        remote_uuids = {adres["uuid"] for adres in remote_adressen}
        preferred_ref = partij.get("voorkeursDigitaalAdres")

        result = InboundOpenklantSyncResult()

        with transaction.atomic():
            local_by_uuid: dict[str, DigitalAddress] = {
                str(mapping.ok_uuid): mapping.digital_address
                for mapping in DigitaalAdresOpenKlantMapping.objects.filter(
                    digital_address__user=user
                ).select_related("digital_address")
            }

            # Track flat field values that lose their DA so we can restore the
            # invariant (user.email/phonenumber always has a matching DA) below.
            orphaned_flat_values: set[tuple[DigitalAddressType, str]] = set()

            # Phase 1: reconcile local DigitalAddress rows against the remote list.

            # - UUID gone -> delete local address (CASCADE removes the mapping)
            for local_ok_uuid in list(local_by_uuid):
                if local_ok_uuid not in remote_uuids:
                    deleted_da = local_by_uuid.pop(local_ok_uuid)
                    for da_type, flat_value in (
                        (DigitalAddressType.email, user.email),
                        (DigitalAddressType.phone, user.phonenumber),
                    ):
                        if (
                            deleted_da.type == da_type
                            and deleted_da.value == flat_value
                        ):
                            orphaned_flat_values.add((da_type, flat_value))
                    deleted_da.delete()
                    result.addresses_deleted += 1

            for remote_adres in remote_adressen:
                remote_ok_uuid = remote_adres["uuid"]
                value = remote_adres["adres"]
                digital_address_type = (
                    DigitalAddressType.email
                    if remote_adres["soortDigitaalAdres"] == "email"
                    else DigitalAddressType.phone
                )

                # - UUID known -> update value in place
                local_address = local_by_uuid.get(remote_ok_uuid)
                if local_address is not None:
                    if local_address.value != value:
                        # Keep the current local value if the new one is owned
                        # by another user.
                        if (
                            digital_address_type == DigitalAddressType.email
                            and user.email_taken_by_other_user(value)
                        ):
                            logger.debug(
                                "skipping remote email address update: already owned by another user",
                                partij_uuid=partij_uuid,
                                adres_uuid=remote_ok_uuid,
                            )
                            result.email_conflicts_skipped += 1
                            continue
                        local_address.value = value
                        local_address.save(update_fields=["value"])
                        result.addresses_updated += 1
                    continue

                # UUID unknown, but the user already has a local address with
                # this value (e.g. created locally and not yet pushed): link it
                # instead of creating a second one, which would violate
                # unique_digital_address_per_user_type_value.
                existing_address = user.digital_addresses.filter(
                    type=digital_address_type, value=value
                ).first()
                if existing_address is not None:
                    if existing_address in local_by_uuid.values():
                        # Already linked to another remote address with the
                        # same value: a duplicate on the remote side.
                        logger.debug(
                            "skipping remote address: duplicates another remote address",
                            partij_uuid=partij_uuid,
                            adres_uuid=remote_ok_uuid,
                        )
                        continue
                    DigitaalAdresOpenKlantMapping.objects.create(
                        digital_address=existing_address, ok_uuid=remote_ok_uuid
                    )
                    local_by_uuid[remote_ok_uuid] = existing_address
                    result.addresses_linked += 1
                    continue

                # UUID unknown -> create new address + mapping, unless the email is owned by another user
                if (
                    digital_address_type == DigitalAddressType.email
                    and user.email_taken_by_other_user(value)
                ):
                    logger.debug(
                        "skipping remote email address: already owned by another user",
                        partij_uuid=partij_uuid,
                        adres_uuid=remote_ok_uuid,
                    )
                    result.email_conflicts_skipped += 1
                    continue

                local_address = user.digital_addresses.create(
                    type=digital_address_type,
                    value=value,
                    login_type=user.login_type,
                )
                DigitaalAdresOpenKlantMapping.objects.create(
                    digital_address=local_address, ok_uuid=remote_ok_uuid
                )
                local_by_uuid[remote_ok_uuid] = local_address
                result.addresses_created += 1

            # Phase 2: sync is_standard_for_type from remote isStandaardAdres.
            # Only acts when remote explicitly designates a standard; if remote
            # has no standard for a type the local flag is left unchanged.
            remote_standard_uuid_by_type = {
                DigitalAddressType.email: next(
                    (
                        a["uuid"]
                        for a in remote_adressen
                        if a["soortDigitaalAdres"] == "email" and a["isStandaardAdres"]
                    ),
                    None,
                ),
                DigitalAddressType.phone: next(
                    (
                        a["uuid"]
                        for a in remote_adressen
                        if a["soortDigitaalAdres"] == "telefoonnummer"
                        and a["isStandaardAdres"]
                    ),
                    None,
                ),
            }

            # Types for which a remote-designated standard was actually applied
            # to a local row this run -- distinct from remote_standard_uuid_by_type
            # simply being non-None, since the designated address may not exist
            # locally (e.g. its email is owned by another user and was skipped
            # in Phase 1), in which case Phase 2 is a no-op for that type.
            applied_standard_types: set[DigitalAddressType] = set()

            for (
                digital_address_type,
                standard_uuid,
            ) in remote_standard_uuid_by_type.items():
                if standard_uuid and (
                    standard_address := local_by_uuid.get(standard_uuid)
                ):
                    user.digital_addresses.filter(type=digital_address_type).update(
                        is_standard_for_type=False
                    )
                    standard_address.is_standard_for_type = True
                    standard_address.save(update_fields=["is_standard_for_type"])
                    applied_standard_types.add(digital_address_type)

            # Phase 3: keep flat fields (user.email, user.phonenumber,
            # user.preferred_address) in sync with the remote standard addresses.
            email_uuid = remote_standard_uuid_by_type[DigitalAddressType.email]
            if email_uuid and (email_address := local_by_uuid.get(email_uuid)):
                # Compared exactly (unlike the eSuite sync): the standard
                # address was already updated in place in Phase 1, so a change
                # in capitalisation has to be mirrored to keep user.email
                # identical to its DigitalAddress.
                if (
                    email_address.value != user.email
                    and not user.email_taken_by_other_user(email_address.value)
                ):
                    user.email = email_address.value
                    result.user_fields_updated.add("email")

            phone_uuid = remote_standard_uuid_by_type[DigitalAddressType.phone]
            if phone_uuid and (phone_address := local_by_uuid.get(phone_uuid)):
                if phone_address.value != user.phonenumber:
                    user.phonenumber = phone_address.value
                    result.user_fields_updated.add("phonenumber")

            if preferred_ref:
                preferred_address = local_by_uuid.get(preferred_ref["uuid"])
                if (
                    preferred_address
                    and user.preferred_address_id != preferred_address.pk
                ):
                    user.preferred_address = preferred_address
                    result.user_fields_updated.add("preferred_address")
            elif user.preferred_address_id is not None:
                user.preferred_address = None
                result.user_fields_updated.add("preferred_address")

            if result.user_fields_updated:
                user.save(update_fields=result.user_fields_updated)

            # Restore invariant: if Phase 1 deleted the only DA that matched
            # user.email or user.phonenumber, recreate it so the flat field is
            # never left without a backing DigitalAddress.
            for da_type, flat_value in orphaned_flat_values:
                if (
                    flat_value
                    # Phase 2 already promoted a remote-designated standard
                    # address for this type this run; restoring the stale
                    # flat value as standard too would create a second
                    # is_standard_for_type=True row for (user, type),
                    # violating unique_standard_digital_address_per_user_type.
                    and da_type not in applied_standard_types
                    and not user.digital_addresses.filter(
                        type=da_type, value=flat_value
                    ).exists()
                ):
                    user.digital_addresses.create(
                        type=da_type,
                        value=flat_value,
                        login_type=user.login_type,
                        is_standard_for_type=True,
                    )
                    result.orphaned_addresses_restored += 1

            change_summary = []
            if result.addresses_created:
                change_summary.append(
                    f"created {result.addresses_created} digital address(es)"
                )
            if result.addresses_updated:
                change_summary.append(
                    f"updated {result.addresses_updated} digital address(es)"
                )
            if result.addresses_deleted:
                change_summary.append(
                    f"deleted {result.addresses_deleted} digital address(es)"
                )
            if result.addresses_linked:
                change_summary.append(
                    f"linked {result.addresses_linked} digital address(es)"
                )
            if result.user_fields_updated:
                change_summary.append(
                    f"updated user fields: {', '.join(sorted(result.user_fields_updated))}"
                )
            if change_summary:
                system_action(
                    f"synced user from OpenKlant partij {partij_uuid}: "
                    f"{'; '.join(change_summary)}",
                    content_object=user,
                )

        if result.addresses_created:
            openklant_metrics.inbound_sync_address_operations.add(
                result.addresses_created, attributes={"operation": "created"}
            )
        if result.addresses_updated:
            openklant_metrics.inbound_sync_address_operations.add(
                result.addresses_updated, attributes={"operation": "updated"}
            )
        if result.addresses_deleted:
            openklant_metrics.inbound_sync_address_operations.add(
                result.addresses_deleted, attributes={"operation": "deleted"}
            )
        if result.addresses_linked:
            openklant_metrics.inbound_sync_address_operations.add(
                result.addresses_linked, attributes={"operation": "linked"}
            )
        if result.email_conflicts_skipped:
            openklant_metrics.email_address_conflicts.add(
                result.email_conflicts_skipped,
                attributes={"partij_uuid": str(partij_uuid)},
            )

        # Push-back: if OpenKlant has no standard email (including when it has
        # no email addresses at all), push the local standard email as the default
        # (unless it is a generated placeholder).
        if not remote_standard_uuid_by_type[DigitalAddressType.email]:
            local_standard_email = user.digital_addresses.filter(
                type=DigitalAddressType.email, is_standard_for_type=True
            ).first()
            if local_standard_email and not is_placeholder_email(
                local_standard_email.value
            ):
                remote_adres, created = self.get_or_create_digitaal_adres_for_partij(
                    partij_uuid=partij_uuid,
                    soort_adres="email",
                    adres=local_standard_email.value,
                    is_standaard_adres=True,
                    adressen=remote_adressen,
                )
                DigitaalAdresOpenKlantMapping.objects.update_or_create(
                    digital_address=local_standard_email,
                    defaults={"ok_uuid": remote_adres["uuid"]},
                )
                system_action(
                    f"pushed standard email to OpenKlant partij {partij_uuid} "
                    f"({'created' if created else 'updated'} remote digitaal adres)",
                    content_object=user,
                )
                result.push_back_fired = True
                openklant_metrics.email_pushback.add(
                    1, attributes={"backend": "openklant2"}
                )

        return result

    def update_partij_from_user_data(
        self,
        partij_uuid: str,
        user: User,
    ) -> list[str]:
        updated_fields: list[str] = []
        remote_adressen: list[DigitaalAdres] | None = None  # lazy-loaded for backfill

        existing_mappings: dict[int, DigitaalAdresOpenKlantMapping] = {
            m.digital_address_id: m
            for m in DigitaalAdresOpenKlantMapping.objects.filter(
                digital_address__user=user
            )
        }

        for address in user.digital_addresses.all():
            # Generated placeholder emails are never sent to OpenKlant
            if address.type == DigitalAddressType.email and is_placeholder_email(
                address.value
            ):
                continue
            soort_adres = cast(
                Literal["email", "telefoonnummer"],
                "email"
                if address.type == DigitalAddressType.email
                else "telefoonnummer",
            )
            is_standaard = address.is_standard_for_type
            mapping = existing_mappings.get(address.pk)

            if mapping:
                try:
                    self.client.digitaal_adres.partial_update(
                        str(mapping.ok_uuid),
                        data=DigitaalAdresPartialUpdateData(
                            adres=address.value,
                            isStandaardAdres=is_standaard,
                        ),
                    )
                    continue
                except OK2NotFound:
                    mapping.delete()
                    openklant_metrics.outbound_stale_mappings.add(1)

            # Backfill: fetch remote list once, then value-match or create
            if remote_adressen is None:
                remote_adressen = self.retrieve_digitale_addressen_for_partij(
                    partij_uuid
                )

            remote_adres, created = self.get_or_create_digitaal_adres_for_partij(
                partij_uuid=partij_uuid,
                soort_adres=soort_adres,
                adres=address.value,
                is_standaard_adres=is_standaard,
                adressen=remote_adressen,
            )
            DigitaalAdresOpenKlantMapping.objects.update_or_create(
                digital_address=address,
                defaults={"ok_uuid": remote_adres["uuid"]},
            )
            if created:
                updated_fields.append(f"digitaleAddresen.{soort_adres}")
                remote_adressen.append(remote_adres)

        if user.preferred_address_id:
            pref_mapping = existing_mappings.get(user.preferred_address_id)
            if pref_mapping:
                self.client.partij.partial_update(
                    partij_uuid,
                    data=PartialUpdatePartijData(
                        voorkeursDigitaalAdres={"uuid": str(pref_mapping.ok_uuid)},
                    ),
                )
                updated_fields.append("voorkeursDigitaalAdres")

        if updated_fields:
            system_action(
                f"updated Partij {partij_uuid} with fields: {', '.join(sorted(updated_fields))}",
            )

        return updated_fields

    def delete_remote_digitaal_adressen(self, ok_uuids: Iterable) -> None:
        """Delete remote digitaal adressen by their OpenKlant UUIDs."""
        for ok_uuid in ok_uuids:
            with contextlib.suppress(OK2NotFound):
                self.client.digitaal_adres.delete(str(ok_uuid))

    def _create_klantcontact(
        self,
        question: str,
        subject: str,
    ) -> KlantContact:
        if len(question.rstrip()) == 0:
            raise ValueError("You must provide a question")
        if not self.config.mijn_vragen_actor:
            raise RuntimeError(
                "You must define an actor to whom the question will be assigned. "
                "Initialize the service with a value for `mijn_vragen_actor`."
            )

        klantcontact = self.client.klant_contact.create(
            data={
                "inhoud": question,
                "onderwerp": subject,
                "taal": "nld",
                "kanaal": self.config.mijn_vragen_kanaal,
                "vertrouwelijk": False,
                "plaatsgevondenOp": timezone.now().isoformat(),
            }
        )
        logger.info("Created klantcontact", klantcontact_uuid=klantcontact["uuid"])

        return klantcontact

    def _create_betrokkene_in_klantcontact(
        self,
        klantcontact_uuid: str,
        was_partij: ForeignKeyRef | None,
        contactnaam: CreateContactnaam | None,
        organisatienaam: str = DEFAULT_BETROKKENE_ORGANISATIENAAM,
    ) -> Betrokkene:
        data = BetrokkeneCreateData(
            wasPartij=was_partij,
            rol="klant",
            hadKlantcontact={"uuid": klantcontact_uuid},
            organisatienaam=organisatienaam,
            initiator=True,
            contactnaam=contactnaam,
        )
        betrokkene = self.client.betrokkene.create(data=data)

        logger.info("Created betrokkene", betrokkene_uuid=betrokkene["uuid"])

        return betrokkene

    def _create_interne_taak(
        self,
        klantcontact_uuid: str,
    ) -> InterneTaak:
        if not self.config.mijn_vragen_actor:
            raise RuntimeError("unexpected error: mijn_vragen_actor not configured")

        taak = self.client.interne_taak.create(
            data={
                "aanleidinggevendKlantcontact": {"uuid": klantcontact_uuid},
                "toelichting": "Beantwoorden vraag",
                "gevraagdeHandeling": "Vraag beantwoorden in aanleiding gevend klant contact",
                "status": InterneTaakStatus.te_verwerken.value,
                "toegewezenAanActor": {"uuid": str(self.config.mijn_vragen_actor)},
            }
        )
        logger.info("Created taak", taak_uuid=taak["uuid"])

        return taak

    def create_question_for_partij(
        self,
        partij: Partij,
        question: str,
        subject: str,
    ) -> OpenKlant2Question:
        partij_uuid = partij["uuid"]
        klantcontact = self._create_klantcontact(question=question, subject=subject)
        self._create_betrokkene_in_klantcontact(
            klantcontact_uuid=klantcontact["uuid"],
            was_partij={"uuid": partij_uuid},
            contactnaam=contactnaam_for_partij(partij),
            organisatienaam=organisatienaam_for_partij(partij),
        )
        # The question is already visible and registered by this point, so a failure
        # below must neither fail the call nor leave the listing cache stale.
        try:
            self._create_interne_taak(klantcontact_uuid=klantcontact["uuid"])
        except Exception:
            logger.exception(
                "Failed to create interne taak for question",
                klantcontact_uuid=klantcontact["uuid"],
            )
        finally:
            self.invalidate_questions_cache(partij_uuid)

        return OpenKlant2Question.from_klantcontact_and_answers(klantcontact, [])

    def create_question_with_betrokkene(
        self,
        question: str,
        subject: str,
        first_name: str,
        last_name: str,
        email: str,
        phonenumber: str,
    ) -> OpenKlant2Question:
        klantcontact = self._create_klantcontact(question=question, subject=subject)
        betrokkene = self._create_betrokkene_in_klantcontact(
            klantcontact_uuid=klantcontact["uuid"],
            was_partij=None,
            contactnaam=CreateContactnaam(voornaam=first_name, achternaam=last_name),
        )

        if email:
            self.get_or_create_digitaal_adres_for_betrokkene(
                betrokkene_uuid=betrokkene["uuid"],
                soort_adres="email",
                adres=email,
            )
        if phonenumber:
            self.get_or_create_digitaal_adres_for_betrokkene(
                betrokkene_uuid=betrokkene["uuid"],
                soort_adres="telefoonnummer",
                adres=phonenumber,
            )

        self._create_interne_taak(klantcontact_uuid=klantcontact["uuid"])

        return OpenKlant2Question.from_klantcontact_and_answers(klantcontact, [])

    def create_question_for_zaak(
        self,
        partij: Partij,
        question: str,
        zaak: Zaak,
    ) -> OpenKlant2Question:
        partij_uuid = partij["uuid"]
        ok2_question = self.create_question_for_partij(
            partij=partij,
            question=question,
            subject=f"Vraag voor zaak: {zaak.identificatie}",
        )

        self.log_system_action(
            "registered question {question_uuid} for partij {partij} via OpenKlant".format(
                question_uuid=ok2_question.question_kcm_uuid, partij=partij_uuid
            )
        )

        # TODO: No convention has (yet) been established for the use of
        # `onderwerpobjectidentificator`; the implementation is provisianal
        onderwerp_object = self.client.onderwerp_object.create(
            data={
                "klantcontact": {"uuid": ok2_question.question_kcm_uuid},
                "wasKlantcontact": None,
                "onderwerpobjectidentificator": {
                    "objectId": str(uuid_from_url(zaak.url)),
                    "codeObjecttype": "zgw-Zaak",
                    "codeRegister": "openzaak",
                    "codeSoortObjectId": "uuid",
                },
            }
        )
        self.log_system_action(
            "Created onderwerp_object {onderwerp_object_uuid} for zaak `{zaak_identificatie}`".format(
                onderwerp_object_uuid=onderwerp_object["uuid"],
                zaak_identificatie=zaak.identificatie,
            )
        )

        # `create_question_for_partij` already did this, but the onderwerpobject that
        # ties the question to the zaak is written after it, and a page view in
        # between would have cached the question without it.
        self.invalidate_questions_cache(partij_uuid)

        return ok2_question

    def create_answer(
        self, partij_uuid: str, question_klantcontact_uuid: str, answer: str
    ) -> OpenKlant2Answer:
        """Create an answer for a question identified through `question_klantcontact_uuid`.

        Note that this method is mainly for documentation and testing. In practice, answers will be
        created by other systems (e.g. the customer support software at the municipality).
        """
        question_klantcontact = self.client.klant_contact.retrieve(
            question_klantcontact_uuid
        )
        answer_klantcontact = self.client.klant_contact.create(
            data={
                "inhoud": answer,
                "onderwerp": question_klantcontact["onderwerp"],
                "taal": "nld",
                "kanaal": self.config.mijn_vragen_kanaal,
                "vertrouwelijk": False,
                "plaatsgevondenOp": timezone.now().isoformat(),
            }
        )

        self.client.betrokkene.create(
            data={
                "rol": "klant",
                "hadKlantcontact": {"uuid": answer_klantcontact["uuid"]},
                "initiator": True,
                "wasPartij": {"uuid": partij_uuid},
                "organisatienaam": "Open Inwoner Platform",
            }
        )

        self.client.onderwerp_object.create(
            data={
                "klantcontact": {
                    "uuid": answer_klantcontact["uuid"],
                },
                "wasKlantcontact": {
                    "uuid": question_klantcontact["uuid"],
                },
            }
        )

        self.invalidate_questions_cache(partij_uuid)

        return OpenKlant2Answer.from_klantcontact(answer_klantcontact)

    def klantcontacten_for_partij(self, partij_uuid: str) -> Iterable[KlantContact]:
        """List every klantcontact the partij was a betrokkene on."""
        params: PagedKlantContactParams = {
            "expand": CONVERSATION_EXPAND,
            # Without this the listing returns every klantcontact there is, for every
            # partij, and the caller throws away all but one user's.
            "hadBetrokkene__wasPartij__uuid": partij_uuid,
            "pageSize": _KLANTCONTACTEN_PAGE_SIZE,
        }
        klantcontacten = self.client.klant_contact.list_iter(params=params)

        def _has_partij_uuid(row) -> bool:
            try:
                uuids = glom.glom(
                    row,
                    (
                        glom.Coalesce("_expand.hadBetrokkenen", default=[]),
                        [(glom.Coalesce("wasPartij.uuid", default=glom.SKIP),)],
                    ),
                )
                return partij_uuid in uuids
            except glom.GlomError:
                logger.warning(
                    "klantcontact_partij_filter_error",
                    klantcontact_uuid=row.get("uuid"),
                )
                return False

        # TODO: once we can assume every deployment is past the version that ignores
        # hadBetrokkene__wasPartij__uuid, this local filter and its foreign-row logging
        # can be deleted.
        def _filtered() -> Iterable[KlantContact]:
            """Apply the partij check locally as well as server side.

            An OpenKlant that predates `hadBetrokkene__wasPartij__uuid` ignores the
            unknown query parameter and returns every klantcontact rather than
            rejecting the request. Dropping this check would therefore not raise, it
            would show one user another user's questions. Anything discarded here
            means the server-side filter did not take effect.
            """
            foreign = 0
            for row in klantcontacten:
                if not _has_partij_uuid(row):
                    foreign += 1
                    continue
                yield row

            if foreign:
                logger.error(
                    "Server-side partij filter was not applied; klantcontacten for "
                    "other partijen were returned and discarded locally",
                    partij_uuid=partij_uuid,
                    discarded=foreign,
                )

        return _filtered()

    def _expanded_onderwerp_objecten(
        self, klantcontact: KlantContact
    ) -> list[OnderwerpObject]:
        """Return a klantcontact's onderwerpobjecten as full resources.

        `klantcontacten_for_partij` asks for `gingOverOnderwerpobjecten` to be
        expanded, so the resources are already in the response and retrieving them
        individually would cost a request per onderwerpobject.
        """
        refs = klantcontact.get("gingOverOnderwerpobjecten") or []
        expanded = expanded_onderwerp_objecten(klantcontact)

        if refs and not expanded:
            # The listing was not expanded after all. Falling back keeps answers from
            # being misread as questions, at the cost of the requests we set out to
            # avoid, so it is worth knowing about.
            logger.warning(
                "Klantcontact onderwerpobjecten were not expanded; retrieving them "
                "individually",
                klantcontact_uuid=klantcontact.get("uuid"),
            )
            expanded = [
                self.client.onderwerp_object.retrieve(ref["uuid"]) for ref in refs
            ]
            # Store the retrieved onderwerpobjecten on the klantcontact, so the next
            # reader finds them there instead of retrieving them again.
            klantcontact.setdefault("_expand", {})["gingOverOnderwerpobjecten"] = (
                expanded
            )

        return expanded

    def _parent_klantcontact_uuid(self, klantcontact: KlantContact) -> str | None:
        """Return the klantcontact this one replies to, if it replies to one.

        Passed to `ConversationGraph.build` in place of its default reader, which goes
        by `_expand` alone, because this one can fall back to retrieving the
        onderwerpobjecten a server left unexpanded.
        """
        return parent_klantcontact_uuid(
            klantcontact, self._expanded_onderwerp_objecten(klantcontact)
        )

    def _build_conversation_fetcher(self) -> OpenKlantConversationFetcher:
        """Build the fetcher that completes one partij's conversations.

        One per resolution, because it carries the time budget the whole of that
        completion shares.
        """
        return OpenKlantConversationFetcher(
            self.build_client,
            timeout=self.config.vragen_fetch_timeout,
            max_workers=self.config.vragen_num_workers,
        )

    def _interne_taak_statuses(
        self, graph: ConversationGraph, klantcontact_uuids: Iterable[str]
    ) -> tuple[str, ...]:
        """The status of every interne taak raised by these klantcontacten.

        Read off the raw klantcontacten rather than off the answers built from them,
        because a reaction without `inhoud` is dropped from the answers while its
        taak still counts.
        """
        statuses: list[str] = []

        for klantcontact_uuid in klantcontact_uuids:
            interne_taken = glom.glom(
                graph.nodes[klantcontact_uuid],
                glom.Coalesce("_expand.leiddeTotInterneTaken", default=[]),
            )
            statuses.extend(
                interne_taak["status"]
                for interne_taak in interne_taken
                if interne_taak.get("status")
            )

        return tuple(statuses)

    def _zaak_uuid_for(self, klantcontact: KlantContact) -> str | None:
        """The zaak a question was asked about, if it was asked about one."""
        return referenced_object_id(
            klantcontact, self._expanded_onderwerp_objecten(klantcontact)
        )

    def _answers_from(
        self, graph: ConversationGraph, answer_uuids: Iterable[str]
    ) -> list[OpenKlant2Answer]:
        answers = []

        for answer_uuid in answer_uuids:
            try:
                answers.append(
                    OpenKlant2Answer.from_klantcontact(graph.nodes[answer_uuid])
                )
            except ValueError:
                logger.warning(
                    "OpenKlant2Answer without content (inhoud)",
                    answer_uuid=answer_uuid,
                )
            except (KeyError, TypeError):
                logger.exception(
                    "Unexpected error creating OpenKlant2Answer for klantcontact",
                    answer_uuid=answer_uuid,
                )

        return answers

    def _questions_cache_key(self, partij_uuid: str) -> str:
        return f"{self.config.service.api_root}:questions:{partij_uuid}"

    def invalidate_questions_cache(self, partij_uuid: str) -> None:
        """Forget a partij's questions after writing one of their own.

        What is cached is the whole resolved listing rather than its parts, so without
        this a question or answer registered here would not show up until the entry
        expired. Staleness for reactions registered elsewhere stays bounded by the
        timeout instead, which is the tradeoff its help text describes.
        """
        cache.delete(self._questions_cache_key(partij_uuid))

    def questions_for_partij(self, partij_uuid: str) -> list[OpenKlant2Question]:
        """Retrieve a partij's questions, each with the reactions that followed it.

        A question is a klantcontact that replies to nothing. Everything replying to
        it becomes one of its answers, whether it replies to the question directly or
        to an earlier reaction: `OpenKlant2Question` sorts those newest-first and its
        `answer` property is the most recent one, so a later reaction supersedes an
        earlier one without either being lost here.
        """
        questions, _ = self._resolve_questions_for_partij(partij_uuid)
        return questions

    def _resolve_questions_for_partij(
        self, partij_uuid: str
    ) -> tuple[list[OpenKlant2Question], bool]:
        """Resolve a partij's conversations, and say whether any of them fell short.

        Completing them costs a request per klantcontact, and the detail page resolves
        the same conversations the list page just did, so the outcome is cached. Only a
        complete one is: an incomplete result is what the user is invited to retry, and
        serving that from the cache would make the retry a no-op.
        """
        cache_key = self._questions_cache_key(partij_uuid)
        if (cached := cache.get(cache_key)) is not None:
            try:
                return [
                    OpenKlant2Question.model_validate(question) for question in cached
                ], False
            except ValidationError:
                # An entry written before a deploy that changed the question model
                logger.info("Discarding questions cached in an older shape")
                cache.delete(cache_key)

        graph, is_complete = ConversationGraph.build(
            self.klantcontacten_for_partij(partij_uuid),
            self._build_conversation_fetcher(),
            parent_uuid_for=self._parent_klantcontact_uuid,
        )

        if orphan_uuids := graph.orphan_uuids:
            # The parent was not in the listing, which leaves the reaction with no
            # question to belong to. Showing it as a question of its own would
            # present the employee's reply as something the citizen asked.
            logger.warning(
                "Klantcontacten reply to a klantcontact that was not returned and "
                "are therefore not shown",
                klantcontact_uuids=orphan_uuids,
            )

        questions: list[OpenKlant2Question] = []
        for root_uuid in graph.root_uuids:
            reaction_uuids = graph.descendants(root_uuid)
            try:
                questions.append(
                    OpenKlant2Question.from_klantcontact_and_answers(
                        graph.nodes[root_uuid],
                        self._answers_from(graph, reaction_uuids),
                        interne_taak_statuses=self._interne_taak_statuses(
                            graph, [root_uuid, *reaction_uuids]
                        ),
                        zaak_uuid=self._zaak_uuid_for(graph.nodes[root_uuid]),
                    )
                )
            except (KeyError, TypeError):
                logger.exception(
                    "Unexpected error creating OpenKlant2Question for klantcontact",
                    question_uuid=root_uuid,
                )

        questions.sort(key=lambda question: question.plaatsgevonden_op)

        if is_complete and (timeout := self.config.vragen_cache_timeout):
            cache.set(
                cache_key,
                [question.model_dump() for question in questions],
                timeout,
            )

        return questions, not is_complete

    def list_questions(
        self, fetch_params: FetchParameters, user: User
    ) -> QuestionsResult:
        partij_uuid = self.resolve_partij_uuid(
            user, lambda: self.get_or_create_partij_for_user(user)[0]
        )
        if not partij_uuid:
            # Will be logged by get_or_create_partij_for_user
            return QuestionsResult(questions=[])

        # The listing arrives in one request, but the reactions it cannot return do
        # not: completing a conversation can time out or fail, and then the citizen
        # is looking at fewer reactions than they have.
        questions, is_incomplete = self._resolve_questions_for_partij(partij_uuid)
        return QuestionsResult(
            questions=self._build_question_dtos(questions, user),
            is_incomplete=is_incomplete,
        )

    def retrieve_question(
        self,
        fetch_params: FetchParameters,
        question_uuid: str,
        user: User,
    ) -> tuple[Question | None, ZaakWithApiGroup | None]:
        def _lookup() -> Partij | None:
            if bsn := fetch_params.get("user_bsn"):
                return self.find_persoon_for_bsn(str(bsn))
            if kvk_or_rsin := fetch_params.get("user_kvk_or_rsin"):
                return self.find_organisatie_for_kvk_and_vestiging(kvk=kvk_or_rsin)
            return None

        partij_uuid = self.resolve_partij_uuid(user, _lookup)
        if not partij_uuid:
            return (None, None)

        all_questions = self.questions_for_partij(partij_uuid=partij_uuid)
        question = next(
            (q for q in all_questions if q.question_kcm_uuid == question_uuid), None
        )
        if not question:
            return (None, None)

        # The listing expands the onderwerpobjecten, so the zaak the question was
        # asked about is already on it and costs no request here.
        if not question.zaak_uuid:
            return self._build_question_dto(question_ok2=question, user=user), None

        zaak_with_api_group = ZGWService().get_zaak_by_uuid(question.zaak_uuid)

        if not zaak_with_api_group:
            logger.info(
                "Unable to find matched contactmomenten zaak with OpenKlant2 backend"
            )
            return self._build_question_dto(question_ok2=question, user=user), None

        return (
            self._build_question_dto(question_ok2=question, user=user),
            zaak_with_api_group,
        )

    def _build_question_dtos(
        self,
        questions_ok2: list[OpenKlant2Question],
        user: User,
    ) -> list[Question]:
        answer_metadata = KlantContactMomentAnswer.objects.get_or_create_mapping(
            user, [question.url for question in questions_ok2]
        )
        return [
            self._build_question_dto(
                question, user=user, answer_metadata=answer_metadata.get(question.url)
            )
            for question in questions_ok2
        ]

    def _build_question_dto(
        self,
        question_ok2: OpenKlant2Question,
        user: User,
        answer_metadata: KlantContactMomentAnswer | None = None,
    ) -> Question:
        if answer_metadata is None:
            answer_metadata, _ = KlantContactMomentAnswer.objects.get_or_create(
                user=user, contactmoment_url=question_ok2.url
            )
        # Newest first, the order `OpenKlant2Question` keeps them in. The detail page
        # reverses it to read the conversation through.
        answers: list[Answer] = [
            {
                "text": answer.answer,
                "uuid": answer.answer_kcm_uuid,
                "registered_date": answer.plaatsgevonden_op,
            }
            for answer in question_ok2.answers
        ]

        # Afgehandeld outranks Beantwoord: it is the more informative end state, and a
        # question can be finished without answer text, which "Onbeantwoord" would
        # otherwise report forever. The answers, if any, are shown either way.
        if question_ok2.is_afgehandeld:
            status = str(Status.afgehandeld.label)
        elif answers:
            status = "Beantwoord"
        else:
            status = "Onbeantwoord"

        return QuestionValidator.validate_python(
            {
                "identification": question_ok2.nummer,
                "api_source_url": question_ok2.url,
                "api_source_uuid": str(question_ok2.question_kcm_uuid),
                "subject": question_ok2.onderwerp,
                "question_text": question_ok2.question,
                "answers": answers,
                "registered_date": question_ok2.plaatsgevonden_op,
                "status": status,
                "channel": question_ok2.kanaal,
                "case_detail_url": getattr(question_ok2, "zaak_url", None),
                "new_answer_available": self._has_new_answer_available(
                    question_ok2, answer=answer_metadata
                ),
                "api_service": KlantenServiceType.OPENKLANT2,
            }
        )

    def _has_new_answer_available(
        self, question: OpenKlant2Question, answer: KlantContactMomentAnswer
    ) -> bool:
        """Whether the newest answer is one the citizen has not read yet.

        Compared by uuid rather than by a flag saying the question has been opened: a
        question collects answers over time, and a tussenbericht that arrives after
        the citizen last looked is new to them even though an earlier answer was not.
        """
        if not (newest := question.answer):
            return False

        answer_is_recent = instance_is_new(
            newest,
            "plaatsgevonden_op",
            timedelta(days=settings.CONTACTMOMENT_NEW_DAYS),
        )
        already_seen = str(answer.last_seen_answer_uuid) == newest.answer_kcm_uuid

        return answer_is_recent and not already_seen

    def list_questions_for_zaak(
        self,
        zaak: Zaak,
        user: User,
    ) -> list[Question]:
        params: ListKlantContactParams = {
            "onderwerpobject__onderwerpobjectidentificatorObjectId": str(
                uuid_from_url(zaak.url)
            ),
            # `gingOverOnderwerpobjecten` is what tells a question from a reaction
            # below; without it every row here would read as a question.
            "expand": ["hadBetrokkenen", "gingOverOnderwerpobjecten"],
        }
        klantcontacten_for_zaak = self.client.klant_contact.list_iter(params=params)
        if not (partij := self.get_partij_for_user(user)):
            logger.error("Partij not found where one was expected", user=user)
            return []

        def partij_is_initiator(klantcontact: KlantContact) -> bool:
            if _expand := klantcontact.get("_expand"):
                if had_betrokkenen := _expand.get("hadBetrokkenen"):
                    for betrokkene in had_betrokkenen:
                        was_partij = betrokkene.get("wasPartij")
                        if was_partij is None:
                            continue
                        partij_was_betrokkene = was_partij["uuid"] == partij["uuid"]
                        partij_was_initiator = betrokkene["initiator"]

                        if partij_was_betrokkene and partij_was_initiator:
                            return True

            return False

        # Only the questions this citizen asked about the zaak. The initiator check
        # keeps out a reaction written by the municipality; the reply check keeps out
        # one registered against the zaak as well as against the klantcontact it
        # replies to, which would otherwise be listed as something the citizen asked.
        questions_by_partij = [
            klantcontact
            for klantcontact in klantcontacten_for_zaak
            if partij_is_initiator(klantcontact)
            and parent_uuid_from_expand(klantcontact) is None
        ]

        questions = [
            OpenKlant2Question.from_klantcontact_and_answers(klantcontact, [])
            for klantcontact in questions_by_partij
        ]
        return self._build_question_dtos(questions_ok2=questions, user=user)
