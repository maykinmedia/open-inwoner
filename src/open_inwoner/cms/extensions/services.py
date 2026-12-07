from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import QuerySet
from django.utils.translation import get_language

from cms.models import Page, PageContent
from djangocms_versioning.constants import PUBLISHED

from open_inwoner.accounts.models import User
from open_inwoner.cms.navigation.manifest import navigation_for_apphook

from .constants import AccessLevel
from .models import CommonExtension, PagePlacement


def get_common_extension(page: Page) -> CommonExtension | None:
    try:
        return page.commonextension
    except ObjectDoesNotExist:
        return None


def user_access_level(user: User | AnonymousUser) -> AccessLevel:
    """
    The highest access level `user` has. Staff users have every level, so they
    can reach any page for editing via the CMS toolbar.
    """
    # levels are ranked (see `AccessLevel`): check from the highest down
    if user.is_staff:
        return AccessLevel.STAFF
    if not user.is_authenticated:
        return AccessLevel.ANONYMOUS
    if user.is_bsn_user or user.is_eherkenning_user:
        return AccessLevel.VERIFIED
    return AccessLevel.LOGGED_IN


def may_access(extension: CommonExtension | None, user: User | AnonymousUser) -> bool:
    """
    Whether `user` may open a page with `extension`, and so see it listed. A page
    without extension is open to everyone.
    """
    if extension is None:
        return True
    return user_access_level(user) >= extension.access_level


def section_page_extensions(section: str) -> QuerySet[CommonExtension]:
    """
    The extensions of the pages standing for `section` that are live: with
    published content in the current language. A draft doesn't restrict the
    section yet.
    """
    published = PageContent._original_manager.filter(
        language=get_language(), versions__state=PUBLISHED
    )
    return CommonExtension.objects.filter(
        section=section, extended_object__in=published.values("page_id")
    )


@transaction.atomic
def apply_page_defaults(page: Page) -> None:
    """
    Give `page` the settings its app declares for a new page
    (`AppNavigation.defaults`): where it is listed, in all languages and
    versions, and its access level, menu icon and indicator. The user condition
    of the app, if any, applies. Does nothing for a page without app.

    What editors set stays: the access level is never lowered (the page may be
    live), an icon or indicator of the page's own is kept, and so is where a
    version is listed once its placement was set. A page with an app stands for
    no section.
    """
    navigation = navigation_for_apphook(page.application_urls)
    if navigation is None:
        return
    defaults = navigation.defaults

    for content in PageContent._original_manager.filter(page=page):
        _placement, created = PagePlacement.objects.get_or_create(
            extended_object=content,
            defaults={"in_account_menu": defaults.in_account_menu},
        )
        if created:
            content.in_navigation = defaults.in_main_menu
            content.save(update_fields=["in_navigation"])

    extension, _created = CommonExtension.objects.get_or_create(extended_object=page)
    extension.access_level = max(extension.access_level, defaults.access_level)
    extension.menu_icon = extension.menu_icon or defaults.menu_icon
    extension.menu_indicator = extension.menu_indicator or defaults.menu_indicator
    extension.user_specific_visibility_condition = True
    # its app's index would otherwise lead away to the section
    extension.section = ""
    # also keeps the deprecated flags in step with the access level
    extension.save()
