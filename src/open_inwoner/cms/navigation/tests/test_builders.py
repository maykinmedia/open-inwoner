from dataclasses import replace

from django.test import SimpleTestCase

from open_inwoner.cms.navigation.builders import (
    build_account_actions,
    build_account_links,
    build_footer,
    build_main,
    build_sidenav,
    build_sitemap,
    build_topics,
    has_counters,
    is_current_page,
    show_sidenav,
    show_topics,
    topics_page_key,
)
from open_inwoner.cms.navigation.types import (
    AccountUrls,
    FooterEntry,
    Location,
    NavigationSettings,
    NavItem,
    PageEntry,
    TopicEntry,
)

HOME = PageEntry(id=1, title="Home", href="/", url_name="pages-root")
CASES = PageEntry(
    id=2,
    title="Mijn zaken",
    href="/cases/",
    icon="inventory_2",
    counter=3,
    url_name="cases:index",
)
BENEFITS = PageEntry(
    id=3, title="Mijn uitkeringen", href="/uitkeringen/", url_name="ssd:uitkeringen"
)
PROFILE = PageEntry(
    id=4,
    title="Mijn profiel",
    href="/profile/",
    apphook="ProfileApphook",
    url_name="profile:detail",
)
MIJN_VRAGEN = PageEntry(
    id=5,
    title="Mijn vragen",
    href="/mijn-vragen/",
    url_name="pages-details-by-slug",
    redirect_url_name="cases:contactmoment_list",
)
ABOUT = PageEntry(
    id=6, title="Over ons", href="/over-ons/", url_name="pages-details-by-slug"
)
SITEMAP = PageEntry(
    id=9,
    title="Sitemap",
    href="/sitemap/",
    apphook="SitemapApphook",
    url_name="sitemap:index",
)

ON_HOME = Location(path="/", view_name="pages-root")
ON_SITEMAP = Location(path="/sitemap/", view_name="sitemap:index")


class IsCurrentPageTests(SimpleTestCase):
    def test_page_matching_view_and_path(self):
        location = Location(path="/cases/", view_name="cases:index")

        self.assertTrue(is_current_page(CASES, location))

    def test_other_page(self):
        location = Location(path="/cases/", view_name="cases:index")

        self.assertFalse(is_current_page(BENEFITS, location))

    def test_cms_page_with_same_url_name_but_other_path(self):
        location = Location(path="/privacy/", view_name="pages-details-by-slug")

        self.assertFalse(is_current_page(ABOUT, location))

    def test_redirect_page_on_its_target(self):
        location = Location(path="/cases/vragen/", view_name="cases:contactmoment_list")

        self.assertTrue(is_current_page(MIJN_VRAGEN, location))

    def test_overview_page_on_its_detail_view(self):
        location = Location(
            path="/uitkeringen/2026/", view_name="ssd:yearly_benefits_index"
        )

        self.assertTrue(is_current_page(BENEFITS, location))

    def test_unresolved_location(self):
        location = Location(path="/cases/", view_name=None)

        self.assertFalse(is_current_page(CASES, location))

    def test_unresolved_page(self):
        page = PageEntry(id=7, title="Kapot", href="/kapot/")
        location = Location(path="/kapot/", view_name="pages-details-by-slug")

        self.assertFalse(is_current_page(page, location))


