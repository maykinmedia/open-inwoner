from unittest.mock import MagicMock, patch

from django.contrib.auth.models import AnonymousUser
from django.contrib.contenttypes.models import ContentType
from django.contrib.sessions.backends.db import SessionStore
from django.core.exceptions import ImproperlyConfigured
from django.db import connection
from django.template import Context
from django.test import RequestFactory, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import Resolver404, resolve, reverse
from django.utils import translation

from cms import api
from cms.models import PageContent
from cms.test_utils.testcases import CMSTestCase
from cms.toolbar.toolbar import CMSToolbar
from djangocms_versioning.constants import DRAFT
from djangocms_versioning.models import Version

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.context_processors import site_navigation
from open_inwoner.cms.extensions.constants import IndicatorChoices
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.faq.cms_apps import FAQApphook
from open_inwoner.cms.navigation import conditions, services
from open_inwoner.cms.navigation.conditions import UserCondition, UserConditions
from open_inwoner.cms.navigation.manifest import AppNavigation
from open_inwoner.cms.navigation.requirements import Requirements
from open_inwoner.cms.profile.cms_appconfig import ProfileConfig
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.tests.cms_tools import create_apphook_page, publish_page
from open_inwoner.components.templatetags.menu import react_sidenav_data
from open_inwoner.pdc.tests.factories import QuestionFactory


