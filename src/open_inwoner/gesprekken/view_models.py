"""The data behind the Mijn Gesprekken templates' JSON (via `msgspec_json_script`),
built from API resources."""

import datetime as dt
from collections.abc import Callable
from typing import Literal
from uuid import UUID

from django.utils.translation import gettext as _

import msgspec

from open_inwoner.utils.url import uuid_from_url

from .api_models import (
    Bijlage,
    Gesprek,
    GesprekDetail,
    GesprekInLijst,
    Gespreksbijdrage,
    Gespreksdeelname,
)

Status = Literal["open", "closed"]
Awaiting = Literal["gemeente", "inwoner"]


class _ViewModel(msgspec.Struct, rename="camel", kw_only=True, frozen=True):
    pass


class VerzenderWeergave(_ViewModel):
    name: str
    is_own: bool


class BijlageWeergave(_ViewModel):
    title: str
    filename: str | None
    size: int | None
    """In bytes."""
    download_url: str


class BijdrageWeergave(_ViewModel):
    uuid: UUID
    text: str
    sent_at: dt.datetime
    is_automatic: bool
    verzender: VerzenderWeergave
    bijlagen: list[BijlageWeergave]


class ZaakSamenvatting(_ViewModel):
    title: str
    identification: str
    url: str


class _GesprekWeergave(_ViewModel):
    onderwerp: str
    status: Status
    awaiting: Awaiting | None
    started_at: dt.datetime
    ended_at: dt.datetime | None


class GesprekInLijstWeergave(_GesprekWeergave):
    url: str


class GesprekWeergave(_GesprekWeergave):
    zaak: ZaakSamenvatting
    bijdragen: list[BijdrageWeergave]


def build_gesprek(
    detail: GesprekDetail,
    own_partij: str | None,
    zaak: ZaakSamenvatting,
    bijlage_url: Callable[[UUID], str],
) -> GesprekWeergave:
    """`bijlage_url` gives the download URL for an informatieobject's UUID."""
    is_own = _is_own_predicate(own_partij)
    deelnames = {d.url: d for d in detail.gespreksdeelnames}

    return GesprekWeergave(
        onderwerp=detail.gespreksonderwerp,
        status=_status(detail),
        awaiting=_awaiting(detail, deelnames),
        started_at=detail.aanvangsmoment_gesprek,
        ended_at=detail.moment_einde_gesprek,
        zaak=zaak,
        bijdragen=[
            _bijdrage(bijdrage, deelnames, is_own, bijlage_url)
            for bijdrage in detail.gespreksbijdragen
        ],
    )


def build_gesprek_in_lijst(
    gesprek: GesprekInLijst, detail: GesprekDetail, url: str
) -> GesprekInLijstWeergave:
    return GesprekInLijstWeergave(
        url=url,
        onderwerp=gesprek.gespreksonderwerp,
        status=_status(gesprek),
        awaiting=_awaiting(detail, {d.url: d for d in detail.gespreksdeelnames}),
        started_at=gesprek.aanvangsmoment_gesprek,
        ended_at=gesprek.moment_einde_gesprek,
    )


def is_own_deelname(deelname: Gespreksdeelname, own_partij: str | None) -> bool:
    # TODO(vng): the API doesn't mark the caller's own deelname, so we match on
    # Partij.
    return own_partij is not None and deelname.partij == own_partij


def _is_own_predicate(own_partij: str | None) -> Callable[[Gespreksdeelname], bool]:
    return lambda deelname: is_own_deelname(deelname, own_partij)


def _status(gesprek: Gesprek) -> Status:
    return "closed" if gesprek.moment_einde_gesprek else "open"


def _awaiting(
    gesprek: GesprekDetail, deelnames: dict[str, Gespreksdeelname]
) -> Awaiting | None:
    """Whose turn it is: the other side of the last non-automatic bijdrage."""
    if gesprek.moment_einde_gesprek:
        return None

    last = next(
        (b for b in reversed(gesprek.gespreksbijdragen) if not b.automatisch), None
    )
    sender = deelnames.get(last.verzender) if last else None
    if sender is None:
        return None
    return "gemeente" if sender.type == "partij" else "inwoner"


def _bijdrage(
    bijdrage: Gespreksbijdrage,
    deelnames: dict[str, Gespreksdeelname],
    is_own: Callable[[Gespreksdeelname], bool],
    bijlage_url: Callable[[UUID], str],
) -> BijdrageWeergave:
    sender = deelnames.get(bijdrage.verzender)
    return BijdrageWeergave(
        uuid=bijdrage.uuid,
        text=bijdrage.tekst_gespreks_bijdrage,
        sent_at=bijdrage.leveringsmoment,
        is_automatic=bijdrage.automatisch,
        verzender=VerzenderWeergave(name=sender.naam, is_own=is_own(sender))
        if sender
        else VerzenderWeergave(name=_("Onbekende deelnemer"), is_own=False),
        bijlagen=[_bijlage(bijlage, bijlage_url) for bijlage in bijdrage.bijlagen],
    )


def _bijlage(bijlage: Bijlage, bijlage_url: Callable[[UUID], str]) -> BijlageWeergave:
    return BijlageWeergave(
        title=bijlage.titel or bijlage.bestandsnaam or _("Bijlage"),
        filename=bijlage.bestandsnaam,
        size=bijlage.bestandsomvang,
        # TODO(vng): unclear what authorises serving a bijlage; for now the
        # download is checked like any document of the zaak.
        download_url=bijlage_url(uuid_from_url(bijlage.enkelvoudig_informatieobject)),
    )
