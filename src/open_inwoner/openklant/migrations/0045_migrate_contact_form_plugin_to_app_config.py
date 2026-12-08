from django.db import migrations

import structlog

logger = structlog.stdlib.get_logger(__name__)

# frozen copies of `OpenklantApphook.__name__`, `OpenklantApphook.app_name`,
# the type `AppHookConfig.save()` would set on `ContactFormAppConfig`, and the
# slot and plugin type of the removed contact form plugin
CONTACT_PAGE_APPHOOK = "OpenklantApphook"
CONTACT_PAGE_NAMESPACE = "openklant"
APP_CONFIG_TYPE = "open_inwoner.openklant.cms_appconfig.ContactFormAppConfig"
PLUGIN_SLOT = "contact_form"
PLUGIN_TYPE = "ContactFormPlugin"
DESCRIPTION_FIELDS = ("description_authenticated_user", "description_anonymous_user")

# the version whose plugin wins: what visitors currently see, else the work in
# progress, else the most recent page content
VERSION_STATE_PRIORITY = {"published": 0, "draft": 1}


def _get_source_descriptions(apps, page) -> dict | None:
    """
    Return the descriptions of the contact form plugin of the `page` version
    that is published, or a draft if none is, or else the most recent one;
    `None` if that version has no plugin.
    """
    ContentType = apps.get_model("contenttypes", "ContentType")
    PageContent = apps.get_model("cms", "PageContent")
    Placeholder = apps.get_model("cms", "Placeholder")
    Version = apps.get_model("djangocms_versioning", "Version")
    ContactFormConfig = apps.get_model("openklant", "ContactFormConfig")

    page_content_type = ContentType.objects.get_for_model(PageContent)
    content_ids = list(
        PageContent.objects.filter(page=page).values_list("pk", flat=True)
    )
    if not content_ids:
        return None

    # contents without a version (e.g. created outside the admin) rank last
    states = dict(
        Version.objects.filter(
            content_type=page_content_type, object_id__in=content_ids
        ).values_list("object_id", "state")
    )
    source_id = min(
        content_ids,
        key=lambda content_id: (
            VERSION_STATE_PRIORITY.get(
                states.get(content_id), len(VERSION_STATE_PRIORITY)
            ),
            -content_id,
        ),
    )
    placeholder = Placeholder.objects.filter(
        content_type=page_content_type,
        object_id=source_id,
        slot=PLUGIN_SLOT,
    ).first()
    if placeholder is None:
        return None

    # raw values: the field descriptor of `ProsemirrorModelField` would wrap them
    # in a document object
    return (
        ContactFormConfig.objects.filter(
            placeholder=placeholder, plugin_type=PLUGIN_TYPE
        )
        .values(*DESCRIPTION_FIELDS)
        .first()
    )


def migrate_plugin_to_app_config(apps, schema_editor):
    """
    Copy the descriptions of the contact form plugin to the app config of its
    page, then delete the plugin from every page version.

    An app config that already has a description is left alone, so text an
    editor entered after deploying the new code is never overwritten.
    """
    Page = apps.get_model("cms", "Page")
    CMSPlugin = apps.get_model("cms", "CMSPlugin")
    ContactFormAppConfig = apps.get_model("openklant", "ContactFormAppConfig")
    ContactFormConfig = apps.get_model("openklant", "ContactFormConfig")

    for page in Page.objects.filter(application_urls=CONTACT_PAGE_APPHOOK):
        if not page.application_namespace:
            page.application_namespace = CONTACT_PAGE_NAMESPACE
            page.save(update_fields=["application_namespace"])

        config, created = ContactFormAppConfig.objects.get_or_create(
            namespace=page.application_namespace,
            defaults={"type": APP_CONFIG_TYPE},
        )
        descriptions = _get_source_descriptions(apps, page)
        # raw values, as above; an empty description is stored as JSON null
        # rather than SQL NULL, so a database `isnull` filter can't be used
        config_queryset = ContactFormAppConfig.objects.filter(pk=config.pk)
        config_is_empty = not any(
            config_queryset.values_list(*DESCRIPTION_FIELDS).get()
        )
        copied = bool(descriptions and config_is_empty)
        if copied:
            config_queryset.update(**descriptions)

        logger.info(
            "contact_form_app_config_migrated",
            page_id=page.pk,
            namespace=page.application_namespace,
            app_config_created=created,
            descriptions_copied=copied,
        )

    # deleting the child rows also deletes their `CMSPlugin` parent rows; the
    # second delete catches parent rows whose child row has gone missing
    deleted, _ = ContactFormConfig.objects.all().delete()
    orphans, _ = CMSPlugin.objects.filter(plugin_type=PLUGIN_TYPE).delete()
    logger.info(
        "contact_form_plugins_deleted", deleted=deleted, orphans_deleted=orphans
    )


class Migration(migrations.Migration):
    dependencies = [
        ("openklant", "0044_contactformappconfig"),
        ("cms", "0041_alter_pageurl_unique_together_pageurl_site_and_more"),
        ("djangocms_versioning", "0018_fix_typo"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.RunPython(
            code=migrate_plugin_to_app_config,
            # the plugins can't be restored; the app configs are left in place
            reverse_code=migrations.RunPython.noop,
        ),
    ]
