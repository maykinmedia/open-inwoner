import json
import uuid

from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.test import tag

from cms import api
from cms.models import CMSPlugin, PageContent, Placeholder
from djangocms_versioning.models import Version
from zgw_consumers.constants import AuthTypes

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.tests import cms_tools
from open_inwoner.openzaak.tests.factories import ServiceFactory
from open_inwoner.utils.tests.test_migrations import TestSuccessfulMigrations

_ESUITE_CONTACTMOMENT_UUID = "aaaaaaaa-aaaa-aaaa-aaaa-111111111111"


@tag("migrations")
class SeenAnswerMigrationTest(TestSuccessfulMigrations):
    """Migration 0040: the boolean 'KlantContactMomentAnswer.is_seen' flag is
    replaced with 'last_seen_answer_uuid'.

    eSuite holds one answer per contactmoment, so for its rows the flag translates
    exactly. A Klanten API row's url is the question's klantcontact rather than the
    answer's, so nothing there identifies the answer that was read.
    """

    app = "openklant"
    migrate_from = "0039_openklant2config_vragen_cache_timeout_and_more"
    migrate_to = "0040_klantcontactmomentanswer_last_seen_answer_uuid_and_more"

    def setUpBeforeMigration(self, apps):
        KlantContactMomentAnswer = apps.get_model(
            "openklant", "KlantContactMomentAnswer"
        )
        user = UserFactory()

        def _answer(url, is_seen):
            return KlantContactMomentAnswer.objects.create(
                user_id=user.id, contactmoment_url=url, is_seen=is_seen
            ).id

        self.seen_id = _answer(
            f"http://esuite.nl/contactmomenten/{_ESUITE_CONTACTMOMENT_UUID}",
            is_seen=True,
        )
        self.unseen_id = _answer(
            "http://esuite.nl/contactmomenten/aaaaaaaa-aaaa-aaaa-aaaa-222222222222",
            is_seen=False,
        )
        self.without_uuid_id = _answer(
            "http://esuite.nl/contactmomenten/legacy", is_seen=True
        )
        self.batch_ids = [
            _answer(f"http://esuite.nl/contactmomenten/{uuid.uuid4()}", is_seen=True)
            for _ in range(5)
        ]

    def _answers(self):
        return self.apps.get_model("openklant", "KlantContactMomentAnswer").objects

    def test_seen_esuite_answer_is_identified_by_its_contactmoment(self):
        self.assertEqual(
            self._answers().get(id=self.seen_id).last_seen_answer_uuid,
            uuid.UUID(_ESUITE_CONTACTMOMENT_UUID),
        )

    def test_unseen_answer_is_left_alone(self):
        self.assertIsNone(self._answers().get(id=self.unseen_id).last_seen_answer_uuid)

    def test_url_without_uuid_is_skipped_rather_than_failing(self):
        self.assertIsNone(
            self._answers().get(id=self.without_uuid_id).last_seen_answer_uuid
        )

    def test_every_seen_row_is_carried_over(self):
        carried_over = self._answers().filter(
            id__in=self.batch_ids, last_seen_answer_uuid__isnull=False
        )
        self.assertEqual(carried_over.count(), len(self.batch_ids))


def _make_openklant2_config(apps, service=None):
    OpenKlant2Config = apps.get_model("openklant", "OpenKlant2Config")
    return OpenKlant2Config.objects.create(service=service)


def _make_service(apps, **kwargs):
    Service = apps.get_model("zgw_consumers", "Service")
    service_obj = ServiceFactory(**kwargs)
    return Service.objects.get(id=service_obj.id)


