from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import override_settings
from django.urls import reverse

from django_webtest import WebTest

from open_inwoner.cms.faq.cms_apps import FAQApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.pdc.models import Question

from .factories import CategoryFactory, ProductFactory, QuestionFactory


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class TestGeneralFAQ(WebTest):
    def test_model_constraints_disallows_both_product_and_category(self):
        product = ProductFactory()
        category = CategoryFactory()
        question = Question(product=product, category=category)

        with self.assertRaises(IntegrityError):
            question.save()

    def test_model_clean_disallows_both_product_and_category(self):
        product = ProductFactory()
        category = CategoryFactory()
        question = Question(product=product, category=category)

        with self.assertRaises(ValidationError) as context:
            question.clean()

        self.assertEqual(
            set(context.exception.error_dict.keys()), {"product", "category"}
        )

    def test_general_faq_view_only_lists_general_questions(self):
        question = QuestionFactory(question="General question")

        product = ProductFactory()
        QuestionFactory(question="Product question", product=product)

        category = CategoryFactory()
        QuestionFactory(question="Category question", category=category)

        response = self.app.get(reverse("faq:index"))

        self.assertContains(response, question.question)

        # Only our general question
        self.assertEqual(list(response.context["faqs"]), [question])

    def test_general_faq_view_shows_message_without_general_questions(self):
        QuestionFactory(question="Product question", product=ProductFactory())

        response = self.app.get(reverse("faq:index"))

        self.assertNotContains(response, "Product question")
        self.assertContains(response, "Er zijn op dit moment geen veelgestelde vragen.")

    def test_general_faq_view_uses_cms_page_title(self):
        cms_tools.create_homepage()
        cms_tools.create_apphook_page(FAQApphook, title="Vragen en antwoorden")

        response = self.app.get(reverse("faq:index"))

        self.assertEqual(response.pyquery("h1").text(), "Vragen en antwoorden")
        self.assertIn("Vragen en antwoorden", response.pyquery("title").text())

    def test_general_faq_view_falls_back_to_default_title_without_cms_page(self):
        response = self.app.get(reverse("faq:index"))

        self.assertEqual(response.pyquery("h1").text(), "Veelgestelde vragen")