class BuildMainTests(SimpleTestCase):
    def test_home_followed_by_children(self):
        location = Location(path="/cases/", view_name="cases:index")

        items = build_main(HOME, [CASES, BENEFITS], location)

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
        items = build_main(HOME, [CASES, PROFILE], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1", "page:2"])

    def test_sitemap_page_excluded(self):
        items = build_main(HOME, [CASES, SITEMAP], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1", "page:2"])

    def test_sitemap_page_excluded_when_its_url_does_not_resolve(self):
        sitemap = replace(SITEMAP, url_name=None)

        items = build_main(HOME, [CASES, sitemap], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1", "page:2"])

    def test_sitemap_page_below_a_page_excluded(self):
        about = replace(ABOUT, children=(SITEMAP,))

        items = build_main(HOME, [about], ON_HOME)

        self.assertEqual(items[1].children, ())

    def test_home_alone(self):
        items = build_main(HOME, [], ON_HOME)

        self.assertEqual([item.key for item in items], ["page:1"])

    def test_pages_below_a_page_become_children(self):
        sub_page = PageEntry(
            id=8, title="Team", href="/over-ons/team/", url_name="pages-details-by-slug"
        )
        about = PageEntry(
            id=6,
            title="Over ons",
            href="/over-ons/",
            url_name="pages-details-by-slug",
            children=(sub_page,),
        )
        location = Location(path="/over-ons/team/", view_name="pages-details-by-slug")

        _home, about_item = build_main(HOME, [about], location)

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


class BuildSidenavTests(SimpleTestCase):
    def test_main_menu(self):
        main = build_main(HOME, [CASES], ON_HOME)

        self.assertEqual(build_sidenav(main), main)

    def test_home_alone_gives_no_sidenav(self):
        self.assertEqual(build_sidenav(build_main(HOME, [], ON_HOME)), ())

    def test_home_with_only_excluded_pages_gives_no_sidenav(self):
        self.assertEqual(build_sidenav(build_main(HOME, [PROFILE], ON_HOME)), ())

    def test_no_main_menu_gives_no_sidenav(self):
        self.assertEqual(build_sidenav(()), ())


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
        products = PageEntry(
            id=9,
            title="Onderwerpen",
            href="/onderwerpen/",
            apphook="ProductsApphook",
            url_name="products:category_list",
        )

        self.assertEqual(topics_page_key([CASES, products]), "page:9")

    def test_no_topics_page_key_without_products_page(self):
        self.assertIsNone(topics_page_key([CASES]))


class ShowSidenavTests(SimpleTestCase):
    def test_shown_for_authenticated_user(self):
        self.assertTrue(show_sidenav(ON_HOME, is_authenticated=True))

    def test_hidden_for_anonymous_user(self):
        self.assertFalse(show_sidenav(ON_HOME, is_authenticated=False))

    def test_hidden_on_flow_views(self):
        for view_name in (
            "kvk:branches",
            "logout_confirm",
            "profile:registration_necessary",
            "profile:email_verification_user",
        ):
            with self.subTest(view_name=view_name):
                location = Location(path="/flow/", view_name=view_name)

                self.assertFalse(show_sidenav(location, is_authenticated=True))

    def test_shown_when_location_unresolved(self):
        location = Location(path="/unknown/", view_name=None)

        self.assertTrue(show_sidenav(location, is_authenticated=True))


class AccountTests(SimpleTestCase):
    URLS = AccountUrls(logout="/accounts/logout-confirm/")

    def test_account_links(self):
        location = Location(path="/profile/", view_name="profile:detail")

        self.assertEqual(
            build_account_links([CASES, PROFILE], location),
            (
                NavItem(
                    key="page:4", label="Mijn profiel", href="/profile/", current=True
                ),
            ),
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
        self.assertTrue(has_counters(build_main(HOME, [CASES], ON_HOME)))

    def test_no_counters(self):
        self.assertFalse(has_counters(build_main(HOME, [BENEFITS], ON_HOME)))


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
        main = build_main(HOME, [CASES, BENEFITS], ON_HOME)
        account = build_account_links([PROFILE], ON_HOME)
        footer = (NavItem(key="page:10", label="Privacy", href="/privacy/"),)

        sitemap = build_sitemap(main, account, footer, ON_SITEMAP)

        self.assertEqual(
            [item.label for item in sitemap],
            ["Home", "Mijn profiel", "Mijn uitkeringen", "Mijn zaken", "Privacy"],
        )

    def test_page_in_menu_and_footer_listed_once(self):
        main = build_main(HOME, [CASES], ON_HOME)
        footer = (NavItem(key="page:2", label="Mijn zaken", href="/cases/"),)

        sitemap = build_sitemap(main, (), footer, ON_SITEMAP)

        self.assertEqual([item.key for item in sitemap], ["page:1", "page:2"])

    def test_current_page_left_out(self):
        footer = (NavItem(key="page:12", label="Sitemap", href="/sitemap/"),)

        sitemap = build_sitemap(build_main(HOME, [], ON_HOME), (), footer, ON_SITEMAP)

        self.assertEqual([item.key for item in sitemap], ["page:1"])

    def test_pages_below_a_page_listed_flat(self):
        team = PageEntry(id=8, title="Team", href="/over-ons/team/")
        about = PageEntry(id=6, title="Over ons", href="/over-ons/", children=(team,))

        sitemap = build_sitemap(build_main(HOME, [about], ON_HOME), (), (), ON_SITEMAP)

        self.assertEqual([item.label for item in sitemap], ["Home", "Over ons", "Team"])
        self.assertTrue(all(item.children == () for item in sitemap))
