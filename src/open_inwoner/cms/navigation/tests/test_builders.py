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
    has_counters,
    is_current_page,
    lists_more_than_home,
    topics_page_in_sitemap,
    topics_page_key,
)
from open_inwoner.cms.navigation.types import (
    ActionEntry,
    CMSPageEntry,
    FooterEntry,
    Location,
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
    in_main_menu=False,
    in_account_menu=True,
)
MIJN_VRAGEN = CMSPageEntry(
    id=5,
    title="Mijn vragen",
    # a section page leads to its section
    href="/cases/contactmomenten/",
    url_name="cases:contactmoment_list",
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
    in_main_menu=False,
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

    def test_redirect_page_on_its_target(self):
        page = CMSPageEntry(
            id=11,
            title="Zoeken",
            href="/zoeken/",
            url_name="pages-details-by-slug",
            redirect_path="/search/",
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

    def test_section_page_in_edit_mode(self):
        # its own path is a CMS page's, not one of its section's views
        location = Location(
            path="/mijn-vragen/", view_name="pages-details-by-slug", page_id=5
        )

        self.assertTrue(is_current_page(MIJN_VRAGEN, location))
        self.assertFalse(is_current_page(CASES, location))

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
    def test_home_keeps_its_own_icon(self):
        home = replace(HOME, icon="cottage")

        items = build_main_menu(home, [], ON_HOME)

        self.assertEqual(items[0].icon, "cottage")

    def test_home_followed_by_children(self):
        location = Location(path="/cases/", view_name="cases:index")

        items = build_main_menu(HOME, [CASES, BENEFITS], location)

        self.assertEqual(
            items,
            (
                NavItem(key="page:1", label="Home", href="/", icon="home"),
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

    def test_pages_outside_main_menu_excluded(self):
        items = build_main_menu(HOME, [CASES, PROFILE, SITEMAP], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1", "page:2"])

    def test_page_outside_main_menu_below_a_page_excluded(self):
        about = replace(ABOUT, children=(SITEMAP,))

        items = build_main_menu(HOME, [about], ON_HOME)

        self.assertEqual(items[1].children, ())

    def test_pages_below_a_page_outside_main_menu_excluded(self):
        hidden = replace(ABOUT, in_main_menu=False, children=(CASES,))

        items = build_main_menu(HOME, [hidden], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1"])

    def test_homepage_outside_main_menu_excluded(self):
        home = replace(HOME, in_main_menu=False)

        items = build_main_menu(home, [CASES], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:2"])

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


class ListsMoreThanHomeTests(SimpleTestCase):
    def test_main_menu_with_pages_below_home(self):
        main_menu = build_main_menu(HOME, [CASES], ON_HOME)

        self.assertTrue(lists_more_than_home(main_menu, HOME))

    def test_main_menu_without_homepage(self):
        home = replace(HOME, in_main_menu=False)
        main_menu = build_main_menu(home, [CASES], ON_HOME)

        self.assertTrue(lists_more_than_home(main_menu, home))

    def test_home_alone(self):
        self.assertFalse(lists_more_than_home(build_main_menu(HOME, [], ON_HOME), HOME))

    def test_home_with_only_pages_outside_main_menu(self):
        self.assertFalse(
            lists_more_than_home(build_main_menu(HOME, [PROFILE], ON_HOME), HOME)
        )

    def test_no_main_menu(self):
        self.assertFalse(lists_more_than_home((), HOME))


class TopicsTests(SimpleTestCase):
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

    def test_no_topics_page_key_when_products_page_outside_main_menu(self):
        # the topics are then listed on their own
        products = CMSPageEntry(
            id=9,
            title="Onderwerpen",
            href="/onderwerpen/",
            apphook="ProductsApphook",
            in_main_menu=False,
        )

        self.assertIsNone(topics_page_key([CASES, products]))

    def test_no_topics_page_key_without_products_page(self):
        self.assertIsNone(topics_page_key([CASES]))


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
    def test_account_links(self):
        location = Location(path="/profile/", view_name="profile:detail")

        self.assertEqual(
            build_account_links(
                HOME, [CASES, PROFILE], location, is_authenticated=True
            ),
            (
                NavItem(
                    key="page:4", label="Mijn profiel", href="/profile/", current=True
                ),
            ),
        )

    def test_account_links_include_homepage(self):
        home = replace(HOME, in_account_menu=True)

        self.assertEqual(
            build_account_links(home, [CASES, PROFILE], ON_HOME, is_authenticated=True),
            (
                NavItem(
                    key="page:1", label="Home", href="/", icon="home", current=True
                ),
                NavItem(key="page:4", label="Mijn profiel", href="/profile/"),
            ),
        )

    def test_homepage_keeps_its_own_icon_in_account_links(self):
        home = replace(HOME, in_account_menu=True, icon="cottage")

        (item,) = build_account_links(home, [], ON_HOME, is_authenticated=True)

        self.assertEqual(item.icon, "cottage")

    def test_no_account_links_for_anonymous_user(self):
        self.assertEqual(
            build_account_links(
                HOME, [CASES, PROFILE], ON_HOME, is_authenticated=False
            ),
            (),
        )

    def test_account_actions(self):
        actions = [
            ActionEntry(name="logout", label="Uitloggen", href="/out/", icon="logout")
        ]

        self.assertEqual(
            build_account_actions(actions),
            (
                NavItem(
                    key="action:logout", label="Uitloggen", href="/out/", icon="logout"
                ),
            ),
        )


class HasCountersTests(SimpleTestCase):
    def test_counter_on_an_item(self):
        self.assertTrue(has_counters(build_main_menu(HOME, [CASES], ON_HOME)))

    def test_no_counters(self):
        self.assertFalse(has_counters(build_main_menu(HOME, [BENEFITS], ON_HOME)))


class BuildFooterTests(SimpleTestCase):
    PRIVACY = FooterEntry(page_id=10, title="Privacy", href="/privacy/", column="left")
    MEMBERS = FooterEntry(
        page_id=11, title="Alleen leden", href="/leden/", column="right"
    )

    def test_entries_in_order(self):
        items = build_footer([self.PRIVACY, self.MEMBERS])

        self.assertEqual(
            items,
            (
                NavItem(key="page:10", label="Privacy", href="/privacy/"),
                NavItem(key="page:11", label="Alleen leden", href="/leden/"),
            ),
        )

    def test_entries_of_one_column(self):
        items = build_footer([self.PRIVACY, self.MEMBERS], "right")

        self.assertEqual([item.key for item in items], ["page:11"])

    def test_page_listed_twice_is_shown_once(self):
        items = build_footer([self.PRIVACY, self.PRIVACY])

        self.assertEqual([item.key for item in items], ["page:10"])


class BuildSitemapTests(SimpleTestCase):
    TEAM = CMSPageEntry(id=8, title="Team", href="/over-ons/team/")
    ABOUT = CMSPageEntry(
        id=6, title="Over ons", href="/over-ons/", in_main_menu=False, children=(TEAM,)
    )
    NOTIFICATIONS = CMSPageEntry(
        id=7,
        title="Meldingsvoorkeuren",
        href="/profile/notificaties/",
        url_name="profile:notifications",
        section="meldingsvoorkeuren",
    )
    PRIVACY = NavItem(key="page:10", label="Privacy", href="/privacy/")

    def _tree(self, items):
        return [(item.label, self._tree(item.children)) for item in items]

    def _groups(self, sitemap):
        return [self._tree(group.items) for group in sitemap]

    def test_groups_home_account_other_pages_and_footer(self):
        profile = replace(PROFILE, children=(self.NOTIFICATIONS,))

        sitemap = build_sitemap(
            HOME, [CASES, profile, BENEFITS], (self.PRIVACY,), ON_SITEMAP
        )

        self.assertEqual(
            self._groups(sitemap),
            [
                [("Home", [])],
                [("Mijn profiel", [("Meldingsvoorkeuren", [])])],
                [("Mijn zaken", []), ("Mijn uitkeringen", [])],
                [("Privacy", [])],
            ],
        )

    def test_pages_outside_the_main_menu_with_the_other_pages(self):
        sitemap = build_sitemap(HOME, [CASES, self.ABOUT], (), ON_SITEMAP)

        self.assertEqual(
            self._groups(sitemap),
            [
                [("Home", [])],
                [("Mijn zaken", []), ("Over ons", [("Team", [])])],
            ],
        )

    def test_footer_page_in_the_tree_listed_with_the_footer(self):
        privacy = CMSPageEntry(
            id=10, title="Privacy", href="/privacy/", in_main_menu=False
        )

        sitemap = build_sitemap(HOME, [CASES, privacy], (self.PRIVACY,), ON_SITEMAP)

        self.assertEqual(
            self._groups(sitemap),
            [[("Home", [])], [("Mijn zaken", [])], [("Privacy", [])]],
        )

    def test_nested_footer_page_listed_with_the_footer_with_its_children(self):
        cookies = CMSPageEntry(id=11, title="Cookies", href="/over-ons/cookies/")
        privacy = CMSPageEntry(
            id=10,
            title="Privacy",
            href="/over-ons/privacy/",
            in_main_menu=False,
            children=(cookies,),
        )
        about = replace(self.ABOUT, children=(self.TEAM, privacy))
        footer = (
            NavItem(key="page:10", label="Privacy", href="/over-ons/privacy/"),
            NavItem(key="page:11", label="Cookies", href="/over-ons/cookies/"),
        )

        sitemap = build_sitemap(HOME, [about], footer, ON_SITEMAP)

        self.assertEqual(
            self._groups(sitemap),
            [
                [("Home", [])],
                [("Over ons", [("Team", [])])],
                [("Privacy", [("Cookies", [])])],
            ],
        )

    def test_footer_page_in_a_menu_keeps_its_group(self):
        contact = CMSPageEntry(id=12, title="Contact", href="/contact/")
        footer = (NavItem(key="page:12", label="Contact", href="/contact/"),)

        sitemap = build_sitemap(HOME, [contact, PROFILE], footer, ON_SITEMAP)

        self.assertEqual(
            self._groups(sitemap),
            [[("Home", [])], [("Mijn profiel", [])], [("Contact", [])]],
        )
        self.assertEqual(sitemap[-1].key, "services")

    def test_footer_group_in_footer_order(self):
        privacy = CMSPageEntry(
            id=10, title="Privacy", href="/privacy/", in_main_menu=False
        )
        footer = (
            NavItem(key="page:20", label="Proclaimer", href="/proclaimer/"),
            self.PRIVACY,
        )

        sitemap = build_sitemap(HOME, [privacy], footer, ON_SITEMAP)

        self.assertEqual(
            self._groups(sitemap),
            [[("Home", [])], [("Proclaimer", []), ("Privacy", [])]],
        )

    def test_groups_keyed_for_their_labels(self):
        sitemap = build_sitemap(HOME, [CASES, PROFILE], (self.PRIVACY,), ON_SITEMAP)

        self.assertEqual(
            [group.key for group in sitemap],
            ["home", "account", "services", "about"],
        )

    def test_empty_groups_left_out(self):
        sitemap = build_sitemap(HOME, [PROFILE], (), ON_SITEMAP)

        self.assertEqual(
            self._groups(sitemap), [[("Home", [])], [("Mijn profiel", [])]]
        )

    TOPICS = CMSPageEntry(
        id=11,
        title="Onderwerpen",
        href="/products/",
        apphook="ProductsApphook",
        children=(CMSPageEntry(id=13, title="Zoeken", href="/products/zoeken/"),),
    )

    def test_topics_page_left_out_when_topics_listed_apart(self):
        sitemap = build_sitemap(
            HOME, [CASES, self.TOPICS], (), ON_SITEMAP, topics_apart=True
        )

        self.assertEqual(
            self._groups(sitemap),
            [[("Home", [])], [("Mijn zaken", []), ("Zoeken", [])]],
        )

    def test_topics_page_in_sitemap(self):
        about = replace(self.ABOUT, children=(self.TOPICS,))

        self.assertTrue(topics_page_in_sitemap([CASES, about]))
        self.assertFalse(
            topics_page_in_sitemap([replace(self.TOPICS, in_sitemap=False)])
        )
        self.assertFalse(topics_page_in_sitemap([CASES]))

    def test_topics_page_kept_by_default(self):
        sitemap = build_sitemap(HOME, [self.TOPICS], (), ON_SITEMAP)

        self.assertEqual(
            self._groups(sitemap),
            [[("Home", [])], [("Onderwerpen", [("Zoeken", [])])]],
        )

    def test_page_not_in_sitemap_makes_way_for_its_children(self):
        about = replace(self.ABOUT, in_sitemap=False)

        sitemap = build_sitemap(HOME, [about], (), ON_SITEMAP)

        self.assertEqual(self._groups(sitemap), [[("Home", [])], [("Team", [])]])

    def test_footer_pages_in_the_tree_listed_once(self):
        footer = (
            self.PRIVACY,
            NavItem(key="page:2", label="Mijn zaken", href="/cases/"),
        )

        sitemap = build_sitemap(HOME, [CASES], footer, ON_SITEMAP)

        self.assertEqual(
            [[item.key for item in group.items] for group in sitemap],
            [["page:1"], ["page:2"], ["page:10"]],
        )

    def test_current_page_left_out(self):
        footer = (NavItem(key="page:12", label="Sitemap", href="/sitemap/"),)

        sitemap = build_sitemap(HOME, [SITEMAP], footer, ON_SITEMAP)

        self.assertEqual(
            [[item.key for item in group.items] for group in sitemap], [["page:1"]]
        )