@tag("migrations")
class MigrateLegacyServiceAuthTest(TestSuccessfulMigrations):
    """Migration 0041: a Service configured the old way (the actual token
    in `secret`, whatever `auth_type` happened to be set) is rewritten to
    the `auth_type=api_key` shape the fixed OpenKlant2Service client
    (commit 28c72c76) now reads its Authorization header from.
    """

    app = "openklant"
    migrate_from = "0040_klantcontactmomentanswer_last_seen_answer_uuid_and_more"
    migrate_to = "0041_migrate_openklant2_service_auth"

    def setUpBeforeMigration(self, apps):
        service = _make_service(
            apps,
            auth_type=AuthTypes.zgw,
            secret="abc123",
            header_key="",
            header_value="",
        )
        self.config_id = _make_openklant2_config(apps, service=service).id

    def _service(self):
        OpenKlant2Config = self.apps.get_model("openklant", "OpenKlant2Config")
        return OpenKlant2Config.objects.get(id=self.config_id).service

    def test_service_is_rewritten_to_api_key_auth(self):
        service = self._service()
        self.assertEqual(service.auth_type, AuthTypes.api_key)
        self.assertEqual(service.header_key, "Authorization")
        self.assertEqual(service.header_value, "Token abc123")


@tag("migrations")
class AlreadyMigratedServiceAuthTest(TestSuccessfulMigrations):
    """Migration 0041 is a no-op for a Service already in the expected
    `auth_type=api_key` shape, even if a leftover `secret` is still set."""

    app = "openklant"
    migrate_from = "0040_klantcontactmomentanswer_last_seen_answer_uuid_and_more"
    migrate_to = "0041_migrate_openklant2_service_auth"

    def setUpBeforeMigration(self, apps):
        service = _make_service(
            apps,
            auth_type=AuthTypes.api_key,
            secret="abc123",
            header_key="Authorization",
            header_value="Token untouched",
        )
        self.config_id = _make_openklant2_config(apps, service=service).id

    def test_service_is_left_untouched(self):
        OpenKlant2Config = self.apps.get_model("openklant", "OpenKlant2Config")
        service = OpenKlant2Config.objects.get(id=self.config_id).service
        self.assertEqual(service.header_value, "Token untouched")


@tag("migrations")
class ServiceWithoutSecretAuthTest(TestSuccessfulMigrations):
    """Migration 0041 leaves a Service alone if there is no `secret` to
    derive a token from, rather than writing an empty Authorization header."""

    app = "openklant"
    migrate_from = "0040_klantcontactmomentanswer_last_seen_answer_uuid_and_more"
    migrate_to = "0041_migrate_openklant2_service_auth"

    def setUpBeforeMigration(self, apps):
        service = _make_service(
            apps,
            auth_type=AuthTypes.zgw,
            secret="",
            header_key="",
            header_value="",
        )
        self.config_id = _make_openklant2_config(apps, service=service).id

    def test_service_is_left_untouched(self):
        OpenKlant2Config = self.apps.get_model("openklant", "OpenKlant2Config")
        service = OpenKlant2Config.objects.get(id=self.config_id).service
        self.assertEqual(service.auth_type, AuthTypes.zgw)
        self.assertEqual(service.header_key, "")


@tag("migrations")
class NoLinkedServiceAuthTest(TestSuccessfulMigrations):
    """Migration 0041 is a no-op when the openklant2 config has no linked
    Service at all (e.g. a fresh environment)."""

    app = "openklant"
    migrate_from = "0040_klantcontactmomentanswer_last_seen_answer_uuid_and_more"
    migrate_to = "0041_migrate_openklant2_service_auth"

    def setUpBeforeMigration(self, apps):
        self.config_id = _make_openklant2_config(apps, service=None).id

    def test_migration_does_not_raise(self):
        OpenKlant2Config = self.apps.get_model("openklant", "OpenKlant2Config")
        config = OpenKlant2Config.objects.get(id=self.config_id)
        self.assertIsNone(config.service_id)


def _text_with_link(text, href):
    return {
        "type": "doc",
        "content": [
            {
                "type": "paragraph",
                "content": [
                    {
                        "type": "text",
                        "text": text,
                        "marks": [{"type": "link", "attrs": {"href": href}}],
                    }
                ],
            }
        ],
    }


