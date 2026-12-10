"""Mock clients: the fixtures from `mock_data` for the user with `MOCK_BSN`, plus what a
user creates, kept per user in the cache. Uploaded file contents are discarded."""

import datetime as dt
from uuid import UUID, uuid4, uuid5

from django.core.cache import cache
from django.core.files.uploadedfile import UploadedFile
from django.utils import timezone

import msgspec

from open_inwoner.accounts.models import User

from .api_models import (
    Bijlage,
    BijlageCreate,
    DeelnameCreate,
    GelezenGespreksbijdrage,
    GelezenGespreksbijdrageCreate,
    Gesprek,
    GesprekCreate,
    GesprekDetail,
    GesprekInLijst,
    Gespreksbijdrage,
    GespreksbijdrageCreate,
    Gespreksdeelname,
    LaatsteBijdrage,
)
from .client import GesprekkenClientError
from .mock_data import (
    ACTOR_AUTOMATISCH_ANTWOORD,
    AUTOMATISCH_ANTWOORD,
    DOCUMENTEN_ROOT,
    GEMEENTE_NAAM,
    GESPREKKEN_ROOT,
    KLANTINTERACTIES_ROOT,
    MOCK_PARTIJ_URL,
    build_gesprekken,
)

MOCK_BSN = "111222333"
"""The only user with fixtures; others start without gesprekken."""

STATE_TIMEOUT = 60 * 60 * 24 * 7


def mock_partij_url(user: User) -> str:
    """Stands in for the user's Partij in Klantinteracties."""
    if user.bsn == MOCK_BSN:
        return MOCK_PARTIJ_URL
    return f"{KLANTINTERACTIES_ROOT}partijen/{uuid5(UUID(int=0), str(user.pk))}"


class _MockState(msgspec.Struct, kw_only=True):
    gesprekken: list[GesprekDetail] = []
    bijdragen: list[Gespreksbijdrage] = []
    """Added to any gesprek, fixtures included."""
    documenten: list[Bijlage] = []
    gelezen: list[GelezenGespreksbijdrage] = []


_state_decoder = msgspec.json.Decoder(_MockState)


class _MockStore:
    def __init__(self, user: User) -> None:
        self.user = user
        self.key = f"gesprekken-mock:{user.pk}"

    def load(self) -> _MockState:
        raw = cache.get(self.key)
        return _state_decoder.decode(raw) if raw else _MockState()

    def save(self, state: _MockState) -> None:
        cache.set(self.key, msgspec.json.encode(state).decode(), STATE_TIMEOUT)


class MockBijlagenClient:
    def __init__(self, user: User) -> None:
        self.store = _MockStore(user)

    def upload_bijlage(self, file: UploadedFile, *, zaak_url: str) -> str:
        url = f"{DOCUMENTEN_ROOT}enkelvoudiginformatieobjecten/{uuid4()}"
        state = self.store.load()
        state.documenten.append(
            Bijlage(
                enkelvoudig_informatieobject=url,
                titel=file.name,
                bestandsnaam=file.name,
                content_type=file.content_type,
                bestandsomvang=file.size,
                versie=1,
            )
        )
        self.store.save(state)
        return url


