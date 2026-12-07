"""
Pure navigation builders: the rules for what each menu shows. Everything here
takes and returns plain data from ``types``: no request, user, database, CMS
menu or URL resolving.
"""

from collections.abc import Iterator, Sequence
from dataclasses import replace

from django.utils.translation import gettext_lazy as _

from .constants import (
    ACCOUNT_APPHOOKS,
    FOOTER_ONLY_APPHOOKS,
    TOPICS_PAGE_APPHOOK,
)
from .types import (
    AccountUrls,
    CMSPageEntry,
    FooterEntry,
    Location,
    NavigationSettings,
    NavItem,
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

    if page.section is not None:
        return page.section == location.route.section

    # a redirect page is current when the user is on its target
    if page.redirect_url_name is not None:
        return page.redirect_url_name == location.view_name

    # every view of an app makes its page current, except for flows and the
    # views of a section with a page of its own
    if page.apphook is not None and page.apphook == location.route.app:
        return (
            not location.route.is_flow
            and location.route.section not in claimed_sections
        )

    # in edit or preview mode the links point to admin URLs, so match the page
    if location.page_id is not None:
        return page.id == location.page_id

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
    The main menu: the homepage followed by the pages below it that are set to
    be in navigation. Shown in the mobile menu, and on desktop as the sidebar
    (see `show_desktop_sidebar`).
    """
    claimed = claimed_sections(children)
    return tuple(
        _page_item(page, location, claimed)
        for page in (home, *_main_menu_pages(children))
        if page.apphook not in ACCOUNT_APPHOOKS
    )


def desktop_sidebar_allowed(location: Location, *, is_authenticated: bool) -> bool:
    """
    Whether the view may show the main menu as the desktop sidebar: only for
    logged-in users, and not on flows (steps a user has to finish).
    """
    return is_authenticated and not location.route.is_flow


def fills_desktop_sidebar(main_menu: Sequence[NavItem]) -> bool:
    """
    Whether the main menu warrants the desktop sidebar: not when only the
    homepage would be listed.
    """
    return len(main_menu) > 1


def has_counters(main_menu: Sequence[NavItem]) -> bool:
    """Whether any main menu item has a counter (e.g. new messages)."""
    return any(item.counter for item in main_menu)


def build_account_links(
    children: Sequence[CMSPageEntry], location: Location, *, is_authenticated: bool
) -> tuple[NavItem, ...]:
    """
    The links to pages in the account menu (e.g. "Mijn profiel"). The account
    menu is for logged-in users only, whatever the pages' own settings.
    """
    if not is_authenticated:
        return ()
    claimed = claimed_sections(children)
    return tuple(
        _page_item(page, location, claimed)
        for page in children
        if page.apphook in ACCOUNT_APPHOOKS
    )


def build_account_actions(
    urls: AccountUrls, *, is_authenticated: bool
) -> tuple[NavItem, ...]:
    """
    The actions in the account menu: switching branch (when there is a URL for
    it) and logging out.
    """
    if not is_authenticated:
        return ()

    items = []
    if urls.switch_branch:
        items.append(
            NavItem(
                key="action:switch_branch",
                label=_("Wissel van vestiging"),
                href=urls.switch_branch,
                icon="autorenew",
            )
        )
    items.append(
        NavItem(
            key="action:logout", label=_("Uitloggen"), href=urls.logout, icon="logout"
        )
    )
    return tuple(items)


def build_footer(entries: Sequence[FooterEntry]) -> tuple[NavItem, ...]:
    """The footer links, in the given order. A page listed twice is shown once."""
    items: dict[str, NavItem] = {}
    for entry in entries:
        key = f"page:{entry.page_id}"
        items.setdefault(key, NavItem(key=key, label=entry.title, href=entry.href))
    return tuple(items.values())


def build_sitemap(
    main_menu: Sequence[NavItem],
    account_links: Sequence[NavItem],
    footer: Sequence[NavItem],
    location: Location,
) -> tuple[NavItem, ...]:
    """
    Every page in the menus and the footer, as one flat list sorted by label.

    A page in more than one list is listed once, and the page the user is on
    (the sitemap itself) is left out.
    """
    items: dict[str, NavItem] = {}
    for item in _flatten((*main_menu, *account_links, *footer)):
        if item.href == location.path:
            continue
        items.setdefault(item.key, item)
    return tuple(sorted(items.values(), key=lambda item: str(item.label)))


def topics_page_key(children: Sequence[CMSPageEntry]) -> str | None:
    """Key of the main menu item under which the topics are listed, if any."""
    for page in children:
        if page.apphook == TOPICS_PAGE_APPHOOK and page.in_main_menu:
            return _page_key(page)
    return None


def show_topics(settings: NavigationSettings, *, is_authenticated: bool) -> bool:
    if not settings.products_published:
        return False
    return is_authenticated or not settings.hide_categories_from_anonymous_users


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
    The pages set to be in navigation, at any level, without the pages reached
    through the footer only. A page left out takes the pages below it along.
    """
    return tuple(
        replace(page, children=_main_menu_pages(page.children))
        for page in pages
        if page.in_main_menu and page.apphook not in FOOTER_ONLY_APPHOOKS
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
