"""
How a user's contact details follow the digital addresses of their OpenKlant
partij, as a pure function of the local and remote state.

Fetching the remote addresses, loading and writing the local state and the
OpenKlant mappings is done by ``OpenKlant2Service.update_user_from_partij``.
"""

import enum
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Literal, Self

from openklant_client.types.resources.digitaal_adres import DigitaalAdres

from open_inwoner.accounts.choices import DigitalAddressType
from open_inwoner.accounts.contact_details import (
    FLAT_FIELDS,
    Address,
    ContactDetails,
    address_key,
)

EMAIL = DigitalAddressType.email
PHONE = DigitalAddressType.phone

SOORT_BY_TYPE = {EMAIL: "email", PHONE: "telefoonnummer"}


@dataclass(frozen=True)
class RemoteAddress:
    uuid: str
    type: str
    value: str
    # Whether this is the standard address of its type. Only email addresses
    # and phone numbers can be, not other kinds of address.
    is_standard: bool

    @classmethod
    def from_digitaal_adres(cls, adres: DigitaalAdres) -> Self:
        soort = adres["soortDigitaalAdres"]
        type_ = EMAIL if soort == "email" else PHONE
        return cls(
            uuid=str(adres["uuid"]),
            type=type_,
            value=adres["adres"],
            is_standard=adres["isStandaardAdres"] and soort == SOORT_BY_TYPE[type_],
        )


class Unchanged(enum.Enum):
    UNCHANGED = "unchanged"


UNCHANGED = Unchanged.UNCHANGED


@dataclass(frozen=True)
class Reconciliation:
    details: ContactDetails
    # Remote uuid -> the local address it is (or becomes) linked to
    links: Mapping[str, Address]
    # Remote uuid of the preferred address (None: no preferred address)
    preferred_uuid: str | None | Literal[Unchanged.UNCHANGED]
    created: int = 0
    updated: int = 0
    deleted: int = 0
    linked: int = 0
    conflicts_skipped: int = 0
    restored: int = 0


def reconcile(
    details: ContactDetails,
    remote: Iterable[RemoteAddress],
    *,
    links: Mapping[int, str],
    preferred_uuid: str | None,
    taken_emails: Collection[str],
) -> Reconciliation:
    """
    The local contact details after following the partij's addresses.

    :param details: the local contact details
    :param remote: the partij's digital addresses
    :param links: local address id -> remote uuid it is linked to
    :param preferred_uuid: uuid of the partij's preferred address, if any
    :param taken_emails: keys (see ``address_key``) of the emails among the
        local and remote addresses that are in use by another user

    OpenKlant is the source of truth:

    - a linked address that is gone remotely is removed;
    - a linked address takes the remote value;
    - an unknown remote address is linked to an unlinked local address with the
      same value, or added (a second remote address with that value is
      skipped);
    - the remote standard address of a type becomes the primary one, and its
      value the user's flat field;
    - the preferred address follows the remote one, if that is linked.

    Except that:

    - an email in use by another user is never taken over;
    - without a remote standard address, the local primary address is kept;
    - if a removed address held the user's flat value and no remote standard
      address replaced it, it is restored as primary address, so the flat
      value keeps its address.
    """
    remote = tuple(remote)
    remote_uuids = {r.uuid for r in remote}
    created = updated = deleted = linked = conflicts_skipped = restored = 0

    def is_taken(type: str, value: str) -> bool:
        return type == EMAIL and address_key(type, value) in taken_emails

    # Linked addresses that are gone remotely
    addresses: list[Address] = []
    orphaned_flat_values: list[tuple[str, str]] = []
    for address in details.addresses:
        linked_uuid = links.get(address.id)
        if linked_uuid is None or linked_uuid in remote_uuids:
            addresses.append(address)
            continue
        deleted += 1
        if address.value == details.flat_value(address.type):
            orphaned_flat_values.append((address.type, address.value))

    # Remote uuid -> index in addresses
    index_by_uuid = {links[a.id]: i for i, a in enumerate(addresses) if a.id in links}

    for r in remote:
        if (i := index_by_uuid.get(r.uuid)) is not None:
            if addresses[i].value != r.value:
                if is_taken(r.type, r.value):
                    conflicts_skipped += 1
                    continue
                addresses[i] = replace(addresses[i], value=r.value)
                updated += 1
            continue

        same_value = next(
            (
                i
                for i, a in enumerate(addresses)
                if a.type == r.type and a.value == r.value
            ),
            None,
        )
        if same_value is not None:
            if same_value not in index_by_uuid.values():
                index_by_uuid[r.uuid] = same_value
                linked += 1
            # else: a duplicate of another remote address
            continue

        if is_taken(r.type, r.value):
            conflicts_skipped += 1
            continue
        addresses.append(Address(type=r.type, value=r.value, is_primary=False))
        index_by_uuid[r.uuid] = len(addresses) - 1
        created += 1

    # Standard addresses
    flat_values = {}
    standard_applied = set()
    for type in FLAT_FIELDS:
        standard_uuid = next(
            (r.uuid for r in remote if r.type == type and r.is_standard), None
        )
        if (i := index_by_uuid.get(standard_uuid)) is None:
            continue
        addresses = [
            replace(a, is_primary=j == i) if a.type == type else a
            for j, a in enumerate(addresses)
        ]
        standard_applied.add(type)
        value = addresses[i].value
        if value != details.flat_value(type) and not is_taken(type, value):
            flat_values[FLAT_FIELDS[type]] = value

    # Restore removed addresses holding a flat value
    for type, value in orphaned_flat_values:
        if (
            value
            # Restoring it as well would give the type two primary addresses
            and type not in standard_applied
            and not any(a.type == type and a.value == value for a in addresses)
        ):
            addresses.append(Address(type=type, value=value, is_primary=True))
            restored += 1

    if preferred_uuid is None:
        preferred: str | None | Literal[Unchanged.UNCHANGED] = None
    elif preferred_uuid in index_by_uuid:
        preferred = preferred_uuid
    else:
        preferred = UNCHANGED

    return Reconciliation(
        details=replace(details, addresses=tuple(addresses), **flat_values),
        links={uuid: addresses[i] for uuid, i in index_by_uuid.items()},
        preferred_uuid=preferred,
        created=created,
        updated=updated,
        deleted=deleted,
        linked=linked,
        conflicts_skipped=conflicts_skipped,
        restored=restored,
    )
