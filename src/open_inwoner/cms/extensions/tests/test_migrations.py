from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import tag

from cms import api

from open_inwoner.cms.footer.cms_plugins import FooterPagesPlugin
from open_inwoner.cms.utils import page_setup
from open_inwoner.configurations.models import SiteConfiguration, SiteConfigurationPage
from open_inwoner.utils.tests.test_migrations import TestSuccessfulMigrations


def _add_content_version(apps, page):
    """
    Give `page` another content (as another version of it has), copied from its
    content. With the historical model: the current one would write columns
    that don't exist yet.
    """
    PageContent = apps.get_model("cms", "PageContent")
    content = PageContent.objects.filter(page_id=page.pk).first()
    content.pk = None
    content.save()


@tag("migrations")
class AccessLevelFromFlagsTests(TestSuccessfulMigrations):
    app = "extensions"
    migrate_from = "0011_commonextension_access_level"
    migrate_to = "0012_access_level_from_flags"

    # the cms app isn't migrated back, so pages are created with its current models

    def setUpBeforeMigration(self, apps):
        CommonExtension = apps.get_model("extensions", "CommonExtension")
        flags = {
            "public": (False, False),
            "logged_in": (True, False),
            "verified": (True, True),
            # set by hand: `save()` used to add `requires_auth`
            "verified_only_flag": (False, True),
        }
        self.extension_ids = {}
        for name, (requires_auth, bsn_or_kvk) in flags.items():
            page = api.create_page(name, "cms/fullwidth.html", "nl")
            extension = CommonExtension.objects.create(
                extended_object_id=page.pk,
                requires_auth=requires_auth,
                requires_auth_bsn_or_kvk=bsn_or_kvk,
            )
            self.extension_ids[name] = extension.pk

    def test_access_level_from_flags(self):
        CommonExtension = self.apps.get_model("extensions", "CommonExtension")
        levels = {
            name: CommonExtension.objects.get(pk=pk).access_level
            for name, pk in self.extension_ids.items()
        }

        self.assertEqual(
            levels,
            {"public": 0, "logged_in": 10, "verified": 20, "verified_only_flag": 20},
        )


@tag("migrations")
class PlacementFromCurrentMenusTests(TestSuccessfulMigrations):
    app = "extensions"
    migrate_from = "0013_pageplacement"
    migrate_to = "0014_placement_from_current_menus"

    # the cms app isn't migrated back, so pages are created with its current models

    def setUpBeforeMigration(self, apps):
        self.home = api.create_page(
            "Home", "cms/fullwidth.html", "nl", reverse_id="home", in_navigation=False
        )
        self.page = api.create_page(
            "Pagina", "cms/fullwidth.html", "nl", parent=self.home, in_navigation=False
        )
        self.nested = api.create_page(
            "Onder", "cms/fullwidth.html", "nl", parent=self.page, in_navigation=False
        )
        self.nested_shown = api.create_page(
            "Ook onder",
            "cms/fullwidth.html",
            "nl",
            parent=self.page,
            in_navigation=True,
        )
        _add_content_version(apps, self.page)
        self.profile = api.create_page(
            "Mijn profiel",
            "cms/fullwidth.html",
            "nl",
            parent=self.home,
            in_navigation=True,
            apphook="ProfileApphook",
            apphook_namespace="profile",
        )
        self.sitemap = api.create_page(
            "Sitemap",
            "cms/fullwidth.html",
            "nl",
            parent=self.home,
            in_navigation=True,
            apphook="SitemapApphook",
            apphook_namespace="sitemap",
        )
        self.outside = api.create_page(
            "Elders", "cms/fullwidth.html", "nl", in_navigation=False
        )

    def _in_navigation(self, page):
        PageContent = self.apps.get_model("cms", "PageContent")
        (in_navigation,) = set(
            PageContent.objects.filter(page_id=page.pk).values_list(
                "in_navigation", flat=True
            )
        )
        return in_navigation

    def test_home_and_its_children_in_main_menu(self):
        self.assertTrue(self._in_navigation(self.home))
        self.assertTrue(self._in_navigation(self.page))

    def test_all_versions_updated(self):
        PageContent = self.apps.get_model("cms", "PageContent")

        self.assertEqual(PageContent.objects.filter(page_id=self.page.pk).count(), 2)
        self.assertTrue(self._in_navigation(self.page))

    def test_deeper_pages_keep_their_setting(self):
        self.assertFalse(self._in_navigation(self.nested))
        self.assertTrue(self._in_navigation(self.nested_shown))

    def test_profile_page_in_account_menu_instead(self):
        PagePlacement = self.apps.get_model("extensions", "PagePlacement")

        self.assertFalse(self._in_navigation(self.profile))
        self.assertTrue(
            PagePlacement.objects.get(
                extended_object__page_id=self.profile.pk
            ).in_account_menu
        )

    def test_sitemap_not_in_main_menu(self):
        self.assertFalse(self._in_navigation(self.sitemap))

    def test_pages_outside_home_left_alone(self):
        self.assertFalse(self._in_navigation(self.outside))


