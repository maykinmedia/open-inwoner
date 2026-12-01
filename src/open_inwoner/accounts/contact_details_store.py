"""
The single writer of a user's contact details: the flat ``User.email`` /
``User.phonenumber`` fields, the user's DigitalAddress rows, and the login type
denormalised onto those rows.

Callers describe a change as a transition on the immutable
:class:`~open_inwoner.accounts.contact_details.ContactDetails` value; this
module loads the current state (locking the user row), applies the transition
and writes the difference.
"""

from collections.abc import Callable
from typing import TYPE_CHECKING

from django.db import transaction

import structlog

from .contact_details import Address, ContactDetails, check_invariants

if TYPE_CHECKING:
    from .models import User

logger = structlog.stdlib.get_logger(__name__)

FLAT_USER_FIELDS = ("email", "phonenumber", "login_type")


def load(user: "User", *, for_update: bool = False) -> ContactDetails:
    """
    The stored contact details of ``user``. With ``for_update``, the user row
    is locked until the end of the surrounding transaction.
    """
    users = type(user)._default_manager.filter(pk=user.pk)
    if for_update:
        users = users.select_for_update()
    email, phonenumber, login_type = users.values_list(*FLAT_USER_FIELDS).get()
    return ContactDetails(
        login_type=login_type,
        email=email,
        phonenumber=phonenumber,
        addresses=tuple(
            Address(type=type_, value=value, is_primary=is_primary, id=pk)
            for pk, type_, value, is_primary in user.digital_addresses.order_by(
                "pk"
            ).values_list("pk", "type", "value", "is_standard_for_type")
        ),
    )


def save(user: "User", old: ContactDetails, new: ContactDetails) -> None:
    """
    Write the difference between ``old`` (as loaded) and ``new``. The flat
    fields of the ``user`` instance are updated too.
    """
    old_by_id = {a.id: a for a in old.addresses}
    new_ids = {a.id for a in new.addresses if a.id is not None}

    # Deletions first, so their values are free for updates and creations
    if removed := [pk for pk in old_by_id if pk not in new_ids]:
        user.digital_addresses.filter(pk__in=removed).delete()

    # Demotions before promotions: a user has at most one primary per type
    changed = [a for a in new.addresses if a.id is not None and a != old_by_id[a.id]]
    for address in sorted(changed, key=lambda a: a.is_primary):
        user.digital_addresses.filter(pk=address.id).update(
            value=address.value, is_standard_for_type=address.is_primary
        )

    for address in new.addresses:
        if address.id is None:
            user.digital_addresses.create(
                type=address.type,
                value=address.value,
                is_standard_for_type=address.is_primary,
                login_type=new.login_type,
            )

    # DigitalAddress.login_type is a copy of the user's, and drives the database
    # uniqueness constraint on email addresses
    user.digital_addresses.exclude(login_type=new.login_type).update(
        login_type=new.login_type
    )

    changed_fields = [f for f in FLAT_USER_FIELDS if getattr(old, f) != getattr(new, f)]
    for field in FLAT_USER_FIELDS:
        setattr(user, field, getattr(new, field))
    if changed_fields:
        user.save(update_fields=changed_fields)

    if problems := check_invariants(new):
        # Pre-existing data may not follow the rules yet; don't block writes.
        logger.warning(
            "contact_details_inconsistent", user_id=user.pk, problems=problems
        )


def update(
    user: "User", transition: Callable[[ContactDetails], ContactDetails]
) -> ContactDetails:
    """Apply ``transition`` to the (locked) stored contact details of ``user``."""
    with transaction.atomic():
        old = load(user, for_update=True)
        new = transition(old)
        save(user, old, new)
    return new
