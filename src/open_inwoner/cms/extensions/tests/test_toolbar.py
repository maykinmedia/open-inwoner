from unittest import mock

from django.template import RequestContext, Template
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import translation

from cms import api
from cms.api import add_plugin
from cms.models import PageContent, Placeholder
from cms.toolbar.utils import get_object_edit_url, get_object_structure_url
from cms.utils.apphook_reload import reload_urlconf
from django_prosemirror.constants import get_empty_doc
from djangocms_versioning.models import Version
from maykin_2fa.test import disable_admin_mfa
from pyquery import PyQuery

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.cases.cms_apps import CasesApphook
from open_inwoner.cms.extensions.cms_toolbars import PageContentObjectToolbar
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.products.cms_apps import ProductsApphook
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.tests import cms_tools


@disable_admin_mfa()
@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class PageContentObjectToolbarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # see the helper's docstring: otherwise versioning can't find the versions
        cms_tools.reset_versionables_content_type_cache()

        cls.user = UserFactory(is_staff=True, is_superuser=True)
        cms_tools.create_homepage()
        # the apphook only resolves once the page is published
        cls.page = cms_tools.create_apphook_page(ProductsApphook)
        cls.published = PageContent.admin_manager.get(page=cls.page, language="nl")

    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def test_live_apphook_page_offers_editing(self):
        response = self.client.get(self.page.get_absolute_url("nl"))

        self.assertEqual(response.status_code, 200)
        doc = PyQuery(response.content)
        self.assertEqual(len(doc(".cms-versioning-js-edit-btn")), 1)

    def test_editing_apphook_page_offers_structure_mode_and_publishing(self):
        # an editor clicking "Edit" on a published page gets a new draft
        draft = Version.objects.get_for_content(self.published).copy(self.user).content

        response = self.client.get(get_object_edit_url(draft, language="nl"))

        self.assertEqual(response.status_code, 200)
        doc = PyQuery(response.content)
        mode_switcher = doc(".cms-toolbar-item-cms-mode-switcher a")
        self.assertIn(
            get_object_structure_url(draft),
            [link.attrib["href"] for link in mode_switcher],
        )
        self.assertEqual(len(doc(".cms-versioning-js-publish-btn")), 1)


