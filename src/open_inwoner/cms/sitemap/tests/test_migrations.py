from django.test import tag

from cms import api
from cms.models import Page, PageContent

from open_inwoner.cms.extensions.tests.test_migrations import without_page_defaults
from open_inwoner.cms.sitemap.cms_apps import SitemapApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.utils.page_display import get_published_apphook_page
from open_inwoner.utils.tests.test_migrations import TestSuccessfulMigrations


class CreateSitemapPageMigrationTestBase(TestSuccessfulMigrations):
    """Migration 0001: create and publish the CMS page that hosts the sitemap."""

    app = "sitemap"
    migrate_from = None
    migrate_to = "0001_create_sitemap_page"

    # the cms app isn't migrated back, so the tests use its current models


@tag("migrations")
class CreateSitemapPageTest(CreateSitemapPageMigrationTestBase):
    def setUpBeforeMigration(self, apps):
        self.homepage = cms_tools.create_homepage()
        self.other_page = api.create_page(
            "Other", "cms/fullwidth.html", "nl", parent=self.homepage
        )

    def test_page_is_created_and_published(self):
        page = get_published_apphook_page(SitemapApphook)

        self.assertIsNotNone(page)
        self.assertEqual(page.application_namespace, "sitemap")
        self.assertEqual(page.get_absolute_url("nl"), "/sitemap/")

        content = PageContent._original_manager.get(page=page, language="nl")
        self.assertEqual(content.title, "Sitemap")
        self.assertEqual(content.slug, "sitemap")
        self.assertEqual(content.template, "cms/fullwidth.html")
        self.assertFalse(content.in_navigation)

    def test_page_is_last_child_of_homepage(self):
        page = get_published_apphook_page(SitemapApphook)

        self.assertEqual(page.parent_id, self.homepage.pk)
        self.assertEqual(
            list(Page.objects.get(pk=self.homepage.pk).get_children()),
            [self.other_page, page],
        )
        self.assertEqual(Page.find_problems(), ([], [], [], [], []))

    def test_page_tree_accepts_new_pages(self):
        api.create_page(
            "New", "cms/fullwidth.html", "nl", parent=self.homepage.reload()
        )

        self.assertEqual(Page.find_problems(), ([], [], [], [], []))


@tag("migrations")
class CreateSitemapPageWithoutPagesTest(CreateSitemapPageMigrationTestBase):
    def test_nothing_is_created(self):
        self.assertFalse(Page.objects.exists())


@tag("migrations")
class CreateSitemapPageAlreadyExistsTest(CreateSitemapPageMigrationTestBase):
    # migrated back with the sitemap app, the extensions app lacks the columns
    # the defaults of a new app page are written to
    @without_page_defaults
    def setUpBeforeMigration(self, apps):
        homepage = cms_tools.create_homepage()
        self.sitemap_page = cms_tools.create_apphook_page(
            SitemapApphook, title="Overzicht", parent_page=homepage, publish=False
        )

    def test_existing_page_is_left_alone(self):
        self.assertEqual(
            list(Page.objects.filter(application_urls="SitemapApphook")),
            [self.sitemap_page],
        )
        self.assertIsNone(get_published_apphook_page(SitemapApphook))


@tag("migrations")
class CreateSitemapPageUrlTakenTest(CreateSitemapPageMigrationTestBase):
    def setUpBeforeMigration(self, apps):
        homepage = cms_tools.create_homepage()
        page = api.create_page(
            "Sitemap", "cms/fullwidth.html", "nl", slug="sitemap", parent=homepage
        )
        # a page only claims its URL once it's published
        cms_tools.publish_page(page, "nl")

    def test_nothing_is_created(self):
        self.assertFalse(
            Page.objects.filter(application_urls="SitemapApphook").exists()
        )
