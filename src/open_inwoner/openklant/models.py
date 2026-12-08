from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.utils.translation import gettext_lazy as _

from cms.extensions import PageContentExtension
from cms.extensions.extension_pool import extension_pool
from cms.models import CMSPlugin
from django_jsonform.models.fields import ArrayField
from django_prosemirror.fields import ProsemirrorModelField
from django_prosemirror.schema import MarkType, NodeType
from ordered_model.models import OrderedModel, OrderedModelManager
from solo.models import SingletonModel
from zgw_consumers.constants import APITypes

from open_inwoner.utils.validators import validate_array_contents_non_empty

from .constants import (
    DEFAULT_KLANTCONTACTMOMENTEN_MAX_REQUESTS,
    KlantenServiceType,
)


class ESuiteKlantConfigManager(models.Manager):
    def get_queryset(self):
        qs = super().get_queryset()
        return qs.select_related("klanten_service", "contactmomenten_service")


class ESuiteKlantConfig(SingletonModel):
    """
    Configuration and defaults for eSuite Klant & Contactmomenten APIs
    """

    klanten_service = models.OneToOneField(
        "zgw_consumers.Service",
        verbose_name=_("Klanten API"),
        on_delete=models.PROTECT,
        limit_choices_to={"api_type": APITypes.kc},
        related_name="+",
        null=True,
        blank=True,
    )
    contactmomenten_service = models.OneToOneField(
        "zgw_consumers.Service",
        verbose_name=_("Contactmomenten API"),
        on_delete=models.PROTECT,
        limit_choices_to={"api_type": APITypes.cmc},
        related_name="+",
        null=True,
        blank=True,
    )

    register_bronorganisatie_rsin = models.CharField(
        verbose_name=_("Organisatie RSIN"),
        max_length=9,
        default="",
        blank=True,
    )
    register_channel = models.CharField(
        verbose_name=_("Contactmoment kanaal"),
        max_length=50,
        default="contactformulier",
        blank=True,
        help_text=_("The channel through which contactmomenten are created"),
    )
    register_type = models.CharField(
        verbose_name=_("Contactmoment type"),
        max_length=50,
        default="Melding",  # 'Melding' is the default
        blank=True,
        help_text=_("Naam van 'contacttype' uit e-Suite"),
    )
    register_employee_id = models.CharField(
        verbose_name=_("Medewerker identificatie"),
        max_length=24,
        default="",
        blank=True,
        help_text=_("Gebruikersnaam van actieve medewerker uit e-Suite"),
    )

    use_rsin_for_innNnpId_query_parameter = models.BooleanField(
        verbose_name=_(
            "Fetch resources from Klanten and Contactmomenten APIs for users authenticated with eHerkenning using RSIN"
        ),
        help_text=_(
            "If enabled, resources from the Klanten and Contactmomenten APIs for eHerkenning "
            "users are fetched using the company RSIN (Open Klant). "
            "If not enabled, these resources are fetched using the KvK number."
        ),
        default=False,
    )
    exclude_contactmoment_kanalen = ArrayField(
        base_field=models.CharField(
            blank=True,
            max_length=100,
            help_text=_(
                "Contactmomenten registered via one of these channels will not be "
                "displayed to users."
            ),
        ),
        null=True,
        blank=True,
        default=list,
        validators=[validate_array_contents_non_empty],
    )
    send_klantcontact_confirmation_email = models.BooleanField(
        verbose_name=_("Send confirmation email for registration of klantcontact"),
        default=False,
        help_text=_(
            "If enabled, a confirmation email will be sent upon registering a klantcontact."
        ),
    )

    contactmoment_num_workers = models.PositiveIntegerField(
        verbose_name=_("Contactmoment worker threads"),
        null=True,
        blank=True,
        default=None,
        help_text=_(
            "Maximum number of worker threads used to retrieve contactmomenten in "
            "parallel for the 'Mijn vragen' pages. Leave empty to use the default."
        ),
    )
    contactmoment_fetch_timeout = models.PositiveIntegerField(
        verbose_name=_("Contactmoment fetch timeout (seconds)"),
        default=15,
        help_text=_(
            "Total time budget in seconds for retrieving contactmomenten for the "
            "'Mijn vragen' pages. Contactmomenten still outstanding when the budget "
            "runs out are reported as missing rather than delaying the page further. "
            "Set slightly below the overall HTTP response timeout of the server."
        ),
    )
    contactmoment_cache_timeout = models.PositiveIntegerField(
        verbose_name=_("Contactmoment cache timeout (seconds)"),
        null=True,
        blank=True,
        default=60 * 5,
        help_text=_(
            "How long (in seconds) contactmoment data is cached: both a klant's list "
            "of klantcontactmomenten and each resolved contactmoment. Since a "
            "contactmoment can gain an answer after it was first cached, this is how "
            "long an answer can take to appear after it was actually given. A "
            "question asked through this site always appears immediately regardless. "
            "Leave empty to disable caching."
        ),
    )
    contactmoment_max_requests = models.PositiveIntegerField(
        verbose_name=_("Contactmoment pagination requests"),
        default=DEFAULT_KLANTCONTACTMOMENTEN_MAX_REQUESTS,
        validators=[MinValueValidator(1)],
        help_text=_(
            "How many further pages of a klant's klantcontactmomenten are retrieved "
            "after the first one, so that a klant with a long history has a bounded "
            "worst case. A klant with more klantcontactmomenten than fit in these "
            "pages sees only the most recent ones. Raising this raises the cost of "
            "every 'Mijn vragen' page view and of the cache warm-up on login."
        ),
    )

    register_api_required_fields = (
        "contactmomenten_service",
        "klanten_service",
        "register_bronorganisatie_rsin",
        "register_type",
    )

    objects = ESuiteKlantConfigManager()

    class Meta:
        verbose_name = _("eSuite Klant configuration")

    @property
    def has_api_configuration(self):
        return all(getattr(self, f, "") for f in self.register_api_required_fields)