@tag("migrations")
class FooterColumnFromSiteConfigurationTests(TestSuccessfulMigrations):
    app = "extensions"
    migrate_from = "0015_pageplacement_footer_column"
    migrate_to = "0016_footer_column_from_site_configuration"

    # the other apps aren't migrated back, so this uses their current models

    def setUpBeforeMigration(self, apps):
        user = page_setup.get_cms_bootstrap_user()
        page_setup.sync_static_alias_plugins(
            "footer_center", [(FooterPagesPlugin, {})], user=user
        )
        page_setup.sync_static_alias_plugins(
            "footer_right", [(FooterPagesPlugin, {})], user=user
        )
        config = SiteConfiguration.get_solo()
        self.privacy = api.create_page("Privacy", "cms/fullwidth.html", "nl")
        SiteConfigurationPage.objects.create(
            configuration=config, cms_page=self.privacy
        )
        self.contact_form = api.create_page(
            "Contact",
            "cms/fullwidth.html",
            "nl",
            apphook="OpenklantApphook",
            apphook_namespace="openklant",
        )
        self.sitemap = api.create_page(
            "Sitemap",
            "cms/fullwidth.html",
            "nl",
            apphook="SitemapApphook",
            apphook_namespace="sitemap",
        )
        self.other = api.create_page("Over ons", "cms/fullwidth.html", "nl")
        _add_content_version(apps, self.privacy)

    def _column(self, page):
        PagePlacement = self.apps.get_model("extensions", "PagePlacement")
        placement = PagePlacement.objects.filter(
            extended_object__page_id=page.pk
        ).first()
        return placement.footer_column if placement else ""

    def test_footer_pages_in_first_column_with_pages_list(self):
        self.assertEqual(self._column(self.privacy), "center")
        self.assertEqual(self._column(self.contact_form), "center")
        self.assertEqual(self._column(self.sitemap), "center")

    def test_other_pages_not_in_footer(self):
        self.assertEqual(self._column(self.other), "")

    def test_all_versions_placed(self):
        PagePlacement = self.apps.get_model("extensions", "PagePlacement")

        self.assertEqual(
            list(
                PagePlacement.objects.filter(
                    extended_object__page_id=self.privacy.pk
                ).values_list("footer_column", flat=True)
            ),
            ["center", "center"],
        )


@tag("migrations")
class FooterColumnOfNewSitemapPageTests(TestSuccessfulMigrations):
    """On an upgrade from before the sitemap page, it is created first."""

    app = "extensions"
    migrate_from = "0015_pageplacement_footer_column"
    migrate_to = "0016_footer_column_from_site_configuration"

    def setUpBeforeMigration(self, apps):
        # (no project state to give for an app migrated back to zero)
        with self._immediate_constraints():
            MigrationExecutor(connection).migrate([("sitemap", None)])
        page_setup.sync_static_alias_plugins(
            "footer_left",
            [(FooterPagesPlugin, {})],
            user=page_setup.get_cms_bootstrap_user(),
        )
        api.create_page("Home", "cms/fullwidth.html", "nl")

    def test_sitemap_page_placed(self):
        Page = self.apps.get_model("cms", "Page")
        PagePlacement = self.apps.get_model("extensions", "PagePlacement")
        sitemap = Page.objects.get(application_urls="SitemapApphook")

        self.assertEqual(
            PagePlacement.objects.get(extended_object__page=sitemap).footer_column,
            "left",
        )


@tag("migrations")
class FooterColumnWithoutPagesListTests(TestSuccessfulMigrations):
    app = "extensions"
    migrate_from = "0015_pageplacement_footer_column"
    migrate_to = "0016_footer_column_from_site_configuration"

    def setUpBeforeMigration(self, apps):
        self.privacy = api.create_page("Privacy", "cms/fullwidth.html", "nl")
        SiteConfigurationPage.objects.create(
            configuration=SiteConfiguration.get_solo(), cms_page=self.privacy
        )

    def test_footer_pages_not_placed(self):
        PagePlacement = self.apps.get_model("extensions", "PagePlacement")

        self.assertFalse(PagePlacement.objects.exists())
