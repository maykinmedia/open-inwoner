from django.db import migrations

import structlog

logger = structlog.stdlib.get_logger(__name__)

# frozen copies of `HOME_REVERSE_ID` and of the apphooks the menus used to place
# by code
HOME_REVERSE_ID = "home"
ACCOUNT_MENU_APPHOOK = "ProfileApphook"
FOOTER_ONLY_APPHOOK = "SitemapApphook"


def placement_from_current_menus(apps, schema_editor):
    """
    Keep the menus as they were: the sidebar listed the homepage and the pages
    directly below it whatever their "in navigation", except the profile page
    (in the account menu instead) and the sitemap (in the footer only). Deeper
    pages were only in the mobile menu, which followed "in navigation", so they
    keep it. Now the menus follow the page settings, so set them to match, in
    all versions.
    """
    Page = apps.get_model("cms", "Page")
    PageContent = apps.get_model("cms", "PageContent")
    PagePlacement = apps.get_model("extensions", "PagePlacement")

    home = Page.objects.filter(reverse_id=HOME_REVERSE_ID).first()
    if home is None:
        return

    tree = Page.objects.filter(path__startswith=home.path, depth__gte=home.depth)
    outside_main_menu = tree.filter(
        application_urls__in=[ACCOUNT_MENU_APPHOOK, FOOTER_ONLY_APPHOOK]
    )
    sidebar = tree.filter(depth__lte=home.depth + 1)
    shown = PageContent.objects.filter(page__in=sidebar).exclude(
        page__in=outside_main_menu
    )
    updated = shown.filter(in_navigation=False).update(in_navigation=True)
    hidden = (
        PageContent.objects.filter(page__in=outside_main_menu)
        .filter(in_navigation=True)
        .update(in_navigation=False)
    )

    account_menu_contents = PageContent.objects.filter(
        page__in=tree, page__application_urls=ACCOUNT_MENU_APPHOOK
    )
    for content in account_menu_contents:
        PagePlacement.objects.update_or_create(
            extended_object=content, defaults={"in_account_menu": True}
        )

    logger.info(
        "placement_from_current_menus",
        put_in_navigation=updated,
        taken_out_of_navigation=hidden,
        put_in_account_menu=len(account_menu_contents),
    )


class Migration(migrations.Migration):
    dependencies = [
        ("extensions", "0013_pageplacement"),
        ("cms", "0041_alter_pageurl_unique_together_pageurl_site_and_more"),
    ]

    operations = [
        migrations.RunPython(placement_from_current_menus, migrations.RunPython.noop),
    ]
