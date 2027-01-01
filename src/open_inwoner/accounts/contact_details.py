"""
A user's contact details as an immutable value, the transitions applied to it,
and its invariants.

A user's email and phone number are stored twice: in the flat ``User.email`` /
``User.phonenumber`` fields (used for login, mail etc.) and as standard
("primary") DigitalAddress rows (used by the profile page and the klanten
syncs), next to any additional addresses. This module describes how they
should change together, without touching the database. Persisting is done
exclusively by :mod:`open_inwoner.accounts.contact_details_store`.

What a change amounts to is described by the events :func:`changes` derives
from the value before and after it; the store writes the addresses from them,
and callers use them to decide on follow-up effects (e.g. pushing the change to
a klanten API).
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace

from .choices import DigitalAddressType
from .emails import is_placeholder_email, is_verified_email

FLAT_FIELDS = {
    DigitalAddressType.email: "email",
    DigitalAddressType.phone: "phonenumber",
}


def address_key(type: str, value: str) -> str:
    """The value addresses of a type are compared by (emails ignore case)."""
    return value.lower() if type == DigitalAddressType.email else value


@dataclass(frozen=True)
class Address:
    type: str
    value: str
    is_primary: bool
    # None for an address that is not stored yet
    id: int | None = None

    @property
    def key(self) -> str:
        return address_key(self.type, self.value)


@dataclass(frozen=True)
class ContactDetails:
    login_type: str
    email: str
    phonenumber: str
    addresses: tuple[Address, ...] = ()
    # Not changed by any transition, but needed to tell whether a change of
    # email loses its verification
    verified_email: str = ""

    def flat_value(self, type: str) -> str:
        return getattr(self, FLAT_FIELDS[type])

    def of_type(self, type: str) -> tuple[Address, ...]:
        return tuple(address for address in self.addresses if address.type == type)

    def primary(self, type: str) -> Address | None:
        return next((a for a in self.of_type(type) if a.is_primary), None)

    @property
    def has_verified_email(self) -> bool:
        return is_verified_email(self.email, self.verified_email)


@dataclass(frozen=True)
class AddressAdded:
    address: Address


@dataclass(frozen=True)
class AddressRemoved:
    address: Address


@dataclass(frozen=True)
class AddressChanged:
    """The value and/or primary flag of a stored address changed."""

    before: Address
    after: Address


@dataclass(frozen=True)
class FlatValueChanged:
    """The user's ``email`` or ``phonenumber`` (see ``FLAT_FIELDS``) changed."""

    type: str
    before: str
    after: str


@dataclass(frozen=True)
class EmailVerificationLost:
    """The user's email changed to an address other than the verified one."""

    verified_email: str
    email: str


Event = (
    AddressAdded
    | AddressRemoved
    | AddressChanged
    | FlatValueChanged
    | EmailVerificationLost
)


def changes(old: ContactDetails, new: ContactDetails) -> tuple[Event, ...]:
    """
    The events that take ``old`` to ``new``. Stored addresses are matched by
    id; an address without one is new.
    """
    old_by_id = {a.id: a for a in old.addresses}
    new_ids = {a.id for a in new.addresses if a.id is not None}
    if unknown := new_ids - old_by_id.keys():
        raise ValueError(f"Unknown address ids: {sorted(unknown)}")

    events: list[Event] = [
        AddressRemoved(a) for a in old.addresses if a.id not in new_ids
    ]
    for address in new.addresses:
        if address.id is None:
            events.append(AddressAdded(address))
        elif address != old_by_id[address.id]:
            events.append(AddressChanged(old_by_id[address.id], address))
    events.extend(
        FlatValueChanged(type, old.flat_value(type), new.flat_value(type))
        for type in FLAT_FIELDS
        if old.flat_value(type) != new.flat_value(type)
    )
    if old.has_verified_email and not new.has_verified_email:
        events.append(EmailVerificationLost(new.verified_email, new.email))
    return tuple(events)


def set_primary(details: ContactDetails, type: str, value: str) -> ContactDetails:
    """
    Make ``value`` the primary address of ``type`` and the user's flat field.

    The current primary address is updated in place (keeping its identity, and
    with it e.g. its OpenKlant mapping); an additional address with the same
    value is removed, so the value isn't listed twice.
    """
    key = address_key(type, value)
    addresses = [
        a
        for a in details.addresses
        if not (a.type == type and not a.is_primary and a.key == key)
    ]
    primary = next((a for a in addresses if a.type == type and a.is_primary), None)
    if primary is None:
        addresses.append(Address(type=type, value=value, is_primary=True))
    else:
        addresses = [replace(a, value=value) if a is primary else a for a in addresses]
    return replace(details, addresses=tuple(addresses), **{FLAT_FIELDS[type]: value})


def clear_primary(details: ContactDetails, type: str) -> ContactDetails:
    """Remove the primary address of ``type`` and clear the user's flat field."""
    return replace(
        details,
        addresses=tuple(
            a for a in details.addresses if not (a.type == type and a.is_primary)
        ),
        **{FLAT_FIELDS[type]: ""},
    )


def replace_addresses(
    details: ContactDetails, type: str, addresses: Iterable[Address]
) -> ContactDetails:
    """
    Replace all addresses of ``type`` (e.g. with the list edited on the profile
    page). The flat field follows the new primary address; without one, it is
    left unchanged.
    """
    addresses = tuple(addresses)
    if any(a.type != type for a in addresses):
        raise ValueError(f"Only {type} addresses can replace {type} addresses")
    primary = next((a for a in addresses if a.is_primary), None)
    flat = {FLAT_FIELDS[type]: primary.value} if primary else {}
    return replace(
        details,
        addresses=tuple(a for a in details.addresses if a.type != type) + addresses,
        **flat,
    )


def check_invariants(details: ContactDetails) -> tuple[str, ...]:
    """
    Describe how ``details`` violates the rules for contact details (empty if
    it doesn't). Generated placeholder emails don't need a primary address.
    """
    problems = []
    for type in FLAT_FIELDS:
        addresses = details.of_type(type)
        primaries = [a for a in addresses if a.is_primary]
        flat = details.flat_value(type)

        if len(primaries) > 1:
            problems.append(f"{type}: more than one primary address")
        keys = [a.key for a in addresses]
        if len(keys) != len(set(keys)):
            problems.append(f"{type}: the same address is listed more than once")
        if primaries and primaries[0].value != flat:
            problems.append(f"{type}: the primary address differs from the user")
        if (
            not primaries
            and flat
            and not (type == DigitalAddressType.email and is_placeholder_email(flat))
        ):
            problems.append(f"{type}: the user's value has no primary address")
    return tuple(problems)
