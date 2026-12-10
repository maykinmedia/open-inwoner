"""Schemas of the MijnGesprekken API (draft spec "next"), for the operations OIP uses."""

import datetime as dt
from typing import Literal
from uuid import UUID

import msgspec

DeelnameType = Literal["actor", "partij"]


class _Resource(msgspec.Struct, rename="camel", kw_only=True, frozen=True):
    pass


class Bijlage(_Resource):
    enkelvoudig_informatieobject: str
    titel: str | None = None
    bestandsnaam: str | None = None
    content_type: str | None = None
    bestandsomvang: int | None = None
    versie: int | None = None


class Gespreksdeelname(_Resource):
    uuid: UUID
    url: str
    gesprek: str
    type: DeelnameType
    naam: str
    aanvangsmoment_deelname: dt.datetime
    moment_einde_deelname: dt.datetime | None = None
    partij: str | None = None
    actor: str | None = None
    namens: str | None = None


class Gespreksbijdrage(_Resource):
    uuid: UUID
    url: str
    gesprek: str
    verzender: str
    tekst_gespreks_bijdrage: str
    leveringsmoment: dt.datetime
    automatisch: bool = False
    is_reactie_op: str | None = None
    bijlagen: list[Bijlage] = []


class LaatsteBijdrage(_Resource):
    uuid: UUID
    url: str
    verzender: str
    leveringsmoment: dt.datetime
    tekst_fragment: str | None = None
    aantal_bijlagen: int | None = None


class Gesprek(_Resource):
    uuid: UUID
    url: str
    referentie: str
    gespreksonderwerp: str
    aanvangsmoment_gesprek: dt.datetime
    moment_einde_gesprek: dt.datetime | None = None
    contactmoment: str | None = None
    aanleiding_zaak: str | None = None
    aanleiding_thema: str | None = None
    aanleiding_product_dienst: str | None = None
    aanleiding_agenda_afspraak: str | None = None
    aanleiding_plan: str | None = None


class GesprekInLijst(Gesprek, kw_only=True):
    laatste_bijdrage: LaatsteBijdrage | None = None


class GesprekDetail(Gesprek, kw_only=True):
    gespreksdeelnames: list[Gespreksdeelname]
    gespreksbijdragen: list[Gespreksbijdrage]


# Request bodies


class DeelnameCreate(_Resource):
    type: DeelnameType
    naam: str
    partij: str | None = None
    actor: str | None = None
    namens: str | None = None


class VerzenderCreate(_Resource):
    """Exactly one of the two."""

    gespreksdeelname: str | None = None
    nieuwe_deelname: DeelnameCreate | None = None


class BijlageCreate(_Resource):
    enkelvoudig_informatieobject: str


class EersteGespreksbijdrageCreate(_Resource):
    tekst_gespreks_bijdrage: str
    verzender: VerzenderCreate
    bijlagen: list[BijlageCreate] = []


class GesprekCreate(_Resource):
    gespreksonderwerp: str
    ontvanger: list[DeelnameCreate]
    eerste_bijdrage: EersteGespreksbijdrageCreate
    aanleiding_zaak: str | None = None


class GespreksbijdrageCreate(_Resource):
    gesprek: str
    tekst_gespreks_bijdrage: str
    verzender: VerzenderCreate
    is_reactie_op: str | None = None
    bijlagen: list[BijlageCreate] = []


class GelezenGespreksbijdrageCreate(_Resource):
    """The bijdrage is in the path."""

    gespreksdeelname: str


class GelezenGespreksbijdrage(_Resource):
    uuid: UUID
    url: str
    gespreksdeelname: str
    gespreksbijdrage: str
    moment_gelezen: dt.datetime
