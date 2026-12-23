from functools import wraps
from unittest import mock

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import override_settings, tag
from django.urls import reverse

from cms import api
from cms.models import Page, PageContent

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.footer.cms_plugins import FooterPagesPlugin
from open_inwoner.cms.products.cms_apps import ProductsApphook
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.utils import page_setup
from open_inwoner.configurations.models import SiteConfiguration, SiteConfigurationPage
from open_inwoner.questionnaire.tests.factories import QuestionnaireStepFactory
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

    @without_page_defaults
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

        questions_path = reverse("cases:contactmoment_list")
        self.questions = redirect_page("Vragen", questions_path)
        # the redirect no longer resolves, the reverse id tells
        self.appointments = redirect_page(
            "Afspraken", "/weg/", reverse_id="mijn-afspraken"
        )
        self.search = redirect_page("Zoeken", reverse("search:search"))
        # the admin's catch-all view has no URL name
        self.unnamed = redirect_page("Beheer", "/admin/foo/")
        domain = apps.get_model("sites", "Site").objects.get().domain
        self.own_site = redirect_page("Hier", f"https://{domain}{questions_path}")
        self.other_site = redirect_page("Elders", f"https://elders.nl{questions_path}")
        self.other_site_by_reverse_id = redirect_page(
            "Vragen elders", "https://elders.nl/vragen/", reverse_id="mijn-vragen"
        )
        # an archived version redirected to the section, the published one doesn't
        self.formerly = redirect_page("Vroeger", questions_path)
        PageContent = apps.get_model("cms", "PageContent")
        archived = PageContent.objects.get(page_id=self.formerly.pk)
        self._add_version(apps, archived, state="archived", number="1")
        archived.pk = None
        archived.redirect = None
        archived.save()
        self._add_version(apps, archived, state="published", number="2")

    @staticmethod
    def _add_version(apps, content, *, state, number):
        ContentType = apps.get_model("contenttypes", "ContentType")
        User = apps.get_model("accounts", "User")
        Version = apps.get_model("djangocms_versioning", "Version")
        Version.objects.create(
            content_type=ContentType.objects.get(app_label="cms", model="pagecontent"),
            object_id=content.pk,
            created_by=User.objects.get_or_create(email="redacteur@example.com")[0],
            state=state,
            number=number,
        )

    def _page(self, page):
        PageContent = self.apps.get_model("cms", "PageContent")
        CommonExtension = self.apps.get_model("extensions", "CommonExtension")
        extension = CommonExtension.objects.filter(extended_object_id=page.pk).first()
        return (
            extension.section if extension else "",
            list(
                PageContent.objects.filter(page_id=page.pk)
                .order_by("pk")
                .values_list("redirect", flat=True)
            ),
        )

    def test_redirect_to_section_becomes_section_page(self):
        self.assertEqual(self._page(self.questions), ("contactmomenten", [None]))

    def test_bootstrapped_redirect_page_found_by_reverse_id(self):
        self.assertEqual(self._page(self.appointments), ("afspraken", [None]))

    def test_other_redirect_pages_left_alone(self):
        self.assertEqual(self._page(self.search), ("", [reverse("search:search")]))

    def test_redirect_to_unnamed_view_left_alone(self):
        self.assertEqual(self._page(self.unnamed), ("", ["/admin/foo/"]))

    def test_redirect_to_own_site_by_url_becomes_section_page(self):
        self.assertEqual(self._page(self.own_site), ("contactmomenten", [None]))

    def test_redirects_to_other_sites_left_alone(self):
        for page in (self.other_site, self.other_site_by_reverse_id):
            with self.subTest(page=page.get_title()):
                section, _redirects = self._page(page)

                self.assertEqual(section, "")

    def test_old_versions_do_not_decide(self):
        self.assertEqual(
            self._page(self.formerly),
            ("", [reverse("cases:contactmoment_list"), None]),
        )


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
        _add_content_version(apps, self.other)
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

    def test_all_versions_taken_out(self):
        PagePlacement = self.apps.get_model("extensions", "PagePlacement")

        self.assertEqual(
            list(
                PagePlacement.objects.filter(
                    extended_object__page_id=self.other.pk
                ).values_list("in_sitemap", flat=True)
            ),
            [False, False],
        )


class CreateMeldingsvoorkeurenPageTestBase(TestSuccessfulMigrations):
    """Migration 0022: a page for the notification preferences under Mijn profiel."""

    app = "extensions"
    migrate_from = "0021_commonextension_user_specific_visibility_condition"
    migrate_to = "0022_create_meldingsvoorkeuren_page"

    # the cms app isn't migrated back, so the tests use its current models

    def _section_pages(self):
        return Page.objects.filter(commonextension__section="meldingsvoorkeuren")


