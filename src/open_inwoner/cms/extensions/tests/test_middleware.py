from unittest import mock

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, TestCase, override_settings
from django.urls import ResolverMatch, reverse

from cms import api

from open_inwoner.accounts.tests.factories import DigidUserFactory, UserFactory
from open_inwoner.cms.cases.cms_apps import CasesApphook
from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.extensions.middleware import PageAccessMiddleware
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.tests.cms_tools import (
    create_apphook_page,
    create_homepage,
    publish_page,
)


def _create_page(title, access_level=None):
    page = api.create_page(title, "cms/fullwidth.html", "nl", in_navigation=True)
    publish_page(page, "nl")
    if access_level is not None:
        CommonExtension.objects.create(extended_object=page, access_level=access_level)
    return page


class PageAccessMiddlewareTests(TestCase):
    def setUp(self):
        self.home = create_homepage()

    def _get(self, page, user=None):
        if user:
            self.client.force_login(user)
        return self.client.get(page.get_absolute_url())

    def test_page_open_to_everyone(self):
        page = _create_page("Open", AccessLevel.ANONYMOUS)

        self.assertEqual(self._get(page).status_code, 200)

    def test_page_without_extension_open_to_everyone(self):
        page = _create_page("Open")

        self.assertEqual(self._get(page).status_code, 200)

    def test_anonymous_user_sent_to_login(self):
        page = _create_page("Leden", AccessLevel.LOGGED_IN)

        response = self._get(page)

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={page.get_absolute_url()}",
            fetch_redirect_response=False,
        )

    def test_logged_in_user_may_open_logged_in_page(self):
        page = _create_page("Leden", AccessLevel.LOGGED_IN)

        response = self._get(page, UserFactory(bsn="", kvk=""))

        self.assertEqual(response.status_code, 200)

    def test_user_without_bsn_or_kvk_sent_to_homepage(self):
        page = _create_page("Alleen DigiD", AccessLevel.VERIFIED)

        response = self._get(page, UserFactory(bsn="", kvk=""))

        self.assertRedirects(
            response, reverse("pages-root"), fetch_redirect_response=False
        )

    def test_digid_user_may_open_verified_page(self):
        page = _create_page("Alleen DigiD", AccessLevel.VERIFIED)

        response = self._get(page, DigidUserFactory())

        self.assertEqual(response.status_code, 200)

    def test_staff_page_closed_to_digid_user(self):
        page = _create_page("Beheer", AccessLevel.STAFF)

        response = self._get(page, DigidUserFactory())

        self.assertRedirects(
            response, reverse("pages-root"), fetch_redirect_response=False
        )

    def test_staff_user_may_open_every_page(self):
        page = _create_page("Beheer", AccessLevel.STAFF)

        response = self._get(page, UserFactory(is_staff=True))

        self.assertEqual(response.status_code, 200)


