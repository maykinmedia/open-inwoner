"""
User conditions: whether something is useful to the user at hand, e.g. whether
they can switch branch. Apps and sections name the condition their pages
depend on in their manifest (``AppNavigation.user_condition``,
``Section.user_condition``); an editor decides per page whether it applies.

Conditions only affect listing: a page is hidden from users the condition
doesn't hold for, but they may still open it (that is up to its access level).

Only checks without calls to external services belong here: they run while the
menus of every request are built.
"""

from collections.abc import Callable
from dataclasses import dataclass

from django.http import HttpRequest
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from open_inwoner.accounts.eherkenning_session import EHerkenningSessionContext
from open_inwoner.ssd.services import user_has_benefits


@dataclass(frozen=True)
class UserCondition:
    # completes "Alleen tonen als ...", e.g. "de gebruiker van vestiging kan wisselen"
    label: str | Promise
    check: Callable[[HttpRequest], bool]
    # met for staff without checking, so they can reach the page, e.g. to edit it
    staff_override: bool = False


def can_switch_branch(request: HttpRequest) -> bool:
    """Whether the user is an eHerkenning user not restricted to one branch."""
    user = request.user
    return (
        user.is_authenticated
        and user.is_eherkenning_user
        and not EHerkenningSessionContext(request).is_branch_restricted()
    )


def has_benefits(request: HttpRequest) -> bool:
    """
    Whether the user has an uitkering report to download; users without BSN
    never do. When that's not known (yet), they are assumed to have: see
    `ssd.services.user_has_benefits`.
    """
    user = request.user
    if not user.is_authenticated or not user.bsn:
        return False
    return user_has_benefits(user) is not False


USER_CONDITIONS: dict[str, UserCondition] = {
    "can_switch_branch": UserCondition(
        label=_("de gebruiker van vestiging kan wisselen"),
        check=can_switch_branch,
    ),
    "has_benefits": UserCondition(
        label=_("de gebruiker een uitkering heeft"),
        check=has_benefits,
        staff_override=True,
    ),
}


class UserConditions:
    """The conditions met by the user of a request, each checked at most once."""

    def __init__(self, request: HttpRequest):
        self.request = request
        self._met: dict[str, bool] = {}

    def met(self, name: str) -> bool:
        if name not in self._met:
            condition = USER_CONDITIONS[name]
            self._met[name] = (
                condition.staff_override and self.request.user.is_staff
            ) or condition.check(self.request)
        return self._met[name]

    def all_met(self, names) -> bool:
        return all(self.met(name) for name in names)
