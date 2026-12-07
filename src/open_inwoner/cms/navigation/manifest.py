"""
What the navigation needs to know about routes, declared once per app.

The module has three parts, all concerned with determining where each route
belongs:

- types: the dataclasses used by apps to declare their routes (``AppNavigation``,
  ``Section``, ``PageDefaults``, ``SiteNavigation``, ``AccountAction``)
- declarations: the routes and actions outside any app (``SITE_NAVIGATION``,
  ``ACCOUNT_ACTIONS``)
- lookups: functions that answer what the declarations say about a route or a
  page (``classify``, ``required_for``, ``find_section``, ...)

Every apphook declares an ``AppNavigation`` as its ``navigation`` attribute.
All routes in the apphook's namespace belong to the app's page: they show the
navigation and make that page current. Two kinds of route are set apart:

- sections: named parts of the app, each with its own routes, which a page of
  their own (e.g. "Mijn vragen") can stand for in the menus
- flows: steps a user has to finish (e.g. completing the registration). They
  show no navigation, and are not blocked by the access level of the app's page.

An app or section can also name a site-wide requirement (see ``requirements``):
while it isn't met, the pages of the app or section are listed nowhere. And it
can name a user condition (see ``conditions``): unless an editor switches it
off for a page, the page is only listed for users the condition holds for.

The actions in the account menus (logging in and out, switching branch) are
declared in ``ACCOUNT_ACTIONS``, and checked the same way as pages.

Routes outside any app are listed in ``SITE_NAVIGATION``, as pages or as flows.
A route listed nowhere is taken for a flow, and a test fails for it.
"""

import functools
from collections.abc import Mapping
from dataclasses import dataclass, field

from django.urls import ResolverMatch
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from cms.apphook_pool import apphook_pool

from open_inwoner.cms.extensions.constants import AccessLevel

from .types import Route

# ---------------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------------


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
    # name of the user condition, see `conditions.USER_CONDITIONS`
    user_condition: str | None = None

    @property
    def all_routes(self) -> frozenset[str]:
        return self.routes | {self.route}


@dataclass(frozen=True)
class PageDefaults:
    """
    The settings a page gets when it is first given the app: where it is listed,
    who may open it and how it shows in the menus. Editors can change them.
    """

    in_main_menu: bool = True
    in_account_menu: bool = False
    access_level: AccessLevel = AccessLevel.ANONYMOUS
    # an `Icons` value
    menu_icon: str = ""
    # an `IndicatorChoices` value
    menu_indicator: str = ""


@dataclass(frozen=True)
class AppNavigation:
    # name of the site-wide requirement, see `requirements.REQUIREMENTS`
    requires: str | None = None
    # name of the user condition, see `conditions.USER_CONDITIONS`
    user_condition: str | None = None
    sections: tuple[Section, ...] = ()
    # qualified URL names of the app's flows
    flows: frozenset[str] = frozenset()
    # the `SiteConfiguration` field with the help text of a route, by route
    help_texts: Mapping[str, str] = field(default_factory=dict)
    # the settings of a page that is given the app
    defaults: PageDefaults = PageDefaults()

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
class AccountAction:
    """An action in the account menus, e.g. logging out."""

    # stable id, e.g. "logout"
    name: str
    label: str | Promise
    # URL name of the view the action leads to
    route: str
    icon: str
    # the level a user needs to see the action
    access_level: AccessLevel = AccessLevel.ANONYMOUS
    # shown only to users who aren't logged in
    anonymous_only: bool = False
    # name of the site-wide requirement, see `requirements.REQUIREMENTS`
    requires: str | None = None
    # name of the user condition, see `conditions.USER_CONDITIONS`
    user_condition: str | None = None


# ---------------------------------------------------------------------------------
# Declarations
# ---------------------------------------------------------------------------------


# in the order they are shown
ACCOUNT_ACTIONS = (
    AccountAction(
        name="login",
        label=_("Inloggen"),
        route="login",
        icon="person",
        anonymous_only=True,
        requires="login_shown",
    ),
    AccountAction(
        name="switch_branch",
        label=_("Wissel van vestiging"),
        route="kvk:branches",
        icon="autorenew",
        access_level=AccessLevel.LOGGED_IN,
        user_condition="can_switch_branch",
    ),
    AccountAction(
        name="logout",
        label=_("Uitloggen"),
        route="logout_confirm",
        icon="logout",
        access_level=AccessLevel.LOGGED_IN,
    ),
)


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


# ---------------------------------------------------------------------------------
# Lookups
# ---------------------------------------------------------------------------------


@functools.cache
def app_navigations() -> dict[str, tuple[str, AppNavigation]]:
    """The apphook class name and navigation of each app, keyed by its namespace."""
    apps = {}
    for name, _label in apphook_pool.get_apphooks():
        app = apphook_pool.get_apphook(name)
        apps[app.app_name] = (name, getattr(app, "navigation", AppNavigation()))
    return apps


def navigation_for_apphook(apphook: str | None) -> AppNavigation | None:
    """The navigation of the app with `apphook` (class name), if any."""
    for app_apphook, navigation in app_navigations().values():
        if app_apphook == apphook:
            return navigation
    return None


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


def _declared(apphook: str | None, section: str | None, attr: str) -> tuple[str, ...]:
    """
    The names `attr` (e.g. "requires") gives for a page with `apphook` (class
    name), or standing for `section`: on its app, and on its section.
    """
    names = []
    for app_apphook, navigation in app_navigations().values():
        found = navigation.section_named(section) if section else None
        if (app_apphook == apphook or found) and (name := getattr(navigation, attr)):
            names.append(name)
        if found and (name := getattr(found, attr)):
            names.append(name)
    return tuple(dict.fromkeys(names))


def required_for(apphook: str | None, section: str | None) -> tuple[str, ...]:
    """The requirements a page with `apphook`, or standing for `section`, depends on."""
    return _declared(apphook, section, "requires")


def user_conditions_for(apphook: str | None, section: str | None) -> tuple[str, ...]:
    """The user conditions a page with `apphook`, or standing for `section`, depends on."""
    return _declared(apphook, section, "user_condition")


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
    The URL name including its application namespaces, e.g. "cases:index"; None
    for a URL pattern without a name. Application namespaces, not instance
    namespaces: the routes are declared by app (see `AppNavigation`), and a CMS
    page may give its app an instance namespace of its own.
    """
    if match.url_name is None:
        return None
    return ":".join([*match.app_names, match.url_name])
