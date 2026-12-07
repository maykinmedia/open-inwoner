from functools import wraps
from unittest import mock

from django.test import override_settings, tag
from django.urls import reverse

from cms import api

from open_inwoner.cms.footer.cms_plugins import FooterPagesPlugin
from open_inwoner.cms.utils import page_setup
from open_inwoner.configurations.models import SiteConfiguration, SiteConfigurationPage
from open_inwoner.utils.tests.test_migrations import TestSuccessfulMigrations


# Pages created before a migration are created with the current models of the
# cms app, but the extensions app is migrated back: the defaults applied when a
# page gets an app would write columns that don't exist yet.
def without_page_defaults(method):
    @mock.patch("open_inwoner.cms.utils.page_setup.apply_page_defaults", new=_skip)
    @mock.patch("open_inwoner.cms.extensions.signals.apply_page_defaults", new=_skip)
    @wraps(method)
    def wrapper(*args, **kwargs):
        return method(*args, **kwargs)

    return wrapper


def _skip(page):
    pass


@tag("migrations")
class AccessLevelFromFlagsTests(TestSuccessfulMigrations):
    app = "extensions"
    migrate_from = "0011_commonextension_access_level"
    migrate_to = "0012_access_level_from_flags"

    # the cms app isn't migrated back, so pages are created with its current models

    @without_page_defaults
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

    @without_page_defaults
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


@tag("migrations")
class FooterColumnFromSiteConfigurationTests(TestSuccessfulMigrations):
    app = "extensions"
    migrate_from = "0015_pageplacement_footer_column"
    migrate_to = "0016_footer_column_from_site_configuration"

    # the other apps aren't migrated back, so this uses their current models

    @without_page_defaults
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


@tag("migrations")
class FooterColumnWithoutPagesListTests(TestSuccessfulMigrations):
    app = "extensions"
    migrate_from = "0015_pageplacement_footer_column"
    migrate_to = "0016_footer_column_from_site_configuration"

    @without_page_defaults
    def setUpBeforeMigration(self, apps):
        self.privacy = api.create_page("Privacy", "cms/fullwidth.html", "nl")
        SiteConfigurationPage.objects.create(
            configuration=SiteConfiguration.get_solo(), cms_page=self.privacy
        )

    def test_footer_pages_not_placed(self):
        PagePlacement = self.apps.get_model("extensions", "PagePlacement")

        self.assertFalse(PagePlacement.objects.exists())


@tag("migrations")
@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class SectionPagesFromRedirectPagesTests(TestSuccessfulMigrations):
    app = "extensions"
    migrate_from = "0017_commonextension_section"
    migrate_to = "0018_section_pages_from_redirect_pages"

    @without_page_defaults
    def setUpBeforeMigration(self, apps):
        def redirect_page(title, redirect, **kwargs):
            return api.create_page(
                title, "cms/fullwidth.html", "nl", redirect=redirect, **kwargs
            )

        self.questions = redirect_page("Vragen", reverse("cases:contactmoment_list"))
        # the redirect no longer resolves, the reverse id tells
        self.appointments = redirect_page(
            "Afspraken", "/weg/", reverse_id="mijn-afspraken"
        )
        self.search = redirect_page("Zoeken", reverse("search:search"))

    def _page(self, page):
        PageContent = self.apps.get_model("cms", "PageContent")
        CommonExtension = self.apps.get_model("extensions", "CommonExtension")
        extension = CommonExtension.objects.filter(extended_object_id=page.pk).first()
        return (
            extension.section if extension else "",
            PageContent.objects.get(page_id=page.pk).redirect,
        )

    def test_redirect_to_section_becomes_section_page(self):
        self.assertEqual(self._page(self.questions), ("contactmomenten", None))

    def test_bootstrapped_redirect_page_found_by_reverse_id(self):
        self.assertEqual(self._page(self.appointments), ("afspraken", None))

    def test_other_redirect_pages_left_alone(self):
        self.assertEqual(self._page(self.search), ("", reverse("search:search")))


@tag("migrations")
class SitemapFromCurrentListsTests(TestSuccessfulMigrations):
    app = "extensions"
    migrate_from = "0019_pageplacement_in_sitemap"
    migrate_to = "0020_sitemap_from_current_lists"

    @without_page_defaults
    def setUpBeforeMigration(self, apps):
        PagePlacement = apps.get_model("extensions", "PagePlacement")
        PageContent = apps.get_model("cms", "PageContent")

        def page(title, in_navigation=False, **placement):
            created = api.create_page(
                title, "cms/fullwidth.html", "nl", in_navigation=in_navigation
            )
            if placement:
                PagePlacement.objects.create(
                    extended_object=PageContent.objects.get(page_id=created.pk),
                    **placement,
                )
            return created

        self.main = page("Hoofdmenu", in_navigation=True)
        self.account = page("Account", in_account_menu=True)
        self.footer = page("Footer", footer_column="left")
        self.other = page("Bedankt")
        self.placed_elsewhere = page("Nergens", in_account_menu=False)

    def _in_sitemap(self, page):
        PagePlacement = self.apps.get_model("extensions", "PagePlacement")
        placement = PagePlacement.objects.filter(
            extended_object__page_id=page.pk
        ).first()
        return placement.in_sitemap if placement else True

    def test_pages_of_menus_and_footer_stay(self):
        self.assertTrue(self._in_sitemap(self.main))
        self.assertTrue(self._in_sitemap(self.account))
        self.assertTrue(self._in_sitemap(self.footer))

    def test_other_pages_taken_out(self):
        self.assertFalse(self._in_sitemap(self.other))
        self.assertFalse(self._in_sitemap(self.placed_elsewhere))