@tag("migrations")
@override_settings(ROOT_URLCONF="open_inwoner.cms.tests.urls")
class CreateMeldingsvoorkeurenPageTests(CreateMeldingsvoorkeurenPageTestBase):
    def setUpBeforeMigration(self, apps):
        homepage = cms_tools.create_homepage()
        self.profile = cms_tools.create_apphook_page(
            ProfileApphook, title="Mijn profiel", parent_page=homepage
        )
        self.other_child = api.create_page(
            "Other", "cms/fullwidth.html", "nl", parent=self.profile
        )

    def test_page_is_created_and_published_under_profile(self):
        page = self._section_pages().get()

        self.assertEqual(page.parent_id, self.profile.pk)
        self.assertEqual(
            page.get_absolute_url("nl"),
            f"{self.profile.get_absolute_url('nl')}meldingsvoorkeuren/",
        )
        content = PageContent.objects.get(page=page, language="nl")
        self.assertEqual(content.title, "Meldingsvoorkeuren")
        self.assertEqual(page.commonextension.access_level, AccessLevel.LOGGED_IN)
        self.assertTrue(page.commonextension.requires_auth)

    def test_page_is_last_child_of_profile(self):
        page = self._section_pages().get()

        self.assertEqual(
            list(Page.objects.get(pk=self.profile.pk).get_children()),
            [self.other_child, page],
        )
        self.assertEqual(Page.find_problems(), ([], [], [], [], []))

    def test_page_leads_to_notification_preferences(self):
        self.client.force_login(UserFactory())

        # the sitemap's groups, as the homepage's navigation has them
        response = self.client.get("/")
        sitemap = response.context["site_navigation"].sitemap

        profile_item = next(
            item
            for group in sitemap
            for item in group.items
            if item.label == "Mijn profiel"
        )
        self.assertIn(
            ("Meldingsvoorkeuren", reverse("profile:notifications")),
            [(child.label, child.href) for child in profile_item.children],
        )


@tag("migrations")
class CreateMeldingsvoorkeurenPageWithoutProfileTests(
    CreateMeldingsvoorkeurenPageTestBase
):
    def setUpBeforeMigration(self, apps):
        cms_tools.create_homepage()

    def test_nothing_is_created(self):
        self.assertFalse(self._section_pages().exists())


@tag("migrations")
class CreateMeldingsvoorkeurenPageAlreadyExistsTests(
    CreateMeldingsvoorkeurenPageTestBase
):
    def setUpBeforeMigration(self, apps):
        homepage = cms_tools.create_homepage()
        cms_tools.create_apphook_page(ProfileApphook, parent_page=homepage)
        self.existing = api.create_page("Meldingen", "cms/fullwidth.html", "nl")
        CommonExtension = apps.get_model("extensions", "CommonExtension")
        CommonExtension.objects.create(
            extended_object_id=self.existing.pk, section="meldingsvoorkeuren"
        )

    def test_existing_page_is_left_alone(self):
        self.assertEqual(list(self._section_pages()), [self.existing])


@tag("migrations")
class CreateMeldingsvoorkeurenPageUrlTakenTests(CreateMeldingsvoorkeurenPageTestBase):
    def setUpBeforeMigration(self, apps):
        homepage = cms_tools.create_homepage()
        profile = cms_tools.create_apphook_page(ProfileApphook, parent_page=homepage)
        api.create_page(
            "Meldingen",
            "cms/fullwidth.html",
            "nl",
            slug="meldingsvoorkeuren",
            parent=profile,
        )

    def test_nothing_is_created(self):
        self.assertFalse(self._section_pages().exists())


class CreateZelftestPageTestBase(TestSuccessfulMigrations):
    """Migration 0023: a page for the self-diagnosis under the homepage."""

    app = "extensions"
    migrate_from = "0022_create_meldingsvoorkeuren_page"
    migrate_to = "0023_create_zelftest_page"

    # the other apps aren't migrated back, so the tests use their current models

    def _section_pages(self):
        return Page.objects.filter(commonextension__section="zelftest")


@tag("migrations")
class CreateZelftestPageTests(CreateZelftestPageTestBase):
    def setUpBeforeMigration(self, apps):
        self.homepage = cms_tools.create_homepage()
        cms_tools.create_apphook_page(ProductsApphook, parent_page=self.homepage)
        QuestionnaireStepFactory(published=True)

    def test_page_is_created_and_published_under_homepage(self):
        page = self._section_pages().get()

        self.assertEqual(page.parent_id, self.homepage.pk)
        self.assertEqual(page.get_absolute_url("nl"), "/zelftest/")
        content = PageContent.objects.get(page=page, language="nl")
        self.assertEqual(content.title, "Zelftest")
        self.assertFalse(content.in_navigation)
        self.assertEqual(page.commonextension.access_level, AccessLevel.ANONYMOUS)
        self.assertEqual(Page.find_problems(), ([], [], [], [], []))

    def test_page_leads_to_the_questionnaires(self):
        response = self.client.get("/")
        sitemap = response.context["site_navigation"].sitemap

        self.assertIn(
            ("Zelftest", reverse("products:questionnaire_list")),
            [(item.label, item.href) for group in sitemap for item in group.items],
        )


@tag("migrations")
class CreateZelftestPageWithoutQuestionnairesTests(CreateZelftestPageTestBase):
    def setUpBeforeMigration(self, apps):
        homepage = cms_tools.create_homepage()
        cms_tools.create_apphook_page(ProductsApphook, parent_page=homepage)

    def test_nothing_is_created(self):
        self.assertFalse(self._section_pages().exists())


@tag("migrations")
class CreateZelftestPageWithoutProductsPageTests(CreateZelftestPageTestBase):
    def setUpBeforeMigration(self, apps):
        cms_tools.create_homepage()
        QuestionnaireStepFactory(published=True)

    def test_nothing_is_created(self):
        self.assertFalse(self._section_pages().exists())


@tag("migrations")
class CreateZelftestPageUrlTakenTests(CreateZelftestPageTestBase):
    def setUpBeforeMigration(self, apps):
        homepage = cms_tools.create_homepage()
        cms_tools.create_apphook_page(ProductsApphook, parent_page=homepage)
        QuestionnaireStepFactory(published=True)
        api.create_page(
            "Test", "cms/fullwidth.html", "nl", slug="zelftest", parent=homepage
        )

    def test_nothing_is_created(self):
        self.assertFalse(self._section_pages().exists())
