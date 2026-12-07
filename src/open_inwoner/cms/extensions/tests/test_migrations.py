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
