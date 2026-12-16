from django.db import models
from django.utils.translation import gettext_lazy as _

from cms.extensions import PageContentExtension, PageExtension
from cms.extensions.extension_pool import extension_pool

from open_inwoner.cms.extensions.constants import (
    AccessLevel,
    FooterColumn,
    Icons,
    IndicatorChoices,
)


class CommonExtension(PageExtension):
    access_level = models.PositiveSmallIntegerField(
        _("Toegang"),
        choices=AccessLevel.choices,
        default=AccessLevel.ANONYMOUS,
        help_text=_(
            "Wie deze pagina mag openen. De pagina verschijnt alleen in menu's, de "
            "footer en de sitemap wanneer een gebruiker tenminste het geconfigureerde "
            "toegangsniveau heeft."
        ),
    )
    # Deprecated: replaced by `access_level`, kept in step with it by `save()`
    # for code of the previous release during deployment. To be removed.
    requires_auth = models.BooleanField(
        _("Requires authentication"),
        default=False,
        help_text=_("Deze pagina vereist een account"),
    )
    requires_auth_bsn_or_kvk = models.BooleanField(
        _("Requires DigiD/eHerkenning authentication"),
        default=False,
        help_text=_(
            "Deze pagina vereist een account met een Digid BSN of eHerkenning KvK"
        ),
    )
    menu_indicator = models.CharField(
        _("Indicator"),
        max_length=32,
        choices=IndicatorChoices.choices,
        blank=True,
        help_text=_("Toon een counter naast het label"),
    )
    menu_icon = models.CharField(
        _("Icon"),
        max_length=32,
        choices=Icons.choices,
        blank=True,
        help_text=_("Icon in het menu"),
    )
    # the choices are the sections of all apps (`manifest.section_choices`), set
    # by the form: they aren't known when models load
    section = models.CharField(
        _("Onderdeel"),
        max_length=64,
        blank=True,
        db_index=True,
        help_text=_(
            "Het onderdeel van een applicatie waar deze pagina voor staat, zoals "
            "Mijn vragen. De pagina leidt dan naar dat onderdeel, en staat in de "
            "menu's alleen als het onderdeel beschikbaar is."
        ),
    )

    # the form labels it "Alleen tonen als <the condition>", and shows it only
    # for pages whose app or section names a user condition
    user_specific_visibility_condition = models.BooleanField(
        _("Alleen tonen als de voorwaarde geldt"),
        default=True,
        help_text=_(
            "Toon de pagina in menu's, de footer en de sitemap alleen aan "
            "gebruikers voor wie dit geldt. Anderen kunnen de pagina nog wel "
            "openen."
        ),
    )

    def __str__(self):
        return str(self.get_page())

    def save(self, *args, **kwargs):
        self.requires_auth = self.access_level >= AccessLevel.LOGGED_IN
        self.requires_auth_bsn_or_kvk = self.access_level >= AccessLevel.VERIFIED
        super().save(*args, **kwargs)


extension_pool.register(CommonExtension)


class PagePlacement(PageContentExtension):
    """
    Where a page is listed, besides the main menu (django CMS's own "in
    navigation"). Per language and versioned, like "in navigation", so all
    placements go live together when a version is published.
    """

    in_account_menu = models.BooleanField(
        _("Accountmenu"),
        default=False,
        help_text=_("Toon deze pagina in het accountmenu"),
    )
    footer_column = models.CharField(
        _("Footer"),
        max_length=16,
        choices=FooterColumn.choices,
        blank=True,
        help_text=_(
            "De kolom van de footer waarin deze pagina staat. De pagina staat "
            "op de plaats van de plugin 'Pages List' in die kolom."
        ),
    )
    in_sitemap = models.BooleanField(
        _("Sitemap"),
        default=True,
        help_text=_(
            "Toon deze pagina in de sitemap. Staat het uit, dan staan de "
            "pagina's eronder op haar plaats."
        ),
    )

    class Meta:
        verbose_name = _("Tonen in")
        verbose_name_plural = _("Tonen in")

    def __str__(self):
        return str(self.extended_object)


extension_pool.register(PagePlacement)
