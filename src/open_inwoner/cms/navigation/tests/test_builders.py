from dataclasses import replace

from django.test import SimpleTestCase

from open_inwoner.cms.navigation.builders import (
    build_account_actions,
    build_account_links,
    build_footer,
    build_main_menu,
    build_sitemap,
    build_topics,
    claimed_sections,
    desktop_sidebar_allowed,
    fills_desktop_sidebar,
    has_counters,
    is_current_page,
    show_topics,
    topics_page_key,
)
from open_inwoner.cms.navigation.types import (
    AccountUrls,
    CMSPageEntry,
    FooterEntry,
    Location,
    NavigationSettings,
    NavItem,
    Route,
    TopicEntry,
)

HOME = CMSPageEntry(id=1, title="Home", href="/", url_name="pages-root")
CASES = CMSPageEntry(
    id=2,
    title="Mijn zaken",
    href="/cases/",
    icon="inventory_2",
    counter=3,
    apphook="CasesApphook",
    url_name="cases:index",
)
BENEFITS = CMSPageEntry(
    id=3,
    title="Mijn uitkeringen",
    href="/uitkeringen/",
    apphook="SSDApphook",
    url_name="ssd:uitkeringen",
)
PROFILE = CMSPageEntry(
    id=4,
    title="Mijn profiel",
    href="/profile/",
    apphook="ProfileApphook",
    url_name="profile:detail",
)
MIJN_VRAGEN = CMSPageEntry(
    id=5,
    title="Mijn vragen",
    href="/mijn-vragen/",
    url_name="pages-details-by-slug",
    redirect_url_name="cases:contactmoment_list",
    section="contactmomenten",
)
ABOUT = CMSPageEntry(
    id=6, title="Over ons", href="/over-ons/", url_name="pages-details-by-slug"
)
SITEMAP = CMSPageEntry(
    id=9,
    title="Sitemap",
    href="/sitemap/",
    apphook="SitemapApphook",
    url_name="sitemap:index",
)

ON_HOME = Location(path="/", view_name="pages-root")
ON_SITEMAP = Location(path="/sitemap/", view_name="sitemap:index")


def _in_cases(path, view_name, section=None):
    return Location(
        path=path, view_name=view_name, route=Route(app="CasesApphook", section=section)
    )


ON_CASES = _in_cases("/cases/", "cases:index")
ON_QUESTION = _in_cases(
    "/cases/contactmomenten/esuite/abc/",
    "cases:contactmoment_detail",
    section="contactmomenten",
)


class IsCurrentPageTests(SimpleTestCase):
    def test_app_page_on_its_own_view(self):
        self.assertTrue(is_current_page(CASES, ON_CASES))

    def test_other_page(self):
        self.assertFalse(is_current_page(BENEFITS, ON_CASES))

    def test_app_page_on_any_view_of_its_app(self):
        location = _in_cases("/cases/zgw/abc/status/", "cases:case_detail")

        self.assertTrue(is_current_page(CASES, location))
        self.assertFalse(is_current_page(MIJN_VRAGEN, location))

    def test_app_page_not_current_on_a_flow_of_its_app(self):
        location = Location(
            path="/profile/register/necessary/",
            view_name="profile:registration_necessary",
            route=Route(app="ProfileApphook", is_flow=True),
        )

        self.assertFalse(is_current_page(PROFILE, location))

    def test_section_page_on_the_views_of_its_section(self):
        on_list = _in_cases(
            "/cases/contactmomenten/",
            "cases:contactmoment_list",
            section="contactmomenten",
        )

        self.assertTrue(is_current_page(MIJN_VRAGEN, on_list))
        self.assertTrue(is_current_page(MIJN_VRAGEN, ON_QUESTION))

    def test_app_page_not_current_on_a_section_with_its_own_page(self):
        self.assertFalse(
            is_current_page(CASES, ON_QUESTION, frozenset({"contactmomenten"}))
        )

    def test_app_page_current_on_a_section_without_its_own_page(self):
        self.assertTrue(is_current_page(CASES, ON_QUESTION))

    def test_redirect_page_outside_a_section_on_its_target(self):
        page = CMSPageEntry(
            id=11,
            title="Zoeken",
            href="/zoeken/",
            url_name="pages-details-by-slug",
            redirect_url_name="search:search",
        )

        self.assertTrue(
            is_current_page(page, Location(path="/search/", view_name="search:search"))
        )
        self.assertFalse(is_current_page(page, ON_CASES))

    def test_cms_page_on_its_path(self):
        location = Location(path="/over-ons/", view_name="pages-details-by-slug")

        self.assertTrue(is_current_page(ABOUT, location))

    def test_cms_page_with_same_url_name_but_other_path(self):
        location = Location(path="/privacy/", view_name="pages-details-by-slug")

        self.assertFalse(is_current_page(ABOUT, location))

    def test_cms_page_in_edit_mode(self):
        # in edit mode the menu links point to the admin URL of each page
        in_edit_mode = replace(ABOUT, href="/admin/cms/placeholder/object/5/edit/6/")
        location = Location(
            path="/over-ons/", view_name="pages-details-by-slug", page_id=6
        )

        self.assertTrue(is_current_page(in_edit_mode, location))
        self.assertFalse(is_current_page(replace(in_edit_mode, id=7), location))

    def test_unresolved_location(self):
        location = Location(path="/cases/", view_name=None)

        self.assertFalse(is_current_page(CASES, location))

    def test_unresolved_page(self):
        page = CMSPageEntry(id=7, title="Kapot", href="/kapot/")
        location = Location(path="/kapot/", view_name="pages-details-by-slug")

        self.assertFalse(is_current_page(page, location))


