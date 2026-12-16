from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import migrations

import structlog

logger = structlog.stdlib.get_logger(__name__)

# frozen copies of `SitemapApphook.__name__` and `SitemapApphook.app_name`
SITEMAP_APPHOOK = "SitemapApphook"
SITEMAP_SLUG = "sitemap"
# frozen copies of the defaults in `open_inwoner.cms.utils.page_setup`
SITEMAP_TITLE = "Sitemap"
LANGUAGE = "nl"
TEMPLATE = "cms/fullwidth.html"
CMS_BOOTSTRAP_USER_EMAIL = "cms-bootstrap@open-inwoner.local"

# treebeard path alphabet and step length used by the CMS page tree
PATH_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PATH_STEPLEN = 4


def _encode_path_step(n: int) -> str:
    digits = []
    while n:
        digits.append(PATH_ALPHABET[n % len(PATH_ALPHABET)])
        n //= len(PATH_ALPHABET)
    return "".join(reversed(digits)).zfill(PATH_STEPLEN)


def _next_child_path(page_model, parent) -> str:
    """
    Return the treebeard path for a new last child of `parent`, or for a new
    last root page if `parent` is None.

    The historical model doesn't inherit from treebeard's `MP_Node`, so the
    path is worked out here. The alphabet is base-36, so `int(x, 36)` decodes
    a step.
    """
    if parent is None:
        siblings = page_model.objects.filter(depth=1)
        prefix = ""
    else:
        siblings = page_model.objects.filter(parent=parent)
        prefix = parent.path

    last_path = siblings.order_by("-path").values_list("path", flat=True).first()
    n = int(last_path[-PATH_STEPLEN:], 36) + 1 if last_path else 1
    return prefix + _encode_path_step(n)


def _supported_fields(model, **fields) -> dict:
    """
    Return the `fields` that exist on the historical `model`.

    django-cms 5.1 adds fields that its own migrations fill for existing rows.
    Whether those migrations ran before this one depends on the upgrade path, so
    the fields can only be set if they are there. Depending on the migrations
    instead would give an inconsistent history where this one already ran.
    """
    names = {field.name for field in model._meta.get_fields()}
    return {name: value for name, value in fields.items() if name in names}


def _get_bootstrap_user(user_model):
    """
    Return the inactive, unprivileged account that setup-configuration also
    records as the author of the CMS pages it creates.
    """
    user, _ = user_model.objects.get_or_create(
        email=CMS_BOOTSTRAP_USER_EMAIL,
        defaults={
            "is_active": False,
            "is_staff": False,
            "is_superuser": False,
            "password": make_password(None),
        },
    )
    return user


def create_sitemap_page(apps, schema_editor):
    """
    Create and publish the CMS page that hosts the sitemap, which used to be a
    fixed URL, so existing installations keep their sitemap.

    Placed under the homepage (if there is one) at the old '/sitemap/' URL,
    like setup-configuration does. Skipped on a database without any pages
    (a new installation or the test database, where setup-configuration
    creates the pages) and if the page or its URL already exists.
    """
    Site = apps.get_model("sites", "Site")
    Page = apps.get_model("cms", "Page")
    PageUrl = apps.get_model("cms", "PageUrl")
    PageContent = apps.get_model("cms", "PageContent")
    Version = apps.get_model("djangocms_versioning", "Version")
    ContentType = apps.get_model("contenttypes", "ContentType")
    User = apps.get_model("accounts", "User")

    site = (
        Site.objects.filter(id=getattr(settings, "SITE_ID", 1)).first()
        or Site.objects.order_by("id").first()
    )
    if site is None or not Page.objects.filter(site=site).exists():
        logger.info("sitemap_page_skipped", reason="no_pages")
        return

    if Page.objects.filter(application_urls=SITEMAP_APPHOOK).exists():
        logger.info("sitemap_page_skipped", reason="page_exists")
        return

    if PageUrl.objects.filter(
        page__site=site, language=LANGUAGE, path=SITEMAP_SLUG
    ).exists():
        logger.warning("sitemap_page_skipped", reason="url_taken", path=SITEMAP_SLUG)
        return

    homepage = Page.objects.filter(site=site, is_home=True).first()

    page = Page.objects.create(
        site=site,
        parent=homepage,
        path=_next_child_path(Page, homepage),
        depth=homepage.depth + 1 if homepage else 1,
        numchild=0,
        application_urls=SITEMAP_APPHOOK,
        application_namespace=SITEMAP_SLUG,
        created_by="cms-migration",
        changed_by="cms-migration",
    )
    if homepage:
        homepage.numchild += 1
        homepage.save(update_fields=["numchild"])

    # the homepage has no URL path of its own, so its children sit at the root
    PageUrl.objects.create(
        page=page,
        language=LANGUAGE,
        slug=SITEMAP_SLUG,
        path=SITEMAP_SLUG,
        managed=True,
        # cms 0045; the historical model skips `PageUrl.save()`, which sets it
        **_supported_fields(PageUrl, site=site),
    )

    # the historical model skips the versioning manager, so the version is
    # created explicitly below
    page_content = PageContent.objects.create(
        page=page,
        language=LANGUAGE,
        title=SITEMAP_TITLE,
        template=TEMPLATE,
        # reached through the footer, not the main menu
        in_navigation=False,
        created_by="cms-migration",
        changed_by="cms-migration",
        # cms 0044; the page URL is derived from this slug on publish
        **_supported_fields(PageContent, slug=SITEMAP_SLUG),
    )

    # the historical model skips `Version.save()`, which numbers the version
    Version.objects.create(
        content_type=ContentType.objects.get(app_label="cms", model="pagecontent"),
        object_id=page_content.pk,
        created_by=_get_bootstrap_user(User),
        state="published",
        number="1",
    )

    logger.info("sitemap_page_created", page_id=page.pk)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0099_alter_action_file_alter_document_file_and_more"),
        ("cms", "0041_alter_pageurl_unique_together_pageurl_site_and_more"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("djangocms_versioning", "0018_fix_typo"),
        ("sites", "0002_alter_domain_unique"),
    ]

    operations = [
        migrations.RunPython(
            code=create_sitemap_page,
            # the page may have been edited since, so it is left in place
            reverse_code=migrations.RunPython.noop,
        ),
    ]
