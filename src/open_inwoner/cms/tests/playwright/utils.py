"""
Helpers to look up the CMS content that a browser test works with.
"""

from django.contrib.contenttypes.models import ContentType
from django.db.models import Model

from cms.models import Page, PageContent, Placeholder
from cms.utils.placeholder import get_declared_placeholders_for_obj
from djangocms_versioning.models import Version


def get_version(content: Model) -> Version:
    return Version.objects.get(
        content_type=ContentType.objects.get_for_model(content), object_id=content.pk
    )


def get_draft(cms_page: Page) -> PageContent:
    """
    Get the content being edited, rather than the version `cms_page` has cached.
    """
    return Page.objects.get(pk=cms_page.pk).get_admin_content("nl")


def get_homepage_draft() -> PageContent:
    return Page.objects.get(is_home=True).get_admin_content("nl")


def get_placeholder_slots(content: PageContent) -> list[str]:
    return [declared.slot for declared in get_declared_placeholders_for_obj(content)]


def get_placeholder(content: Model, slot: str) -> Placeholder:
    return Placeholder.objects.get_for_obj(content).get(slot=slot)