class SectionPageToolbarTests(TestCase):
    """On a section's views, the toolbar edits the page standing for the section."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cms_tools.reset_versionables_content_type_cache()
        cms_tools.create_homepage()
        cls.cases_page = cms_tools.create_apphook_page(CasesApphook)
        cls.questions_page = api.create_page(
            "Mijn vragen", "cms/fullwidth.html", "nl", slug="mijn-vragen"
        )
        cms_tools.publish_page(cls.questions_page, "nl")
        CommonExtension.objects.update_or_create(
            extended_object=cls.questions_page,
            defaults={"section": "contactmomenten"},
        )

    def _edited(self, view_name: str):
        namespace, url_name = view_name.split(":")
        request = RequestFactory().get("/")
        request.resolver_match = mock.Mock(
            url_name=url_name, app_names=[namespace], namespaces=[namespace]
        )
        request.current_page = self.cases_page
        toolbar = PageContentObjectToolbar(request, mock.Mock(), True, "")
        toolbar.current_lang = "nl"
        return toolbar.get_rendered_page_content()

    def test_view_of_a_section(self):
        self.assertEqual(
            self._edited("cases:contactmoment_detail").page, self.questions_page
        )

    def test_view_of_the_app(self):
        self.assertEqual(self._edited("cases:case_detail").page, self.cases_page)

    def test_section_without_page(self):
        CommonExtension.objects.filter(extended_object=self.questions_page).update(
            section=""
        )

        self.assertEqual(
            self._edited("cases:contactmoment_detail").page, self.cases_page
        )


@disable_admin_mfa()
class SectionPageMenuToolbarTests(TestCase):
    """
    'Mijn vragen' and 'Mijn afspraken' have their own CMS page, but their views are
    part of another app ('Mijn zaken' and 'Mijn profiel'). On these views, the page
    menu in the toolbar must open the settings of their own page, not those of the
    other app's page.
    """

    disabled_class = "cms-toolbar-item-navigation-disabled"

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cms_tools.reset_versionables_content_type_cache()
        # don't leak the URLs of the apphook pages: runs after they're rolled back
        cls.addClassCleanup(reload_urlconf)

        cls.user = UserFactory(is_staff=True, is_superuser=True)
        cms_tools.create_homepage()
        cls.cases_page = cms_tools.create_apphook_page(CasesApphook)
        cls.profile_page = cms_tools.create_apphook_page(ProfileApphook)
        cls.questions_page = cls.create_section_page("Mijn vragen", "contactmomenten")
        cls.appointments_page = cls.create_section_page("Mijn afspraken", "afspraken")

    @staticmethod
    def create_section_page(title: str, section: str):
        page = api.create_page(title, "cms/fullwidth.html", "nl")
        cms_tools.publish_page(page, "nl")
        CommonExtension.objects.update_or_create(
            extended_object=page, defaults={"section": section}
        )
        return page

    def setUp(self):
        super().setUp()
        # the CMS picks up new apphook pages only after the first request
        reload_urlconf()

    def get_settings_items(self, url: str, page) -> list[PyQuery]:
        """The items for the page settings and advanced settings of `page`."""
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        doc = PyQuery(response.content)
        content = PageContent.admin_manager.get(page=page, language="nl")
        return [
            doc(f"#cms-top a[href^='{admin_url}']").parent("li")
            for admin_url in (
                reverse("admin:cms_pagecontent_change", args=[content.pk]),
                reverse("admin:cms_page_advanced", args=[page.pk]),
            )
        ]

    def section_views(self):
        cases_url = self.cases_page.get_absolute_url("nl")
        profile_url = self.profile_page.get_absolute_url("nl")
        return (
            (f"{cases_url}contactmomenten/", self.questions_page, self.cases_page),
            (f"{profile_url}appointments", self.appointments_page, self.profile_page),
        )

    def test_page_menu_manages_section_page(self):
        self.client.force_login(self.user)

        for url, section_page, app_page in self.section_views():
            with self.subTest(url=url):
                for item in self.get_settings_items(url, section_page):
                    self.assertEqual(len(item), 1)
                    self.assertFalse(item.has_class(self.disabled_class))
                    self.assertFalse(item.parents("li").has_class(self.disabled_class))
                for item in self.get_settings_items(url, app_page):
                    self.assertEqual(len(item), 0)

    def test_items_without_permission_are_disabled(self):
        self.client.force_login(UserFactory(is_staff=True))

        for url, section_page, _app_page in self.section_views():
            with self.subTest(url=url):
                for item in self.get_settings_items(url, section_page):
                    self.assertEqual(len(item), 1)
                    self.assertTrue(item.has_class(self.disabled_class))

    def test_page_menu_unchanged_without_section_page(self):
        CommonExtension.objects.update(section="")
        self.client.force_login(self.user)

        for url, _section_page, app_page in self.section_views():
            with self.subTest(url=url):
                for item in self.get_settings_items(url, app_page):
                    self.assertEqual(len(item), 1)
                    self.assertTrue(item.parents("li").has_class(self.disabled_class))

    def test_page_menu_of_app_page_unchanged(self):
        self.client.force_login(self.user)

        for page in (self.cases_page, self.profile_page):
            with self.subTest(page=page):
                url = page.get_absolute_url("nl")
                for item in self.get_settings_items(url, page):
                    self.assertEqual(len(item), 1)
                    self.assertFalse(item.parents("li").has_class(self.disabled_class))


class ApphookPagePlaceholderTests(TestCase):
    """
    Visitors get no toolbar object, so placeholders on apphook pages have to come
    from the published content without one.
    """

    def setUp(self):
        super().setUp()
        cms_tools.reset_versionables_content_type_cache()
        self.user = UserFactory(is_staff=True, is_superuser=True)
        self.page = cms_tools.create_apphook_page(ProductsApphook)

    def add_text(self, page_content: PageContent, text: str):
        placeholder = Placeholder.objects.get_for_obj(page_content).get(
            slot="banner_text"
        )
        plugin = add_plugin(
            placeholder=placeholder,
            plugin_type="TextPlugin",
            language="nl",
            body=get_empty_doc(),
        )
        plugin.body.html = f"<p>{text}</p>"
        plugin.save()

    def test_visitor_sees_published_version_of_placeholder(self):
        first = PageContent.admin_manager.get(page=self.page, language="nl")
        first_version = Version.objects.get_for_content(first)
        second = first_version.copy(self.user).content
        self.add_text(second, "Tweede versie")
        # archives the first version
        Version.objects.get_for_content(second).publish(self.user)

        request = cms_tools.get_request(page=self.page)
        template = Template("{% load cms_tags %}{% placeholder 'banner_text' %}")
        with translation.override("nl"):
            rendered = template.render(RequestContext(request))

        self.assertIn("Tweede versie", rendered)
