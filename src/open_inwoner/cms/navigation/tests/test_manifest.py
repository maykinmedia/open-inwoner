from importlib import import_module
from unittest import mock

from django.test import SimpleTestCase
from django.urls import ResolverMatch, URLPattern, URLResolver, get_resolver, reverse

from cms.apphook_pool import apphook_pool

from open_inwoner.cms.navigation.conditions import USER_CONDITIONS
from open_inwoner.cms.navigation.manifest import (
    ACCOUNT_ACTIONS,
    SITE_NAVIGATION,
    AppNavigation,
    Section,
    app_navigations,
    classify,
    help_text_field,
    qualified_url_name,
    required_for,
    user_conditions_for,
)
from open_inwoner.cms.navigation.requirements import REQUIREMENTS
from open_inwoner.cms.navigation.types import Route
from open_inwoner.configurations.models import SiteConfiguration

# Routes that render no page of the site, so need no navigation: the admin, APIs,
# callbacks of the login providers and other machine endpoints
NOT_SITE_PAGES = (
    "admin/",
    "api/",
    "api-auth/",
    "csp/",
    "prosemirror/",
    "oidc/",
    "digid-oidc/",
    "eherkenning-oidc/",
    "eidas-oidc/",
    "digid/",
    "eherkenning/",
    "metadata/",
    "cms-plugins/",
    "_healthz/",
    "mail-editor/",
    "silk/",
    "__debug__/",
    "^.well-known/",
    "^static/",
    "^media/",
)


def _named_routes(patterns, namespaces=(), prefix=""):
    """(path, qualified URL name) of every named route below `patterns`."""
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            nested = namespaces + ((pattern.namespace,) if pattern.namespace else ())
            yield from _named_routes(
                pattern.url_patterns, nested, prefix + str(pattern.pattern)
            )
        elif isinstance(pattern, URLPattern) and pattern.name:
            yield prefix + str(pattern.pattern), ":".join((*namespaces, pattern.name))


def _app_routes(app) -> set[str]:
    routes = set()
    for module in app.get_urls():
        patterns = import_module(module).urlpatterns
        routes |= {
            name for _path, name in _named_routes(patterns, namespaces=(app.app_name,))
        }
    return routes


class ClassifyTests(SimpleTestCase):
    def test_view_of_an_app(self):
        self.assertEqual(classify("cases:case_detail"), Route(app="CasesApphook"))

    def test_view_of_a_section(self):
        self.assertEqual(
            classify("cases:contactmoment_detail"),
            Route(app="CasesApphook", section="contactmomenten"),
        )

    def test_flow_of_an_app(self):
        self.assertEqual(
            classify("profile:registration_necessary"),
            Route(app="ProfileApphook", is_flow=True),
        )

    def test_page_outside_apps(self):
        self.assertEqual(classify("search:search"), Route())

    def test_flow_outside_apps(self):
        self.assertEqual(classify("kvk:branches"), Route(is_flow=True))

    def test_unlisted_route_outside_apps_is_a_flow(self):
        self.assertEqual(classify("nieuw"), Route(is_flow=True))

    def test_unresolved_path_shows_navigation(self):
        self.assertEqual(classify(None), Route())


class RequiredForTests(SimpleTestCase):
    def test_app_page(self):
        self.assertEqual(required_for("FAQApphook", None), ("faq_questions_exist",))

    def test_app_without_requirement(self):
        self.assertEqual(required_for("CasesApphook", None), ())

    def test_section_page(self):
        self.assertEqual(
            required_for(None, "contactmomenten"), ("profile_section:questions",)
        )

    def test_page_without_app_or_section(self):
        self.assertEqual(required_for(None, None), ())


# an app with a user condition, and a section with one of its own
TEST_APPS = {
    "test": (
        "TestApphook",
        AppNavigation(
            user_condition="for_app",
            sections=(
                Section(
                    name="test-section",
                    label="Test",
                    route="test:section",
                    user_condition="for_section",
                ),
            ),
        ),
    ),
}


@mock.patch(
    "open_inwoner.cms.navigation.manifest.app_navigations", return_value=TEST_APPS
)
class UserConditionsForTests(SimpleTestCase):
    def test_app_page(self, _apps):
        self.assertEqual(user_conditions_for("TestApphook", None), ("for_app",))

    def test_section_page(self, _apps):
        self.assertEqual(
            user_conditions_for(None, "test-section"), ("for_app", "for_section")
        )

    def test_page_without_app_or_section(self, _apps):
        self.assertEqual(user_conditions_for(None, None), ())
        self.assertEqual(user_conditions_for("OtherApphook", None), ())


class DeclaredUserConditionsTests(SimpleTestCase):
    def test_benefits_only_for_users_with_benefits(self):
        self.assertEqual(user_conditions_for("SSDApphook", None), ("has_benefits",))


