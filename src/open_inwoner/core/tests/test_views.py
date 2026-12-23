from django.contrib.auth.models import AnonymousUser
from django.test import TestCase
from django.test.utils import override_settings
from django.urls import reverse
from django.utils.crypto import get_random_string

from cms import api
from cms.models import PageContent
from pyquery import PyQuery

from open_inwoner.accounts.tests.factories import (
    DigidUserFactory,
    UserFactory,
    eHerkenningUserFactory,
)
from open_inwoner.cms.cases.cms_apps import CasesApphook
from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.extensions.models import CommonExtension, PagePlacement
from open_inwoner.cms.inbox.cms_apps import InboxApphook
from open_inwoner.cms.products.cms_apps import ProductsApphook
from open_inwoner.cms.profile.cms_appconfig import ProfileConfig
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.sitemap.cms_apps import SitemapApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.tests.cms_tools import (
    create_apphook_page,
    create_homepage,
    place_in_footer,
    publish_page,
)
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.core.views import _get_category_data_for_user
from open_inwoner.pdc.tests.factories import CategoryFactory, ProductFactory
from open_inwoner.questionnaire.tests.factories import QuestionnaireStepFactory


class SitemapCategoryDataTest(TestCase):
    def test_display_categories_simple(self):
        """No children, no products"""
        anon_user = AnonymousUser()
        category = CategoryFactory()

        res = _get_category_data_for_user(category, anon_user)

        self.assertEqual(res["category"], category)
        self.assertEqual(len(res["sub_categories"]), 0)
        self.assertEqual(list(res["products"]), [])

    def test_display_category_children(self):
        """Test display of category children, no nesting, no products"""
        anon_user = AnonymousUser()

        scenarios = [
            (True, True, 2),
            (True, False, 1),
            (False, True, 1),
            (False, False, 1),
        ]
        for published, visible, result in scenarios:
            with self.subTest(f"published: {published}, visible: {visible}"):
                root_category = CategoryFactory()
                # sanity check: one category is always visible
                root_category.add_child(
                    slug=get_random_string(length=8),
                    published=True,
                    visible_for_anonymous=True,
                )
                root_category.add_child(
                    slug=f"child2-published-{published}-visible-{visible}",
                    published=published,
                    visible_for_anonymous=visible,
                )

                res = _get_category_data_for_user(root_category, anon_user)

                self.assertEqual(len(res["sub_categories"]), result)

    def test_display_category_products(self):
        """Test display of category products, no children"""
        anon_user = AnonymousUser()

        scenarios = [(True, 2), (False, 1)]
        for published, result in scenarios:
            with self.subTest(f"published: {published}"):
                root_category = CategoryFactory()
                # sanity check: one product is always visible
                ProductFactory(
                    name=get_random_string(length=8),
                    categories=(root_category,),
                )
                ProductFactory(
                    name=get_random_string(length=8),
                    categories=(root_category,),
                    published=published,
                )

                res = _get_category_data_for_user(root_category, anon_user)

                self.assertEqual(len(res["products"]), result)

    def test_display_categories_nested(self):
        """Test display of nested category structure"""
        anon_user = AnonymousUser()

        root_category = CategoryFactory()
        # children
        root_child1 = root_category.add_child(
            name="root child 1",
            slug="root-child-1",
            published=True,
            visible_for_anonymous=True,
        )
        root_child2 = root_category.add_child(
            name="root child 2",
            slug="root-child-2",
            published=True,
            visible_for_anonymous=True,
        )
        root_category.add_child(
            name="root child invisible",
            slug="root-child-invisible",
            published=True,
            visible_for_anonymous=False,
        )
        # nested children
        nested_child_1 = root_child1.add_child(
            name="nested child 1",
            slug="nested-child-1",
            published=True,
            visible_for_anonymous=True,
        )
        nested_child_2 = root_child1.add_child(
            name="nested child 2",
            slug="nested-child-2",
            published=True,
            visible_for_anonymous=True,
        )
        # products
        prod1 = ProductFactory(
            name="prod1",
            categories=(nested_child_1,),
            published=True,
        )
        ProductFactory(
            name="prod2",
            categories=(nested_child_1,),
            published=False,
        )

        res = _get_category_data_for_user(root_category, anon_user)

        # Unfortunately we cannot use `self.assertEqual` on `res` since
        # `res` contains empty instances of `ProductQueryset` for which
        # `==` gives the wrong result; hence we need to resort to
        # piecemeal asserts

        # root
        self.assertEqual(res["category"], root_category)
        self.assertEqual(list(res["products"]), [])

        # sub categories level 1
        sub_categories = res["sub_categories"]
        self.assertEqual(len(sub_categories), 2)

        child1 = sub_categories[0]
        self.assertEqual(child1["category"], root_child1)
        self.assertEqual(list(child1["products"]), [])

        child2 = sub_categories[1]
        self.assertEqual(child2["category"], root_child2)
        self.assertEqual(list(child2["products"]), [])

        # sub categories level 2
        sub_sub_categories = child1["sub_categories"]
        self.assertEqual(len(sub_sub_categories), 2)

        nested_1 = sub_sub_categories[0]
        self.assertEqual(nested_1["category"], nested_child_1)
        self.assertEqual(list(nested_1["products"]), [prod1])

        nested_2 = sub_sub_categories[1]
        self.assertEqual(nested_2["category"], nested_child_2)
        self.assertEqual(list(nested_2["products"]), [])

    def test_display_category_visibility(self):
        """Test restriction of visibility for different users"""
        anon_user = AnonymousUser()
        digid_user = DigidUserFactory()
        eherkenning_user = eHerkenningUserFactory()

        scenarios_anon = [
            (True, True, True, 2),
            (True, True, False, 2),
            (True, False, True, 2),
            (True, False, False, 2),
            (False, True, True, 1),
            (False, True, False, 1),
            (False, False, True, 1),
            (False, False, False, 1),
        ]
        for visible_anon, visible_citizen, visible_eh, res_anon in scenarios_anon:
            with self.subTest(
                f"Scenario for anon user: {visible_anon}, {visible_citizen}, {visible_eh}"
            ):
                root_category = CategoryFactory()
                root_category.add_child(
                    name="root child 1",
                    slug=get_random_string(length=8),
                    published=True,
                    visible_for_anonymous=True,
                    visible_for_citizens=True,
                    visible_for_companies=True,
                )
                root_category.add_child(
                    name="root child 2",
                    slug=get_random_string(length=8),
                    published=True,
                    visible_for_anonymous=visible_anon,
                    visible_for_citizens=visible_citizen,
                    visible_for_companies=visible_eh,
                )

                res = _get_category_data_for_user(root_category, anon_user)

                self.assertEqual(len(res["sub_categories"]), res_anon)

        scenarios_citizen = [
            (True, True, True, 2),
            (True, True, False, 2),
            (True, False, True, 1),
            (True, False, False, 1),
            (False, True, True, 2),
            (False, True, False, 2),
            (False, False, True, 1),
            (False, False, False, 1),
        ]
        for visible_anon, visible_citizen, visible_eh, res_citizen in scenarios_citizen:
            with self.subTest(
                f"Scenario for anon user: {visible_anon}, {visible_citizen}, {visible_eh}"
            ):
                root_category = CategoryFactory()
                root_category.add_child(
                    name="root child 1",
                    slug=get_random_string(length=8),
                    published=True,
                    visible_for_anonymous=True,
                    visible_for_citizens=True,
                    visible_for_companies=True,
                )
                root_category.add_child(
                    name="root child 2",
                    slug=get_random_string(length=8),
                    published=True,
                    visible_for_anonymous=visible_anon,
                    visible_for_citizens=visible_citizen,
                    visible_for_companies=visible_eh,
                )

                res = _get_category_data_for_user(root_category, digid_user)

                self.assertEqual(len(res["sub_categories"]), res_citizen)

        scenarios_company = [
            (True, True, True, 2),
            (True, True, False, 1),
            (True, False, True, 2),
            (True, False, False, 1),
            (False, True, True, 2),
            (False, True, False, 1),
            (False, False, True, 2),
            (False, False, False, 1),
        ]
        for visible_anon, visible_citizen, visible_eh, res_company in scenarios_company:
            with self.subTest(
                f"Scenario for anon user: {visible_anon}, {visible_citizen}, {visible_eh}"
            ):
                root_category = CategoryFactory()
                root_category.add_child(
                    name="root child 1",
                    slug=get_random_string(length=8),
                    published=True,
                    visible_for_anonymous=True,
                    visible_for_citizens=True,
                    visible_for_companies=True,
                )
                root_category.add_child(
                    name="root child 2",
                    slug=get_random_string(length=8),
                    published=True,
                    visible_for_anonymous=visible_anon,
                    visible_for_citizens=visible_citizen,
                    visible_for_companies=visible_eh,
                )

                res = _get_category_data_for_user(root_category, eherkenning_user)

                self.assertEqual(len(res["sub_categories"]), res_company)


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class SitemapViewTest(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.home = create_homepage()
        self.config = SiteConfiguration.objects.create(name="Test Site")

    def _link_list(self, response) -> list[tuple[str, str]]:
        """The sitemap's page links, as (label, href) pairs."""
        doc = PyQuery(response.content)
        return [
            (link.find(".link__text").text(), link.attr("href"))
            for link in doc.find(".sitemap__section:first-child a").items()
        ]

    def _links(self, response) -> dict[str, str]:
        """The sitemap's page links, as {label: href}."""
        return dict(self._link_list(response))

    def test_sitemap_renders_for_anonymous_user(self):
        response = self.client.get(reverse("sitemap:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, '<h1 class="utrecht-heading-1">Sitemap</h1>', html=True
        )

    def test_sitemap_shows_page_tree(self):
        about = api.create_page(
            "Over ons", "cms/fullwidth.html", "nl", parent=self.home
        )
        publish_page(about, "nl")
        team = api.create_page("Team", "cms/fullwidth.html", "nl", parent=about)
        publish_page(team, "nl")

        response = self.client.get(reverse("sitemap:index"))

        doc = PyQuery(response.content)
        nested = doc.find(
            ".sitemap__section:first-child .utrecht-unordered-list--nested"
        )
        self.assertEqual(nested.find(".link__text").text(), "Team")
        # also pages outside the main menu
        self.assertIn("Over ons", self._links(response))

    def test_page_set_not_to_be_in_sitemap_left_out(self):
        page = api.create_page("Bedankt", "cms/fullwidth.html", "nl", parent=self.home)
        publish_page(page, "nl")
        PagePlacement.objects.create(
            extended_object=PageContent._original_manager.get(page=page),
            in_sitemap=False,
        )

        response = self.client.get(reverse("sitemap:index"))

        self.assertNotIn("Bedankt", self._links(response))

    def test_sitemap_renders_for_authenticated_user(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("sitemap:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, '<h1 class="utrecht-heading-1">Sitemap</h1>', html=True
        )

    def test_sitemap_uses_cms_page_title(self):
        create_apphook_page(SitemapApphook, title="Overzicht van de site")

        response = self.client.get(reverse("sitemap:index"))

        self.assertContains(
            response,
            '<h1 class="utrecht-heading-1">Overzicht van de site</h1>',
            html=True,
        )
        self.assertContains(response, "<title>Overzicht van de site - ")

    def test_sitemap_does_not_list_itself(self):
        # in the footer, so it would otherwise be listed
        create_apphook_page(SitemapApphook, title="Overzicht van de site")

        response = self.client.get(reverse("sitemap:index"))

        self.assertNotIn("Overzicht van de site", self._links(response))

    def test_sitemap_includes_categories(self):
        cms_tools.create_apphook_page(ProductsApphook)
        category = CategoryFactory(published=True, visible_for_anonymous=True)

        response = self.client.get(reverse("sitemap:index"))

        self.assertEqual(response.status_code, 200)
        self.assertIn(category.name.encode(), response.content)

    def test_topics_page_listed_once_with_the_topics(self):
        cms_tools.create_apphook_page(
            ProductsApphook, title="Onderwerpen", parent_page=self.home
        )
        CategoryFactory(published=True, visible_for_anonymous=True)

        response = self.client.get(reverse("sitemap:index"))

        doc = PyQuery(response.content)
        labels = [link.text() for link in doc.find(".sitemap .link__text").items()]
        self.assertEqual(labels.count("Onderwerpen"), 1)
        self.assertNotIn("Onderwerpen", self._links(response))

    def test_topics_left_out_with_topics_page_set_not_to_be_in_sitemap(self):
        page = cms_tools.create_apphook_page(
            ProductsApphook, title="Onderwerpen", parent_page=self.home
        )
        PagePlacement.objects.update_or_create(
            extended_object=PageContent._original_manager.get(page=page),
            defaults={"in_sitemap": False},
        )
        category = CategoryFactory(published=True, visible_for_anonymous=True)

        response = self.client.get(reverse("sitemap:index"))

        sitemap_text = PyQuery(response.content).find(".sitemap").text()
        self.assertNotIn("Onderwerpen", sitemap_text)
        self.assertNotIn(category.name, sitemap_text)

    def test_topics_page_in_tree_without_topics(self):
        cms_tools.create_apphook_page(
            ProductsApphook, title="Onderwerpen", parent_page=self.home
        )

        response = self.client.get(reverse("sitemap:index"))

        self.assertIn("Onderwerpen", self._links(response))

    def _zelftest_page(self):
        cms_tools.create_apphook_page(ProductsApphook, parent_page=self.home)
        page = api.create_page("Zelftest", "cms/fullwidth.html", "nl", parent=self.home)
        publish_page(page, "nl")
        CommonExtension.objects.create(extended_object=page, section="zelftest")

    def test_zelftest_listed_with_the_services(self):
        self._zelftest_page()
        QuestionnaireStepFactory(published=True)

        response = self.client.get(reverse("sitemap:index"))

        self.assertEqual(
            self._links(response)["Zelftest"], reverse("products:questionnaire_list")
        )

    def test_zelftest_left_out_while_switched_off(self):
        self._zelftest_page()
        QuestionnaireStepFactory(published=True)
        ProfileConfig.objects.create(namespace="profile", selfdiagnose=False)

        response = self.client.get(reverse("sitemap:index"))

        self.assertNotIn("Zelftest", self._links(response))

    def test_sitemap_includes_homepage(self):
        response = self.client.get(reverse("sitemap:index"))

        self.assertEqual(self._links(response)["Home"], self.home.get_absolute_url())

    def test_sitemap_has_no_login_link(self):
        response = self.client.get(reverse("sitemap:index"))

        self.assertNotIn(reverse("login"), self._links(response).values())

    def test_sitemap_includes_menu_pages(self):
        page = create_apphook_page(
            CasesApphook,
            title="Mijn zaken",
            parent_page=self.home,
            extension_args={"access_level": AccessLevel.LOGGED_IN},
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("sitemap:index"))

        self.assertEqual(self._links(response)["Mijn zaken"], page.get_absolute_url())

    def test_sitemap_excludes_login_only_menu_pages_for_anonymous_user(self):
        create_apphook_page(
            CasesApphook,
            title="Mijn zaken",
            parent_page=self.home,
            extension_args={"access_level": AccessLevel.LOGGED_IN},
        )

        response = self.client.get(reverse("sitemap:index"))

        self.assertNotIn("Mijn zaken", self._links(response))

    def test_sitemap_excludes_unpublished_menu_pages(self):
        create_apphook_page(
            CasesApphook, title="Mijn zaken", parent_page=self.home, publish=False
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("sitemap:index"))

        self.assertNotIn("Mijn zaken", self._links(response))

    def test_sitemap_includes_account_pages_but_not_logout(self):
        page = create_apphook_page(
            ProfileApphook, title="Mijn profiel", parent_page=self.home
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("sitemap:index"))
        links = self._links(response)

        self.assertEqual(links["Mijn profiel"], page.get_absolute_url())
        self.assertNotIn(reverse("logout_confirm"), links.values())

    def _profile_with_notifications_page(self):
        profile = create_apphook_page(
            ProfileApphook, title="Mijn profiel", parent_page=self.home
        )
        notifications = api.create_page(
            "Meldingsvoorkeuren", "cms/fullwidth.html", "nl", parent=profile
        )
        publish_page(notifications, "nl")
        CommonExtension.objects.create(
            extended_object=notifications, section="meldingsvoorkeuren"
        )

    def test_sitemap_lists_notifications_under_profile(self):
        self._profile_with_notifications_page()
        self.client.force_login(self.user)

        response = self.client.get(reverse("sitemap:index"))

        doc = PyQuery(response.content)
        profile_item = doc.find(".sitemap__group > li").filter(
            lambda i, el: PyQuery(el).children("a").find(".link__text").text()
            == "Mijn profiel"
        )
        self.assertEqual(
            profile_item.find(".utrecht-unordered-list--nested a").attr("href"),
            reverse("profile:notifications"),
        )

    def test_sitemap_leaves_out_notifications_while_switched_off(self):
        self._profile_with_notifications_page()
        self.config.notifications_actions_enabled = False
        self.config.notifications_messages_enabled = False
        self.config.notifications_plans_enabled = False
        self.config.notifications_cases_enabled = False
        self.config.save()
        self.client.force_login(self.user)

        response = self.client.get(reverse("sitemap:index"))

        self.assertNotIn("Meldingsvoorkeuren", self._links(response))

    def test_sitemap_groups_home_and_account_pages_apart(self):
        self._profile_with_notifications_page()
        self.client.force_login(self.user)

        response = self.client.get(reverse("sitemap:index"))

        doc = PyQuery(response.content)
        groups = [
            [
                PyQuery(item).children("a").find(".link__text").text()
                for item in PyQuery(group).children("li")
            ]
            for group in doc.find(".sitemap__group")
        ]
        self.assertEqual(groups, [["Home"], ["Mijn profiel"]])

    def test_sitemap_groups_labelled(self):
        self._profile_with_notifications_page()
        privacy = api.create_page("Privacy", "cms/fullwidth.html", "nl")
        publish_page(privacy, "nl")
        place_in_footer(privacy)
        self.client.force_login(self.user)

        response = self.client.get(reverse("sitemap:index"))

        labels = [
            group.attr("aria-label")
            for group in PyQuery(response.content).find(".sitemap__group").items()
        ]
        self.assertEqual(labels, [None, "Account", "Over deze website"])

    def test_footer_page_under_homepage_listed_with_the_footer(self):
        create_apphook_page(CasesApphook, title="Mijn zaken", parent_page=self.home)
        privacy = api.create_page(
            "Privacy", "cms/fullwidth.html", "nl", parent=self.home
        )
        publish_page(privacy, "nl")
        place_in_footer(privacy)
        contact = api.create_page(
            "Contact", "cms/fullwidth.html", "nl", parent=self.home, in_navigation=True
        )
        publish_page(contact, "nl")
        place_in_footer(contact)
        self.client.force_login(DigidUserFactory())

        response = self.client.get(reverse("sitemap:index"))

        groups = {
            group.attr("aria-label"): [
                link.text() for link in group.find(".link__text").items()
            ]
            for group in PyQuery(response.content).find(".sitemap__group").items()
        }
        self.assertEqual(groups["Over deze website"], ["Privacy"])
        self.assertIn("Contact", groups["Diensten"])
        self.assertIn("Mijn zaken", groups["Diensten"])

    def test_topics_labelled(self):
        cms_tools.create_apphook_page(ProductsApphook, parent_page=self.home)
        CategoryFactory(published=True, visible_for_anonymous=True)

        response = self.client.get(reverse("sitemap:index"))

        topics = PyQuery(response.content).find(
            '.sitemap__section[aria-label="Onderwerpen"]'
        )
        self.assertEqual(
            topics.find("a").attr("href"), reverse("products:category_list")
        )

    def test_sitemap_lists_page_in_menu_and_footer_once(self):
        page = create_apphook_page(
            InboxApphook, title="Mijn berichten", parent_page=self.home
        )
        place_in_footer(page)
        self.client.force_login(self.user)

        response = self.client.get(reverse("sitemap:index"))

        labels = [label for label, _href in self._link_list(response)]
        self.assertEqual(labels.count("Mijn berichten"), 1)

    def test_sitemap_includes_footer_cms_pages(self):
        page = api.create_page(
            "Privacy Policy", "cms/fullwidth.html", "nl", in_navigation=True
        )
        publish_page(page, "nl")
        place_in_footer(page)

        response = self.client.get(reverse("sitemap:index"))

        self.assertIn("Privacy Policy", self._links(response))

    def test_sitemap_excludes_auth_required_footer_pages_for_anonymous(self):
        page = api.create_page(
            "Members Only", "cms/fullwidth.html", "nl", in_navigation=True
        )
        publish_page(page, "nl")
        CommonExtension.objects.create(
            extended_object=page, access_level=AccessLevel.LOGGED_IN
        )
        place_in_footer(page)

        response = self.client.get(reverse("sitemap:index"))

        self.assertNotIn("Members Only", self._links(response))

    def test_sitemap_includes_auth_required_footer_pages_for_authenticated(self):
        page = api.create_page(
            "Members Only", "cms/fullwidth.html", "nl", in_navigation=True
        )
        publish_page(page, "nl")
        CommonExtension.objects.create(
            extended_object=page, access_level=AccessLevel.LOGGED_IN
        )
        place_in_footer(page)
        self.client.force_login(self.user)

        response = self.client.get(reverse("sitemap:index"))

        self.assertIn("Members Only", self._links(response))

    def _add_bsn_or_kvk_footer_page(self):
        page = api.create_page(
            "Alleen DigiD", "cms/fullwidth.html", "nl", in_navigation=True
        )
        publish_page(page, "nl")
        CommonExtension.objects.create(
            extended_object=page, access_level=AccessLevel.VERIFIED
        )
        place_in_footer(page)

    def test_sitemap_excludes_bsn_or_kvk_footer_pages_for_user_without_bsn_or_kvk(
        self,
    ):
        self._add_bsn_or_kvk_footer_page()
        self.client.force_login(UserFactory(bsn="", kvk=""))

        response = self.client.get(reverse("sitemap:index"))

        self.assertNotIn("Alleen DigiD", self._links(response))

    def test_sitemap_includes_bsn_or_kvk_footer_pages_for_digid_user(self):
        self._add_bsn_or_kvk_footer_page()
        self.client.force_login(DigidUserFactory())

        response = self.client.get(reverse("sitemap:index"))

        self.assertIn("Alleen DigiD", self._links(response))
