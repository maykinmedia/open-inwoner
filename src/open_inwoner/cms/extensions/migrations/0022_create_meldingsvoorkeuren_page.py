from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import migrations

import structlog

logger = structlog.stdlib.get_logger(__name__)

# frozen copies of the section name (`ProfileApphook.navigation`), of
# `ProfileApphook.__name__`, and of the defaults in
# `open_inwoner.cms.utils.page_setup`
SECTION = "meldingsvoorkeuren"
PROFILE_APPHOOK = "ProfileApphook"
TITLE = "Meldingsvoorkeuren"
SLUG = "meldingsvoorkeuren"
LANGUAGE = "nl"
TEMPLATE = "cms/fullwidth.html"
CMS_BOOTSTRAP_USER_EMAIL = "cms-bootstrap@open-inwoner.local"
# frozen copy of `AccessLevel.LOGGED_IN`
ACCESS_LEVEL_LOGGED_IN = 10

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
    The treebeard path for a new last child of `parent`. The historical model
    doesn't inherit from treebeard's `MP_Node`, so the path is worked out here.
    The alphabet is base-36, so `int(x, 36)` decodes a step.
    """
    siblings = page_model.objects.filter(parent=parent)
    last_path = siblings.order_by("-path").values_list("path", flat=True).first()
    n = int(last_path[-PATH_STEPLEN:], 36) + 1 if last_path else 1
    return parent.path + _encode_path_step(n)


def _get_bootstrap_user(user_model):
    """
    The inactive, unprivileged account that setup-configuration also records as
    the author of the CMS pages it creates.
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


def create_meldingsvoorkeuren_page(apps, schema_editor):
    """
    Create and publish a page standing for the notification preferences under
    Mijn profiel, so the sitemap lists them there.

    Skipped without a profile page (a new installation or the test database,
    where setup-configuration creates the pages), if a page already stands for
    the section, and if the page's URL is taken.
    """
    Site = apps.get_model("sites", "Site")
    Page = apps.get_model("cms", "Page")
    PageUrl = apps.get_model("cms", "PageUrl")
    PageContent = apps.get_model("cms", "PageContent")
    Version = apps.get_model("djangocms_versioning", "Version")
    ContentType = apps.get_model("contenttypes", "ContentType")
    CommonExtension = apps.get_model("extensions", "CommonExtension")
    User = apps.get_model("accounts", "User")

    site = (
        Site.objects.filter(id=getattr(settings, "SITE_ID", 1)).first()
        or Site.objects.order_by("id").first()
    )
    profile_page = (
        Page.objects.filter(site=site, application_urls=PROFILE_APPHOOK)
        .order_by("path")
        .first()
    )
    if profile_page is None:
        logger.info("meldingsvoorkeuren_page_skipped", reason="no_profile_page")
        return

    if CommonExtension.objects.filter(section=SECTION).exists():
        logger.info("meldingsvoorkeuren_page_skipped", reason="page_exists")
        return

    profile_url = PageUrl.objects.filter(page=profile_page, language=LANGUAGE).first()
    if profile_url is None:
        logger.info("meldingsvoorkeuren_page_skipped", reason="no_profile_url")
        return
    path = f"{profile_url.path}/{SLUG}" if profile_url.path else SLUG
    if PageUrl.objects.filter(page__site=site, language=LANGUAGE, path=path).exists():
        logger.warning("meldingsvoorkeuren_page_skipped", reason="url_taken", path=path)
        return

    page = Page.objects.create(
        site=site,
        parent=profile_page,
        path=_next_child_path(Page, profile_page),
        depth=profile_page.depth + 1,
        numchild=0,
        created_by="cms-migration",
        changed_by="cms-migration",
    )
    profile_page.numchild += 1
    profile_page.save(update_fields=["numchild"])

    PageUrl.objects.create(
        page=page, language=LANGUAGE, slug=SLUG, path=path, managed=True
    )

    # the historical model skips the versioning manager, so the version is
    # created explicitly below
    page_content = PageContent.objects.create(
        page=page,
        language=LANGUAGE,
        title=TITLE,
        template=TEMPLATE,
        # its parent, Mijn profiel, is in the account menu, not the main menu
        in_navigation=True,
        created_by="cms-migration",
        changed_by="cms-migration",
    )

    # the historical model skips `save()`, which keeps the deprecated flags in
    # step with the access level
    CommonExtension.objects.create(
        extended_object=page,
        section=SECTION,
        access_level=ACCESS_LEVEL_LOGGED_IN,
        requires_auth=True,
    )

    # the historical model skips `Version.save()`, which numbers the version
    Version.objects.create(
        content_type=ContentType.objects.get(app_label="cms", model="pagecontent"),
        object_id=page_content.pk,
        created_by=_get_bootstrap_user(User),
        state="published",
        number="1",
    )

    logger.info("meldingsvoorkeuren_page_created", page_id=page.pk, path=path)


class Migration(migrations.Migration):
    dependencies = [
        ("extensions", "0021_commonextension_user_specific_visibility_condition"),
        ("accounts", "0099_alter_action_file_alter_document_file_and_more"),
        ("cms", "0041_alter_pageurl_unique_together_pageurl_site_and_more"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("djangocms_versioning", "0018_fix_typo"),
        ("sites", "0002_alter_domain_unique"),
    ]

    operations = [
        migrations.RunPython(
            code=create_meldingsvoorkeuren_page,
            # the page may have been edited since, so it is left in place
            reverse_code=migrations.RunPython.noop,
        ),
    ]
