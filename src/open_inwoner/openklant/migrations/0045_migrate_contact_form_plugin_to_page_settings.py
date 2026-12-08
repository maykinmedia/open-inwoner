from django.db import migrations

import structlog

logger = structlog.stdlib.get_logger(__name__)

# frozen copies of `OpenklantApphook.__name__` and of the slot and plugin type of
# the removed contact form plugin
CONTACT_PAGE_APPHOOK = "OpenklantApphook"
PLUGIN_SLOT = "contact_form"
PLUGIN_TYPE = "ContactFormPlugin"
DESCRIPTION_FIELDS = ("description_authenticated_user", "description_anonymous_user")


def migrate_plugin_to_page_settings(apps, schema_editor):
    """
    Copy the descriptions of the contact form plugin in each version of a contact
    page to the settings of that same version, then delete the plugins.

    A version that already has settings is left alone, so text an editor entered
    after deploying the new code is never overwritten.
    """
    ContentType = apps.get_model("contenttypes", "ContentType")
    PageContent = apps.get_model("cms", "PageContent")
    CMSPlugin = apps.get_model("cms", "CMSPlugin")
    ContactFormConfig = apps.get_model("openklant", "ContactFormConfig")
    ContactFormSettings = apps.get_model("openklant", "ContactFormSettings")

    page_content_type = ContentType.objects.get_for_model(PageContent)
    content_ids = PageContent.objects.filter(
        page__application_urls=CONTACT_PAGE_APPHOOK
    ).values_list("pk", flat=True)

    # raw values: the field descriptor of `ProsemirrorModelField` would wrap them
    # in a document object
    plugins = (
        ContactFormConfig.objects.filter(
            plugin_type=PLUGIN_TYPE,
            placeholder__slot=PLUGIN_SLOT,
            placeholder__content_type=page_content_type,
            placeholder__object_id__in=list(content_ids),
        )
        .order_by("position", "pk")
        .values("placeholder__object_id", *DESCRIPTION_FIELDS)
    )
    copied = 0
    for plugin in plugins:
        _settings, created = ContactFormSettings.objects.get_or_create(
            extended_object_id=plugin["placeholder__object_id"],
            defaults={name: plugin[name] for name in DESCRIPTION_FIELDS},
        )
        copied += created

    # deleting the child rows also deletes their `CMSPlugin` parent rows; the
    # second delete catches parent rows whose child row has gone missing
    deleted, _ = ContactFormConfig.objects.all().delete()
    orphans, _ = CMSPlugin.objects.filter(plugin_type=PLUGIN_TYPE).delete()
    logger.info(
        "contact_form_plugins_migrated",
        copied=copied,
        deleted=deleted,
        orphans_deleted=orphans,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("openklant", "0044_contactformsettings"),
        ("cms", "0041_alter_pageurl_unique_together_pageurl_site_and_more"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.RunPython(
            code=migrate_plugin_to_page_settings,
            # the plugins can't be restored; the page settings are left in place
            reverse_code=migrations.RunPython.noop,
        ),
    ]
