from pathlib import Path
from typing import Annotated, Literal, NamedTuple

from django.utils.functional import SimpleLazyObject

from cms.app_base import CMSApp
from cms.models import Page
from cms.plugin_base import CMSPluginBase
from django_setup_configuration import ConfigurationModel
from django_setup_configuration.configuration import BaseConfigurationStep
from django_setup_configuration.exceptions import ConfigurationRunFailed
from pydantic import Field

from open_inwoner.cms.banner.cms_plugins import BannerImagePlugin, BannerTextPlugin
from open_inwoner.cms.banner.models import BannerText
from open_inwoner.cms.benefits.cms_apps import SSDApphook
from open_inwoner.cms.cases.cms_apps import CasesApphook
from open_inwoner.cms.collaborate.cms_apps import CollaborateApphook
from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.faq.cms_apps import FAQApphook
from open_inwoner.cms.footer.cms_plugins import FooterPagesPlugin
from open_inwoner.cms.inbox.cms_apps import InboxApphook
from open_inwoner.cms.plugins.cms_plugins.appointments import UserAppointmentsPlugin
from open_inwoner.cms.plugins.cms_plugins.tasks import TasksPlugin
from open_inwoner.cms.plugins.cms_plugins.userfeed import UserFeedPlugin
from open_inwoner.cms.plugins.cms_plugins.zaken import CMSZakenPlugin
from open_inwoner.cms.plugins.models.appointments import UserAppointments
from open_inwoner.cms.plugins.models.tasks import TasksConfig
from open_inwoner.cms.plugins.models.userfeed import UserFeed
from open_inwoner.cms.plugins.models.zaken import CMSZakenPluginConfig
from open_inwoner.cms.products.cms_apps import ProductsApphook
from open_inwoner.cms.products.cms_plugins import (
    CategoriesPlugin,
    ProductLocationPlugin,
)
from open_inwoner.cms.profile.cms_appconfig import ProfileConfig
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.sitemap.cms_apps import SitemapApphook
from open_inwoner.cms.utils import page_setup
from open_inwoner.mijn_afval.cms.cms_apps import MijnAfvalApphook
from open_inwoner.openklant.cms_apps import OpenklantApphook


class BannerImagePluginConfig(ConfigurationModel):
    """Configuration for the banner image placed on the homepage."""

    image: Annotated[
        str,
        Field(
            description=(
                "Path to the image file. It is uploaded to the media library if "
                "an image with the same name and content isn't there yet."
            )
        ),
    ]
    image_height: Annotated[
        int | None,
        Field(description="Image height in pixels. Defaults to the image's height."),
    ] = None


class BannerTextPluginConfig(ConfigurationModel):
    """Configuration for the welcome banner text placed on the homepage."""

    class Meta:
        django_model_refs = {BannerText: ["title", "description"]}


class ZakenPluginConfig(ConfigurationModel):
    """Configuration for the 'Mijn zaken' plugin placed on the homepage."""

    class Meta:
        django_model_refs = {CMSZakenPluginConfig: ["title", "num_zaken"]}


class TasksPluginConfig(ConfigurationModel):
    """Configuration for the 'Mijn taken' plugin placed on the homepage."""

    object_type_dimpact: str | None = None

    class Meta:
        django_model_refs = {TasksConfig: ["title", "object_type_dimpact"]}


class UserFeedPluginConfig(ConfigurationModel):
    """Configuration for the 'Openstaande acties' plugin placed on the homepage."""

    class Meta:
        django_model_refs = {UserFeed: ["title"]}


class AppointmentsPluginConfig(ConfigurationModel):
    """Configuration for the 'Mijn afspraken' plugin placed on the homepage."""

    class Meta:
        django_model_refs = {UserAppointments: ["title"]}


class CategoriesPluginConfig(ConfigurationModel):
    """The 'Categories' plugin placed on the homepage (it has no settings)."""


class ProductLocationPluginConfig(ConfigurationModel):
    """The 'Product Location' map placed on the homepage (it has no settings)."""


