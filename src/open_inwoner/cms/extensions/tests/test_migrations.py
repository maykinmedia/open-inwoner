from django.test import tag

from cms import api

from open_inwoner.utils.tests.test_migrations import TestSuccessfulMigrations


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
        return PageContent.objects.get(page_id=page.pk).in_navigation

    def test_pages_below_home_in_main_menu(self):
        self.assertTrue(self._in_navigation(self.home))
        self.assertTrue(self._in_navigation(self.page))
        self.assertTrue(self._in_navigation(self.nested))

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
