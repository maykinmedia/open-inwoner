from unittest import mock

from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, SimpleTestCase, TestCase

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.navigation import requirements
from open_inwoner.cms.navigation.services import RequestNavigation
from open_inwoner.cms.navigation.types import TopicEntry
from open_inwoner.configurations.models import SiteConfiguration


class FromContextTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get("/")

    def test_navigation_from_context(self):
        navigation = RequestNavigation(self.request)

        result = RequestNavigation.from_context(
            {"request": self.request, "site_navigation": navigation}
        )

        self.assertIs(result, navigation)

    def test_new_navigation_without_context_processors(self):
        result = RequestNavigation.from_context({"request": self.request})

        self.assertIsInstance(result, RequestNavigation)
        self.assertIs(result.request, self.request)

    def test_other_value_under_the_same_name_raises(self):
        with self.assertRaisesMessage(TypeError, "is a dict, expected"):
            RequestNavigation.from_context(
                {"request": self.request, "site_navigation": {}}
            )


@mock.patch(
    "open_inwoner.cms.navigation.services._collect_topics",
    return_value=[TopicEntry(slug="afval", name="Afval", href="/onderwerpen/afval/")],
)
class TopicsTests(TestCase):
    def _topic_keys(self, user, *, products_published=True) -> list[str]:
        request = RequestFactory().get("/")
        request.user = user
        with mock.patch.dict(
            requirements.REQUIREMENTS,
            {"products_published": lambda: products_published},
        ):
            return [item.key for item in RequestNavigation(request).topics]

    def test_topics_shown(self, _collect):
        self.assertEqual(self._topic_keys(AnonymousUser()), ["topic:afval"])

    def test_topics_hidden_without_products_page(self, _collect):
        self.assertEqual(self._topic_keys(UserFactory(), products_published=False), [])

    def test_topics_hidden_from_anonymous_users_when_configured(self, _collect):
        config = SiteConfiguration.get_solo()
        config.hide_categories_from_anonymous_users = True
        config.save()

        self.assertEqual(self._topic_keys(AnonymousUser()), [])
        self.assertEqual(self._topic_keys(UserFactory()), ["topic:afval"])
