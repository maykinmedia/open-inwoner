"""
What the navigation needs to know about routes, declared once per app.

Every apphook declares an ``AppNavigation`` as its ``navigation`` attribute.
All routes in the apphook's namespace belong to the app's page: they show the
navigation and make that page current. Two kinds of route are set apart:

- sections: named parts of the app, each with its own routes, which a page of
  their own (e.g. "Mijn vragen") can stand for in the menus
- flows: steps a user has to finish (e.g. completing the registration). They
  show no navigation, and are not blocked by the access level of the app's page.

An app or section can also name a site-wide requirement (see ``requirements``):
while it isn't met, the pages of the app or section are listed nowhere.

Routes outside any app are listed in ``SITE_NAVIGATION``, as pages or as flows.
A route listed nowhere is taken for a flow, and a test fails for it.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cache

from django.urls import ResolverMatch
from django.utils.functional import Promise

from cms.apphook_pool import apphook_pool


@dataclass(frozen=True)
class Section:
    # unique across all apps, e.g. "contactmomenten"
    name: str
    label: str | Promise
    # qualified URL name of the section's entry view, e.g. "cases:contactmoment_list"
    route: str
    # the section's other views, e.g. the detail view of a contactmoment
    routes: frozenset[str] = frozenset()
    # name of the site-wide requirement, see `requirements.REQUIREMENTS`
    requires: str | None = None

    @property
    def all_routes(self) -> frozenset[str]:
        return self.routes | {self.route}


@dataclass(frozen=True)
class AppNavigation:
    # name of the site-wide requirement, see `requirements.REQUIREMENTS`
    requires: str | None = None
    sections: tuple[Section, ...] = ()
    # qualified URL names of the app's flows
    flows: frozenset[str] = frozenset()
    # the `SiteConfiguration` field with the help text of a route, by route
    help_texts: Mapping[str, str] = field(default_factory=dict)

    def section_named(self, name: str) -> Section | None:
        for section in self.sections:
            if section.name == name:
                return section
        return None

    def section_for(self, view_name: str) -> Section | None:
        for section in self.sections:
            if view_name in section.all_routes:
                return section
        return None


@dataclass(frozen=True)
class SiteNavigation:
    """The routes outside any app."""

    # routes that show the navigation
    pages: frozenset[str] = field(default_factory=frozenset)
    # steps a user has to finish, or ways in and out of the site
    flows: frozenset[str] = field(default_factory=frozenset)
    # the `SiteConfiguration` field with the help text of a route, by route
    help_texts: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Route:
    """Where a view belongs in the navigation."""

    # class name of the apphook whose page the view belongs to, if any
    app: str | None = None
    # name of the section the view belongs to, if any
    section: str | None = None
    # a step the user has to finish: shows no navigation
    is_flow: bool = False


SITE_NAVIGATION = SiteNavigation(
    pages=frozenset(
        {
            # CMS content pages, the homepage included
            "pages-root",
            "pages-details-by-slug",
            "search:search",
        }
    ),
    flows=frozenset(
        {
            # logging in and out
            "login",
            "logout",
            "logout_confirm",
            "verify_token",
            "resend_token",
            "add_phone_number",
            "oidc-error",
            "cms_login",
            "sessions:restart-session",
            "kvk:branches",
            # registration
            "django_registration_register",
            "django_registration_disallowed",
            "django_registration_complete",
            "mail:verification",
            # passwords
            "password_change",
            "password_change_done",
            "password_reset",
            "password_reset_done",
            "password_reset_confirm",
            "password_reset_complete",
            # the CMS page creation wizard
            "cms_wizard_create",
        }
    ),
    help_texts={
        "pages-root": "home_help_text",
        "search:search": "search_help_text",
    },
)


@cache
def app_navigations() -> dict[str, tuple[str, AppNavigation]]:
    """The apphook class name and navigation of each app, keyed by its namespace."""
    apps = {}
    for name, _label in apphook_pool.get_apphooks():
        app = apphook_pool.get_apphook(name)
        apps[app.app_name] = (name, getattr(app, "navigation", AppNavigation()))
    return apps


def classify(view_name: str | None) -> Route:
    """
    Where the view named `view_name` (qualified, e.g. "cases:index") belongs.
    An unresolved path (`None`, e.g. a page not found) shows the navigation, to
    help the user on.
    """
    if view_name is None:
        return Route()

    namespace = view_name.split(":")[0] if ":" in view_name else None
    if app := app_navigations().get(namespace):
        apphook, navigation = app
        section = navigation.section_for(view_name)
        return Route(
            app=apphook,
            section=section.name if section else None,
            is_flow=view_name in navigation.flows,
        )

    return Route(is_flow=view_name not in SITE_NAVIGATION.pages)


def required_for(apphook: str | None, section: str | None) -> tuple[str, ...]:
    """
    The requirements a page with `apphook` (class name), or standing for
    `section`, depends on: those of its app and of its section.
    """
    names = []
    for app_apphook, navigation in app_navigations().values():
        if app_apphook == apphook and navigation.requires:
            names.append(navigation.requires)
        if section and (found := navigation.section_named(section)):
            if navigation.requires:
                names.append(navigation.requires)
            if found.requires:
                names.append(found.requires)
    return tuple(dict.fromkeys(names))


def find_section(name: str | None) -> Section | None:
    """The section named `name`, of any app."""
    if not name:
        return None
    for _apphook, navigation in app_navigations().values():
        if section := navigation.section_named(name):
            return section
    return None


def section_choices() -> list[tuple[str, str]]:
    """The sections of all apps, as choices sorted by label."""
    sections = [
        section
        for _apphook, navigation in app_navigations().values()
        for section in navigation.sections
    ]
    return sorted(
        ((section.name, str(section.label)) for section in sections),
        key=lambda choice: choice[1],
    )


def help_text_field(view_name: str | None) -> str | None:
    """The `SiteConfiguration` field with the help text for the view, if any."""
    if view_name is None:
        return None
    namespace = view_name.split(":")[0] if ":" in view_name else None
    if app := app_navigations().get(namespace):
        _apphook, navigation = app
        return navigation.help_texts.get(view_name)
    return SITE_NAVIGATION.help_texts.get(view_name)


def qualified_url_name(match: ResolverMatch) -> str | None:
    """
    The URL name including its namespaces, e.g. "cases:index"; None for a URL
    pattern without a name.
    """
    if match.url_name is None:
        return None
    if match.namespaces:
        return f"{':'.join(match.namespaces)}:{match.url_name}"
    return match.url_name
