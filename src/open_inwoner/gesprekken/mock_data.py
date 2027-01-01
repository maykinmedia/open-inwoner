"""Three gesprekken: open awaiting the gemeente, open awaiting the inwoner, and closed.

The same gesprekken, with fixed UUIDs, are linked to whichever zaak they are requested for.
"""

import datetime as dt
from uuid import UUID

from .api_models import (
    Bijlage,
    GesprekDetail,
    Gespreksbijdrage,
    Gespreksdeelname,
)

GESPREKKEN_ROOT = "https://gesprekken.mock.example/api/v1/"
KLANTINTERACTIES_ROOT = "https://klantinteracties.mock.example/api/v1/"
DOCUMENTEN_ROOT = "https://documenten.mock.example/api/v1/"

MOCK_PARTIJ_URL = (
    f"{KLANTINTERACTIES_ROOT}partijen/7d1c0a52-3f6e-4b8a-9c21-5e4f3a2b1c0d"
)
MOCK_PARTIJ_NAAM = "Jan Jansen"

GESPREK_OPEN_AWAITING_GEMEENTE = UUID("9e5b0000-0000-4000-8000-000000000001")
GESPREK_OPEN_AWAITING_INWONER = UUID("9e5b0000-0000-4000-8000-000000000002")
GESPREK_CLOSED = UUID("9e5b0000-0000-4000-8000-000000000003")

ACTOR_KLANTCONTACT = (
    f"{KLANTINTERACTIES_ROOT}actoren/0a7e5c11-2b44-4d0e-9f3a-6c1d2e3f4a05"
)
ACTOR_AUTOMATISCH_ANTWOORD = (
    f"{KLANTINTERACTIES_ROOT}actoren/0a7e5c11-2b44-4d0e-9f3a-6c1d2e3f4a02"
)
GEMEENTE_NAAM = "Gemeente Voorbeeld"
AUTOMATISCH_ANTWOORD = (
    "Hartelijk dank voor uw bericht. Wij hebben uw vraag in goede orde ontvangen. "
    "Wij streven ernaar om binnen 24 uur te reageren."
)

_ACTOR_TEAM_VERGUNNINGEN = (
    f"{KLANTINTERACTIES_ROOT}actoren/0a7e5c11-2b44-4d0e-9f3a-6c1d2e3f4a01"
)
_ACTOR_PETRA = f"{KLANTINTERACTIES_ROOT}actoren/0a7e5c11-2b44-4d0e-9f3a-6c1d2e3f4a03"
_ACTOR_SANDER = f"{KLANTINTERACTIES_ROOT}actoren/0a7e5c11-2b44-4d0e-9f3a-6c1d2e3f4a04"


def _at(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value)


def _gesprek_url(uuid: UUID) -> str:
    return f"{GESPREKKEN_ROOT}gesprekken/{uuid}"


def _deelname(
    n: int,
    gesprek: UUID,
    *,
    naam: str,
    since: str,
    until: str | None = None,
    partij: str | None = None,
    actor: str | None = None,
) -> Gespreksdeelname:
    uuid = UUID(f"de1e0000-0000-4000-8000-{n:012d}")
    return Gespreksdeelname(
        uuid=uuid,
        url=f"{GESPREKKEN_ROOT}gespreksdeelnames/{uuid}",
        gesprek=_gesprek_url(gesprek),
        type="partij" if partij else "actor",
        naam=naam,
        partij=partij,
        actor=actor,
        aanvangsmoment_deelname=_at(since),
        moment_einde_deelname=_at(until) if until else None,
    )


def _bijdrage(
    n: int,
    verzender: Gespreksdeelname,
    *,
    at: str,
    tekst: str,
    automatisch: bool = False,
    reactie_op: Gespreksbijdrage | None = None,
    bijlagen: list[Bijlage] | None = None,
) -> Gespreksbijdrage:
    uuid = UUID(f"b11d0000-0000-4000-8000-{n:012d}")
    return Gespreksbijdrage(
        uuid=uuid,
        url=f"{GESPREKKEN_ROOT}gespreksbijdragen/{uuid}",
        gesprek=verzender.gesprek,
        verzender=verzender.url,
        tekst_gespreks_bijdrage=tekst,
        leveringsmoment=_at(at),
        automatisch=automatisch,
        is_reactie_op=reactie_op.url if reactie_op else None,
        bijlagen=bijlagen or [],
    )


