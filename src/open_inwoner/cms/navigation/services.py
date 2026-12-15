"""
Gathers the navigation inputs for a request and hands them to ``builders``.
Everything with side effects (the request, the user, queries, the CMS
menu, URL resolving, logging) lives here.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from typing import Any, Self, cast
from urllib.parse import urlparse

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ImproperlyConfigured
from django.db.models import Q
from django.http import HttpRequest
from django.template import Context
from django.urls import NoReverseMatch, Resolver404, resolve, reverse
from django.utils.functional import cached_property
from django.utils.translation import get_language

import structlog
from cms.models import Page, PageContent
from djangocms_versioning.constants import DRAFT, PUBLISHED
from menus.base import NavigationNode
from menus.menu_pool import MenuRenderer, menu_pool

from open_inwoner.accounts.models import User
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.extensions.services import (
    get_common_extension,
    may_access,
    user_access_level,
)
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.pdc.models import Category

from . import builders
from .conditions import UserConditions
from .constants import CMS_RENDER_VIEW_NAMES, HOME_REVERSE_ID
from .manifest import (
    ACCOUNT_ACTIONS,
    classify,
    find_section,
    qualified_url_name,
    required_for,
    user_conditions_for,
)
from .requirements import Requirements
from .types import (
    ActionEntry,
    CMSPageEntry,
    FooterEntry,
    Location,
    NavItem,
    SitemapGroup,
    TopicEntry,
)

__all__ = ["CONTEXT_NAME", "RequestNavigation", "section_href"]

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
        self.requirements = Requirements()
        self.conditions = UserConditions(request)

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
    def _cms_page_tree(self) -> tuple[CMSPageEntry, list[CMSPageEntry]] | None:
        try:
            return _collect_cms_page_tree(
                self.request, self.requirements, self.conditions
            )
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
    def show_main_menu(self) -> bool:
        """Whether the main menu is shown at all: not on flows, on any layout."""
        return not self.location.is_flow

    @cached_property
    def show_desktop_sidebar(self) -> bool:
        """
        Whether the main menu is shown as the desktop sidebar. The view is
        checked first, so views that never show it don't build the menu.
        """
        if not builders.desktop_sidebar_allowed(
            self.location, is_authenticated=self.is_authenticated
        ):
            return False
        if self._cms_page_tree is None:
            return False
        home, _children = self._cms_page_tree
        return builders.lists_more_than_home(self.main_menu, home)

    @cached_property
    def has_mobile_menu(self) -> bool:
        """
        Whether the mobile menu (and its button) is shown: not on flows, and
        only with pages besides the homepage, or topics, to offer.
        """
        if not self.show_main_menu:
            return False
        if self.topics:
            return True
        if self._cms_page_tree is None:
            return False
        home, _children = self._cms_page_tree
        return builders.lists_more_than_home(self.main_menu, home)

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
        """The account actions for the user, e.g. logging in or out."""
        return builders.build_account_actions(
            _collect_account_actions(
                self.request.user, self.requirements, self.conditions
            )
        )

    @cached_property
    def _footer_entries(self) -> list[FooterEntry]:
        return _collect_footer_entries(
            self.request.user, self.requirements, self.conditions
        )

    @cached_property
    def footer(self) -> tuple[NavItem, ...]:
        """The footer links of all columns."""
        return builders.build_footer(self._footer_entries)

    def footer_column(self, column: str) -> tuple[NavItem, ...]:
        """The footer links of one column (a `FooterColumn` value)."""
        return builders.build_footer(self._footer_entries, column)

    @cached_property
    def sitemap(self) -> tuple[SitemapGroup, ...]:
        """The sitemap's groups of pages, see `builders.build_sitemap`."""
        if self._cms_page_tree is None:
            return ()
        home, children = self._cms_page_tree
        return builders.build_sitemap(
            home,
            children,
            self.footer,
            self.location,
            # the sitemap template lists the topics apart, under their own link
            topics_apart=self.sitemap_lists_topics,
        )

    @cached_property
    def sitemap_lists_topics(self) -> bool:
        """
        Whether the sitemap lists the topics (apart from the pages, see
        `sitemap`): there are topics for the user, and the topics page is set to
        be in the sitemap.
        """
        if not self.topics or self._cms_page_tree is None:
            return False
        _home, children = self._cms_page_tree
        return builders.topics_page_in_sitemap(children)

    @cached_property
    def topics(self) -> tuple[NavItem, ...]:
        if not self.requirements.met("products_published"):
            return ()
        if not self.is_authenticated and (
            SiteConfiguration.get_solo().hide_categories_from_anonymous_users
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
    request: HttpRequest, requirements: Requirements, conditions: UserConditions
) -> tuple[CMSPageEntry, list[CMSPageEntry]]:
    """
    The homepage and the pages below it that the user may see: a partial CMS
    page tree, read from the CMS menu.

    Left out are the pages outside the homepage's subtree, the pages
    ``MenuModifier`` hides for the user (it also sets the counters), the pages
    without content for the user in the current language, and the pages not
    listed for the user (see `_is_listed`). Pages that are not set to be in
    navigation stay in (with ``in_main_menu=False``): they can still be in
    another menu, such as the account menu.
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
    child_nodes = _home_children(home_node, nodes)
    # flatten the list to avoid recursion
    for child_node in child_nodes:
        child_node.parent = None

    # `nodes` holds every node of the tree, so one query per lookup covers all
    page_ids = [node.id for node in nodes]
    sections, condition_off = _page_options()
    pages = _PageData(
        apphooks=_apphooks_by_page_id(),
        icons=_menu_icons(page_ids),
        visible=_visible_page_ids(page_ids, request),
        account_menu=_placed_page_ids(request, in_account_menu=True),
        not_in_sitemap=_placed_page_ids(request, in_sitemap=False),
        sections=sections,
        condition_off=condition_off,
    )
    return (
        # the homepage is itself, whatever its section
        cast(CMSPageEntry, _page_entry(home_node, replace(pages, sections={}))),
        _page_entries(child_nodes, menu_renderer, pages, requirements, conditions),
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
    # the ids of the pages set to be in the account menu
    account_menu: frozenset[int]
    # the ids of the pages set not to be in the sitemap
    not_in_sitemap: frozenset[int]
    # the section of every page that stands for one, by page id
    sections: dict[int, str]
    # the ids of the pages listed whatever their user condition
    condition_off: frozenset[int]


def _home_children(
    home_node: NavigationNode, nodes: list[NavigationNode]
) -> list[NavigationNode]:
    """
    The nodes of the pages directly below the homepage. When the site's root
    page is not in the navigation, the CMS detaches them from it (they become
    top-level nodes), so they are then found by their page instead.
    """
    if home_node.children:
        return home_node.children
    child_ids = set(
        Page.objects.filter(parent_id=home_node.id).values_list("pk", flat=True)
    )
    return [node for node in nodes if node.id in child_ids]


def _placed_page_ids(request: HttpRequest, **placement: bool) -> frozenset[int]:
    """
    The pages whose placement (`PagePlacement` fields) matches in their content
    for the current language: the published content, or (for staff, e.g. in
    edit mode) the draft.
    """
    states = [PUBLISHED, DRAFT] if request.user.is_staff else [PUBLISHED]
    return frozenset(
        PageContent._original_manager.filter(
            language=get_language(),
            versions__state__in=states,
            **{f"pageplacement__{field}": value for field, value in placement.items()},
        ).values_list("page_id", flat=True)
    )


def _page_options() -> tuple[dict[int, str], frozenset[int]]:
    """
    The section of every page that stands for one, keyed by page id, and the ids
    of the pages whose user condition is switched off.
    """
    options = CommonExtension.objects.filter(
        ~Q(section="") | Q(user_specific_visibility_condition=False)
    ).values_list("extended_object_id", "section", "user_specific_visibility_condition")
    sections = {page_id: section for page_id, section, _on in options if section}
    condition_off = frozenset(page_id for page_id, _section, on in options if not on)
    return sections, condition_off


def _is_listed(
    apphook: str | None,
    section: str | None,
    *,
    condition_on: bool,
    requirements: Requirements,
    conditions: UserConditions,
) -> bool:
    """
    Whether a page with `apphook` (class name), or standing for `section`, is
    listed for the user: the requirements of its app and section are met, and
    (unless switched off for the page) so are their user conditions.
    """
    if not requirements.all_met(required_for(apphook, section)):
        return False
    return not condition_on or conditions.all_met(user_conditions_for(apphook, section))


def section_href(name: str) -> str | None:
    """
    Where a page standing for the section `name` leads: the section's entry
    view, or None if it has none (e.g. its app has no published page).
    """
    if (section := find_section(name)) is None:
        return None
    try:
        return reverse(section.route)
    except NoReverseMatch:
        return None


def _apphooks_by_page_id() -> dict[int, str]:
    """The apphook of every page that has one, keyed by page id."""
    pages = (
        Page.objects.exclude(application_urls__isnull=True)
        .exclude(application_urls="")
        .values_list("pk", "application_urls")
    )
    return {page_id: apphook for page_id, apphook in pages}


def _page_entries(
    nodes: list[NavigationNode],
    menu_renderer: MenuRenderer,
    pages: _PageData,
    requirements: Requirements,
    conditions: UserConditions,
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
        entry = _page_entry(node, pages)
        if entry is None:
            continue
        if not _is_listed(
            entry.apphook,
            entry.section,
            condition_on=entry.id not in pages.condition_off,
            requirements=requirements,
            conditions=conditions,
        ):
            continue
        children = _page_entries(
            node.children, menu_renderer, pages, requirements, conditions
        )
        entries.append(replace(entry, children=tuple(children)))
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


def _collect_footer_entries(
    user: User | AnonymousUser,
    requirements: Requirements,
    conditions: UserConditions,
) -> list[FooterEntry]:
    """
    The pages whose published content in the current language is set to be in
    a footer column, in page-tree order. Left out are pages the user may not
    open, and pages not listed for the user (see `_is_listed`), e.g. the contact
    form while contact registration is disabled.
    """
    contents = (
        PageContent._original_manager.filter(
            language=get_language(), versions__state=PUBLISHED
        )
        .exclude(pageplacement__footer_column="")
        .exclude(pageplacement__isnull=True)
        .select_related("page__commonextension", "pageplacement")
        .order_by("page__path")
    )

    entries = []
    for content in contents:
        page = content.page
        extension = get_common_extension(page)
        if not may_access(extension, user):
            continue
        section = extension.section if extension else ""
        if not _is_listed(
            page.application_urls,
            section or None,
            condition_on=(
                extension is None or extension.user_specific_visibility_condition
            ),
            requirements=requirements,
            conditions=conditions,
        ):
            continue
        href = section_href(section) if section else page.get_absolute_url()
        if href is None:
            continue
        entries.append(
            FooterEntry(
                page_id=page.pk,
                title=content.title,
                href=href,
                column=content.pageplacement.footer_column,
            )
        )
    return entries


def _collect_account_actions(
    user: User | AnonymousUser,
    requirements: Requirements,
    conditions: UserConditions,
) -> list[ActionEntry]:
    """
    The account actions (`manifest.ACCOUNT_ACTIONS`) for the user: those at or
    below their access level, whose requirement and user condition are met.
    """
    level = user_access_level(user)
    entries = []
    for action in ACCOUNT_ACTIONS:
        if level < action.access_level:
            continue
        if action.anonymous_only and user.is_authenticated:
            continue
        if action.requires and not requirements.met(action.requires):
            continue
        if action.user_condition and not conditions.met(action.user_condition):
            continue
        entries.append(
            ActionEntry(
                name=action.name,
                label=str(action.label),
                href=reverse(action.route),
                icon=action.icon,
            )
        )
    return entries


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


def _page_entry(node: NavigationNode, pages: _PageData) -> CMSPageEntry | None:
    """The entry of the page of `node`; None for a section page that leads nowhere."""
    section = pages.sections.get(node.id)
    if section is None:
        href = node.get_absolute_url()
    elif (href := section_href(section)) is None:
        return None
    return CMSPageEntry(
        id=node.id,
        title=node.get_menu_title(),
        href=href,
        icon=pages.icons.get(node.id),
        counter=_extract_counter(node),
        apphook=pages.apphooks.get(node.id),
        url_name=_resolve_url_name(href),
        section=section,
        redirect_path=_site_path(node.attr.get("redirect_url")),
        # "in navigation" of the content the menu shows
        in_main_menu=node.visible,
        in_account_menu=node.id in pages.account_menu,
        in_sitemap=node.id not in pages.not_in_sitemap,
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


def _site_path(url: str | None) -> str | None:
    """The path of `url` if it leads to a page of this site, else None."""
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.netloc or not parsed.path.startswith("/"):
        return None
    return parsed.path


def _resolve_url_name(url: str) -> str | None:
    try:
        return qualified_url_name(resolve(url))
    except Resolver404:
        logger.debug("Could not resolve menu URL", url=url)
        return None
