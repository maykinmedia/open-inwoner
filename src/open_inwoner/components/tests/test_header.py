from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.template import Context, Template
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import translation

from cms import api
from cms.models import PageContent
from pyquery import PyQuery

from open_inwoner.accounts.tests.factories import (
    DigidUserFactory,
    UserFactory,
    eHerkenningUserFactory,
    eHerkenningVestigingUserFactory,
)
from open_inwoner.cms.extensions.constants import IndicatorChoices
from open_inwoner.cms.extensions.models import PagePlacement
from open_inwoner.cms.inbox.cms_apps import InboxApphook
from open_inwoner.cms.products.cms_apps import ProductsApphook
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.tests.cms_tools import (
    create_apphook_page,
    publish_page,
    show_in_main_menu,
)
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.pdc.tests.factories import CategoryFactory


class HeaderTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = UserFactory()
        cls.user.set_password("12345")
        cls.user.email = "test@email.com"
        cls.user.save()

        cls.digid_user = DigidUserFactory.create()
        cls.eherkenning_user = eHerkenningUserFactory.create()
        cls.vestiging_user = eHerkenningVestigingUserFactory.create()

        cms_tools.create_homepage()

        # PrimaryNavigation.html requires apphook + categories
        create_apphook_page(ProductsApphook)
        cls.published1 = CategoryFactory(
            path="0001",
            name="First one",
            slug="first-one",
            visible_for_anonymous=True,
            visible_for_citizens=False,
            visible_for_companies=False,
        )
        cls.published2 = CategoryFactory(
            path="0002",
            name="Second one",
            slug="second-one",
            visible_for_anonymous=True,
            visible_for_citizens=True,
            visible_for_companies=False,
        )
        cls.published3 = CategoryFactory(
            path="0003",
            name="Third one",
            slug="third-one",
            visible_for_anonymous=False,
            visible_for_citizens=False,
            visible_for_companies=True,
        )
        cls.published4 = CategoryFactory(
            path="0004",
            name="Fourth one",
            slug="fourth-one",
            visible_for_anonymous=False,
            visible_for_citizens=True,
            visible_for_companies=True,
        )
        cls.subcategory = CategoryFactory.build(
            name="foo",
            visible_for_anonymous=True,
            visible_for_citizens=True,
            visible_for_companies=True,
        )
        # Subcategories should not show up
        cls.published1.add_child(instance=cls.subcategory)

    def test_categories_hidden_from_anonymous_users(self):
        config = SiteConfiguration.get_solo()
        config.hide_categories_from_anonymous_users = True
        config.save()

        response = self.client.get("/")

        doc = PyQuery(response.content)

        categories = doc.find("[title='Onderwerpen']")
        self.assertEqual(len(categories), 0)

    def test_categories_not_hidden_from_anonymous_users(self):
        config = SiteConfiguration.get_solo()
        config.hide_categories_from_anonymous_users = False
        config.save()

        response = self.client.get("/")

        doc = PyQuery(response.content)

        categories = doc.find("[title='Onderwerpen']")
        self.assertEqual(len(categories), 2)
        self.assertEqual(categories[0].tag, "a")
        self.assertEqual(categories[1].tag, "button")

        links = [x for x in doc.find("[title='Onderwerpen'] + ul li a").items()]
        self.assertEqual(len(links), 4)
        self.assertEqual(links[0].attr("href"), self.published1.get_absolute_url())
        self.assertEqual(links[1].attr("href"), self.published2.get_absolute_url())
        self.assertEqual(links[2].attr("href"), self.published1.get_absolute_url())
        self.assertEqual(links[3].attr("href"), self.published2.get_absolute_url())

    def test_categories_visibility_for_digid_users(self):
        config = SiteConfiguration.get_solo()
        config.hide_categories_from_anonymous_users = False
        config.save()

        self.client.force_login(self.digid_user)

        response = self.client.get("/", user=self.digid_user)

        doc = PyQuery(response.content)

        categories = doc.find("[title='Onderwerpen']")

        self.assertEqual(len(categories), 2)
        self.assertEqual(categories[0].tag, "a")
        self.assertEqual(categories[1].tag, "button")

        links = [x for x in doc.find("[title='Onderwerpen'] + ul li a").items()]

        self.assertEqual(len(links), 4)
        self.assertEqual(links[0].attr("href"), self.published2.get_absolute_url())
        self.assertEqual(links[1].attr("href"), self.published4.get_absolute_url())
        self.assertEqual(links[2].attr("href"), self.published2.get_absolute_url())
        self.assertEqual(links[3].attr("href"), self.published4.get_absolute_url())

    @patch("open_inwoner.kvk.middleware.KvKLoginMiddleware.requires_redirect")
    def test_categories_visibility_for_eherkenning_users(self, mock_kvk_redirect):
        mock_kvk_redirect.return_value = False

        config = SiteConfiguration.get_solo()
        config.hide_categories_from_anonymous_users = False
        config.save()

        self.client.force_login(self.vestiging_user)

        response = self.client.get("/", user=self.vestiging_user)

        doc = PyQuery(response.content)

        categories = doc.find("[title='Onderwerpen']")

        self.assertEqual(len(categories), 2)
        self.assertEqual(categories[0].tag, "a")
        self.assertEqual(categories[1].tag, "button")

        links = [x for x in doc.find("[title='Onderwerpen'] + ul li a").items()]
        self.assertEqual(len(links), 4)

        self.assertEqual(links[0].attr("href"), self.published3.get_absolute_url())
        self.assertEqual(links[1].attr("href"), self.published4.get_absolute_url())
        self.assertEqual(links[2].attr("href"), self.published3.get_absolute_url())
        self.assertEqual(links[3].attr("href"), self.published4.get_absolute_url())

    def _get_mobile_account_panel(self):
        doc = PyQuery(self.client.get("/").content)
        return doc.find("#openMobileSettings"), doc.find(".header__settings")

    def test_anonymous_user_can_open_mobile_account_panel(self):
        config = SiteConfiguration.get_solo()
        config.login_show = True
        config.save()

        toggle, panel = self._get_mobile_account_panel()

        self.assertEqual(len(toggle), 1)
        with translation.override("nl"):
            self.assertEqual(toggle.attr("title"), translation.gettext("Inloggen"))
        self.assertEqual(len(panel.find(f"a[href='{reverse('login')}']")), 1)
        self.assertEqual(len(panel.find(".accessibility-header__mobilenav")), 1)

    def test_anonymous_user_without_login_can_reach_mobile_accessibility(self):
        config = SiteConfiguration.get_solo()
        config.login_show = False
        config.save()

        toggle, panel = self._get_mobile_account_panel()

        self.assertEqual(len(toggle), 1)
        with translation.override("nl"):
            self.assertEqual(
                toggle.attr("title"), translation.gettext("Toegankelijkheid")
            )
        self.assertEqual(len(panel.find(f"a[href='{reverse('login')}']")), 0)
        self.assertEqual(len(panel.find(".accessibility-header__mobilenav")), 1)

    def test_authenticated_user_can_open_mobile_account_panel(self):
        self.client.force_login(self.user)

        toggle, panel = self._get_mobile_account_panel()

        self.assertEqual(len(toggle), 1)
        self.assertEqual(len(panel.find(f"a[href='{reverse('login')}']")), 0)
        self.assertEqual(len(panel.find(f"a[href='{reverse('logout_confirm')}']")), 1)
        self.assertEqual(len(panel.find(".accessibility-header__mobilenav")), 1)

    def test_search_bar_hidden_from_anonymous_users(self):
        config = SiteConfiguration.get_solo()
        config.hide_search_from_anonymous_users = True
        config.save()

        response = self.client.get("/")
        doc = PyQuery(response.content)

        search_forms = [
            form
            for form in doc.find("form").items()
            if form.find("button[title='Zoeken']")
        ]

        self.assertEqual(
            len(search_forms), 0, "Search form should be hidden for anonymous users."
        )

    def test_search_bar_not_hidden_from_anonymous_users(self):
        config = SiteConfiguration.get_solo()
        config.hide_search_from_anonymous_users = False
        config.save()

        response = self.client.get("/")
        doc = PyQuery(response.content)

        search_forms = [
            form
            for form in doc.find("form").items()
            if form.find("button[title='Zoeken']")
        ]

        self.assertGreater(
            len(search_forms), 0, "Search form should be visible for anonymous users."
        )

        # Check each search form for the expected input element
        for search_form in search_forms:
            search_input = search_form.find("input[type='text'][name='query']")
            self.assertEqual(
                len(search_input),
                1,
                "Each search form should have a single text input named 'query'.",
            )