def _bijlage(
    n: int, *, titel: str, bestandsnaam: str, content_type: str, bestandsomvang: int
) -> Bijlage:
    return Bijlage(
        enkelvoudig_informatieobject=(
            f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/"
            f"d0c00000-0000-4000-8000-{n:012d}"
        ),
        titel=titel,
        bestandsnaam=bestandsnaam,
        content_type=content_type,
        bestandsomvang=bestandsomvang,
        versie=1,
    )


def _open_awaiting_gemeente(aanleiding_zaak: str | None) -> GesprekDetail:
    gesprek = GESPREK_OPEN_AWAITING_GEMEENTE
    inwoner = _deelname(
        1,
        gesprek,
        naam=MOCK_PARTIJ_NAAM,
        partij=MOCK_PARTIJ_URL,
        since="2026-12-07T09:12:00+00:00",
    )
    team = _deelname(
        2,
        gesprek,
        naam="Team Vergunningen",
        actor=_ACTOR_TEAM_VERGUNNINGEN,
        since="2026-12-07T09:12:00+00:00",
    )
    automatisch = _deelname(
        3,
        gesprek,
        naam=GEMEENTE_NAAM,
        actor=ACTOR_AUTOMATISCH_ANTWOORD,
        since="2026-12-07T09:12:05+00:00",
    )
    vraag = _bijdrage(
        1,
        inwoner,
        at="2026-12-07T09:12:00+00:00",
        tekst=(
            "Goedemorgen, in de brief staat dat ik nog een situatietekening moet "
            "aanleveren. Moet dat een tekening op schaal zijn, of is een schets met "
            "de maten voldoende?"
        ),
    )
    antwoord = _bijdrage(
        2,
        automatisch,
        at="2026-12-07T09:12:05+00:00",
        tekst="Bedankt voor uw bericht. We reageren binnen 2 werkdagen.",
        automatisch=True,
        reactie_op=vraag,
    )
    return GesprekDetail(
        uuid=gesprek,
        url=_gesprek_url(gesprek),
        referentie="2026-GEM-00141",
        gespreksonderwerp="Vraag over de situatietekening",
        aanvangsmoment_gesprek=_at("2026-12-07T09:12:00+00:00"),
        aanleiding_zaak=aanleiding_zaak,
        gespreksdeelnames=[inwoner, team, automatisch],
        gespreksbijdragen=[vraag, antwoord],
    )


def _open_awaiting_inwoner(aanleiding_zaak: str | None) -> GesprekDetail:
    gesprek = GESPREK_OPEN_AWAITING_INWONER
    petra = _deelname(
        4,
        gesprek,
        naam="Petra de Vries",
        actor=_ACTOR_PETRA,
        since="2026-12-02T14:30:00+00:00",
    )
    inwoner = _deelname(
        5,
        gesprek,
        naam=MOCK_PARTIJ_NAAM,
        partij=MOCK_PARTIJ_URL,
        since="2026-12-02T14:30:00+00:00",
    )
    vraag = _bijdrage(
        3,
        petra,
        at="2026-12-02T14:30:00+00:00",
        tekst=(
            "Beste heer Jansen,\n\n"
            "Voor de beoordeling van uw aanvraag willen we graag weten wanneer u met "
            "de werkzaamheden wilt beginnen. Kunt u ook een foto van de huidige "
            "situatie meesturen?\n\n"
            "Met vriendelijke groet,\n"
            "Petra de Vries"
        ),
    )
    antwoord = _bijdrage(
        4,
        inwoner,
        at="2026-12-03T19:47:00+00:00",
        tekst="We willen begin maart beginnen. Ik heb twee foto's bijgevoegd.",
        reactie_op=vraag,
        bijlagen=[
            _bijlage(
                1,
                titel="Voorgevel",
                bestandsnaam="voorgevel.jpg",
                content_type="image/jpeg",
                bestandsomvang=2_457_600,
            ),
            _bijlage(
                2,
                titel="Achtertuin",
                bestandsnaam="achtertuin.jpg",
                content_type="image/jpeg",
                bestandsomvang=1_843_200,
            ),
        ],
    )
    vervolgvraag = _bijdrage(
        5,
        petra,
        at="2026-12-08T10:05:00+00:00",
        tekst=(
            "Dank u wel. Plaatst de aannemer ook een container op de stoep? Dan "
            "heeft u daarvoor een aparte ontheffing nodig."
        ),
        reactie_op=antwoord,
    )
    return GesprekDetail(
        uuid=gesprek,
        url=_gesprek_url(gesprek),
        referentie="2026-GEM-00133",
        gespreksonderwerp="Planning van de werkzaamheden",
        aanvangsmoment_gesprek=_at("2026-12-02T14:30:00+00:00"),
        aanleiding_zaak=aanleiding_zaak,
        gespreksdeelnames=[petra, inwoner],
        gespreksbijdragen=[vraag, antwoord, vervolgvraag],
    )


