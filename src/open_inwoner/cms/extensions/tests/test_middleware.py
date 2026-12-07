from unittest import mock

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, TestCase
from django.urls import reverse

from cms import api

from open_inwoner.accounts.tests.factories import DigidUserFactory, UserFactory
from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.extensions.middleware import PageAccessMiddleware
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.tests.cms_tools import create_homepage, publish_page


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
        self.page = _create_page("Leden", AccessLevel.LOGGED_IN)

    def _process(self, path, page, user=None):
        request = RequestFactory().get(path)
        request.user = user or AnonymousUser()
        request.current_page = page
        return self.middleware.process_view(request, mock.Mock(), (), {})

    def test_other_views_of_the_page_not_checked(self):
        # e.g. the views of an apphook below its page
        path = f"{self.page.get_absolute_url()}stap/"

        self.assertIsNone(self._process(path, self.page))

    def test_view_without_page_not_checked(self):
        self.assertIsNone(self._process("/accounts/login/", None))

    def test_homepage_closed_to_logged_in_user_raises(self):
        home = create_homepage()
        CommonExtension.objects.create(
            extended_object=home, access_level=AccessLevel.VERIFIED
        )

        with self.assertRaises(PermissionDenied):
            self._process(home.get_absolute_url(), home, UserFactory(bsn="", kvk=""))
