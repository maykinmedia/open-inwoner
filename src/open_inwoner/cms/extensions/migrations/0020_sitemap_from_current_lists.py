from django.db import migrations
from django.db.models import Q

import structlog

logger = structlog.stdlib.get_logger(__name__)


def sitemap_from_current_lists(apps, schema_editor):
    """
    Keep the sitemap as it was: it listed the pages of the main menu, the
    account menu and the footer. Now it lists every page set to be in it (the
    default for new pages), so take the other pages out, in all versions.
    """
    PageContent = apps.get_model("cms", "PageContent")
    PagePlacement = apps.get_model("extensions", "PagePlacement")

    listed = (
        Q(in_navigation=True)
        | Q(pageplacement__in_account_menu=True)
        | (Q(pageplacement__isnull=False) & ~Q(pageplacement__footer_column=""))
    )
    unlisted = PageContent.objects.exclude(listed)

    count = 0
    for content in unlisted:
        PagePlacement.objects.update_or_create(
            extended_object=content, defaults={"in_sitemap": False}
        )
        count += 1

    logger.info("sitemap_from_current_lists", taken_out_of_sitemap=count)


class Migration(migrations.Migration):
    dependencies = [
        ("extensions", "0019_pageplacement_in_sitemap"),
        ("cms", "0041_alter_pageurl_unique_together_pageurl_site_and_more"),
    ]

    operations = [
        migrations.RunPython(sitemap_from_current_lists, migrations.RunPython.noop),
    ]