class DisplaySearchTemplateTagTest(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.template = Template(
            "{% load header_tags %}{% display_search_for_user as result %}{{ result }}"
        )

    def _should_display_search(self, context):
        """
        Helper method to evaluate whether search should be displayed.

        Returns:
            bool: True if the `display_search` template tag indicates search should be shown
        """
        result = self.template.render(context)
        return result.strip() == "True"

    # Tests for global `search_enabled` setting

    def test_search_disabled_globally_for_authenticated_user(self):
        config = SiteConfiguration.get_solo()
        config.search_enabled = False
        config.save()

        request = self.factory.get("/")
        request.user = UserFactory()
        context = Context({"request": request})

        self.assertFalse(
            self._should_display_search(context),
            "Search should be hidden when search_enabled is False, even for authenticated users",
        )

    def test_search_disabled_globally_for_anonymous_user(self):
        """
        Search is hidden when search_enabled is False, even if anonymous
        users are normally allowed
        """
        config = SiteConfiguration.get_solo()
        config.search_enabled = False
        config.hide_search_from_anonymous_users = False
        config.save()

        request = self.factory.get("/")
        request.user = AnonymousUser()
        context = Context({"request": request})

        self.assertFalse(
            self._should_display_search(context),
            "Search should be hidden when search_enabled is False, regardless of other settings",
        )

    # Tests for authenticated users

    def test_authenticated_user_always_sees_search_when_enabled(self):
        config = SiteConfiguration.get_solo()
        config.search_enabled = True
        config.save()

        request = self.factory.get("/")
        request.user = UserFactory()
        context = Context({"request": request})

        self.assertTrue(
            self._should_display_search(context),
            "Authenticated users should always see search when search_enabled is True",
        )

    def test_authenticated_user_sees_search_regardless_of_anonymous_setting(self):
        config = SiteConfiguration.get_solo()
        config.search_enabled = True
        config.hide_search_from_anonymous_users = True
        config.save()

        request = self.factory.get("/")
        request.user = UserFactory()
        context = Context({"request": request})

        self.assertTrue(
            self._should_display_search(context),
            "Authenticated users should see search even when hide_search_from_anonymous_users is True",
        )

    # Tests for anonymous users

    def test_anonymous_user_sees_search_when_not_hidden(self):
        config = SiteConfiguration.get_solo()
        config.search_enabled = True
        config.hide_search_from_anonymous_users = False
        config.save()

        request = self.factory.get("/")
        request.user = AnonymousUser()
        context = Context({"request": request})

        self.assertTrue(
            self._should_display_search(context),
            "Anonymous users should see search when hide_search_from_anonymous_users is False",
        )

    def test_anonymous_user_search_hidden(self):
        config = SiteConfiguration.get_solo()
        config.search_enabled = True
        config.hide_search_from_anonymous_users = True
        config.save()

        request = self.factory.get("/")
        request.user = AnonymousUser()
        context = Context({"request": request})

        self.assertFalse(
            self._should_display_search(context),
            "Anonymous users should not see search when hide_search_from_anonymous_users is True",
        )


class MobileMainMenuTest(TestCase):
    def setUp(self):
        self.home = cms_tools.create_homepage()
        CategoryFactory(
            path="0001", name="Afval", slug="afval", visible_for_anonymous=True
        )

    def _mobile_menu(self):
        doc = PyQuery(self.client.get("/").content)
        return doc.find(".primary-navigation--mobile[aria-label='Hoofd navigatie']")

    def _add_page(self, title="Over ons"):
        page = api.create_page(
            title, "cms/fullwidth.html", "nl", parent=self.home, in_navigation=True
        )
        publish_page(page, "nl")
        return page

    def test_home_comes_first_with_home_icon(self):
        self._add_page()

        menu = self._mobile_menu()

        first_link = menu.find("li a").eq(0)
        self.assertEqual(first_link.attr("href"), self.home.get_absolute_url())
        self.assertIn("home", first_link.text())

    def test_pages_below_a_page_are_nested(self):
        about = api.create_page(
            "Over ons", "cms/fullwidth.html", "nl", parent=self.home, in_navigation=True
        )
        publish_page(about, "nl")
        team = api.create_page(
            "Team", "cms/fullwidth.html", "nl", parent=about, in_navigation=True
        )
        publish_page(team, "nl")

        menu = self._mobile_menu()

        nested = menu.find(f"a[href='{about.get_absolute_url()}'] ~ ul li a")
        self.assertEqual(
            [link.attrib["href"] for link in nested], [team.get_absolute_url()]
        )

    def test_menu_button_with_pages_besides_home(self):
        # also for anonymous users from whom the topics are hidden
        config = SiteConfiguration.get_solo()
        config.hide_categories_from_anonymous_users = True
        config.save()
        self._add_page()

        doc = PyQuery(self.client.get("/").content)

        self.assertEqual(len(doc.find(".header__button")), 1)
        self.assertEqual(len(self._mobile_menu()), 1)

    def test_no_menu_button_with_home_alone(self):
        doc = PyQuery(self.client.get("/").content)

        self.assertEqual(len(doc.find(".header__button")), 0)
        self.assertEqual(len(self._mobile_menu()), 0)

    def test_topics_listed_under_products_page_with_its_title(self):
        products = create_apphook_page(
            ProductsApphook, title="Thema's", parent_page=self.home
        )
        show_in_main_menu(products)

        menu = self._mobile_menu()

        toggle = menu.find('[title="Thema\'s"]')
        self.assertEqual(len(toggle), 1)
        self.assertEqual(
            [link.attrib["href"] for link in menu.find('[title="Thema\'s"] + ul li a')],
            [reverse("products:category_detail", kwargs={"slug": "afval"})],
        )
        # not listed a second time at the end of the menu
        self.assertEqual(len(menu.find("[title='Onderwerpen']")), 0)


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class AccountMenuTest(TestCase):
    def setUp(self):
        self.home = cms_tools.create_homepage()
        self.profile = create_apphook_page(
            ProfileApphook, title="Mijn gegevens", parent_page=self.home
        )
        self.user = DigidUserFactory()
        self.client.force_login(self.user)

    def _menus(self):
        doc = PyQuery(self.client.get("/").content)
        return (
            doc.find(".header__settings"),
            doc.find("#authenticated-navigation-submenu"),
        )

    def test_no_account_links_for_anonymous_user(self):
        # the profile page doesn't require login in its page settings here
        self.client.logout()

        doc = PyQuery(self.client.get("/").content)

        hrefs = [link.attrib["href"] for link in doc.find(".header__settings a")]
        self.assertNotIn(self.profile.get_absolute_url(), hrefs)
        self.assertNotIn(reverse("logout_confirm"), hrefs)

    def test_profile_page_and_logout_in_both_account_menus(self):
        for menu in self._menus():
            with self.subTest(menu=menu.attr("class") or menu.attr("id")):
                hrefs = [link.attrib["href"] for link in menu.find("a")]

                self.assertIn(self.profile.get_absolute_url(), hrefs)
                self.assertIn(reverse("logout_confirm"), hrefs)
                self.assertIn("Mijn gegevens", menu.text())

    def test_no_indicator_dot_without_counters(self):
        doc = PyQuery(self.client.get("/").content)

        self.assertEqual(
            len(doc.find(".primary-navigation__authenticated .indicator__dot")), 0
        )

    def test_indicator_dot_with_counters(self):
        create_apphook_page(
            InboxApphook,
            parent_page=self.home,
            extension_args={"menu_indicator": IndicatorChoices.inbox_new_messages},
        )

        with patch.object(type(self.user), "get_new_messages_total", return_value=2):
            doc = PyQuery(self.client.get("/").content)

        self.assertEqual(
            len(doc.find(".primary-navigation__authenticated .indicator__dot")), 1
        )

    def test_profile_page_not_in_main_menu(self):
        doc = PyQuery(self.client.get("/").content)

        main_menu = doc.find(
            ".primary-navigation--mobile[aria-label='Hoofd navigatie']"
        )
        self.assertNotIn(
            self.profile.get_absolute_url(),
            [link.attrib["href"] for link in main_menu.find("a")],
        )

    def test_any_page_can_be_in_the_account_menu(self):
        page = api.create_page(
            "Instellingen", "cms/fullwidth.html", "nl", parent=self.home
        )
        PagePlacement.objects.create(
            extended_object=PageContent._original_manager.get(page=page),
            in_account_menu=True,
        )
        publish_page(page, "nl")

        for menu in self._menus():
            with self.subTest(menu=menu.attr("class") or menu.attr("id")):
                hrefs = [link.attrib["href"] for link in menu.find("a")]

                self.assertIn(page.get_absolute_url(), hrefs)

    def test_no_main_menu_on_flows(self):
        doc = PyQuery(self.client.get(reverse("logout_confirm")).content)

        self.assertEqual(
            len(doc.find(".primary-navigation--mobile[aria-label='Hoofd navigatie']")),
            0,
        )
        self.assertEqual(len(doc.find(".primary-navigation__main")), 0)
        # the account menu stays
        self.assertEqual(len(doc.find("#authenticated-navigation-submenu")), 1)
