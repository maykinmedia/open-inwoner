from django.conf import settings
from django.test import override_settings
from django.urls import reverse

from django_webtest import WebTest

from open_inwoner.accounts.tests.factories import (
    DigidUserFactory,
    UserFactory,
    eHerkenningUserFactory,
)
from open_inwoner.cms.products.cms_apps import ProductsApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.questionnaire.tests.factories import QuestionnaireStepFactory

from .factories import CategoryFactory

PATCHED_MIDDLEWARE = [
    m
    for m in settings.MIDDLEWARE
    if m != "open_inwoner.kvk.middleware.KvKLoginMiddleware"
]


@override_settings(
    ROOT_URLCONF="open_inwoner.cms.tests.urls", MIDDLEWARE=PATCHED_MIDDLEWARE
)
class TestPublishedCategories(WebTest):
    def setUp(self):
        self.user = UserFactory()
        self.digid_user = DigidUserFactory()
        self.eherkenning_user = eHerkenningUserFactory()
        self.published1 = CategoryFactory(
            path="0001",
            name="First one",
            slug="first-one",
            visible_for_anonymous=True,
            visible_for_citizens=False,
            visible_for_companies=False,
        )
        self.published2 = CategoryFactory(
            path="0002",
            name="Second one",
            slug="second-one",
            visible_for_anonymous=True,
            visible_for_citizens=True,
            visible_for_companies=False,
        )
        self.published3 = CategoryFactory(
            path="0003",
            name="Third one",
            slug="third-one",
            visible_for_anonymous=False,
            visible_for_citizens=False,
            visible_for_companies=True,
        )
        self.published4 = CategoryFactory(
            path="0004",
            name="Fourth one",
            slug="fourth-one",
            visible_for_anonymous=False,
            visible_for_citizens=True,
            visible_for_companies=True,
        )
        self.draft1 = CategoryFactory(
            path="0005", name="Fifth one", slug="fifth-one", published=False
        )
        self.draft2 = CategoryFactory(
            path="0006", name="Sixth one", slug="sixth-one", published=False
        )
        self.subcategory = CategoryFactory.build(
            name="foo",
            visible_for_anonymous=True,
            visible_for_citizens=True,
            visible_for_companies=True,
        )
        # Subcategories should not show up
        self.published2.add_child(instance=self.subcategory)
        cms_tools.create_homepage()

    def test_only_published_categories_exist_in_breadcrumbs_when_anonymous(self):
        cms_tools.create_apphook_page(ProductsApphook)

        response = self.app.get("/")
        self.assertEqual(
            [topic.label for topic in response.context["site_navigation"].topics],
            [self.published1.name, self.published2.name],
        )

    def test_only_published_categories_exist_in_breadcrumbs_when_logged_in_with_digid(
        self,
    ):
        cms_tools.create_apphook_page(ProductsApphook)

        response = self.app.get("/", user=self.digid_user)
        self.assertEqual(
            [topic.label for topic in response.context["site_navigation"].topics],
            [self.published2.name, self.published4.name],
        )

    def test_only_published_categories_exist_in_breadcrumbs_when_logged_in_with_eherkenning(
        self,
    ):
        cms_tools.create_apphook_page(ProductsApphook)

        response = self.app.get("/", user=self.eherkenning_user)
        self.assertEqual(
            [topic.label for topic in response.context["site_navigation"].topics],
            [self.published3.name, self.published4.name],
        )

    def test_only_published_categories_exist_in_list_page_when_anonymous(self):
        response = self.app.get(reverse("products:category_list"))
        self.assertEqual(
            list(response.context["categories"]), [self.published1, self.published2]
        )

    def test_only_published_categories_exist_in_list_page_when_logged_in_with_digid(
        self,
    ):
        response = self.app.get(reverse("products:category_list"), user=self.digid_user)
        self.assertEqual(
            list(response.context["categories"]), [self.published2, self.published4]
        )

    def test_only_published_categories_exist_in_list_page_when_logged_in_with_erherkenning(
        self,
    ):
        response = self.app.get(
            reverse("products:category_list"), user=self.eherkenning_user
        )
        self.assertEqual(
            list(response.context["categories"]), [self.published3, self.published4]
        )

    def test_only_published_subcategories_exist_in_detail_page_when_anonymous(self):
        descendent1 = self.published1.add_child(
            path="00010001", name="first-child", slug="first-child", published=True
        )
        descendent2 = self.published1.add_child(
            path="00010002", name="second-child", slug="second-child", published=False
        )
        response = self.app.get(
            reverse("products:category_detail", kwargs={"slug": self.published1.slug})
        )
        self.assertEqual(list(response.context["subcategories"]), [descendent1])

    def test_only_published_subcategories_exist_in_detail_page_when_logged_in_with_digid(
        self,
    ):
        descendent1 = self.published4.add_child(
            path="00010003", name="first-child-2", slug="first-child-2", published=True
        )
        descendent2 = self.published4.add_child(
            path="00010004",
            name="second-child-2",
            slug="second-child-2",
            published=False,
        )
        response = self.app.get(
            reverse("products:category_detail", kwargs={"slug": self.published4.slug}),
            user=self.digid_user,
        )
        self.assertEqual(list(response.context["subcategories"]), [descendent1])

    def test_only_published_subcategories_exist_in_detail_page_when_logged_in_with_eherkenning(
        self,
    ):
        descendent1 = self.published3.add_child(
            path="00010003", name="first-child-2", slug="first-child-2", published=True
        )
        descendent2 = self.published3.add_child(
            path="00010004",
            name="second-child-2",
            slug="second-child-2",
            published=False,
        )
        response = self.app.get(
            reverse("products:category_detail", kwargs={"slug": self.published3.slug}),
            user=self.eherkenning_user,
        )
        self.assertEqual(list(response.context["subcategories"]), [descendent1])

    def test_auto_redirect_to_link(self):
        category = CategoryFactory(
            path="1234",
            name="redirect",
            slug="redirect",
            auto_redirect_to_link="http://www.example.com",
        )

        response = self.app.get(
            reverse("products:category_detail", kwargs={"slug": category.slug})
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "http://www.example.com")

    def test_only_published_categories_exist_in_my_categories_page(self):
        response = self.app.get(reverse("profile:categories"), user=self.user)
        self.assertEqual(
            list(response.context["form"].fields["selected_categories"].queryset.all()),
            [
                self.published1,
                self.published2,
                self.subcategory,
                self.published3,
                self.published4,
            ],
        )


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class TestHighlightedQuestionnaire(WebTest):
    def setUp(self):
        self.category = CategoryFactory()
        self.questionnaire = QuestionnaireStepFactory(
            path="0001", category=self.category
        )
        self.highlighted_questionnaire_1 = QuestionnaireStepFactory(
            path="0003", category=self.category, highlighted=True
        )
        self.highlighted_questionnaire_2 = QuestionnaireStepFactory(
            path="0004", category=self.category, highlighted=True
        )
        self.highlighted_questionnaire_3 = QuestionnaireStepFactory(
            path="0005", category=self.category, highlighted=True
        )

    def test_all_questionnaires_are_shown_on_anonymous_category_detailed_page(self):
        response = self.app.get(
            reverse("products:category_detail", kwargs={"slug": self.category.slug})
        )
        self.assertEqual(
            list(response.context["questionnaire_roots"]),
            [
                self.questionnaire,
                self.highlighted_questionnaire_1,
                self.highlighted_questionnaire_2,
                self.highlighted_questionnaire_3,
            ],
        )

    def test_all_questionnaires_are_shown_on_user_category_detailed_page(self):
        user = UserFactory()
        response = self.app.get(
            reverse("products:category_detail", kwargs={"slug": self.category.slug}),
            user=user,
        )
        self.assertEqual(
            list(response.context["questionnaire_roots"]),
            [
                self.questionnaire,
                self.highlighted_questionnaire_1,
                self.highlighted_questionnaire_2,
                self.highlighted_questionnaire_3,
            ],
        )
