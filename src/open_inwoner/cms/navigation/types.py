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
    # the app section the page stands for, if any: its href leads there
    section: str | None = None
    # for a page redirecting elsewhere on the site: the path it redirects to
    redirect_path: str | None = None
    # placement, as set on the page: "in navigation" puts it in the main menu
    in_main_menu: bool = True
    in_account_menu: bool = False
    in_sitemap: bool = True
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
    # the footer column the page is in (a `FooterColumn` value)
    column: str


@dataclass(frozen=True)
class ActionEntry:
    """An account action the user may take, e.g. logging out."""

    # the `manifest.AccountAction` name, e.g. "logout"
    name: str
    label: str
    href: str
    icon: str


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


@dataclass(frozen=True)
class SitemapGroup:
    """A group of pages the sitemap shows apart, under its own label."""

    # "home", "account", "services" or "about"
    key: str
    items: tuple[NavItem, ...]