class PageAccessMiddlewareUnitTests(TestCase):
    def setUp(self):
        self.middleware = PageAccessMiddleware(get_response=mock.Mock())
        self.profile_page = create_apphook_page(
            ProfileApphook,
            parent_page=create_homepage(),
            extension_args={"access_level": AccessLevel.LOGGED_IN},
        )

    def _process(
        self, page, url_name, user=None, path="/profile/stap/", instance_namespace=None
    ):
        request = RequestFactory().get(path)
        request.user = user or AnonymousUser()
        request.current_page = page
        namespace, _, name = url_name.rpartition(":")
        app_names = [namespace] if namespace else []
        request.resolver_match = ResolverMatch(
            mock.Mock(),
            (),
            {},
            url_name=name,
            app_names=app_names,
            namespaces=[instance_namespace] if instance_namespace else app_names,
        )
        return self.middleware.process_view(request, mock.Mock(), (), {})

    def test_other_views_of_the_app_checked(self):
        response = self._process(self.profile_page, "profile:appointments")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_views_of_the_app_under_an_instance_namespace_checked(self):
        response = self._process(
            self.profile_page, "profile:appointments", instance_namespace="mijn-profiel"
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_flows_of_the_app_not_checked(self):
        self.assertIsNone(
            self._process(self.profile_page, "profile:registration_necessary")
        )

    def test_view_of_another_app_not_checked(self):
        self.assertIsNone(self._process(self.profile_page, "cases:index"))

    def test_view_without_page_not_checked(self):
        self.assertIsNone(self._process(None, "login", path="/accounts/login/"))

    def test_admin_views_not_checked(self):
        # e.g. the CMS edit endpoint, which renders a page under an admin URL
        with mock.patch("open_inwoner.cms.extensions.middleware.classify") as classify:
            self.assertIsNone(
                self._process(
                    self.profile_page,
                    "admin:cms_placeholder_render_object_edit",
                    path="/admin/cms/placeholder/object/1/edit/1/",
                )
            )

        classify.assert_not_called()

    def test_unresolved_path_not_checked(self):
        request = RequestFactory().get("/does-not-exist/")
        request.user = AnonymousUser()
        request.current_page = self.profile_page
        request.resolver_match = None

        with mock.patch("open_inwoner.cms.extensions.middleware.classify") as classify:
            self.assertIsNone(
                self.middleware.process_view(request, mock.Mock(), (), {})
            )

        classify.assert_not_called()

    def test_homepage_closed_to_logged_in_user_raises(self):
        home = self.profile_page.parent_page
        CommonExtension.objects.create(
            extended_object=home, access_level=AccessLevel.VERIFIED
        )

        with self.assertRaises(PermissionDenied):
            self._process(home, "pages-root", UserFactory(bsn="", kvk=""), path="/")

    def test_section_views_checked_against_section_page(self):
        CommonExtension.objects.filter(extended_object=self.profile_page).update(
            access_level=AccessLevel.ANONYMOUS
        )
        page = _create_page("Mijn afspraken", AccessLevel.VERIFIED)
        CommonExtension.objects.filter(extended_object=page).update(section="afspraken")
        user = UserFactory(bsn="", kvk="")

        response = self._process(self.profile_page, "profile:appointments", user)

        self.assertEqual(response.url, reverse("pages-root"))
        self.assertIsNone(
            self._process(self.profile_page, "profile:appointments", DigidUserFactory())
        )

    def test_draft_section_page_does_not_restrict_its_section(self):
        CommonExtension.objects.filter(extended_object=self.profile_page).update(
            access_level=AccessLevel.ANONYMOUS
        )
        page = api.create_page("Mijn afspraken", "cms/fullwidth.html", "nl")
        CommonExtension.objects.create(
            extended_object=page, access_level=AccessLevel.STAFF, section="afspraken"
        )

        self.assertIsNone(
            self._process(self.profile_page, "profile:appointments", DigidUserFactory())
        )


@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class SectionPageTests(TestCase):
    def setUp(self):
        self.home = create_homepage()
        self.profile_page = create_apphook_page(ProfileApphook, parent_page=self.home)
        self.page = _create_page("Mijn afspraken")
        CommonExtension.objects.create(extended_object=self.page, section="afspraken")

    def test_page_leads_to_its_section(self):
        response = self.client.get(self.page.get_absolute_url())

        self.assertRedirects(
            response, reverse("profile:appointments"), fetch_redirect_response=False
        )

    def test_access_checked_before_leading_on(self):
        CommonExtension.objects.filter(extended_object=self.page).update(
            access_level=AccessLevel.LOGGED_IN
        )

        response = self.client.get(self.page.get_absolute_url())

        self.assertTrue(response.url.startswith(reverse("login")))

    def test_page_at_its_sections_path_does_not_loop(self):
        href = reverse("cases:contactmoment_list")
        cases_page = create_apphook_page(CasesApphook, parent_page=self.home)
        page = api.create_page(
            "Contactmomenten",
            "cms/fullwidth.html",
            "nl",
            slug=href.strip("/").rsplit("/", 1)[-1],
            parent=cases_page,
        )
        publish_page(page, "nl")
        CommonExtension.objects.create(extended_object=page, section="contactmomenten")
        self.assertEqual(page.get_absolute_url(), href)

        response = self.client.get(href)

        self.assertNotEqual(response.get("Location"), href)
