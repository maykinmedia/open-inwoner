"""
Gathers the navigation inputs for a request and hands them to ``builders``.
Everything with side effects (the request, the user, queries, the CMS
menu, URL resolving, logging) lives here.
"""

from typing import cast

from django.core.exceptions import ImproperlyConfigured, ObjectDoesNotExist
from django.http import HttpRequest
from django.urls import Resolver404, ResolverMatch, resolve, reverse
from django.utils.functional import cached_property
from django.utils.translation import get_language

import structlog
from cms.models import Page, PageContent
from djangocms_versioning.constants import DRAFT, PUBLISHED
from menus.base import NavigationNode
from menus.menu_pool import menu_pool

from open_inwoner.accounts.eherkenning_session import EHerkenningSessionContext
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.extensions.services import page_hidden_for_user
from open_inwoner.cms.footer.utils import get_footer_cms_pages
from open_inwoner.cms.utils.page_display import products_page_is_published
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.openklant.models import KlantenSysteemConfig
from open_inwoner.pdc.models import Category

from . import builders
from .constants import HOME_REVERSE_ID
from .types import (
    AccountUrls,
    FooterEntry,
    Location,
    NavigationSettings,
    NavItem,
    PageEntry,
    TopicEntry,
)

logger = structlog.stdlib.get_logger(__name__)


class RequestNavigation:
    """
    The navigation for one request.

    Each list is built on first use and then kept, so a request that never
    renders a menu (e.g. the admin) does not pay for it, and one that renders it
    twice does not pay twice.
    """

    def __init__(self, request: HttpRequest):
        self.request = request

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
        match = getattr(self.request, "resolver_match", None)
        return Location(
            path=self.request.path,
            view_name=_qualified_url_name(match) if match else None,
        )

    @cached_property
    def show_sidenav(self) -> bool:
        return builders.show_sidenav(
            self.location, is_authenticated=self.is_authenticated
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
    def _main_pages(self) -> tuple[PageEntry, list[PageEntry]] | None:
        try:
            return collect_main_pages(self.request)
        except Exception:
            logger.exception("Error loading main menu")
            return None

    @cached_property
    def main(self) -> tuple[NavItem, ...]:
        if self._main_pages is None:
            return ()
        home, children = self._main_pages
        return builders.build_main(home, children, self.location)

    @cached_property
    def sidenav(self) -> tuple[NavItem, ...]:
        """The main menu where the desktop sidenav is shown, else nothing."""
        if not self.show_sidenav:
            return ()
        return builders.build_sidenav(self.main)

    @cached_property
    def has_counters(self) -> bool:
        return builders.has_counters(self.main)

    @cached_property
    def account_links(self) -> tuple[NavItem, ...]:
        if self._main_pages is None:
            return ()
        _home, children = self._main_pages
        return builders.build_account_links(children, self.location)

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
        return builders.build_footer(collect_footer_entries(self.request.user))

    @cached_property
    def sitemap(self) -> tuple[NavItem, ...]:
        return builders.build_sitemap(
            self.main, self.account_links, self.footer, self.location
        )

    @cached_property
    def topics(self) -> tuple[NavItem, ...]:
        if not builders.show_topics(
            self.settings, is_authenticated=self.is_authenticated
        ):
            return ()
        return builders.build_topics(collect_topics(self.request.user), self.location)

    @cached_property
    def topics_key(self) -> str | None:
        """Key of the main menu item under which the topics are listed."""
        if self._main_pages is None:
            return None
        _home, children = self._main_pages
        return builders.topics_page_key(children)


def collect_main_pages(request: HttpRequest) -> tuple[PageEntry, list[PageEntry]]:
    """
    The homepage and the pages below it that the user may see.

    Reads the CMS menu (so ``MenuModifier`` applies its access rules and
    counters), then drops pages without content for the user in the current
    language.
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

    apphooks = _apphooks_by_page_id()
    return (
        _page_entry(home_node, apphooks),
        _page_entries(child_nodes, menu_renderer, request, apphooks),
    )


def _apphooks_by_page_id() -> dict[int, str]:
    """The apphook of every page that has one, keyed by page id."""
    return dict(
        Page.objects.exclude(application_urls__isnull=True)
        .exclude(application_urls="")
        .values_list("pk", "application_urls")
    )


def _page_entries(
    nodes, menu_renderer, request: HttpRequest, apphooks: dict[int, str]
) -> list[PageEntry]:
    # the same steps as the `show_menu` tag per level, so `MenuModifier` hides
    # pages and sets counters on every level
    if not nodes:
        return []
    nodes = menu_renderer.apply_modifiers(
        nodes, namespace=None, root_id=HOME_REVERSE_ID, post_cut=True
    )
    return [
        _page_entry(
            node,
            apphooks,
            children=_page_entries(node.children, menu_renderer, request, apphooks),
        )
        for node in nodes
        if is_visible_to_user(node.id, request)
    ]


def collect_topics(user) -> list[TopicEntry]:
    """The root product categories the user may see."""
    return [
        TopicEntry(
            slug=category.slug,
            name=category.name,
            href=reverse("products:category_detail", kwargs={"slug": category.slug}),
        )
        for category in Category.get_root_nodes().published().visible_for_user(user)
    ]


def collect_footer_entries(user) -> list[FooterEntry]:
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
        if page_hidden_for_user(_get_extension(page), user):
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


def _get_extension(page: Page) -> CommonExtension | None:
    try:
        return page.commonextension
    except ObjectDoesNotExist:
        return None


def is_visible_to_user(page_id: int, request: HttpRequest) -> bool:
    """
    Whether the page has published content in the current language, or (for
    staff, e.g. browsing in edit mode) draft content.
    """
    language = get_language()
    states = [PUBLISHED, DRAFT] if request.user.is_staff else [PUBLISHED]

    visible = PageContent._original_manager.filter(
        page_id=page_id, language=language, versions__state__in=states
    ).exists()
    if not visible:
        logger.debug(
            "Skipping menu node without content for user",
            page_id=page_id,
            language=language,
        )
    return visible


def extract_icon(page_id: int) -> str | None:
    try:
        extension = CommonExtension.objects.get(extended_object_id=page_id)
    except CommonExtension.DoesNotExist:
        return None
    return extension.menu_icon or None


def _page_entry(
    node: NavigationNode,
    apphooks: dict[int, str],
    children: list[PageEntry] | None = None,
) -> PageEntry:
    href = node.get_absolute_url()
    redirect_url = node.attr.get("redirect_url")
    return PageEntry(
        id=node.id,
        title=node.get_menu_title(),
        href=href,
        icon=extract_icon(node.id),
        counter=_extract_counter(node),
        apphook=apphooks.get(node.id),
        url_name=_resolve_url_name(href),
        redirect_url_name=_resolve_url_name(redirect_url) if redirect_url else None,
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


def _resolve_url_name(url: str) -> str | None:
    try:
        return _qualified_url_name(resolve(url))
    except Resolver404:
        logger.debug("Could not resolve menu URL", url=url)
        return None


def _qualified_url_name(match: ResolverMatch) -> str:
    """The URL name including its namespaces, e.g. "cases:index"."""
    if match.namespaces:
        return f"{':'.join(match.namespaces)}:{match.url_name}"
    return cast(str, match.url_name)
