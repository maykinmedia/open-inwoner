from urllib.parse import urlparse

from django.db import migrations
from django.urls import Resolver404, resolve

import structlog

logger = structlog.stdlib.get_logger(__name__)

# frozen copies of the sections' entry routes, and of the reverse ids of the
# redirect pages created by setup-configuration
SECTION_BY_ROUTE = {
    "cases:contactmoment_list": "contactmomenten",
    "profile:appointments": "afspraken",
}
SECTION_BY_REVERSE_ID = {
    "mijn-vragen": "contactmomenten",
    "mijn-afspraken": "afspraken",
}


def _section_for_redirect(redirect: str) -> str | None:
    try:
        match = resolve(urlparse(redirect).path)
    except Resolver404:
        return None
    except Exception:
        # the URLs of apphooks are built from the database, which may not be
        # in a state to do so mid-migration
        logger.warning("section_pages_redirect_unresolved", redirect=redirect)
        return None
    url_name = ":".join([*match.namespaces, match.url_name])
    return SECTION_BY_ROUTE.get(url_name)


def section_pages_from_redirect_pages(apps, schema_editor):
    """
    Pages that only redirected to a section of an app (e.g. "Mijn vragen") now
    stand for that section instead: set it, and clear their redirect in all
    versions, so they lead to the section as the page itself.
    """
    PageContent = apps.get_model("cms", "PageContent")
    CommonExtension = apps.get_model("extensions", "CommonExtension")

    sections = {}
    for content in PageContent.objects.exclude(redirect=None).exclude(redirect=""):
        section = _section_for_redirect(content.redirect)
        if section is None:
            section = SECTION_BY_REVERSE_ID.get(content.page.reverse_id)
        if section is not None:
            sections.setdefault(content.page_id, section)

    for page_id, section in sections.items():
        CommonExtension.objects.update_or_create(
            extended_object_id=page_id, defaults={"section": section}
        )
        PageContent.objects.filter(page_id=page_id).update(redirect=None)

    logger.info("section_pages_from_redirect_pages", pages=sections)


class Migration(migrations.Migration):
    dependencies = [
        ("extensions", "0017_commonextension_section"),
        ("cms", "0041_alter_pageurl_unique_together_pageurl_site_and_more"),
    ]

    operations = [
        migrations.RunPython(
            section_pages_from_redirect_pages, migrations.RunPython.noop
        ),
    ]
