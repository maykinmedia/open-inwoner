from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from cms.models import Page

from .services import apply_page_defaults


@receiver(pre_save, sender=Page, dispatch_uid="extensions_remember_page_app")
def remember_page_app(sender, instance: Page, raw=False, **kwargs):
    """Note the app the page had before the save, to see if it gets one."""
    if raw or instance.pk is None:
        instance._previous_application_urls = None
        return
    instance._previous_application_urls = (
        Page.objects.filter(pk=instance.pk)
        .values_list("application_urls", flat=True)
        .first()
    )


@receiver(post_save, sender=Page, dispatch_uid="extensions_apply_page_defaults")
def apply_defaults_to_new_app_page(sender, instance: Page, raw=False, **kwargs):
    """
    A page that is given an app (e.g. in its advanced settings) gets the app's
    page settings. A page that already had an app keeps its own.
    """
    if raw:
        return
    had_app = bool(getattr(instance, "_previous_application_urls", None))
    if instance.application_urls and not had_app:
        apply_page_defaults(instance)