class ContactFormSubject(OrderedModel):
    subject = models.CharField(
        verbose_name=_("Onderwerp"),
        max_length=255,
    )
    esuite_subject_code = models.CharField(
        verbose_name=_("e-Suite 'onderwerp' code"),
        max_length=255,
        null=True,
        blank=True,
    )
    esuite_config = models.ForeignKey(
        "ESuiteKlantConfig",
        null=True,
        on_delete=models.CASCADE,
    )
    openklant_config = models.ForeignKey(
        "OpenKlant2Config",
        null=True,
        on_delete=models.CASCADE,
    )

    order_with_respect_to = "esuite_config"

    objects = OrderedModelManager()

    class Meta(OrderedModel.Meta):
        verbose_name = _("Contact formulier onderwerp")
        verbose_name_plural = _("Contact formulier onderwerpen")
        ordering = ("order",)

    def __str__(self):
        return self.subject


class KlantContactMomentAnswerManager(models.Manager):
    def get_or_create_mapping(
        self, user, urls: list[str]
    ) -> dict[str, "KlantContactMomentAnswer"]:
        """Return the seen-state rows for `urls`, creating any that do not exist yet.

        Both the eSuite and the OpenKlant2 question listings need this for a whole
        page at a time; resolving it per question costs a query and possibly an
        insert per row.
        """
        if not urls:
            return {}

        answers = {
            answer.contactmoment_url: answer
            for answer in self.filter(user=user, contactmoment_url__in=urls)
        }

        if missing := [url for url in urls if url not in answers]:
            with transaction.atomic():
                self.bulk_create(
                    [self.model(user=user, contactmoment_url=url) for url in missing],
                    # A concurrent request may have created the same rows between
                    # the query above and this insert; the unique constraint on
                    # (user, contactmoment_url) makes that a no-op instead of an
                    # IntegrityError.
                    ignore_conflicts=True,
                )
            # `ignore_conflicts` leaves the created objects without a primary key,
            # so the rows have to be read back.
            answers.update(
                {
                    answer.contactmoment_url: answer
                    for answer in self.filter(user=user, contactmoment_url__in=missing)
                }
            )

        return answers