class HelpTextFieldTests(SimpleTestCase):
    def test_route_of_an_app(self):
        self.assertEqual(help_text_field("profile:detail"), "account_help_text")

    def test_route_outside_apps(self):
        self.assertEqual(help_text_field("pages-root"), "home_help_text")

    def test_route_without_help_text(self):
        self.assertIsNone(help_text_field("profile:edit"))
        self.assertIsNone(help_text_field("login"))

    def test_unresolved_path(self):
        self.assertIsNone(help_text_field(None))


class ManifestTests(SimpleTestCase):
    def test_every_apphook_declares_its_navigation(self):
        for name, _label in apphook_pool.get_apphooks():
            app = apphook_pool.get_apphook(name)
            with self.subTest(apphook=name):
                self.assertIsInstance(getattr(app, "navigation", None), AppNavigation)

    def test_declared_routes_exist_in_their_app(self):
        for name, _label in apphook_pool.get_apphooks():
            app = apphook_pool.get_apphook(name)
            declared = set(app.navigation.flows) | set(app.navigation.help_texts)
            for section in app.navigation.sections:
                declared |= section.all_routes
            with self.subTest(apphook=name):
                self.assertLessEqual(declared, _app_routes(app))

    def test_requirements_exist(self):
        names = set()
        for _apphook, navigation in app_navigations().values():
            names.add(navigation.requires)
            names |= {section.requires for section in navigation.sections}

        self.assertLessEqual(names - {None}, set(REQUIREMENTS))

    def test_user_conditions_exist(self):
        names = {action.user_condition for action in ACCOUNT_ACTIONS}
        for _apphook, navigation in app_navigations().values():
            names.add(navigation.user_condition)
            names |= {section.user_condition for section in navigation.sections}

        self.assertLessEqual(names - {None}, set(USER_CONDITIONS))

    def test_account_actions(self):
        names = [action.name for action in ACCOUNT_ACTIONS]
        self.assertEqual(len(names), len(set(names)))

        for action in ACCOUNT_ACTIONS:
            with self.subTest(action=action.name):
                reverse(action.route)
                self.assertIn(action.requires, {None, *REQUIREMENTS})

    def test_section_names_unique(self):
        names = [
            section.name
            for _apphook, navigation in app_navigations().values()
            for section in navigation.sections
        ]

        self.assertEqual(len(names), len(set(names)))

    def test_every_site_route_classified(self):
        """
        Every route outside the apps is listed as a page or a flow, so a new view
        doesn't silently get the wrong navigation.
        """
        app_namespaces = set(app_navigations())
        listed = SITE_NAVIGATION.pages | SITE_NAVIGATION.flows

        unclassified = {
            name
            for path, name in _named_routes(get_resolver().url_patterns)
            if not path.startswith(NOT_SITE_PAGES)
            and name.split(":")[0] not in app_namespaces
            and name not in listed
        }

        self.assertEqual(unclassified, set())

    def test_site_help_texts_for_site_pages(self):
        self.assertLessEqual(set(SITE_NAVIGATION.help_texts), SITE_NAVIGATION.pages)

    def test_help_texts_name_site_configuration_fields(self):
        fields = {field.name for field in SiteConfiguration._meta.get_fields()}
        help_texts = [SITE_NAVIGATION.help_texts] + [
            navigation.help_texts for _apphook, navigation in app_navigations().values()
        ]

        for field_name in {name for texts in help_texts for name in texts.values()}:
            with self.subTest(field=field_name):
                self.assertIn(field_name, fields)

    def test_site_route_not_both_page_and_flow(self):
        self.assertEqual(SITE_NAVIGATION.pages & SITE_NAVIGATION.flows, set())


class QualifiedUrlNameTests(SimpleTestCase):
    @staticmethod
    def _match(url_name, app_names=(), namespaces=None):
        return ResolverMatch(
            lambda request: None,
            (),
            {},
            url_name=url_name,
            app_names=app_names,
            namespaces=app_names if namespaces is None else namespaces,
        )

    def test_name_without_namespace(self):
        self.assertEqual(qualified_url_name(self._match("login")), "login")

    def test_name_with_namespaces(self):
        match = self._match("detail", app_names=["cases", "contactmomenten"])

        self.assertEqual(qualified_url_name(match), "cases:contactmomenten:detail")

    def test_instance_namespace_of_its_own(self):
        match = self._match("index", app_names=["cases"], namespaces=["mijn-zaken"])

        self.assertEqual(qualified_url_name(match), "cases:index")

    def test_unnamed_pattern(self):
        self.assertIsNone(qualified_url_name(self._match(None)))

    def test_unnamed_pattern_with_namespace(self):
        self.assertIsNone(qualified_url_name(self._match(None, app_names=["cases"])))
