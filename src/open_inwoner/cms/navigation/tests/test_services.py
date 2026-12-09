from unittest import mock

from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import resolve, reverse

from open_inwoner.accounts.eherkenning_session import EHerkenningSessionContext
from open_inwoner.accounts.tests.factories import (
    UserFactory,
    eHerkenningUserFactory,
)
from open_inwoner.cms.navigation import conditions, requirements
from open_inwoner.cms.navigation.conditions import UserCondition, UserConditions
from open_inwoner.cms.navigation.manifest import AppNavigation
from open_inwoner.cms.navigation.requirements import Requirements
from open_inwoner.cms.navigation.services import (
    RequestNavigation,
    _collect_account_actions,
    _is_listed,
)
from open_inwoner.cms.navigation.types import CMSPageEntry, TopicEntry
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


class AccountActionsTests(TestCase):
    def _actions(self, user, *, restricted=False) -> list[str]:
        request = RequestFactory().get("/")
        request.user = user
        request.session = {
            EHerkenningSessionContext.KVK_BRANCH_RESTRICTION_SESSION_KEY: restricted
        }
        actions = _collect_account_actions(
            user, Requirements(), UserConditions(request)
        )
        return [action.name for action in actions]

    def test_login_for_anonymous_user(self):
        self.assertEqual(self._actions(AnonymousUser()), ["login"])

    def test_no_login_when_switched_off(self):
        config = SiteConfiguration.get_solo()
        config.login_show = False
        config.save()

        self.assertEqual(self._actions(AnonymousUser()), [])

    def test_logout_for_logged_in_user(self):
        self.assertEqual(self._actions(UserFactory()), ["logout"])
        self.assertEqual(self._actions(UserFactory(is_staff=True)), ["logout"])

    def test_switch_branch_for_eherkenning_user(self):
        user = eHerkenningUserFactory()

        self.assertEqual(self._actions(user), ["switch_branch", "logout"])
        self.assertEqual(self._actions(user, restricted=True), ["logout"])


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


HOME_PAGE = CMSPageEntry(id=1, title="Home", href="/", url_name="pages-root")
ABOUT_PAGE = CMSPageEntry(
    id=2, title="Over ons", href="/over-ons/", url_name="pages-details-by-slug"
)


@mock.patch("open_inwoner.cms.navigation.services._collect_topics", return_value=[])
class MobileMenuTests(TestCase):
    def _has_mobile_menu(self, children, *, path="/") -> bool:
        request = RequestFactory().get(path)
        request.user = AnonymousUser()
        request.resolver_match = resolve(path)
        with mock.patch(
            "open_inwoner.cms.navigation.services._collect_cms_page_tree",
            return_value=(HOME_PAGE, children),
        ):
            return RequestNavigation(request).has_mobile_menu

    def test_shown_with_pages_besides_home(self, _topics):
        # also for anonymous users from whom the topics are hidden
        config = SiteConfiguration.get_solo()
        config.hide_categories_from_anonymous_users = True
        config.save()

        self.assertTrue(self._has_mobile_menu([ABOUT_PAGE]))

    def test_shown_with_topics_only(self, _topics):
        _topics.return_value = [
            TopicEntry(slug="afval", name="Afval", href="/onderwerpen/afval/")
        ]

        with mock.patch.dict(
            requirements.REQUIREMENTS, {"products_published": lambda: True}
        ):
            self.assertTrue(self._has_mobile_menu([]))

    def test_not_shown_with_home_alone(self, _topics):
        self.assertFalse(self._has_mobile_menu([]))

    def test_not_shown_on_flows(self, _topics):
        self.assertFalse(self._has_mobile_menu([ABOUT_PAGE], path=reverse("login")))


# a page of this app is listed when "req" is met and (unless switched off for
# the page) "cond" holds
TEST_APPS = {
    "test": ("TestApphook", AppNavigation(requires="req", user_condition="cond"))
}


@mock.patch(
    "open_inwoner.cms.navigation.manifest.app_navigations", return_value=TEST_APPS
)
class IsListedTests(SimpleTestCase):
    def _is_listed(self, *, met: bool, holds: bool, condition_on=True) -> bool:
        with (
            mock.patch.dict(requirements.REQUIREMENTS, {"req": lambda: met}),
            mock.patch.dict(
                conditions.USER_CONDITIONS,
                {"cond": UserCondition("cond", lambda request: holds)},
            ),
        ):
            return _is_listed(
                "TestApphook",
                None,
                condition_on=condition_on,
                requirements=Requirements(),
                conditions=UserConditions(RequestFactory().get("/")),
            )

    def test_listed_when_requirement_met_and_condition_holds(self, _apps):
        self.assertTrue(self._is_listed(met=True, holds=True))

    def test_not_listed_when_condition_fails(self, _apps):
        self.assertFalse(self._is_listed(met=True, holds=False))

    def test_condition_switched_off_for_page(self, _apps):
        self.assertTrue(self._is_listed(met=True, holds=False, condition_on=False))

    def test_requirement_applies_whatever_the_condition(self, _apps):
        self.assertFalse(self._is_listed(met=False, holds=True, condition_on=False))
