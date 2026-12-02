from django.contrib.auth.models import AnonymousUser

from open_inwoner.accounts.models import User

from .models import CommonExtension


def page_hidden_for_user(
    extension: CommonExtension | None, user: User | AnonymousUser
) -> bool:
    """
    Whether a page with `extension` is kept out of the menus for `user`.

    Pages that require an account are hidden from anonymous users, and pages
    that require DigiD or eHerkenning from users logged in without a BSN or KvK.
    Staff users see every page, so they can reach it for editing via the CMS
    toolbar.
    """
    if extension is None or user.is_staff:
        return False

    if extension.requires_auth and not user.is_authenticated:
        return True

    if extension.requires_auth_bsn_or_kvk:
        return not (
            user.is_authenticated and (user.is_bsn_user or user.is_eherkenning_user)
        )

    return False