class CMSHomepageConfig(ConfigurationModel):
    """Configuration for the site homepage (a plain CMS page with no apphook)."""

    enabled: bool = False
    title: Annotated[str, Field(description="Page title for the homepage.")] = "Home"
    banner_image: Annotated[
        BannerImagePluginConfig | None,
        Field(description="Adds a banner image plugin to the homepage."),
    ] = Field(default=None)
    banner: Annotated[
        BannerTextPluginConfig | None,
        Field(description="Adds a welcome banner text plugin to the homepage."),
    ] = Field(default=None)
    mijn_zaken: Annotated[
        ZakenPluginConfig | None,
        Field(description="Adds a 'Mijn zaken' plugin to the homepage."),
    ] = Field(default=None)
    mijn_taken: Annotated[
        TasksPluginConfig | None,
        Field(description="Adds a 'Mijn taken' plugin to the homepage."),
    ] = Field(default=None)
    acties: Annotated[
        UserFeedPluginConfig | None,
        Field(description="Adds an 'Openstaande acties' plugin to the homepage."),
    ] = Field(default=None)
    mijn_afspraken: Annotated[
        AppointmentsPluginConfig | None,
        Field(description="Adds a 'Mijn afspraken' plugin to the homepage."),
    ] = Field(default=None)
    categories: Annotated[
        CategoriesPluginConfig | None,
        Field(description="Adds a 'Categories' plugin to the homepage."),
    ] = Field(default=None)
    product_locations: Annotated[
        ProductLocationPluginConfig | None,
        Field(
            description=(
                "Adds a 'Product Location' plugin (a map of all product "
                "locations) to the homepage."
            )
        ),
    ] = Field(default=None)


AccessLevelName = Literal["anonymous", "logged_in", "verified", "staff"]


class PageExtensionConfig(ConfigurationModel):
    """The common extension settings of a page: access and menu presentation."""

    access_level: Annotated[
        AccessLevelName | None,
        Field(
            description=(
                "Who may open the page, and so who sees it listed: 'anonymous' "
                "(everyone), 'logged_in', 'verified' (logged in with DigiD or "
                "eHerkenning) or 'staff'. Defaults to the level the deprecated "
                "'requires_auth' and 'requires_auth_bsn_or_kvk' settings "
                "describe, else to the app's default for a new page, else "
                "'anonymous'. Left out, an existing page keeps its level."
            )
        ),
    ] = None

    class Meta:
        django_model_refs = {
            CommonExtension: [
                "requires_auth",
                "requires_auth_bsn_or_kvk",
                "menu_indicator",
                "menu_icon",
            ]
        }
        extra_kwargs = {
            "requires_auth": {"description": "Deprecated: use 'access_level'."},
            "requires_auth_bsn_or_kvk": {
                "description": "Deprecated: use 'access_level'."
            },
        }

    def extension_args(self) -> dict:
        """
        The settings given in the configuration: the others keep the value of
        the page, which for a new page of an app is the app's default.
        """
        given = self.model_fields_set
        args = {
            name: getattr(self, name)
            for name in ("menu_indicator", "menu_icon")
            if name in given
        }
        if given & {"access_level", "requires_auth", "requires_auth_bsn_or_kvk"}:
            args["access_level"] = self._access_level()
        return args

    def _access_level(self) -> AccessLevel:
        if self.access_level is not None:
            return AccessLevel[self.access_level.upper()]
        if self.requires_auth_bsn_or_kvk:
            return AccessLevel.VERIFIED
        if self.requires_auth:
            return AccessLevel.LOGGED_IN
        return AccessLevel.ANONYMOUS


class CMSPageConfig(PageExtensionConfig):
    """Configuration for a single CMS apphook-backed page."""

    enabled: bool = False
    title: Annotated[
        str | None,
        Field(
            description=(
                "Page title shown in navigation and the browser tab. "
                "Defaults to the apphook's built-in name when not set."
            )
        ),
    ] = None


class CMSSectionPageConfig(PageExtensionConfig):
    """
    Configuration for a page standing for a section of an app, e.g. "Mijn
    vragen" of the cases app: a page in the tree, and so in the menus, that
    leads to the section. See `page_setup.create_section_page`.
    """

    enabled: bool = False
    title: Annotated[str, Field(description="Page title shown in navigation.")]
    redirect_url_name: Annotated[
        str | None,
        Field(
            description=(
                "Deprecated and ignored: the page leads to its section. Will be "
                "removed in a future release."
            )
        ),
    ] = None


class CMSProfilePageConfig(CMSPageConfig):
    """Configuration for the Profile page; extends CMSPageConfig with section toggles."""

    class Meta:
        django_model_refs = {
            ProfileConfig: [
                "my_data",
                "selected_categories",
                "mentors",
                "my_contacts",
                "selfdiagnose",
                "actions",
                "notifications",
                "questions",
                "ssd",
                "newsletters",
                "appointments",
            ]
        }


class CMSFooterConfig(ConfigurationModel):
    """Configuration for the plugins placed in the footer blocks."""

    pages_list: Annotated[
        Literal["left", "center", "right"] | None,
        Field(
            description=(
                "Adds a 'Pages List' plugin to this footer block and puts the "
                "contact form and sitemap pages, if configured, in it. Other "
                "pages are put in a footer block in their page settings."
            )
        ),
    ] = None