class KlantContactMomentAnswer(models.Model):
    objects = KlantContactMomentAnswerManager()

    user = models.ForeignKey(
        "accounts.User",
        verbose_name=_("User"),
        on_delete=models.CASCADE,
        related_name="contactmoment_answers",
        help_text=_(
            "This is the user that asked the question to which this is an answer."
        ),
    )
    contactmoment_url = models.URLField(
        verbose_name=_("ContactMoment URL"), max_length=1000
    )
    last_seen_answer_uuid = models.UUIDField(
        verbose_name=_("Last seen answer"),
        null=True,
        blank=True,
        help_text=_(
            "The most recent answer the user has seen. A question can collect several "
            "answers over time, so recording which one was seen is what makes a later "
            "answer show as new. Empty until the user opens a question that has one."
        ),
    )

    class Meta:
        verbose_name = _("KlantContactMoment")
        verbose_name_plural = _("KlantContactMomenten")
        unique_together = [["user", "contactmoment_url"]]


class OpenKlant2Config(SingletonModel):
    service = models.OneToOneField(
        "zgw_consumers.Service",
        verbose_name=_("Klanten API"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )

    # Vragen
    mijn_vragen_kanaal = models.CharField(
        verbose_name=_("Mijn vragen kanaal"),
        default="",
        blank=True,
        help_text=_(
            "Het kanaal waaronder nieuwe vragen als Klantcontact object zullen worden "
            "aangemaakt. Dit kanaal wordt alleen gebruikt bij het aanmaken van vragen: "
            "het ophalen van vragen en reacties is niet beperkt tot dit kanaal."
        ),
    )
    mijn_vragen_organisatie_naam = models.CharField(
        verbose_name=_("Mijn vragen organisatie naam"),
        default="",
        blank=True,
    )
    mijn_vragen_actor = models.CharField(
        verbose_name=_("Mijn vragen actor"),
        default="",
        blank=True,
        help_text=_(
            "De UUID van een bestaande Actor in de de configureerde API waaraan nieuwe vragen worden toegewezen"
        ),
    )
    interne_taak_gevraagde_handeling = models.CharField(
        verbose_name=_("Interne taak gevraagde handeling"),
        default="",
        blank=True,
        help_text=_(
            "Beschrijving van de gevraagde handeling voor de interne taak die ontstaat als resultaat van een vraag"
        ),
    )
    interne_taak_toelichting = models.CharField(
        verbose_name=_("Interne taak toelichting"),
        default="",
        blank=True,
        help_text=_(
            "Toelichting bij de gevraagde handeling voor de interne taak die ontstaat als resultaat van een vraag"
        ),
    )

    partij_cache_timeout = models.PositiveIntegerField(
        verbose_name=_("Partij cache timeout (seconds)"),
        null=True,
        blank=True,
        default=60 * 5,
        help_text=_(
            "How long (in seconds) the partij belonging to a user is remembered. "
            "Every klantinteracties page starts by resolving this, so caching it "
            "saves a request per page view. Only the identifier is cached, not the "
            "partij data itself. Leave empty to disable caching."
        ),
    )

    vragen_num_workers = models.PositiveIntegerField(
        verbose_name=_("Vragen worker threads"),
        null=True,
        blank=True,
        default=None,
        help_text=_(
            "How many reactions are looked up at the same time while building the "
            "'Mijn vragen' pages. A higher number makes those pages faster but asks "
            "more of the Klanten API at once. Leave empty to use the default."
        ),
    )
    vragen_fetch_timeout = models.PositiveIntegerField(
        verbose_name=_("Vragen fetch timeout (seconds)"),
        default=15,
        validators=[MinValueValidator(1)],
        help_text=_(
            "How long looking up reactions for the 'Mijn vragen' pages may take in "
            "total. Whatever is not found within this time is left out, and the user "
            "is told the overview is incomplete and offered a retry, rather than "
            "kept waiting. Keep this below the time limit of the web server."
        ),
    )
    vragen_cache_timeout = models.PositiveIntegerField(
        verbose_name=_("Vragen cache timeout (seconds)"),
        null=True,
        blank=True,
        default=60 * 5,
        help_text=_(
            "How long a user's questions and reactions are remembered, so that not "
            "every page view has to look them up again. A reaction registered "
            "elsewhere can take this long to show up; anything done through this "
            "site appears immediately. Leave empty to disable caching."
        ),
    )

    register_api_required_fields = ("service",)

    @property
    def has_api_configuration(self):
        return all(getattr(self, f, False) for f in self.register_api_required_fields)

    class Meta:
        verbose_name = _("OpenKlant2 configuration")


# Deprecated in favor of `validate_backend_choice`, which has more general use
# TODO: Can be removed after migration openklant.0024_alter_klantensysteemconfig_primary_backend has been squashed
def validate_primary_backend(value):
    if value == KlantenServiceType.OPENKLANT2.value:
        config = OpenKlant2Config.get_solo()
        if not config.service:
            raise ValidationError(
                "OpenKlant2 must be configured with a Klanten API service before it can be selected "
                "as backend"
            )
        return

    config = ESuiteKlantConfig.get_solo()
    if not config.klanten_service:
        raise ValidationError(
            "The Esuite klant system must be configured with a Klanten API service before it can be selected "
            "as backend"
        )
    if not config.contactmomenten_service:
        raise ValidationError(
            "The Esuite klant system must be configured with a Contactmomenten API service service before "
            "it can be selected as backend"
        )


def validate_backend_choice(value):
    if value == KlantenServiceType.OPENKLANT2.value:
        config = OpenKlant2Config.get_solo()
        if not config.service:
            raise ValidationError(
                "OpenKlant2 must be configured with a Klanten API service before it can be selected "
                "as backend"
            )
        return

    config = ESuiteKlantConfig.get_solo()
    if not config.klanten_service:
        raise ValidationError(
            "The Esuite klant system must be configured with a Klanten API service before it can be selected "
            "as backend"
        )
    if not config.contactmomenten_service:
        raise ValidationError(
            "The Esuite klant system must be configured with a Contactmomenten API service service before "
            "it can be selected as backend"
        )


class KlantenSysteemConfig(SingletonModel):
    primary_backend = models.CharField(
        verbose_name=_("Primary backend"),
        blank=True,
        max_length=10,
        choices=[(service.value, service.name) for service in KlantenServiceType],
        help_text=_(
            "Choose the primary backend for retrieving klanten data. "
            "Changes to klanten data will be saved to both backends (if configured)."
        ),
        validators=[validate_backend_choice],
    )
    register_contact_via_api = models.BooleanField(
        verbose_name=_("Registreer op API"),
        default=False,
        help_text=_(
            "Contacts initiated or questions submitted by a client (e.g. via a contact form) will be "
            "registered in the appropriate API (eSuite or OpenKlant2)."
        ),
    )
    register_contact_email = models.EmailField(
        verbose_name=_("Registreer op email adres"),
        blank=True,
        help_text=_(
            "Contacts initiated or questions submitted by a client (e.g. via a contact form) will be "
            "registered via email."
        ),
    )
    send_email_confirmation = models.BooleanField(
        verbose_name=_("Stuur contactformulier e-mailbevestiging"),
        help_text=_(
            "If enabled the 'contactform_confirmation' email template will be sent. "
            "If disabled the external API will send a confirmation email."
        ),
        default=False,
    )

    class Meta:
        verbose_name = _("Configuratie Klanten Systeem")

    def __str__(self):
        return "Configuratie Klanten Systeem"

    @property
    def has_api_configuration(self) -> bool:
        match self.primary_backend:
            case KlantenServiceType.ESUITE.value:
                config = ESuiteKlantConfig.get_solo()
            case KlantenServiceType.OPENKLANT2.value:
                config = OpenKlant2Config.get_solo()
            case _:
                config = None
        return getattr(config, "has_api_configuration", False)

    @property
    def contact_registration_enabled(self) -> bool:
        return bool(self.register_contact_email or self.has_api_configuration)

    def has_api_service_configured(
        self, klanten_service_type: KlantenServiceType
    ) -> bool:
        match klanten_service_type:
            case KlantenServiceType.ESUITE:
                config = ESuiteKlantConfig.get_solo()
                return getattr(config, "klanten_service", None) is not None
            case KlantenServiceType.OPENKLANT2:
                config = OpenKlant2Config.get_solo()
                return getattr(config, "service", None) is not None
            case _:
                return False


class DigitaalAdresOpenKlantMapping(models.Model):
    digital_address = models.OneToOneField(
        "accounts.DigitalAddress",
        on_delete=models.CASCADE,
        related_name="openklant_mapping",
        verbose_name=_("Digital address"),
    )
    ok_uuid = models.UUIDField(
        verbose_name=_("OpenKlant UUID"),
    )

    class Meta:
        verbose_name = _("Digitaal adres OpenKlant mapping")
        verbose_name_plural = _("Digitaal adres OpenKlant mappings")

    def __str__(self):
        return f"{self.digital_address} → {self.ok_uuid}"


class ContactFormConfig(CMSPlugin):
    """
    Legacy model of the removed contact form plugin.

    Only kept until its data has been migrated to `ContactFormSettings`; to
    be removed together with its table.
    """

    description_authenticated_user = ProsemirrorModelField(
        _("Description authenticated users"),
        allowed_node_types=[NodeType.HARD_BREAK, NodeType.PARAGRAPH],
        allowed_mark_types=[
            MarkType.STRONG,
            MarkType.ITALIC,
            MarkType.UNDERLINE,
            MarkType.LINK,
        ],
        null=True,
        blank=True,
        help_text=_("Description of the contact form for authenticated users"),
    )
    description_anonymous_user = ProsemirrorModelField(
        _("Description anonymous users"),
        allowed_node_types=[NodeType.HARD_BREAK, NodeType.PARAGRAPH],
        allowed_mark_types=[
            MarkType.STRONG,
            MarkType.ITALIC,
            MarkType.UNDERLINE,
            MarkType.LINK,
        ],
        null=True,
        blank=True,
        help_text=_(
            "Description of the contact form for anonymous/non-authenticated users"
        ),
    )


class ContactFormSettings(PageContentExtension):
    """
    Settings of a page with the contact form, per language and version.

    Editors change them in the 'Page settings' of the page, see
    `OpenklantApphook.page_settings`.
    """

    DESCRIPTION_NODE_TYPES = [NodeType.HARD_BREAK, NodeType.PARAGRAPH]
    DESCRIPTION_MARK_TYPES = [
        MarkType.STRONG,
        MarkType.ITALIC,
        MarkType.UNDERLINE,
        MarkType.LINK,
    ]

    description_authenticated_user = ProsemirrorModelField(
        _("Description authenticated users"),
        allowed_node_types=DESCRIPTION_NODE_TYPES,
        allowed_mark_types=DESCRIPTION_MARK_TYPES,
        null=True,
        blank=True,
        help_text=_("Description of the contact form for authenticated users"),
    )
    description_anonymous_user = ProsemirrorModelField(
        _("Description anonymous users"),
        allowed_node_types=DESCRIPTION_NODE_TYPES,
        allowed_mark_types=DESCRIPTION_MARK_TYPES,
        null=True,
        blank=True,
        help_text=_(
            "Description of the contact form for anonymous/non-authenticated users"
        ),
    )

    class Meta:
        verbose_name = _("Contactformulier")
        verbose_name_plural = _("Contactformulier")

    def __str__(self):
        return str(self.extended_object)

    def get_description(self, user):
        """Return the description shown to `user` (authenticated or anonymous)."""
        if user.is_authenticated:
            return self.description_authenticated_user
        return self.description_anonymous_user


extension_pool.register(ContactFormSettings)
