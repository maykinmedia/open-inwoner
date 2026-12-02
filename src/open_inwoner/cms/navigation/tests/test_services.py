from django.test import RequestFactory, SimpleTestCase
from django.urls import ResolverMatch

from open_inwoner.cms.navigation.services import (
    RequestNavigation,
    _qualified_url_name,
)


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


class QualifiedUrlNameTests(SimpleTestCase):
    @staticmethod
    def _match(url_name, namespaces=()):
        return ResolverMatch(
            lambda request: None, (), {}, url_name=url_name, namespaces=namespaces
        )

    def test_name_without_namespace(self):
        self.assertEqual(_qualified_url_name(self._match("login")), "login")

    def test_name_with_namespaces(self):
        match = self._match("detail", namespaces=["cases", "contactmomenten"])

        self.assertEqual(_qualified_url_name(match), "cases:contactmomenten:detail")

    def test_unnamed_pattern(self):
        self.assertIsNone(_qualified_url_name(self._match(None)))

    def test_unnamed_pattern_with_namespace(self):
        self.assertIsNone(_qualified_url_name(self._match(None, namespaces=["cases"])))
