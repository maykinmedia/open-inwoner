from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction

from cms.models import Page, PageContent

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


@transaction.atomic
def apply_page_defaults(page: Page) -> None:
    """
    Give `page` the settings its app declares for a new page
    (`AppNavigation.defaults`): where it is listed, in all languages and
    versions, and its access level, menu icon and indicator. The user condition
    of the app, if any, applies. Does nothing for a page without app.
    """
    navigation = navigation_for_apphook(page.application_urls)
    if navigation is None:
        return
    defaults = navigation.defaults

    contents = PageContent._original_manager.filter(page=page)
    contents.update(in_navigation=defaults.in_main_menu)
    for content in contents:
        PagePlacement.objects.update_or_create(
            extended_object=content,
            defaults={"in_account_menu": defaults.in_account_menu},
        )

    extension, _created = CommonExtension.objects.get_or_create(extended_object=page)
    extension.access_level = defaults.access_level
    extension.menu_icon = defaults.menu_icon
    extension.menu_indicator = defaults.menu_indicator
    extension.user_specific_visibility_condition = True
    # also keeps the deprecated flags in step with the access level
    extension.save()
