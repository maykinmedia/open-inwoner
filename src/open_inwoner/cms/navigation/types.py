from dataclasses import dataclass

# Inputs: gathered by the services, read by the builders


@dataclass(frozen=True)
class Route:
    """Where a view belongs in the navigation, see `manifest.classify`."""

    # class name of the apphook whose page the view belongs to, if any
    app: str | None = None
    # name of the section the view belongs to, if any
    section: str | None = None
    # a step the user has to finish: shows no navigation
    is_flow: bool = False


@dataclass(frozen=True)
class Location:
    """Where the user is, i.e. the current request."""

    path: str
    # qualified URL name of the current view (e.g. "cases:index"); None if the
    # path did not resolve
    view_name: str | None
    # where the view belongs; nowhere in particular if it did not resolve
    route: Route = Route()
    # the CMS page rendered in edit or preview mode, whose menu links then point
    # to its admin URL instead of the page itself; None outside these modes
    page_id: int | None = None


@dataclass(frozen=True)
class CMSPageEntry:
    """
    A CMS page the user may see, as found in the partial CMS page tree (see
    `services._collect_cms_page_tree`).
    """

    id: int
    title: str
    href: str
    icon: str | None = None
    counter: int | None = None
    # class name of the page's apphook (e.g. "ProfileApphook"); None if it has none
    apphook: str | None = None
    # qualified URL name the page's href resolves to; None if it does not resolve
    url_name: str | None = None
    # for redirect pages: qualified URL name of the redirect target
    redirect_url_name: str | None = None
    # the page's "in navigation" setting: whether it is in the main menu
    in_main_menu: bool = True
    # the app section the page stands for (for a redirect page: its target's)
    section: str | None = None
    # pages below this one that the user may see
    children: tuple["CMSPageEntry", ...] = ()


@dataclass(frozen=True)
class TopicEntry:
    """A (root) product category the user may see."""

    slug: str
    name: str
    href: str


@dataclass(frozen=True)
class FooterEntry:
    """A published CMS page listed in the footer that the user may see."""

    page_id: int
    title: str
    href: str


@dataclass(frozen=True)
class AccountUrls:
    """Where the account actions lead."""

    logout: str
    # only set when the user can switch branch
    switch_branch: str | None = None


@dataclass(frozen=True)
class NavigationSettings:
    """Site-wide settings that affect the navigation."""

    hide_categories_from_anonymous_users: bool
    products_published: bool


# Output: built by the builders, rendered by templates and template tags


@dataclass(frozen=True)
class NavItem:
    # stable id, e.g. "page:42", "topic:afval", "action:logout"
    key: str
    label: str
    href: str
    icon: str | None = None
    counter: int | None = None
    current: bool = False
    contains_current: bool = False
    children: tuple["NavItem", ...] = ()