class ClaimedSectionsTests(SimpleTestCase):
    def test_sections_of_pages_at_any_level(self):
        parent = replace(ABOUT, children=(MIJN_VRAGEN,))

        self.assertEqual(
            claimed_sections([CASES, parent]), frozenset({"contactmomenten"})
        )

    def test_main_menu_marks_section_page_current_instead_of_app_page(self):
        main_menu = build_main_menu(HOME, [CASES, MIJN_VRAGEN], ON_QUESTION)

        self.assertEqual(
            [item.label for item in main_menu if item.current], ["Mijn vragen"]
        )


class BuildMainMenuTests(SimpleTestCase):
    def test_home_followed_by_children(self):
        location = Location(path="/cases/", view_name="cases:index")

        items = build_main_menu(HOME, [CASES, BENEFITS], location)

        self.assertEqual(
            items,
            (
                NavItem(key="page:1", label="Home", href="/"),
                NavItem(
                    key="page:2",
                    label="Mijn zaken",
                    href="/cases/",
                    icon="inventory_2",
                    counter=3,
                    current=True,
                ),
                NavItem(key="page:3", label="Mijn uitkeringen", href="/uitkeringen/"),
            ),
        )

    def test_profile_page_excluded(self):
        items = build_main_menu(HOME, [CASES, PROFILE], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1", "page:2"])

    def test_sitemap_page_excluded(self):
        items = build_main_menu(HOME, [CASES, SITEMAP], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1", "page:2"])

    def test_sitemap_page_excluded_when_its_url_does_not_resolve(self):
        sitemap = replace(SITEMAP, url_name=None)

        items = build_main_menu(HOME, [CASES, sitemap], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1", "page:2"])

    def test_sitemap_page_below_a_page_excluded(self):
        about = replace(ABOUT, children=(SITEMAP,))

        items = build_main_menu(HOME, [about], ON_HOME)

        self.assertEqual(items[1].children, ())

    def test_page_not_in_navigation_excluded(self):
        hidden = replace(BENEFITS, in_main_menu=False)

        items = build_main_menu(HOME, [CASES, hidden], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1", "page:2"])

    def test_page_not_in_navigation_below_a_page_excluded(self):
        about = replace(ABOUT, children=(replace(BENEFITS, in_main_menu=False),))

        items = build_main_menu(HOME, [about], ON_HOME)

        self.assertEqual(items[1].children, ())

    def test_pages_below_a_page_not_in_navigation_excluded(self):
        about = replace(ABOUT, in_main_menu=False, children=(BENEFITS,))

        items = build_main_menu(HOME, [about], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1"])

    def test_home_alone(self):
        items = build_main_menu(HOME, [], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1"])

    def test_pages_below_a_page_become_children(self):
        sub_page = CMSPageEntry(
            id=8, title="Team", href="/over-ons/team/", url_name="pages-details-by-slug"
        )
        about = CMSPageEntry(
            id=6,
            title="Over ons",
            href="/over-ons/",
            url_name="pages-details-by-slug",
            children=(sub_page,),
        )
        location = Location(path="/over-ons/team/", view_name="pages-details-by-slug")

        _home, about_item = build_main_menu(HOME, [about], location)

        self.assertFalse(about_item.current)
        self.assertTrue(about_item.contains_current)
        self.assertEqual(
            about_item.children,
            (
                NavItem(
                    key="page:8",
                    label="Team",
                    href="/over-ons/team/",
                    current=True,
                ),
            ),
        )


class FillsDesktopSidebarTests(SimpleTestCase):
    def test_main_menu_with_pages_below_home(self):
        self.assertTrue(fills_desktop_sidebar(build_main_menu(HOME, [CASES], ON_HOME)))

    def test_home_alone(self):
        self.assertFalse(fills_desktop_sidebar(build_main_menu(HOME, [], ON_HOME)))

    def test_home_with_only_excluded_pages(self):
        self.assertFalse(
            fills_desktop_sidebar(build_main_menu(HOME, [PROFILE], ON_HOME))
        )

    def test_no_main_menu(self):
        self.assertFalse(fills_desktop_sidebar(()))


class TopicsTests(SimpleTestCase):
    SETTINGS = NavigationSettings(
        hide_categories_from_anonymous_users=False, products_published=True
    )

    def test_topics_shown(self):
        self.assertTrue(show_topics(self.SETTINGS, is_authenticated=False))

    def test_topics_hidden_without_products_page(self):
        settings = replace(self.SETTINGS, products_published=False)

        self.assertFalse(show_topics(settings, is_authenticated=True))

    def test_topics_hidden_from_anonymous_users_when_configured(self):
        settings = replace(self.SETTINGS, hide_categories_from_anonymous_users=True)

        self.assertFalse(show_topics(settings, is_authenticated=False))
        self.assertTrue(show_topics(settings, is_authenticated=True))

    def test_build_topics(self):
        topics = [
            TopicEntry(slug="afval", name="Afval", href="/onderwerpen/afval/"),
            TopicEntry(slug="werk", name="Werk", href="/onderwerpen/werk/"),
        ]
        location = Location(
            path="/onderwerpen/werk/", view_name="products:category_detail"
        )

        self.assertEqual(
            build_topics(topics, location),
            (
                NavItem(key="topic:afval", label="Afval", href="/onderwerpen/afval/"),
                NavItem(
                    key="topic:werk",
                    label="Werk",
                    href="/onderwerpen/werk/",
                    current=True,
                ),
            ),
        )

    def test_topics_page_key(self):
        products = CMSPageEntry(
            id=9,
            title="Onderwerpen",
            href="/onderwerpen/",
            apphook="ProductsApphook",
            url_name="products:category_list",
        )

        self.assertEqual(topics_page_key([CASES, products]), "page:9")

    def test_no_topics_page_key_without_products_page(self):
        self.assertIsNone(topics_page_key([CASES]))

    def test_no_topics_page_key_when_products_page_not_in_navigation(self):
        products = CMSPageEntry(
            id=9,
            title="Onderwerpen",
            href="/onderwerpen/",
            apphook="ProductsApphook",
            url_name="products:category_list",
            in_main_menu=False,
        )

        self.assertIsNone(topics_page_key([CASES, products]))


class DesktopSidebarAllowedTests(SimpleTestCase):
    def test_allowed_for_authenticated_user(self):
        self.assertTrue(desktop_sidebar_allowed(ON_HOME, is_authenticated=True))

    def test_not_allowed_for_anonymous_user(self):
        self.assertFalse(desktop_sidebar_allowed(ON_HOME, is_authenticated=False))

    def test_not_allowed_on_flows(self):
        location = Location(
            path="/kvk/branches/", view_name="kvk:branches", route=Route(is_flow=True)
        )

        self.assertFalse(desktop_sidebar_allowed(location, is_authenticated=True))

    def test_allowed_when_location_unresolved(self):
        location = Location(path="/unknown/", view_name=None)

        self.assertTrue(desktop_sidebar_allowed(location, is_authenticated=True))


class AccountTests(SimpleTestCase):
    URLS = AccountUrls(logout="/accounts/logout-confirm/")

    def test_account_links(self):
        location = Location(path="/profile/", view_name="profile:detail")

        self.assertEqual(
            build_account_links([CASES, PROFILE], location, is_authenticated=True),
            (
                NavItem(
                    key="page:4", label="Mijn profiel", href="/profile/", current=True
                ),
            ),
        )

    def test_account_link_not_in_navigation_listed(self):
        profile = replace(PROFILE, in_main_menu=False)

        items = build_account_links([CASES, profile], ON_HOME, is_authenticated=True)

        self.assertEqual([item.key for item in items], ["page:4"])

    def test_no_account_links_for_anonymous_user(self):
        self.assertEqual(
            build_account_links([CASES, PROFILE], ON_HOME, is_authenticated=False), ()
        )

    def test_logout_for_authenticated_user(self):
        actions = build_account_actions(self.URLS, is_authenticated=True)

        self.assertEqual([item.key for item in actions], ["action:logout"])
        self.assertEqual(actions[0].href, "/accounts/logout-confirm/")

    def test_switch_branch_before_logout(self):
        urls = replace(self.URLS, switch_branch="/kvk/")

        actions = build_account_actions(urls, is_authenticated=True)

        self.assertEqual(
            [item.key for item in actions], ["action:switch_branch", "action:logout"]
        )
        self.assertEqual(actions[0].href, "/kvk/")

    def test_no_actions_for_anonymous_user(self):
        self.assertEqual(build_account_actions(self.URLS, is_authenticated=False), ())


class HasCountersTests(SimpleTestCase):
    def test_counter_on_an_item(self):
        self.assertTrue(has_counters(build_main_menu(HOME, [CASES], ON_HOME)))

    def test_no_counters(self):
        self.assertFalse(has_counters(build_main_menu(HOME, [BENEFITS], ON_HOME)))


class BuildFooterTests(SimpleTestCase):
    PRIVACY = FooterEntry(page_id=10, title="Privacy", href="/privacy/")
    MEMBERS = FooterEntry(page_id=11, title="Alleen leden", href="/leden/")

    def test_entries_in_order(self):
        items = build_footer([self.PRIVACY, self.MEMBERS])

        self.assertEqual(
            items,
            (
                NavItem(key="page:10", label="Privacy", href="/privacy/"),
                NavItem(key="page:11", label="Alleen leden", href="/leden/"),
            ),
        )

    def test_page_listed_twice_is_shown_once(self):
        items = build_footer([self.PRIVACY, self.PRIVACY])

        self.assertEqual([item.key for item in items], ["page:10"])


class BuildSitemapTests(SimpleTestCase):
    def test_menus_and_footer_sorted_by_label(self):
        main_menu = build_main_menu(HOME, [CASES, BENEFITS], ON_HOME)
        account = build_account_links([PROFILE], ON_HOME, is_authenticated=True)
        footer = (NavItem(key="page:10", label="Privacy", href="/privacy/"),)

        sitemap = build_sitemap(main_menu, account, footer, ON_SITEMAP)

        self.assertEqual(
            [item.label for item in sitemap],
            ["Home", "Mijn profiel", "Mijn uitkeringen", "Mijn zaken", "Privacy"],
        )

    def test_page_in_menu_and_footer_listed_once(self):
        main_menu = build_main_menu(HOME, [CASES], ON_HOME)
        footer = (NavItem(key="page:2", label="Mijn zaken", href="/cases/"),)

        sitemap = build_sitemap(main_menu, (), footer, ON_SITEMAP)

        self.assertEqual([item.key for item in sitemap], ["page:1", "page:2"])

    def test_current_page_left_out(self):
        footer = (NavItem(key="page:12", label="Sitemap", href="/sitemap/"),)

        sitemap = build_sitemap(
            build_main_menu(HOME, [], ON_HOME), (), footer, ON_SITEMAP
        )

        self.assertEqual([item.key for item in sitemap], ["page:1"])

    def test_pages_below_a_page_listed_flat(self):
        team = CMSPageEntry(id=8, title="Team", href="/over-ons/team/")
        about = CMSPageEntry(
            id=6, title="Over ons", href="/over-ons/", children=(team,)
        )

        sitemap = build_sitemap(
            build_main_menu(HOME, [about], ON_HOME), (), (), ON_SITEMAP
        )

        self.assertEqual([item.label for item in sitemap], ["Home", "Over ons", "Team"])
        self.assertTrue(all(item.children == () for item in sitemap))