@override_settings(
    CMS_PERMISSION=False,
    ROOT_URLCONF="open_inwoner.components.tests.test_urls",
    LANGUAGE_CODE="nl",
    LANGUAGES=[("nl", "Dutch"), ("en", "English")],
    USE_I18N=True,
)
class TestSideNavigationMenuFactory(CMSTestCase):
    def setUp(self):
        super().setUp()
        self.factory = RequestFactory()
        self.regular_user = UserFactory(is_staff=False)
        self.staff_user = UserFactory(is_staff=True)

        # Create home page with correct reverse_id
        self.home_page = api.create_page(
            "Home",
            "cms/fullwidth.html",
            "nl",
            reverse_id="home",
            in_navigation=True,
            slug="home",
        )
        publish_page(self.home_page, "nl")

    def _get_request(self, user=None, path="/"):
        request = self.factory.get(path)
        request.user = user or self.regular_user
        request.session = SessionStore()
        request.session.create()
        request.toolbar = CMSToolbar(request)

        # Simulate Django's URL resolution middleware
        try:
            request.resolver_match = resolve(path)
        except Resolver404:
            request.resolver_match = None

        return request

    def _get_menu_data(self, user, path="/"):
        with translation.override("nl"):
            context = Context(site_navigation(self._get_request(user=user, path=path)))
            return react_sidenav_data(context)

    def _home_item(self, current=False):
        return {
            "href": self.home_page.get_absolute_url(),
            "label": "Home",
            "icon": "home",
            "current": current,
            "counter": None,
        }

    def test_home_page_is_first_menu_item(self):
        child_page = api.create_page(
            "Child Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(child_page, "nl")

        menu_data = self._get_menu_data(
            self.regular_user, path=self.home_page.get_absolute_url()
        )

        self.assertEqual(menu_data[0], self._home_item(current=True))
        self.assertEqual([item["label"] for item in menu_data], ["Home", "Child Page"])

    def test_menu_follows_page_tree_order(self):
        pages = {}
        for title in ("Eerste", "Tweede", "Derde"):
            pages[title] = api.create_page(
                title,
                "cms/fullwidth.html",
                "nl",
                parent=self.home_page,
                in_navigation=True,
            )
            publish_page(pages[title], "nl")
        # tree order differs from creation order
        pages["Derde"].move_page(self.home_page, position="first-child")

        menu_data = self._get_menu_data(self.regular_user)

        self.assertEqual(
            [item["label"] for item in menu_data],
            ["Home", "Derde", "Eerste", "Tweede"],
        )

    def test_faq_page_is_a_regular_menu_item(self):
        faq_page = create_apphook_page(
            FAQApphook,
            title="Veelgestelde vragen",
            extension_args={"menu_icon": "quiz"},
            parent_page=self.home_page,
        )
        # listed once there are general questions
        QuestionFactory()

        menu_data = self._get_menu_data(self.regular_user)

        self.assertEqual(
            menu_data,
            [
                self._home_item(),
                {
                    "href": faq_page.get_absolute_url(),
                    "label": "Veelgestelde vragen",
                    "icon": "quiz",
                    "current": False,
                    "counter": None,
                },
            ],
        )

    def test_menu_follows_in_navigation(self):
        hidden_page = api.create_page(
            "Hidden Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=False,
        )
        publish_page(hidden_page, "nl")
        child_page = api.create_page(
            "Child Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(child_page, "nl")

        menu_data = self._get_menu_data(self.regular_user)

        self.assertEqual([item["label"] for item in menu_data], ["Home", "Child Page"])

    def test_menu_without_homepage_when_it_is_not_in_navigation(self):
        PageContent._original_manager.filter(page=self.home_page).update(
            in_navigation=False
        )
        for title in ("First Page", "Second Page"):
            page = api.create_page(
                title,
                "cms/fullwidth.html",
                "nl",
                parent=self.home_page,
                in_navigation=True,
            )
            publish_page(page, "nl")

        menu_data = self._get_menu_data(self.regular_user)

        self.assertEqual(
            [item["label"] for item in menu_data], ["First Page", "Second Page"]
        )

    def test_menu_when_site_root_is_not_in_navigation(self):
        # the CMS then detaches the pages below the site root from it
        self.home_page.set_as_homepage()
        PageContent._original_manager.filter(page=self.home_page).update(
            in_navigation=False
        )
        child_page = api.create_page(
            "Child Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(child_page, "nl")

        menu_data = self._get_menu_data(self.regular_user)

        self.assertEqual([item["label"] for item in menu_data], ["Child Page"])

    def test_app_page_listed_only_when_its_requirement_is_met(self):
        create_apphook_page(FAQApphook, title="FAQ", parent_page=self.home_page)
        child_page = api.create_page(
            "Child Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(child_page, "nl")

        # the FAQ page requires general questions
        menu_data = self._get_menu_data(self.regular_user)
        self.assertEqual([item["label"] for item in menu_data], ["Home", "Child Page"])

        QuestionFactory()
        menu_data = self._get_menu_data(self.regular_user)
        self.assertEqual(
            [item["label"] for item in menu_data], ["Home", "FAQ", "Child Page"]
        )

    def test_app_page_hidden_when_its_user_condition_fails(self):
        faq_page = create_apphook_page(
            FAQApphook, title="FAQ", parent_page=self.home_page
        )
        QuestionFactory()
        child_page = api.create_page(
            "Child Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(child_page, "nl")

        # the FAQ app with a condition that fails for every user
        apps = {
            FAQApphook.app_name: (
                FAQApphook.__name__,
                AppNavigation(requires="faq_questions_exist", user_condition="test"),
            )
        }
        with (
            patch(
                "open_inwoner.cms.navigation.manifest.app_navigations",
                return_value=apps,
            ),
            patch.dict(
                conditions.USER_CONDITIONS,
                {"test": UserCondition("test", lambda request: False)},
            ),
        ):
            menu_data = self._get_menu_data(self.regular_user)
            self.assertEqual(
                [item["label"] for item in menu_data], ["Home", "Child Page"]
            )

            # switched off for the page
            CommonExtension.objects.filter(extended_object=faq_page).update(
                user_specific_visibility_condition=False
            )
            menu_data = self._get_menu_data(self.regular_user)
            self.assertEqual(
                [item["label"] for item in menu_data], ["Home", "FAQ", "Child Page"]
            )

    # with the views of the apps at fixed paths
    @override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
    def test_section_page_leads_to_its_section_when_available(self):
        # not in the main menu itself
        create_apphook_page(ProfileApphook, parent_page=self.home_page)
        section_page = api.create_page(
            "Mijn afspraken",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(section_page, "nl")
        CommonExtension.objects.create(
            extended_object=section_page, section="afspraken"
        )

        # the appointments section of the profile is switched off by default (and
        # with only the homepage left, there is no menu)
        self.assertEqual(self._get_menu_data(self.regular_user), [])

        ProfileConfig.objects.update(appointments=True)
        appointments = reverse("profile:appointments")
        menu_data = self._get_menu_data(self.regular_user, path=appointments)
        self.assertEqual(
            menu_data[1],
            {
                "href": appointments,
                "label": "Mijn afspraken",
                "icon": None,
                "current": True,
                "counter": None,
            },
        )

    def test_menu_is_empty_when_homepage_has_no_children(self):
        menu_data = self._get_menu_data(self.regular_user)

        self.assertEqual(menu_data, [])

    def test_menu_icons_from_draft_page_common_extension(self):
        page_with_icon = api.create_page(
            "Page With Icon",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(page_with_icon, "nl")

        # Add CommonExtension to the draft version
        CommonExtension.objects.create(
            extended_object=page_with_icon,  # This is the draft version
            menu_icon="person",
        )

        # Regular user should see published page with icon
        regular_menu = self._get_menu_data(self.regular_user)
        expected_regular_menu = [
            self._home_item(),
            {
                "href": page_with_icon.get_absolute_url(),
                "label": "Page With Icon",
                "icon": "person",
                "current": False,
                "counter": None,
            },
        ]
        self.assertEqual(
            regular_menu,
            expected_regular_menu,
            msg="Regular user should see published page with icon from draft version CommonExtension",
        )

        # Staff user should see the same
        staff_menu = self._get_menu_data(self.staff_user)
        expected_staff_menu = [
            self._home_item(),
            {
                "href": page_with_icon.get_absolute_url(),
                "label": "Page With Icon",
                "icon": "person",
                "current": False,
                "counter": None,
            },
        ]
        self.assertEqual(
            staff_menu,
            expected_staff_menu,
            msg="Staff user should see same icon from draft version",
        )

    def test_menu_pages_without_common_extension_show_no_icon(self):
        page_without_icon = api.create_page(
            "Page Without Icon",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(page_without_icon, "nl")
        # Intentionally avoid creating a CommonExtension

        # Regular user should see page with null icon
        regular_menu = self._get_menu_data(self.regular_user)
        expected_regular_menu = [
            self._home_item(),
            {
                "href": page_without_icon.get_absolute_url(),
                "label": "Page Without Icon",
                "icon": None,
                "current": False,
                "counter": None,
            },
        ]
        self.assertEqual(
            regular_menu,
            expected_regular_menu,
            msg="Page without CommonExtension should show no icon",
        )

        # Staff user should see the same structure
        staff_menu = self._get_menu_data(self.staff_user)
        expected_staff_menu = [
            self._home_item(),
            {
                "href": page_without_icon.get_absolute_url(),
                "label": "Page Without Icon",
                "icon": None,
                "current": False,
                "counter": None,
            },
        ]
        self.assertEqual(
            staff_menu,
            expected_staff_menu,
            msg="Staff should see same structure with no icon",
        )

    def test_menu_icon_fallback_between_draft_and_public_versions(self):
        # Create page with icon on draft (most common)
        page_draft_icon = api.create_page(
            "Page Draft Icon",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(page_draft_icon, "nl")

        CommonExtension.objects.create(
            extended_object=page_draft_icon,
            menu_icon="draft_icon",
        )

        # Regular user should see icon from draft version CommonExtension
        regular_menu = self._get_menu_data(self.regular_user)
        expected_regular_menu = [
            self._home_item(),
            {
                "href": page_draft_icon.get_absolute_url(),
                "label": "Page Draft Icon",
                "icon": "draft_icon",
                "current": False,
                "counter": None,
            },
        ]
        self.assertEqual(
            regular_menu,
            expected_regular_menu,
            msg="Regular user should see icon found via fallback to draft version",
        )

        # Staff user should see the same complete structure
        staff_menu = self._get_menu_data(self.staff_user)
        expected_staff_menu = [
            self._home_item(),
            {
                "href": page_draft_icon.get_absolute_url(),
                "label": "Page Draft Icon",
                "icon": "draft_icon",
                "current": False,
                "counter": None,
            },
        ]
        self.assertEqual(
            staff_menu,
            expected_staff_menu,
            msg="Staff user should see same fallback behavior as regular user",
        )

    def test_menu_counters_are_calculated_from_user_specific_data(self):
        # Create page with inbox message indicator
        inbox_page = api.create_page(
            "My Messages",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(inbox_page, "nl")

        CommonExtension.objects.create(
            extended_object=inbox_page,
            menu_indicator=IndicatorChoices.inbox_new_messages,
        )

        # Set up user to have 7 new messages
        self.regular_user.get_new_messages_total = lambda: 7

        menu_data = self._get_menu_data(self.regular_user)
        expected_menu = [
            self._home_item(),
            {
                "href": inbox_page.get_absolute_url(),
                "label": "My Messages",
                "icon": None,
                "current": False,
                "counter": 7,
            },
        ]
        self.assertEqual(
            menu_data,
            expected_menu,
            msg="Counter should match user's message count",
        )

    def test_current_page_is_highlighted_when_user_visits_that_page(self):
        # Create two pages to test current detection
        visited_page = api.create_page(
            "Visited Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
            slug="visited-page",
        )
        publish_page(visited_page, "nl")

        other_page = api.create_page(
            "Other Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
            slug="other-page",
        )
        publish_page(other_page, "nl")

        visited_page_url = visited_page.get_absolute_url()
        menu_data = self._get_menu_data(self.regular_user, path=visited_page_url)

        expected_menu = [
            self._home_item(),
            {
                "href": visited_page.get_absolute_url(),
                "label": "Visited Page",
                "icon": None,
                "current": True,
                "counter": None,
            },
            {
                "href": other_page.get_absolute_url(),
                "label": "Other Page",
                "icon": None,
                "current": False,
                "counter": None,
            },
        ]
        self.assertEqual(
            menu_data,
            expected_menu,
            msg="Visited page should be marked as current, other page should not",
        )

    def _make_request(self, user, path="/"):
        request = self.factory.get(path)
        request.user = user
        request.session = SessionStore()
        request.session.create()
        request.toolbar = CMSToolbar(request)
        return request

    def _downgrade_to_draft(self, page, language="nl"):
        """
        Force the published Version for page/language back to DRAFT state,
        bypassing FSM transitions. This simulates a page that was never published
        (or whose published version was retracted) so that only a DRAFT version
        remains. Used to set up draft-visibility test scenarios.
        """
        ct = ContentType.objects.get_for_model(PageContent)
        Version.objects.filter(
            content_type=ct,
            object_id__in=PageContent._original_manager.filter(
                page=page, language=language
            ).values("pk"),
        ).update(state=DRAFT)

    def test_draft_page_not_visible_to_regular_users_but_visible_to_staff(self):
        """
        _visible_page_ids filters out draft pages for regular users but
        allows staff through. Tested directly on _visible_page_ids because
        the CMS 4.1.x default menu (outside edit mode) only delivers published
        nodes, so draft pages never reach _visible_page_ids via the full stack.
        """
        page = api.create_page(
            "Draft Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(page, "nl")
        self._downgrade_to_draft(page)

        with translation.override("nl"):
            regular_request = self._make_request(self.regular_user)
            self.assertNotIn(
                page.pk,
                services._visible_page_ids([page.pk], regular_request),
                msg="Regular user must not see a draft-only page",
            )

            staff_request = self._make_request(self.staff_user)
            self.assertIn(
                page.pk,
                services._visible_page_ids([page.pk], staff_request),
                msg="Staff user must see a draft-only page",
            )

    def test_menu_icons_on_draft_only_pages_are_visible_to_staff(self):
        """See test_draft_page_not_visible_to_regular_users_but_visible_to_staff
        for why we test _visible_page_ids and _menu_icons directly."""
        page = api.create_page(
            "Draft Page With Icon",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(page, "nl")
        CommonExtension.objects.create(extended_object=page, menu_icon="edit")
        self._downgrade_to_draft(page)

        with translation.override("nl"):
            staff_request = self._make_request(self.staff_user)

            self.assertIn(
                page.pk,
                services._visible_page_ids([page.pk], staff_request),
                msg="Staff user must see a draft-only page",
            )
            self.assertEqual(
                services._menu_icons([page.pk]),
                {page.pk: "edit"},
                msg="Staff user must see icon on a draft-only page",
            )

    def test_pages_only_published_in_other_languages_are_hidden_from_menu(self):
        dutch_page = api.create_page(
            "Dutch Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(dutch_page, "nl")

        en_page = api.create_page(
            "English Only Page",
            "cms/fullwidth.html",
            "en",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(en_page, "en")  # Only publish in English, not Dutch

        # Menu in Dutch context should only contain Dutch page
        menu_data = self._get_menu_data(self.regular_user)
        expected_menu = [
            self._home_item(),
            {
                "href": dutch_page.get_absolute_url(),
                "label": "Dutch Page",
                "icon": None,
                "current": False,
                "counter": None,
            },
        ]
        self.assertEqual(
            menu_data,
            expected_menu,
            msg="Menu in Dutch context should only contain Dutch page",
        )

    def test_invalid_counter_values_are_handled_gracefully(self):
        page_with_broken_counter = api.create_page(
            "Broken Counter Page",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(page_with_broken_counter, "nl")

        CommonExtension.objects.create(
            extended_object=page_with_broken_counter,
            menu_indicator=IndicatorChoices.inbox_new_messages,
        )

        # Set up user method to return invalid (non-integer) value
        self.regular_user.get_new_messages_total = lambda: "not-a-number"

        # Menu should still generate successfully with counter as None
        menu_data = self._get_menu_data(self.regular_user)
        expected_menu = [
            self._home_item(),
            {
                "href": page_with_broken_counter.get_absolute_url(),
                "label": "Broken Counter Page",
                "icon": None,
                "current": False,
                "counter": None,
            },
        ]
        self.assertEqual(
            menu_data,
            expected_menu,
            msg="Counter should be None when conversion fails",
        )

    def test_missing_home_page_raises_configuration_error(self):
        self.home_page.delete()

        request = self.factory.get("/")
        request.user = self.regular_user
        request.toolbar = CMSToolbar(request)

        with self.assertRaisesRegex(
            ImproperlyConfigured,
            "You must define a root CMS page with reverse_id='home'",
        ):
            services._collect_cms_page_tree(
                request, Requirements(), UserConditions(request)
            )

    def test_page_not_in_navigation_left_out_of_menu(self):
        shown = api.create_page(
            "Shown",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=True,
        )
        publish_page(shown, "nl")
        hidden = api.create_page(
            "Hidden",
            "cms/fullwidth.html",
            "nl",
            parent=self.home_page,
            in_navigation=False,
        )
        publish_page(hidden, "nl")

        menu_data = self._get_menu_data(self.regular_user)

        self.assertEqual([item["label"] for item in menu_data], ["Home", "Shown"])

    @staticmethod
    def _collect(request):
        return services._collect_cms_page_tree(
            request, Requirements(), UserConditions(request)
        )

    def _count_collect_queries(self) -> int:
        with translation.override("nl"):
            # the first run fills the CMS menu cache, which new pages clear
            self._collect(self._get_request())
            with CaptureQueriesContext(connection) as queries:
                self._collect(self._get_request())
        return len(queries)

    def _create_menu_page(self, title, parent):
        page = api.create_page(
            title, "cms/fullwidth.html", "nl", parent=parent, in_navigation=True
        )
        publish_page(page, "nl")
        CommonExtension.objects.create(extended_object=page, menu_icon="edit")
        return page

    def test_queries_do_not_grow_with_the_number_of_pages(self):
        # the same depth both times: `MenuModifier` queries once per level
        parent = self._create_menu_page("Page 1", self.home_page)
        self._create_menu_page("Page 2", parent)
        few_pages = self._count_collect_queries()

        self._create_menu_page("Page 3", self.home_page)
        for number in range(4, 8):
            self._create_menu_page(f"Page {number}", parent)
        many_pages = self._count_collect_queries()

        self.assertEqual(many_pages, few_pages)

    def test_menu_data_is_not_built_until_it_is_used(self):
        # the context processor runs on every render, including the admin, so it
        # must not walk the menu tree for pages that never show the desktop sidebar
        with patch.object(services, "_collect_cms_page_tree") as mock_collect:
            site_navigation(self._get_request())

        mock_collect.assert_not_called()

    def test_menu_data_is_not_built_for_anonymous_users(self):
        request = self._get_request()
        request.user = AnonymousUser()

        with patch.object(services, "_collect_cms_page_tree") as mock_collect:
            shown = site_navigation(request)["site_navigation"].show_desktop_sidebar

        self.assertFalse(shown)
        mock_collect.assert_not_called()

    def test_menu_data_is_not_built_on_flow_views(self):
        request = self._get_request()
        request.resolver_match = MagicMock(namespaces=[], url_name="logout_confirm")

        with patch.object(services, "_collect_cms_page_tree") as mock_collect:
            shown = site_navigation(request)["site_navigation"].show_desktop_sidebar

        self.assertFalse(shown)
        mock_collect.assert_not_called()

    def test_menu_data_is_computed_once_per_request(self):
        request = self._get_request()
        context = Context(site_navigation(request))

        with patch.object(
            services, "_collect_cms_page_tree", wraps=services._collect_cms_page_tree
        ) as mock_collect:
            # both the "is there a desktop sidebar" check and the JSON payload
            first_result = context["site_navigation"].show_desktop_sidebar
            second_result = react_sidenav_data(context)

        mock_collect.assert_called_once()
        self.assertEqual(first_result, bool(second_result))

    def test_menu_data_is_not_shared_between_requests(self):
        context_a = Context(site_navigation(self._get_request()))
        context_b = Context(site_navigation(self._get_request()))

        with patch.object(
            services, "_collect_cms_page_tree", wraps=services._collect_cms_page_tree
        ) as mock_collect:
            context_a["site_navigation"].show_desktop_sidebar
            context_b["site_navigation"].show_desktop_sidebar

        self.assertEqual(mock_collect.call_count, 2)