class CMSPagesConfigurationModel(ConfigurationModel):
    """
    Groups per-page configuration for the homepage, every CMS apphook page, and
    every section page (a page standing for a part of an app, e.g. "Mijn
    vragen" of the cases app).

    Omitting a page is the same as disabling it, hence the ``None`` defaults. A
    model instance as default would be more direct, but the documentation
    generator serializes field defaults to JSON and cannot handle those.
    """

    homepage: CMSHomepageConfig | None = Field(default=None)
    ssd: CMSPageConfig | None = Field(default=None)
    cases: CMSPageConfig | None = Field(default=None)
    collaborate: CMSPageConfig | None = Field(default=None)
    inbox: CMSPageConfig | None = Field(default=None)
    products: CMSPageConfig | None = Field(default=None)
    profile: CMSProfilePageConfig | None = Field(default=None)
    openklant: CMSPageConfig | None = Field(default=None)
    mijn_afval: CMSPageConfig | None = Field(default=None)
    faq: CMSPageConfig | None = Field(default=None)
    sitemap: CMSPageConfig | None = Field(default=None)
    mijn_vragen: CMSSectionPageConfig | None = Field(default=None)
    mijn_afspraken: CMSSectionPageConfig | None = Field(default=None)
    meldingsvoorkeuren: CMSSectionPageConfig | None = Field(default=None)
    zelftest: CMSSectionPageConfig | None = Field(default=None)
    footer: CMSFooterConfig | None = Field(default=None)


# maps the field name on CMSPagesConfigurationModel to the apphook it configures
# (the ordering determines the order of the pages in the navigation)
_APP_HOOKS: dict[str, type[CMSApp]] = {
    "ssd": SSDApphook,
    "cases": CasesApphook,
    "collaborate": CollaborateApphook,
    "inbox": InboxApphook,
    "products": ProductsApphook,
    "profile": ProfileApphook,
    "openklant": OpenklantApphook,
    "mijn_afval": MijnAfvalApphook,
    "faq": FAQApphook,
    "sitemap": SitemapApphook,
}

# the apphook pages put in the footer block of the 'Pages List' plugin
_FOOTER_APPHOOKS: tuple[type[CMSApp], ...] = (OpenklantApphook, SitemapApphook)


class SectionPage(NamedTuple):
    # the page's lookup key (see `page_setup.get_or_create_section_page`)
    reverse_id: str
    # the section the page stands for
    section: str
    # the apphook of the page it is created under; the homepage if None, or if
    # there is no such page
    parent_apphook: type[CMSApp] | None = None


# maps the field name on CMSPagesConfigurationModel to its section page
_SECTION_PAGES: dict[str, SectionPage] = {
    "mijn_vragen": SectionPage("mijn-vragen", "contactmomenten"),
    "mijn_afspraken": SectionPage("mijn-afspraken", "afspraken"),
    "meldingsvoorkeuren": SectionPage(
        "meldingsvoorkeuren", "meldingsvoorkeuren", parent_apphook=ProfileApphook
    ),
    "zelftest": SectionPage("zelftest", "zelftest"),
}

# the ProfileConfig fields, i.e. everything CMSProfilePageConfig adds on top of
# the common page configuration
_PROFILE_CONFIG_FIELDS = tuple(
    name
    for name in CMSProfilePageConfig.model_fields
    if name not in CMSPageConfig.model_fields
)

# maps a homepage placeholder slot to the CMSHomepageConfig fields and plugins
# it holds (ordering determines plugin order). The banner has its own slot: the
# template only shows it to logged-in users, anonymous users get the welcome
# text from the site configuration instead.
_HOMEPAGE_PLUGINS: dict[str, dict[str, type[CMSPluginBase]]] = {
    "banner_image": {"banner_image": BannerImagePlugin},
    "banner_text": {"banner": BannerTextPlugin},
    "content": {
        "mijn_zaken": CMSZakenPlugin,
        "mijn_taken": TasksPlugin,
        "acties": UserFeedPlugin,
        "mijn_afspraken": UserAppointmentsPlugin,
        "categories": CategoriesPlugin,
        "product_locations": ProductLocationPlugin,
    },
}


