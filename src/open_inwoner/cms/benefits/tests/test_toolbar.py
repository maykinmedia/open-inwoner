from django.test import TestCase
from django.urls import reverse

from cms.models import PageContent
from cms.toolbar.utils import get_object_edit_url
from cms.utils.apphook_reload import reload_urlconf
from djangocms_versioning.models import Version
from maykin_2fa.test import disable_admin_mfa
from pyquery import PyQuery

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.benefits.cms_apps import SSDApphook
from open_inwoner.cms.products.cms_apps import ProductsApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.pdc.tests.factories import CategoryFactory
from open_inwoner.ssd.tests.factories import SSDConfigFactory

DISABLED = "cms-toolbar-item-navigation-disabled"


@disable_admin_mfa()
class UitkeringenPageMenuToolbarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # see the helper's docstring: otherwise versioning can't find the versions
        cms_tools.reset_versionables_content_type_cache()

        # don't leak the URLs of the apphook pages: runs after they're rolled back
        cls.addClassCleanup(reload_urlconf)

        SSDConfigFactory()
        cls.user = UserFactory(is_staff=True, is_superuser=True)
        cms_tools.create_homepage()
        cls.page = cms_tools.create_apphook_page(SSDApphook)
        cls.published = PageContent.admin_manager.get(page=cls.page, language="nl")

    def setUp(self):
        super().setUp()
        # the CMS picks up new apphook pages only after the first request
        reload_urlconf()

    def get_item(self, response, url_name: str, pk: int) -> PyQuery:
        """The item of the toolbar's page menu linking to the given admin page."""
        self.assertEqual(response.status_code, 200)
        url = reverse(f"admin:{url_name}", args=[pk])
        item = PyQuery(response.content)(f"#cms-top a[href^='{url}']").parent("li")
        self.assertEqual(len(item), 1)
        return item

    def get_page_settings(self, response, page_content: PageContent) -> PyQuery:
        return self.get_item(response, "cms_pagecontent_change", page_content.pk)

    def assertMenuEnabled(self, item: PyQuery):
        self.assertFalse(item.parents("li").has_class(DISABLED))

    def test_page_menu_is_enabled_on_all_views(self):
        self.client.force_login(self.user)
        root = self.page.get_absolute_url("nl")

        for path in ("", "maandspecificaties/", "jaaropgaven/"):
            with self.subTest(path=path):
                response = self.client.get(f"{root}{path}")

                self.assertTemplateUsed(response, "pages/ssd/reports_base.html")
                item = self.get_page_settings(response, self.published)
                self.assertMenuEnabled(item)
                self.assertFalse(item.has_class(DISABLED))

    def test_items_without_permission_stay_disabled(self):
        self.client.force_login(UserFactory(is_staff=True))
        url = f"{self.page.get_absolute_url('nl')}maandspecificaties/"

        item = self.get_page_settings(self.client.get(url), self.published)

        self.assertMenuEnabled(item)
        self.assertTrue(item.has_class(DISABLED))

    def test_page_menu_of_other_apps_is_unaffected(self):
        page = cms_tools.create_apphook_page(ProductsApphook)
        page_content = PageContent.admin_manager.get(page=page, language="nl")
        reload_urlconf()
        category = CategoryFactory()
        self.client.force_login(self.user)

        response = self.client.get(f"{page.get_absolute_url('nl')}{category.slug}/")

        item = self.get_page_settings(response, page_content)
        self.assertTrue(item.parents("li").has_class(DISABLED))

    def test_page_can_be_edited(self):
        # an editor clicking "Edit" on a published page gets a new draft
        draft = Version.objects.get_for_content(self.published).copy(self.user).content
        self.client.force_login(self.user)

        response = self.client.get(get_object_edit_url(draft, language="nl"))

        self.assertTemplateUsed(response, "pages/ssd/monthly_reports_list.html")
        delete = self.get_item(response, "cms_page_delete", self.page.pk)
        self.assertMenuEnabled(delete)
        self.assertFalse(delete.has_class(DISABLED))
        doc = PyQuery(response.content)
        self.assertEqual(len(doc(".cms-versioning-js-publish-btn")), 1)
