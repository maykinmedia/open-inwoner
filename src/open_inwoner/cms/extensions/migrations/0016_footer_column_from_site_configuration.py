from django.db import migrations

import structlog

logger = structlog.stdlib.get_logger(__name__)

# frozen copies of the footer columns' static codes (in order) and of the
# apphooks the footer list used to add by code
FOOTER_STATIC_CODES = (
    ("left", "footer_left"),
    ("center", "footer_center"),
    ("right", "footer_right"),
)
PAGES_LIST_PLUGIN = "FooterPagesPlugin"
CONTACT_FORM_APPHOOK = "OpenklantApphook"
SITEMAP_APPHOOK = "SitemapApphook"
PUBLISHED = "published"


def _columns_with_pages_list(apps) -> list[str]:
    """The footer columns whose published content has a 'Pages List' plugin."""
    ContentType = apps.get_model("contenttypes", "ContentType")
    Version = apps.get_model("djangocms_versioning", "Version")
    AliasContent = apps.get_model("djangocms_alias", "AliasContent")
    CMSPlugin = apps.get_model("cms", "CMSPlugin")

    content_type = ContentType.objects.filter(
        app_label="djangocms_alias", model="aliascontent"
    ).first()
    if content_type is None:
        return []

    published_ids = Version.objects.filter(
        content_type=content_type, state=PUBLISHED
    ).values_list("object_id", flat=True)
    columns = []
    for column, static_code in FOOTER_STATIC_CODES:
        content_ids = AliasContent.objects.filter(
            pk__in=published_ids, alias__static_code=static_code
        ).values_list("pk", flat=True)
        if CMSPlugin.objects.filter(
            plugin_type=PAGES_LIST_PLUGIN,
            placeholder__content_type=content_type,
            placeholder__object_id__in=content_ids,
        ).exists():
            columns.append(column)
    return columns


def footer_column_from_site_configuration(apps, schema_editor):
    """
    Keep the footer as it was: every 'Pages List' plugin listed the contact form
    page, the pages of the site configuration and the sitemap page. Now a page
    says which column it is in, so give those pages the column of the plugin, in
    all versions. Where the plugin is in several columns, the first one is used.
    """
    Page = apps.get_model("cms", "Page")
    PageContent = apps.get_model("cms", "PageContent")
    PagePlacement = apps.get_model("extensions", "PagePlacement")
    SiteConfigurationPage = apps.get_model("configurations", "SiteConfigurationPage")

    columns = _columns_with_pages_list(apps)
    if not columns:
        return
    column = columns[0]

    page_ids = set(
        SiteConfigurationPage.objects.exclude(cms_page=None).values_list(
            "cms_page_id", flat=True
        )
    )
    page_ids |= set(
        Page.objects.filter(
            application_urls__in=[CONTACT_FORM_APPHOOK, SITEMAP_APPHOOK]
        ).values_list("pk", flat=True)
    )

    contents = PageContent.objects.filter(page_id__in=page_ids)
    for content in contents:
        PagePlacement.objects.update_or_create(
            extended_object=content, defaults={"footer_column": column}
        )

    logger.info(
        "footer_column_from_site_configuration",
        column=column,
        columns_with_pages_list=columns,
        pages=len(page_ids),
        contents=len(contents),
    )


class Migration(migrations.Migration):
    dependencies = [
        ("extensions", "0015_pageplacement_footer_column"),
        ("configurations", "0102_sanitize_prosemirror_link_hrefs"),
        ("djangocms_alias", "0004_alter_aliascontent_language"),
        ("djangocms_versioning", "0018_fix_typo"),
        ("contenttypes", "0002_remove_content_type_name"),
        # creates the sitemap page on an upgrade, for it to be placed here
        ("sitemap", "0001_create_sitemap_page"),
    ]

    operations = [
        migrations.RunPython(
            footer_column_from_site_configuration, migrations.RunPython.noop
        ),
    ]
