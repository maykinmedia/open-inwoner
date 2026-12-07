from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ObjectDoesNotExist

from cms.models import Page

from open_inwoner.accounts.models import User

from .constants import AccessLevel
from .models import CommonExtension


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