@tag("migrations")
class SanitizeProsemirrorLinkHrefsMigrationTest(TestSuccessfulMigrations):
    """
    Test migration 0042: strip unsafe hrefs from stored prosemirror link marks
    on ContactFormConfig.description_authenticated_user/description_anonymous_user.
    """

    migrate_from = "0041_migrate_openklant2_service_auth"
    migrate_to = "0042_sanitize_prosemirror_link_hrefs"
    app = "openklant"

    def setUpBeforeMigration(self, apps):
        Placeholder = apps.get_model("cms", "Placeholder")
        placeholder = Placeholder.objects.create(slot="content")

        # Use raw SQL to create the CMSPlugin row, avoiding treebeard fields
        # (depth, path, numchild) removed in CMS 4.
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO cms_cmsplugin
                    (placeholder_id, language, plugin_type, position, creation_date, changed_date)
                VALUES (%s, %s, %s, %s, NOW(), NOW())
                RETURNING id
                """,
                (placeholder.id, "nl", "ContactFormPlugin", 0),
            )
            self.plugin_id = cursor.fetchone()[0]

            cursor.execute(
                """
                INSERT INTO openklant_contactformconfig
                    (cmsplugin_ptr_id, description_authenticated_user, description_anonymous_user)
                VALUES (%s, %s::jsonb, %s::jsonb)
                """,
                (
                    self.plugin_id,
                    json.dumps(_text_with_link("click", "javascript:alert(1)")),
                    json.dumps(_text_with_link("click", "https://example.com")),
                ),
            )

    def _get_field(self, field_name):
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT {field_name}::text FROM openklant_contactformconfig "
                "WHERE cmsplugin_ptr_id = %s",
                (self.plugin_id,),
            )
            return json.loads(cursor.fetchone()[0])

    def test_unsafe_href_stripped_from_description_authenticated_user(self):
        doc = self._get_field("description_authenticated_user")
        text_node = doc["content"][0]["content"][0]
        self.assertEqual(text_node["marks"], [])

    def test_safe_href_preserved_on_description_anonymous_user(self):
        doc = self._get_field("description_anonymous_user")
        text_node = doc["content"][0]["content"][0]
        self.assertEqual(text_node["marks"][0]["attrs"]["href"], "https://example.com")


@tag("migrations")
class SetContactPageTemplateMigrationTest(TestSuccessfulMigrations):
    """
    Test migration 0043: put contact pages on the contact form template.
    """

    migrate_from = "0042_sanitize_prosemirror_link_hrefs"
    migrate_to = "0043_set_contact_page_template"
    app = "openklant"

    def setUpBeforeMigration(self, apps):
        # the cms app isn't migrated back, so its current models can be used
        self.contact_page = api.create_page(
            "Contact",
            "cms/fullwidth.html",
            "nl",
            apphook="OpenklantApphook",
            apphook_namespace="openklant",
        )
        cms_tools.publish_page(self.contact_page, "nl")
        self.other_page = api.create_page("Other", "cms/fullwidth.html", "nl")

    def _get_template(self, page):
        PageContent = self.apps.get_model("cms", "PageContent")
        return PageContent.objects.get(page_id=page.pk, language="nl").template

    def test_contact_page_gets_contact_form_template(self):
        self.assertEqual(
            self._get_template(self.contact_page), "cms/contactform/form_outer.html"
        )

    def test_other_page_is_left_untouched(self):
        self.assertEqual(self._get_template(self.other_page), "cms/fullwidth.html")


def _prosemirror_doc(text: str) -> dict:
    return {
        "type": "doc",
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
    }


def _create_contact_page(namespace: str = "openklant"):
    """Create a contact page whose first version is published."""
    page = api.create_page(
        "Contact",
        "cms/fullwidth.html",
        "nl",
        apphook="OpenklantApphook",
        apphook_namespace=namespace,
    )
    cms_tools.publish_page(page, "nl")
    return page


def _create_draft(page):
    """Create a draft version next to the published one of `page`."""
    content = PageContent._original_manager.create(
        page=page, language="nl", title="Contact", template="cms/fullwidth.html"
    )
    Version.objects.create(content=content, created_by=UserFactory())
    return content


def _add_contact_form_plugin(apps, content, text: str):
    """Add the (no longer registered) contact form plugin to `content`."""
    placeholder, _ = Placeholder.objects.get_or_create(
        slot="contact_form",
        content_type=ContentType.objects.get_for_model(content),
        object_id=content.pk,
    )
    ContactFormConfig = apps.get_model("openklant", "ContactFormConfig")
    return ContactFormConfig.objects.create(
        placeholder_id=placeholder.pk,
        plugin_type="ContactFormPlugin",
        language="nl",
        position=1,
        description_authenticated_user=_prosemirror_doc(f"{text} (authenticated)"),
        description_anonymous_user=_prosemirror_doc(f"{text} (anonymous)"),
    ).pk


def _get_descriptions(apps, content) -> dict:
    # raw values: the field descriptor of `ProsemirrorModelField` would wrap them
    return (
        apps.get_model("openklant", "ContactFormSettings")
        .objects.filter(extended_object_id=content.pk)
        .values("description_authenticated_user", "description_anonymous_user")
        .get()
    )


@tag("migrations")
class MigrateContactFormPluginMigrationTest(TestSuccessfulMigrations):
    """
    Test migration 0045: move the contact form plugin's descriptions to the
    settings of the page version it is in.
    """

    migrate_from = "0044_contactformsettings"
    migrate_to = "0045_migrate_contact_form_plugin_to_page_settings"
    app = "openklant"

    def setUpBeforeMigration(self, apps):
        # the cms app isn't migrated back, so its current models can be used
        page = _create_contact_page()
        self.published = PageContent._original_manager.get(page=page, language="nl")
        _add_contact_form_plugin(apps, self.published, "Published")
        self.draft = _create_draft(page)
        _add_contact_form_plugin(apps, self.draft, "Draft")

        edited_page = _create_contact_page("edited")
        self.edited = PageContent._original_manager.get(page=edited_page, language="nl")
        _add_contact_form_plugin(apps, self.edited, "Plugin")
        apps.get_model("openklant", "ContactFormSettings").objects.create(
            extended_object_id=self.edited.pk,
            description_anonymous_user=_prosemirror_doc("Edited"),
        )

        self.without_plugin = PageContent._original_manager.get(
            page=_create_contact_page("empty"), language="nl"
        )

    def test_each_version_keeps_its_descriptions(self):
        for content, text in ((self.published, "Published"), (self.draft, "Draft")):
            with self.subTest(text):
                self.assertEqual(
                    _get_descriptions(self.apps, content),
                    {
                        "description_authenticated_user": _prosemirror_doc(
                            f"{text} (authenticated)"
                        ),
                        "description_anonymous_user": _prosemirror_doc(
                            f"{text} (anonymous)"
                        ),
                    },
                )

    def test_existing_settings_kept(self):
        self.assertEqual(
            _get_descriptions(self.apps, self.edited),
            {
                "description_authenticated_user": None,
                "description_anonymous_user": _prosemirror_doc("Edited"),
            },
        )

    def test_version_without_plugin_gets_no_settings(self):
        ContactFormSettings = self.apps.get_model("openklant", "ContactFormSettings")

        self.assertFalse(
            ContactFormSettings.objects.filter(
                extended_object_id=self.without_plugin.pk
            ).exists()
        )

    def test_plugins_deleted_from_all_versions(self):
        self.assertFalse(
            CMSPlugin.objects.filter(plugin_type="ContactFormPlugin").exists()
        )
        self.assertFalse(
            self.apps.get_model("openklant", "ContactFormConfig").objects.exists()
        )


@tag("migrations")
class ResetContactPageTemplateMigrationTest(TestSuccessfulMigrations):
    """
    Test migration 0046: put contact pages back on the default template.
    """

    migrate_from = "0045_migrate_contact_form_plugin_to_page_settings"
    migrate_to = "0046_reset_contact_page_template"
    app = "openklant"

    def setUpBeforeMigration(self, apps):
        self.contact_page = _create_contact_page()
        # the contact form template is no longer in CMS_TEMPLATES, so
        # `api.create_page` refuses it
        PageContent._original_manager.filter(page=self.contact_page).update(
            template="cms/contactform/form_outer.html"
        )
        self.other_page = api.create_page(
            "Other", "cms/cms_flatpage_template.html", "nl"
        )

    def _get_template(self, page):
        return PageContent._original_manager.get(page=page, language="nl").template

    def test_contact_page_gets_default_template(self):
        self.assertEqual(self._get_template(self.contact_page), "cms/fullwidth.html")

    def test_other_page_is_left_untouched(self):
        self.assertEqual(
            self._get_template(self.other_page), "cms/cms_flatpage_template.html"
        )
