from django.db import migrations

import structlog

logger = structlog.stdlib.get_logger(__name__)

# frozen copies of `OpenklantApphook.__name__`, the removed contact form page
# template and `page_setup.DEFAULT_TEMPLATE`
CONTACT_PAGE_APPHOOK = "OpenklantApphook"
CONTACT_FORM_TEMPLATE = "cms/contactform/form_outer.html"
DEFAULT_TEMPLATE = "cms/fullwidth.html"


def _set_template(apps, from_template: str, to_template: str) -> int:
    PageContent = apps.get_model("cms", "PageContent")

    # all versions, so restoring an older one doesn't bring the template back
    return PageContent.objects.filter(
        page__application_urls=CONTACT_PAGE_APPHOOK, template=from_template
    ).update(template=to_template)


def reset_contact_page_template(apps, schema_editor):
    """
    Put contact pages back on the default template: the contact form template
    no longer exists, the view renders the whole page itself.
    """
    updated = _set_template(apps, CONTACT_FORM_TEMPLATE, DEFAULT_TEMPLATE)
    logger.info("contact_page_template_reset", page_contents_updated=updated)


def restore_contact_page_template(apps, schema_editor):
    _set_template(apps, DEFAULT_TEMPLATE, CONTACT_FORM_TEMPLATE)


class Migration(migrations.Migration):
    dependencies = [
        ("openklant", "0045_migrate_contact_form_plugin_to_page_settings"),
        ("cms", "0041_alter_pageurl_unique_together_pageurl_site_and_more"),
    ]

    operations = [
        migrations.RunPython(
            code=reset_contact_page_template,
            reverse_code=restore_contact_page_template,
        ),
    ]
