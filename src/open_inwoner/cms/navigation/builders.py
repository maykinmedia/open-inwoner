"""
Pure navigation builders: the rules for what each menu shows. Everything here
takes and returns plain data from ``types``: no request, user, database, CMS
menu or URL resolving.
"""

from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace

from .constants import HOME_ICON, TOPICS_PAGE_APPHOOK
from .types import (
    ActionEntry,
    CMSPageEntry,
    FooterEntry,
    Location,
    NavItem,
    SitemapGroup,
    TopicEntry,
)


def is_current_page(
    page: CMSPageEntry,
    location: Location,
    claimed_sections: frozenset[str] = frozenset(),
) -> bool:
    """
    Whether the user is on `page`. `claimed_sections` are the sections with a
    page of their own among the pages the user may see: their views make that
    page current rather than the app's page.
    """
    # we don't know where the user is, so nothing is current (404, unresolved request etc.)
    if location.view_name is None:
        return False

    # in edit or preview mode the page being edited is current: the links point
    # to admin URLs, and a section page's own path isn't one of its section's
    if location.page_id is not None:
        return page.id == location.page_id

    if page.section is not None:
        return page.section == location.route.section

    # a redirect page is current when the user is on its target
    if page.redirect_path is not None:
        return page.redirect_path == location.path

    # every view of an app makes its page current, except for flows and the
    # views of a section with a page of its own
    if page.apphook is not None and page.apphook == location.route.app:
        return (
            not location.route.is_flow
            and location.route.section not in claimed_sections
        )

    # CMS pages share a catch-all URL name, so the paths must match too
    return page.url_name == location.view_name and page.href == location.path


def claimed_sections(pages: Sequence[CMSPageEntry]) -> frozenset[str]:
    """The sections that have a page of their own among `pages`, at any level."""
    sections = set()
    for page in pages:
        if page.section is not None:
            sections.add(page.section)
        sections |= claimed_sections(page.children)
    return frozenset(sections)


def build_main_menu(
    home: CMSPageEntry, children: Sequence[CMSPageEntry], location: Location
) -> tuple[NavItem, ...]:
    """
    The main menu: the homepage followed by the pages below it, those set to be
    in the main menu ("in navigation"). Shown in the mobile menu, and on desktop
    as the sidebar (see `show_desktop_sidebar`). The homepage has a house icon
    unless it has an icon of its own.
    """
    claimed = claimed_sections(children)
    home = replace(home, icon=home.icon or HOME_ICON)
    pages = _main_menu_pages((home, *children))
    return tuple(_page_item(page, location, claimed) for page in pages)


def desktop_sidebar_allowed(location: Location, *, is_authenticated: bool) -> bool:
    """
    Whether the view may show the main menu as the desktop sidebar: only for
    logged-in users, and not on flows (steps a user has to finish).
    """
    return is_authenticated and not location.route.is_flow


def lists_more_than_home(main_menu: Sequence[NavItem], home: CMSPageEntry) -> bool:
    """
    Whether the main menu lists anything besides the homepage: at most the
    homepage warrants neither the desktop sidebar nor the mobile menu.
    """
    home_key = _page_key(home)
    return any(item.key != home_key for item in main_menu)


def has_counters(main_menu: Sequence[NavItem]) -> bool:
    """Whether any main menu item has a counter (e.g. new messages)."""
    return any(item.counter for item in main_menu)


def build_account_links(
    home: CMSPageEntry,
    children: Sequence[CMSPageEntry],
    location: Location,
    *,
    is_authenticated: bool,
) -> tuple[NavItem, ...]:
    """
    The links to pages in the account menu (e.g. "Mijn profiel"): the homepage
    and the pages below it, those set to be in the account menu. The account
    menu is for logged-in users only, whatever the pages' own settings. The
    homepage has a house icon unless it has an icon of its own, as in the main
    menu.
    """
    if not is_authenticated:
        return ()
    claimed = claimed_sections(children)
    home = replace(home, icon=home.icon or HOME_ICON)
    return tuple(
        _page_item(page, location, claimed)
        for page in (home, *children)
        if page.in_account_menu
    )


def build_account_actions(actions: Sequence[ActionEntry]) -> tuple[NavItem, ...]:
    """The items of the account actions, e.g. logging in or out."""
    return tuple(
        NavItem(
            key=f"action:{action.name}",
            label=action.label,
            href=action.href,
            icon=action.icon,
        )
        for action in actions
    )


def build_footer(
    entries: Sequence[FooterEntry], column: str | None = None
) -> tuple[NavItem, ...]:
    """
    The footer links of `column` (or of all columns), in the given order. A page
    listed twice is shown once.
    """
    items: dict[str, NavItem] = {}
    for entry in entries:
        if column is not None and entry.column != column:
            continue
        key = f"page:{entry.page_id}"
        items.setdefault(key, NavItem(key=key, label=entry.title, href=entry.href))
    return tuple(items.values())


