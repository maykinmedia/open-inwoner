"""
Gathers the navigation inputs for a request and hands them to ``builders``.
Everything with side effects (the request, the user, queries, the CMS
menu, URL resolving, logging) lives here.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any, Self

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest
from django.template import Context
from django.urls import Resolver404, resolve, reverse
from django.utils.functional import cached_property
from django.utils.translation import get_language

import structlog
from cms.models import Page, PageContent
from djangocms_versioning.constants import DRAFT, PUBLISHED
from menus.base import NavigationNode
from menus.menu_pool import MenuRenderer, menu_pool

from open_inwoner.accounts.eherkenning_session import EHerkenningSessionContext
from open_inwoner.accounts.models import User
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.extensions.services import get_common_extension, may_access
from open_inwoner.cms.footer.utils import get_footer_cms_pages
from open_inwoner.cms.utils.page_display import products_page_is_published
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.openklant.models import KlantenSysteemConfig
from open_inwoner.pdc.models import Category

from . import builders
from .constants import CMS_RENDER_VIEW_NAMES, HOME_REVERSE_ID
from .manifest import classify, qualified_url_name
from .types import (
    AccountUrls,
    CMSPageEntry,
    FooterEntry,
    Location,
    NavigationSettings,
    NavItem,
    TopicEntry,
)

__all__ = ["CONTEXT_NAME", "RequestNavigation"]

logger = structlog.stdlib.get_logger(__name__)

# Template context variable holding the `RequestNavigation` of the request
CONTEXT_NAME = "site_navigation"


class RequestNavigation:
    """
    The navigation for one request.

    Each list is built on first use and then kept, so a request that never
    renders a menu (e.g. the admin) does not pay for it, and one that renders it
    twice does not pay twice.
    """

    def __init__(self, request: HttpRequest):
        self.request = request

    @classmethod
    def from_context(cls, context: Context | Mapping[str, Any]) -> Self:
        """
        The navigation of the request being rendered: the one the
        ``site_navigation`` context processor added, or a new one when the
        context did not go through the context processors (e.g. a plugin
        rendered on its own).

        Raises ``TypeError`` if the context holds something else under that
        name, e.g. because a view or template set a variable of the same name.
        """
        navigation = context.get(CONTEXT_NAME)
        if navigation is None:
            return cls(context["request"])
        if not isinstance(navigation, cls):
            raise TypeError(
                f"'{CONTEXT_NAME}' in the template context is a "
                f"{type(navigation).__name__}, expected {cls.__name__}; a view or "
                "template may be overriding the context processor"
            )
        return navigation

    @cached_property
    def is_authenticated(self) -> bool:
        return self.request.user.is_authenticated

    @cached_property
    def can_switch_branch(self) -> bool:
        """Whether the user is an eHerkenning user not restricted to one branch."""
        user = self.request.user
        return (
            user.is_authenticated
            and user.is_eherkenning_user
            and not EHerkenningSessionContext(self.request).is_branch_restricted()
        )

    @cached_property
    def location(self) -> Location:
        path = self.request.path
        match = getattr(self.request, "resolver_match", None)
        view_name = qualified_url_name(match) if match else None
        page_id = None
        if view_name in CMS_RENDER_VIEW_NAMES and (
            page := getattr(self.request, "current_page", None)
        ):
            path, view_name = _page_location(page)
            page_id = page.pk
        route = classify(view_name)
        return Location(
            path=path,
            page_id=page_id,
            view_name=view_name,
            app=route.app,
            section=route.section,
            is_flow=route.is_flow,
        )

    @cached_property
    def settings(self) -> NavigationSettings:
        config = SiteConfiguration.get_solo()
        return NavigationSettings(
            hide_categories_from_anonymous_users=(
                config.hide_categories_from_anonymous_users
            ),
            products_published=products_page_is_published(),
        )

    @cached_property
    def _cms_page_tree(self) -> tuple[CMSPageEntry, list[CMSPageEntry]] | None:
        try:
            return _collect_cms_page_tree(self.request)
        except Exception:
            logger.exception("Error loading the CMS page tree")
            return None

    @cached_property
    def main_menu(self) -> tuple[NavItem, ...]:
        """The main menu, whatever the layout: mobile menu or desktop sidebar."""
        if self._cms_page_tree is None:
            return ()
        home, children = self._cms_page_tree
        return builders.build_main_menu(home, children, self.location)

    @cached_property
    def show_desktop_sidebar(self) -> bool:
        """
        Whether the main menu is shown as the desktop sidebar. The view is
        checked first, so views that never show it don't build the menu.
        """
        return builders.desktop_sidebar_allowed(
            self.location, is_authenticated=self.is_authenticated
        ) and builders.fills_desktop_sidebar(self.main_menu)

    @cached_property
    def has_counters(self) -> bool:
        return builders.has_counters(self.main_menu)

    @cached_property
    def account_links(self) -> tuple[NavItem, ...]:
        if self._cms_page_tree is None:
            return ()
        _home, children = self._cms_page_tree
        return builders.build_account_links(
            children, self.location, is_authenticated=self.is_authenticated
        )

    @cached_property
    def account_actions(self) -> tuple[NavItem, ...]:
        urls = AccountUrls(
            logout=reverse("logout_confirm"),
            switch_branch=(reverse("kvk:branches") if self.can_switch_branch else None),
        )
        return builders.build_account_actions(
            urls, is_authenticated=self.is_authenticated
        )

    @cached_property
    def footer(self) -> tuple[NavItem, ...]:
        return builders.build_footer(_collect_footer_entries(self.request.user))

    @cached_property
    def sitemap(self) -> tuple[NavItem, ...]:
        return builders.build_sitemap(
            self.main_menu, self.account_links, self.footer, self.location
        )

    @cached_property
    def topics(self) -> tuple[NavItem, ...]:
        if not builders.show_topics(
            self.settings, is_authenticated=self.is_authenticated
        ):
            return ()
        return builders.build_topics(_collect_topics(self.request.user), self.location)

    @cached_property
    def topics_key(self) -> str | None:
        """Key of the main menu item under which the topics are listed."""
        if self._cms_page_tree is None:
            return None
        _home, children = self._cms_page_tree
        return builders.topics_page_key(children)


def _collect_cms_page_tree(
    request: HttpRequest,
) -> tuple[CMSPageEntry, list[CMSPageEntry]]:
    """
    The homepage and the pages below it that the user may see: a partial CMS
    page tree, read from the CMS menu.

    Left out are the pages outside the homepage's subtree, the pages
    ``MenuModifier`` hides for the user (it also sets the counters), and the
    pages without content for the user in the current language. Pages that are
    not set to be in navigation stay in (with ``in_main_menu=False``): they can
    still be in another menu, such as the account menu.
    """
    # NOTE: this follows the basic processing steps of the ShowMenuBelowId class
    # in menus
    menu_renderer = menu_pool.get_renderer(request)
    nodes = menu_renderer.get_nodes(namespace=None, root_id=HOME_REVERSE_ID)

    if not (
        id_nodes := menu_pool.get_nodes_by_attribute(
            nodes, "reverse_id", HOME_REVERSE_ID
        )
    ):
        raise ImproperlyConfigured(
            "You must define a root CMS page with reverse_id='home' to show the "
            "side navigation menu"
        )

    home_node = id_nodes[0]
    child_nodes = home_node.children
    # flatten the list to avoid recursion
    for child_node in child_nodes:
        child_node.parent = None

    # `nodes` holds every node of the tree, so one query per lookup covers all
    page_ids = [node.id for node in nodes]
    pages = _PageData(
        apphooks=_apphooks_by_page_id(),
        icons=_menu_icons(page_ids),
        visible=_visible_page_ids(page_ids, request),
    )
    return (
        _page_entry(home_node, pages),
        _page_entries(child_nodes, menu_renderer, pages),
    )


@dataclass(frozen=True)
class _PageData:
    """What the CMS menu nodes lack about pages, looked up for all at once."""

    # the apphook of every page that has one, by page id
    apphooks: dict[int, str]
    # the menu icon of every page that has one, by page id
    icons: dict[int, str]
    # the ids of the pages with content the user may see (see `_visible_page_ids`)
    visible: frozenset[int]


def _apphooks_by_page_id() -> dict[int, str]:
    """The apphook of every page that has one, keyed by page id."""
    pages = (
        Page.objects.exclude(application_urls__isnull=True)
        .exclude(application_urls="")
        .values_list("pk", "application_urls")
    )
    return {page_id: apphook for page_id, apphook in pages}


def _page_entries(
    nodes: list[NavigationNode], menu_renderer: MenuRenderer, pages: _PageData
) -> list[CMSPageEntry]:
    # the same steps as the `show_menu` tag per level, so `MenuModifier` hides
    # pages and sets counters on every level
    if not nodes:
        return []
    nodes = menu_renderer.apply_modifiers(
        nodes, namespace=None, root_id=HOME_REVERSE_ID, post_cut=True
    )
    entries = []
    for node in nodes:
        if node.id not in pages.visible:
            logger.debug("Skipping menu node without content for user", page_id=node.id)
            continue
        children = _page_entries(node.children, menu_renderer, pages)
        entries.append(_page_entry(node, pages, children=children))
    return entries


def _collect_topics(user: User | AnonymousUser) -> list[TopicEntry]:
    """The root product categories the user may see."""
    return [
        TopicEntry(
            slug=category.slug,
            name=category.name,
            href=reverse("products:category_detail", kwargs={"slug": category.slug}),
        )
        for category in Category.get_root_nodes().published().visible_for_user(user)
    ]


def _collect_footer_entries(user: User | AnonymousUser) -> list[FooterEntry]:
    """
    The footer pages (Algemene configuratie > CMS pages, then the sitemap page),
    preceded by the contact form page when contact registration is enabled.
    Pages without published content in the current language are left out, and
    so are pages the user may not see (the same check as the main menu).
    """
    pages = get_footer_cms_pages()
    if KlantenSysteemConfig.get_solo().contact_registration_enabled:
        if contact_form_page := _get_contact_form_page():
            pages.insert(0, contact_form_page)

    language = get_language()
    entries = []
    for page in pages:
        if not may_access(get_common_extension(page), user):
            continue
        content = PageContent._original_manager.filter(
            page=page, language=language, versions__state=PUBLISHED
        ).first()
        if content is None:
            continue
        entries.append(
            FooterEntry(
                page_id=page.pk,
                title=content.title,
                href=page.get_absolute_url(),
            )
        )
    return entries


def _get_contact_form_page() -> Page | None:
    page_ids = PageContent._original_manager.filter(
        template="cms/contactform/form_outer.html",
        versions__state=PUBLISHED,
    ).values_list("page_id", flat=True)
    return Page.objects.filter(id__in=page_ids).first()


def _visible_page_ids(
    page_ids: Collection[int], request: HttpRequest
) -> frozenset[int]:
    """
    The ids among `page_ids` of the pages with published content in the current
    language, or (for staff, e.g. browsing in edit mode) draft content.
    """
    states = [PUBLISHED, DRAFT] if request.user.is_staff else [PUBLISHED]
    return frozenset(
        PageContent._original_manager.filter(
            page_id__in=page_ids, language=get_language(), versions__state__in=states
        ).values_list("page_id", flat=True)
    )


def _menu_icons(page_ids: Collection[int]) -> dict[int, str]:
    """The menu icon of every page among `page_ids` that has one, by page id."""
    extensions = (
        CommonExtension.objects.filter(extended_object_id__in=page_ids)
        .exclude(menu_icon="")
        .values_list("extended_object_id", "menu_icon")
    )
    return {page_id: icon for page_id, icon in extensions}


def _page_entry(
    node: NavigationNode,
    pages: _PageData,
    children: list[CMSPageEntry] | None = None,
) -> CMSPageEntry:
    href = node.get_absolute_url()
    redirect_url = node.attr.get("redirect_url")
    redirect_url_name = _resolve_url_name(redirect_url) if redirect_url else None
    return CMSPageEntry(
        id=node.id,
        title=node.get_menu_title(),
        href=href,
        icon=pages.icons.get(node.id),
        # "in navigation" of the content the menu shows
        in_main_menu=node.visible,
        counter=_extract_counter(node),
        apphook=pages.apphooks.get(node.id),
        url_name=_resolve_url_name(href),
        redirect_url_name=redirect_url_name,
        section=classify(redirect_url_name).section if redirect_url_name else None,
        children=tuple(children or ()),
    )


def _extract_counter(node: NavigationNode) -> int | None:
    # set by MenuModifier from the page's menu_indicator
    indicator = getattr(node, "indicator", None)
    if not indicator or str(indicator) == "0":
        return None
    try:
        return int(indicator)
    except (ValueError, TypeError):
        logger.warning(
            "Got a menu indicator value that cannot be coerced to int",
            indicator=indicator,
        )
        return None


def _page_location(page: Page) -> tuple[str, str | None]:
    """
    The path and view name of `page`, for a CMS toolbar view rendering it (see
    `CMS_RENDER_VIEW_NAMES`), so the menus show as on the page itself.
    """
    path = page.get_absolute_url()
    try:
        match = resolve(path)
    except Resolver404:
        return path, None
    return path, qualified_url_name(match)


def _resolve_url_name(url: str) -> str | None:
    try:
        return qualified_url_name(resolve(url))
    except Resolver404:
        logger.debug("Could not resolve menu URL", url=url)
        return None
