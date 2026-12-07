from django.db import models
from django.utils.translation import gettext_lazy as _

from cms.extensions import PageExtension
from cms.extensions.extension_pool import extension_pool

from open_inwoner.cms.extensions.constants import AccessLevel, Icons, IndicatorChoices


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

    def __str__(self):
        return str(self.get_page())

    def save(self, *args, **kwargs):
        self.requires_auth = self.access_level >= AccessLevel.LOGGED_IN
        self.requires_auth_bsn_or_kvk = self.access_level >= AccessLevel.VERIFIED
        super().save(*args, **kwargs)


extension_pool.register(CommonExtension)