class CMSPagesConfigurationStep(BaseConfigurationStep):
    """
    Creates or updates the site homepage and every individually enabled CMS
    apphook or section page.

    The step reads nested configuration from ``CMSPagesConfigurationModel``.
    Each sub-model carries an ``enabled`` flag; entries whose flag is ``False``
    (the default) are skipped so deployments only create the pages they need.

    A page that already exists is not left untouched: its title, common
    extension settings (``access_level`` and friends) and, for the profile
    page, its section toggles are all overwritten to match this configuration
    on every run, so changes made to them in the CMS admin do not survive a
    re-run. The homepage's ``mijn_zaken``/``mijn_taken`` plugins, if
    configured, are overwritten the same way. Anything else on a page --
    placeholders, plugins this step doesn't explicitly manage -- is left
    alone.
    """

    verbose_name = "Configuration for CMS pages"
    enable_setting = "cms_pages_config_enable"
    namespace = "cms_pages_config"
    config_model = CMSPagesConfigurationModel

    def execute(self, model: CMSPagesConfigurationModel) -> None:
        # resolved on first use, so a run with nothing left to create does not
        # add the service account to the user table
        user = SimpleLazyObject(page_setup.get_cms_bootstrap_user)
        homepage = self._get_or_create_homepage(model.homepage, user=user)

        if homepage is not None:
            self._sync_homepage_plugins(homepage, model.homepage, user=user)

        for model_attr, apphook in _APP_HOOKS.items():
            page_config: CMSPageConfig | None = getattr(model, model_attr)
            if page_config is None or not page_config.enabled:
                continue

            extension_args = page_config.extension_args()
            config_args = (
                {field: getattr(page_config, field) for field in _PROFILE_CONFIG_FIELDS}
                if isinstance(page_config, CMSProfilePageConfig)
                else None
            )

            page_setup.get_or_create_apphook_page(
                apphook,
                user=user,
                title=page_config.title,
                extension_args=extension_args,
                config_args=config_args,
                parent_page=homepage,
            )

        self._sync_section_pages(model, homepage, user=user)

        if model.footer is not None and model.footer.pages_list is not None:
            page_setup.sync_static_alias_plugins(
                f"footer_{model.footer.pages_list}",
                [(FooterPagesPlugin, {})],
                user=user,
            )
            for apphook in _FOOTER_APPHOOKS:
                if page := Page.objects.filter(
                    application_urls=apphook.__name__
                ).first():
                    page_setup.set_page_placement(
                        page, footer_column=model.footer.pages_list
                    )

    def _sync_section_pages(
        self, model: CMSPagesConfigurationModel, homepage: Page | None, *, user
    ) -> None:
        """Create or update every enabled section page (see `_SECTION_PAGES`)."""
        for model_attr, section_page in _SECTION_PAGES.items():
            page_config: CMSSectionPageConfig | None = getattr(model, model_attr)
            if page_config is None or not page_config.enabled:
                continue
            parent_page = homepage
            if section_page.parent_apphook is not None:
                parent_page = (
                    Page.objects.filter(
                        application_urls=section_page.parent_apphook.__name__
                    ).first()
                    or homepage
                )
            page_setup.get_or_create_section_page(
                user=user,
                reverse_id=section_page.reverse_id,
                title=page_config.title,
                section=section_page.section,
                extension_args=page_config.extension_args(),
                parent_page=parent_page,
            )

    def _get_or_create_homepage(
        self, config: CMSHomepageConfig | None, *, user
    ) -> Page | None:
        """
        Return the homepage that apphook pages are nested under.

        Creates or updates it when a config is provided and enabled. If a
        homepage already exists but this run doesn't enable one, it is
        returned as-is (not overwritten), so disabling the homepage doesn't
        detach the apphook pages from the page tree. Returns ``None`` only
        if there is no homepage and none was requested.
        """
        if config is not None and config.enabled:
            return page_setup.get_or_create_homepage(user=user, title=config.title)

        return Page.objects.filter(reverse_id=page_setup.HOMEPAGE_REVERSE_ID).first()

    def _sync_homepage_plugins(
        self, homepage: Page, config: CMSHomepageConfig | None, *, user
    ) -> None:
        """
        Add or update the plugins configured for the homepage.

        A plugin field left out of the configuration is not removed if it
        was previously added: like everything else this step doesn't
        explicitly manage, it is left as-is for admins to change.
        """
        if config is None:
            return

        for slot, plugins in _HOMEPAGE_PLUGINS.items():
            plugin_specs = [
                (plugin_class, self._plugin_fields(plugin_class, plugin_config))
                for model_attr, plugin_class in plugins.items()
                if (plugin_config := getattr(config, model_attr)) is not None
            ]
            page_setup.sync_placeholder_plugins(homepage, slot, plugin_specs, user=user)

    def _plugin_fields(
        self, plugin_class: type[CMSPluginBase], plugin_config: ConfigurationModel
    ) -> dict:
        fields = plugin_config.model_dump()
        if plugin_class is not BannerImagePlugin:
            return fields

        path = Path(fields["image"])
        if not path.is_file():
            raise ConfigurationRunFailed(f"Banner image file not found: {path}")

        try:
            image = page_setup.get_or_create_filer_image(path)
        except ValueError as exc:
            raise ConfigurationRunFailed(f"Banner image: {exc}") from exc
        return {
            "image": image,
            "image_height": fields["image_height"] or int(image.height),
        }
