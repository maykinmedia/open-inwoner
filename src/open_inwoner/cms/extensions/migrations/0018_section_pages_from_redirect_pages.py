from collections import defaultdict
from urllib.parse import urlparse

from django.db import migrations, transaction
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
PUBLISHED = "published"
DRAFT = "draft"


def _section_for_path(path: str) -> str | None:
    try:
        # a savepoint: the URLs of apphooks are built from the database, and a
        # failed query (which django CMS may swallow) would otherwise abort the
        # transaction of the whole migration
        with transaction.atomic():
            match = resolve(path)
    except Resolver404:
        return None
    except Exception:
        # the database may not be in a state to build them mid-migration
        logger.warning("section_pages_redirect_unresolved", path=path)
        return None
    if match.url_name is None:
        return None
    # by application namespace: a page may give its app an instance namespace
    # of its own
    return SECTION_BY_ROUTE.get(":".join([*match.app_names, match.url_name]))


def _section_for_redirect(content, hosts: set[str]) -> str | None:
    url = urlparse(content.redirect)
    if url.netloc and url.netloc not in hosts:
        # a redirect to another site
        return None
    return _section_for_path(url.path) or SECTION_BY_REVERSE_ID.get(
        content.page.reverse_id
    )


def _deciding_contents(apps):
    """
    The pages with a redirect, each with the contents that decide what it
    stands for: its published ones, else its drafts, else those without a
    version (from before versioning). Older versions (archived, unpublished)
    don't count.
    """
    ContentType = apps.get_model("contenttypes", "ContentType")
    Version = apps.get_model("djangocms_versioning", "Version")
    PageContent = apps.get_model("cms", "PageContent")

    redirecting = PageContent.objects.exclude(redirect=None).exclude(redirect="")
    contents = PageContent.objects.filter(
        page_id__in=redirecting.values("page_id")
    ).select_related("page")
    content_type = ContentType.objects.filter(
        app_label="cms", model="pagecontent"
    ).first()
    states = (
        dict(
            Version.objects.filter(
                content_type=content_type, object_id__in=contents.values("pk")
            ).values_list("object_id", "state")
        )
        if content_type
        else {}
    )

    by_page = defaultdict(lambda: defaultdict(list))
    for content in contents:
        by_page[content.page_id][states.get(content.pk)].append(content)
    for page_id, by_state in by_page.items():
        yield page_id, by_state[PUBLISHED] or by_state[DRAFT] or by_state[None]


def section_pages_from_redirect_pages(apps, schema_editor):
    """
    Pages that only redirected to a section of an app (e.g. "Mijn vragen") now
    stand for that section instead: set it, and clear their redirect in all
    versions, so they lead to the section as the page itself. Their current
    version decides: the published one, else the draft.
    """
    PageContent = apps.get_model("cms", "PageContent")
    CommonExtension = apps.get_model("extensions", "CommonExtension")
    Site = apps.get_model("sites", "Site")

    hosts = set(Site.objects.values_list("domain", flat=True))
    sections = {}
    for page_id, contents in _deciding_contents(apps):
        for content in contents:
            if content.redirect and (section := _section_for_redirect(content, hosts)):
                sections[page_id] = section
                break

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
        ("contenttypes", "0002_remove_content_type_name"),
        ("djangocms_versioning", "0018_fix_typo"),
        ("sites", "0002_alter_domain_unique"),
    ]

    operations = [
        migrations.RunPython(
            section_pages_from_redirect_pages, migrations.RunPython.noop
        ),
    ]