class MockGesprekkenClient:
    """Scoped to `user`: only the gesprekken this inwoner takes part in."""

    def __init__(self, user: User) -> None:
        self.user = user
        self.store = _MockStore(user)

    def _gesprekken(self, aanleiding_zaak: str | None) -> list[GesprekDetail]:
        state = self.store.load()
        # The fixtures belong to every zaak, so only a zaak filter can name one.
        fixtures = (
            build_gesprekken(aanleiding_zaak) if self.user.bsn == MOCK_BSN else []
        )
        return [
            msgspec.structs.replace(
                gesprek,
                gespreksbijdragen=sorted(
                    gesprek.gespreksbijdragen
                    + [b for b in state.bijdragen if b.gesprek == gesprek.url],
                    key=lambda b: b.leveringsmoment,
                ),
            )
            for gesprek in fixtures + state.gesprekken
        ]

    def lijst_gesprekken(
        self,
        *,
        aanleiding_zaak: str | None = None,
    ) -> list[GesprekInLijst]:
        gesprekken = [
            _to_list_item(g)
            for g in self._gesprekken(aanleiding_zaak)
            if aanleiding_zaak in (None, g.aanleiding_zaak)
        ]
        return sorted(gesprekken, key=lambda g: g.aanvangsmoment_gesprek, reverse=True)

    def haal_gesprek_op(self, uuid: UUID) -> GesprekDetail | None:
        return next((g for g in self._gesprekken(None) if g.uuid == uuid), None)

    def maak_gesprek_aan(self, body: GesprekCreate) -> Gesprek:
        state = self.store.load()
        verzender = body.eerste_bijdrage.verzender.nieuwe_deelname
        if verzender is None:
            raise GesprekkenClientError("The mock only supports `nieuweDeelname`.")

        now = timezone.now()
        uuid = uuid4()
        url = f"{GESPREKKEN_ROOT}gesprekken/{uuid}"
        afzender, *ontvangers = [
            _deelname(d, url, now) for d in [verzender, *body.ontvanger]
        ]
        automatisch = _deelname(
            DeelnameCreate(
                type="actor", actor=ACTOR_AUTOMATISCH_ANTWOORD, naam=GEMEENTE_NAAM
            ),
            url,
            now,
        )
        vraag = _bijdrage(
            url,
            afzender,
            body.eerste_bijdrage.tekst_gespreks_bijdrage,
            _bijlagen(state, body.eerste_bijdrage.bijlagen),
            now,
        )
        # A registration may answer every bijdrage of an inwoner automatically.
        antwoord = msgspec.structs.replace(
            _bijdrage(url, automatisch, AUTOMATISCH_ANTWOORD, [], now),
            automatisch=True,
            is_reactie_op=vraag.url,
        )
        gesprek = GesprekDetail(
            uuid=uuid,
            url=url,
            referentie=f"MOCK-{len(state.gesprekken) + 1:05d}",
            gespreksonderwerp=body.gespreksonderwerp,
            aanvangsmoment_gesprek=now,
            aanleiding_zaak=body.aanleiding_zaak,
            gespreksdeelnames=[afzender, *ontvangers, automatisch],
            gespreksbijdragen=[vraag, antwoord],
        )
        state.gesprekken.append(gesprek)
        self.store.save(state)
        return _to_gesprek(gesprek)

    def maak_gespreksbijdrage_aan(
        self, body: GespreksbijdrageCreate
    ) -> Gespreksbijdrage:
        gesprek = next(
            (g for g in self._gesprekken(None) if g.url == body.gesprek), None
        )
        if gesprek is None:
            raise GesprekkenClientError("Unknown gesprek.")
        if gesprek.moment_einde_gesprek:
            raise GesprekkenClientError("The gesprek has ended.")
        verzender = next(
            (
                d
                for d in gesprek.gespreksdeelnames
                if d.url == body.verzender.gespreksdeelname
                and d.moment_einde_deelname is None
            ),
            None,
        )
        if verzender is None:
            raise GesprekkenClientError("The mock only supports an active deelname.")

        state = self.store.load()
        bijdrage = msgspec.structs.replace(
            _bijdrage(
                gesprek.url,
                verzender,
                body.tekst_gespreks_bijdrage,
                _bijlagen(state, body.bijlagen),
                timezone.now(),
            ),
            is_reactie_op=body.is_reactie_op,
        )
        state.bijdragen.append(bijdrage)
        self.store.save(state)
        return bijdrage

    def markeer_gespreksbijdrage_gelezen(
        self, uuid: UUID, body: GelezenGespreksbijdrageCreate
    ) -> GelezenGespreksbijdrage:
        gesprek, bijdrage = next(
            (
                (g, b)
                for g in self._gesprekken(None)
                for b in g.gespreksbijdragen
                if b.uuid == uuid
            ),
            (None, None),
        )
        if gesprek is None or bijdrage is None:
            raise GesprekkenClientError("Unknown gespreksbijdrage.", status_code=404)
        if not any(d.url == body.gespreksdeelname for d in gesprek.gespreksdeelnames):
            raise GesprekkenClientError(
                "The deelname is not part of the gesprek.", status_code=400
            )

        state = self.store.load()
        # Reading again keeps the first moment; the spec doesn't say.
        if gelezen := next(
            (
                g
                for g in state.gelezen
                if g.gespreksbijdrage == bijdrage.url
                and g.gespreksdeelname == body.gespreksdeelname
            ),
            None,
        ):
            return gelezen
        gelezen_uuid = uuid4()
        gelezen = GelezenGespreksbijdrage(
            uuid=gelezen_uuid,
            url=f"{GESPREKKEN_ROOT}gelezengespreksbijdragen/{gelezen_uuid}",
            gespreksdeelname=body.gespreksdeelname,
            gespreksbijdrage=bijdrage.url,
            moment_gelezen=timezone.now(),
        )
        state.gelezen.append(gelezen)
        self.store.save(state)
        return gelezen


def _deelname(
    deelname: DeelnameCreate, gesprek_url: str, now: dt.datetime
) -> Gespreksdeelname:
    uuid = uuid4()
    return Gespreksdeelname(
        **msgspec.structs.asdict(deelname),
        uuid=uuid,
        url=f"{GESPREKKEN_ROOT}gespreksdeelnames/{uuid}",
        gesprek=gesprek_url,
        aanvangsmoment_deelname=now,
    )


def _bijdrage(
    gesprek_url: str,
    verzender: Gespreksdeelname,
    tekst: str,
    bijlagen: list[Bijlage],
    now: dt.datetime,
) -> Gespreksbijdrage:
    uuid = uuid4()
    return Gespreksbijdrage(
        uuid=uuid,
        url=f"{GESPREKKEN_ROOT}gespreksbijdragen/{uuid}",
        gesprek=gesprek_url,
        verzender=verzender.url,
        tekst_gespreks_bijdrage=tekst,
        leveringsmoment=now,
        bijlagen=bijlagen,
    )


def _bijlagen(state: _MockState, refs: list[BijlageCreate]) -> list[Bijlage]:
    # The registration reads the documents from the Documenten API.
    documenten = {d.enkelvoudig_informatieobject: d for d in state.documenten}
    try:
        return [documenten[ref.enkelvoudig_informatieobject] for ref in refs]
    except KeyError as exc:
        raise GesprekkenClientError("Unknown document.") from exc


def _to_gesprek(gesprek: GesprekDetail) -> Gesprek:
    fields = msgspec.structs.asdict(gesprek)
    del fields["gespreksdeelnames"], fields["gespreksbijdragen"]
    return Gesprek(**fields)


def _to_list_item(gesprek: GesprekDetail) -> GesprekInLijst:
    laatste = gesprek.gespreksbijdragen[-1] if gesprek.gespreksbijdragen else None
    return GesprekInLijst(
        **msgspec.structs.asdict(_to_gesprek(gesprek)),
        laatste_bijdrage=LaatsteBijdrage(
            uuid=laatste.uuid,
            url=laatste.url,
            verzender=laatste.verzender,
            leveringsmoment=laatste.leveringsmoment,
            tekst_fragment=laatste.tekst_gespreks_bijdrage[:200],
            aantal_bijlagen=len(laatste.bijlagen),
        )
        if laatste
        else None,
    )