def _closed(aanleiding_zaak: str | None) -> GesprekDetail:
    gesprek = GESPREK_CLOSED
    sander = _deelname(
        6,
        gesprek,
        naam="Sander Bakker",
        actor=_ACTOR_SANDER,
        since="2026-11-12T08:40:00+00:00",
        until="2026-11-14T12:00:00+00:00",
    )
    inwoner = _deelname(
        7,
        gesprek,
        naam=MOCK_PARTIJ_NAAM,
        partij=MOCK_PARTIJ_URL,
        since="2026-11-12T08:40:00+00:00",
    )
    petra = _deelname(
        8,
        gesprek,
        naam="Petra de Vries",
        actor=_ACTOR_PETRA,
        since="2026-11-14T12:00:00+00:00",
    )
    verzoek = _bijdrage(
        6,
        sander,
        at="2026-11-12T08:40:00+00:00",
        tekst=(
            "We hebben uw aanvraag ontvangen. Wilt u het aanvraagformulier nog "
            "ondertekend terugsturen? U vindt het formulier in de bijlage."
        ),
        bijlagen=[
            _bijlage(
                3,
                titel="Aanvraagformulier",
                bestandsnaam="aanvraagformulier.pdf",
                content_type="application/pdf",
                bestandsomvang=184_320,
            ),
        ],
    )
    ondertekend = _bijdrage(
        7,
        inwoner,
        at="2026-11-13T20:15:00+00:00",
        tekst="Hierbij het ondertekende formulier.",
        reactie_op=verzoek,
        bijlagen=[
            _bijlage(
                4,
                titel="Aanvraagformulier (ondertekend)",
                bestandsnaam="aanvraagformulier-ondertekend.pdf",
                content_type="application/pdf",
                bestandsomvang=212_992,
            ),
        ],
    )
    afronding = _bijdrage(
        8,
        petra,
        at="2026-11-14T12:05:00+00:00",
        tekst=(
            "Ik neem uw aanvraag over van mijn collega.\n"
            "Het formulier is in orde en uw aanvraag is compleet. U hoeft verder "
            "niets te doen."
        ),
        reactie_op=ondertekend,
    )
    return GesprekDetail(
        uuid=gesprek,
        url=_gesprek_url(gesprek),
        referentie="2026-GEM-00098",
        gespreksonderwerp="Ondertekening aanvraagformulier",
        aanvangsmoment_gesprek=_at("2026-11-12T08:40:00+00:00"),
        # Closed automatically, three days after the gemeente's last bijdrage.
        moment_einde_gesprek=_at("2026-11-17T12:05:00+00:00"),
        contactmoment=(
            f"{KLANTINTERACTIES_ROOT}klantcontacten/"
            "7c1e2d3f-5b8e-4d21-9a6f-0c1e2d3f4a5b"
        ),
        aanleiding_zaak=aanleiding_zaak,
        gespreksdeelnames=[sander, inwoner, petra],
        gespreksbijdragen=[verzoek, ondertekend, afronding],
    )


def build_gesprekken(aanleiding_zaak: str | None) -> list[GesprekDetail]:
    return [
        _open_awaiting_gemeente(aanleiding_zaak),
        _open_awaiting_inwoner(aanleiding_zaak),
        _closed(aanleiding_zaak),
    ]