def build_sitemap(
    home: CMSPageEntry,
    children: Sequence[CMSPageEntry],
    footer: Sequence[NavItem],
    location: Location,
    *,
    topics_apart: bool = False,
) -> tuple[SitemapGroup, ...]:
    """
    The pages set to be in the sitemap, in groups shown apart: the homepage
    ("home"), the account pages (e.g. "Mijn profiel") with the pages below them
    ("account"), the other pages below the homepage ("services"), and the footer
    pages ("about"). Empty groups are left out.

    A footer page is listed in "about", in footer order and with the pages below
    it, wherever it is in the page tree, unless it is also in the main menu or
    the account menu (e.g. a contact form): then the menu decides its group.

    A page left out makes way for the pages below it: a page set not to be in
    the sitemap, the sitemap itself (which the user is on), and, with
    `topics_apart`, the topics page, as the sitemap lists the topics apart.
    """

    def left_out(page: CMSPageEntry) -> bool:
        return (
            not page.in_sitemap
            or page.href == location.path
            or (topics_apart and page.apphook == TOPICS_PAGE_APPHOOK)
        )

    footer_keys = {item.key for item in footer}

    def about_only(page: CMSPageEntry) -> bool:
        return (
            _page_key(page) in footer_keys
            and not page.in_main_menu
            and not page.in_account_menu
        )

    tree, about_pages = _split_off(children, about_only)
    account = [page for page in tree if page.in_account_menu]
    other = [page for page in tree if not page.in_account_menu]
    groups = [
        SitemapGroup("home", _sitemap_items((home,), left_out)),
        SitemapGroup("account", _sitemap_items(account, left_out)),
        SitemapGroup("services", _sitemap_items(other, left_out)),
    ]
    in_tree = {item.key for group in groups for item in _flatten(group.items)}
    # the footer pages from the page tree, each with the pages below it
    from_tree = {
        _page_key(page): _sitemap_items((page,), left_out) for page in about_pages
    }
    # listed already: in another group, or below a footer page from the tree
    listed = in_tree | {
        child.key
        for items in from_tree.values()
        for item in items
        for child in _flatten(item.children)
    }
    about: list[NavItem] = []
    for item in footer:
        if item.key in from_tree:
            about.extend(from_tree[item.key])
        elif item.key not in listed and item.href != location.path:
            # a footer page outside the homepage's page tree
            about.append(replace(item, children=()))
    groups.append(SitemapGroup("about", tuple(about)))
    return tuple(group for group in groups if group.items)


def _split_off(
    pages: Sequence[CMSPageEntry], split: Callable[[CMSPageEntry], bool]
) -> tuple[list[CMSPageEntry], list[CMSPageEntry]]:
    """
    `pages` without the pages, at any level, for which `split` holds, and those
    pages, each with the pages below it.
    """
    kept: list[CMSPageEntry] = []
    split_off: list[CMSPageEntry] = []
    for page in pages:
        if split(page):
            split_off.append(page)
            continue
        children, below = _split_off(page.children, split)
        kept.append(replace(page, children=tuple(children)))
        split_off.extend(below)
    return kept, split_off


def _sitemap_items(
    pages: Sequence[CMSPageEntry], left_out: Callable[[CMSPageEntry], bool]
) -> tuple[NavItem, ...]:
    items: list[NavItem] = []
    for page in pages:
        children = _sitemap_items(page.children, left_out)
        if left_out(page):
            items.extend(children)
            continue
        items.append(
            NavItem(
                key=_page_key(page),
                label=page.title,
                href=page.href,
                children=children,
            )
        )
    return tuple(items)


def topics_page_key(children: Sequence[CMSPageEntry]) -> str | None:
    """Key of the main menu item under which the topics are listed, if any."""
    for page in children:
        if page.apphook == TOPICS_PAGE_APPHOOK and page.in_main_menu:
            return _page_key(page)
    return None


def topics_page_in_sitemap(pages: Sequence[CMSPageEntry]) -> bool:
    """Whether the topics page is among `pages`, at any level, set to be in the sitemap."""
    for page in pages:
        if page.apphook == TOPICS_PAGE_APPHOOK:
            return page.in_sitemap
        if topics_page_in_sitemap(page.children):
            return True
    return False


def build_topics(
    topics: Sequence[TopicEntry], location: Location
) -> tuple[NavItem, ...]:
    return tuple(
        NavItem(
            key=f"topic:{topic.slug}",
            label=topic.name,
            href=topic.href,
            current=topic.href == location.path,
        )
        for topic in topics
    )


def _main_menu_pages(pages: Sequence[CMSPageEntry]) -> tuple[CMSPageEntry, ...]:
    """
    The pages set to be in the main menu ("in navigation"), at any level. A page
    left out takes the pages below it along.
    """
    return tuple(
        replace(page, children=_main_menu_pages(page.children))
        for page in pages
        if page.in_main_menu
    )


def _flatten(items: Sequence[NavItem]) -> Iterator[NavItem]:
    for item in items:
        yield replace(item, children=())
        yield from _flatten(item.children)


def _page_key(page: CMSPageEntry) -> str:
    return f"page:{page.id}"


def _page_item(
    page: CMSPageEntry, location: Location, claimed: frozenset[str]
) -> NavItem:
    children = tuple(_page_item(child, location, claimed) for child in page.children)
    return NavItem(
        key=_page_key(page),
        label=page.title,
        href=page.href,
        icon=page.icon,
        counter=page.counter,
        current=is_current_page(page, location, claimed),
        contains_current=any(
            child.current or child.contains_current for child in children
        ),
        children=children,
    )
