from django.test import RequestFactory, SimpleTestCase

from open_inwoner.cms.navigation.services import RequestNavigation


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
