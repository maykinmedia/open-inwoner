"""
Pure navigation builders: the rules for what each menu shows. Everything here
takes and returns plain data from ``types``: no request, user, database, CMS
menu or URL resolving.
"""

from collections.abc import Sequence
from dataclasses import replace

from django.utils.translation import gettext_lazy as _

from .constants import (
    ACCOUNT_APPHOOKS,
    CURRENT_FOR_VIEW_NAMES,
    FOOTER_ONLY_APPHOOKS,
    SIDENAV_HIDDEN_VIEW_NAMES,
    TOPICS_PAGE_APPHOOK,
)
from .types import (
    AccountUrls,
    FooterEntry,
    Location,
    NavigationSettings,
    NavItem,
    PageEntry,
    TopicEntry,
)


def is_current_page(page: PageEntry, location: Location) -> bool:
    if location.view_name is None:
        return False

    # a redirect page is current when the user is on its target
    if page.redirect_url_name and page.redirect_url_name == location.view_name:
        return True

    if page.url_name is None:
        return False

    # CMS pages share a catch-all URL name, so the paths must match too
    if page.url_name == location.view_name and page.href == location.path:
        return True

    return location.view_name in CURRENT_FOR_VIEW_NAMES.get(page.url_name, ())


def build_main(
    home: PageEntry, children: Sequence[PageEntry], location: Location
) -> tuple[NavItem, ...]:
    """The main menu: the homepage followed by the pages below it."""
    return tuple(
        _page_item(page, location)
        for page in (home, *_without_footer_only(children))
        if page.apphook not in ACCOUNT_APPHOOKS
    )


def show_sidenav(location: Location, *, is_authenticated: bool) -> bool:
    """Whether the desktop sidenav is shown at all."""
    if not is_authenticated:
        return False
    return location.view_name not in SIDENAV_HIDDEN_VIEW_NAMES


def build_sidenav(main: Sequence[NavItem]) -> tuple[NavItem, ...]:
    """
    The desktop sidenav: the main menu, but nothing when only the homepage
    would be listed, as that alone does not warrant a sidenav.
    """
    return tuple(main) if len(main) > 1 else ()


def has_counters(main: Sequence[NavItem]) -> bool:
    """Whether any main menu item has a counter (e.g. new messages)."""
    return any(item.counter for item in main)


def build_account_links(
    children: Sequence[PageEntry], location: Location
) -> tuple[NavItem, ...]:
    """The links to pages in the account menu (e.g. "Mijn profiel")."""
    return tuple(
        _page_item(page, location)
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
    main: Sequence[NavItem],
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
    for item in _flatten((*main, *account_links, *footer)):
        if item.href == location.path:
            continue
        items.setdefault(item.key, item)
    return tuple(sorted(items.values(), key=lambda item: str(item.label)))


def topics_page_key(children: Sequence[PageEntry]) -> str | None:
    """Key of the main menu item under which the topics are listed, if any."""
    for page in children:
        if page.apphook == TOPICS_PAGE_APPHOOK:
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


def _without_footer_only(pages: Sequence[PageEntry]) -> tuple[PageEntry, ...]:
    return tuple(
        replace(page, children=_without_footer_only(page.children))
        for page in pages
        if page.apphook not in FOOTER_ONLY_APPHOOKS
    )


def _flatten(items: Sequence[NavItem]):
    for item in items:
        yield replace(item, children=())
        yield from _flatten(item.children)


def _page_key(page: PageEntry) -> str:
    return f"page:{page.id}"


def _page_item(page: PageEntry, location: Location) -> NavItem:
    children = tuple(_page_item(child, location) for child in page.children)
    return NavItem(
        key=_page_key(page),
        label=page.title,
        href=page.href,
        icon=page.icon,
        counter=page.counter,
        current=is_current_page(page, location),
        contains_current=any(
            child.current or child.contains_current for child in children
        ),
        children=children,
    )
