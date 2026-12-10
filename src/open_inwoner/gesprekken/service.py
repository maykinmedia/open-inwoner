from collections.abc import Callable, Iterator
from contextlib import contextmanager
from uuid import UUID

from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from django.utils.translation import gettext as _

from open_inwoner.accounts.models import User
from open_inwoner.utils.api import APIError

from .api_models import (
    BijlageCreate,
    DeelnameCreate,
    EersteGespreksbijdrageCreate,
    GelezenGespreksbijdrageCreate,
    GesprekCreate,
    GesprekDetail,
    GespreksbijdrageCreate,
    Gespreksdeelname,
    VerzenderCreate,
)
from .client import BijlagenClient, GesprekkenClient
from .mock import MockBijlagenClient, MockGesprekkenClient, mock_partij_url
from .mock_data import ACTOR_KLANTCONTACT
from .view_models import (
    GesprekInLijstWeergave,
    GesprekWeergave,
    ZaakSamenvatting,
    build_gesprek,
    build_gesprek_in_lijst,
    is_own_deelname,
)


class GesprekkenError(Exception):
    """Mijn Gesprekken failed: an API failed or refused, or the request can't be met."""


class GesprekNotFound(GesprekkenError):
    """No such gesprek about the zaak, for this inwoner."""


class BijdrageNotFound(GesprekkenError):
    """No such bijdrage in the gesprek."""


class NoActiveDeelname(GesprekkenError):
    """The inwoner doesn't (or no longer) take part in the gesprek."""


@contextmanager
def _client_errors(message: str) -> Iterator[None]:
    # `APIError`: the MijnGesprekken client raises `GesprekkenClientError`, the
    # Documenten and Zaken API clients behind the bijlagen their `ZgwAPIError`s.
    try:
        yield
    except APIError as exc:
        raise GesprekkenError(message) from exc


class GesprekkenService:
    """Mijn Gesprekken for one inwoner."""

    def __init__(
        self,
        *,
        user: User,
        client: GesprekkenClient,
        bijlagen: BijlagenClient,
        partij_url: str | None,
        ontvanger: DeelnameCreate,
    ) -> None:
        self.user = user
        self.client = client
        self.bijlagen = bijlagen
        self.partij_url = partij_url
        self.ontvanger = ontvanger

    def gesprekken_bij_zaak(
        self, zaak_url: str, *, detail_url: Callable[[UUID], str]
    ) -> list[GesprekInLijstWeergave]:
        gesprekken = []
        with _client_errors("The gesprekken could not be listed."):
            for gesprek in self.client.lijst_gesprekken(aanleiding_zaak=zaak_url):
                # TODO(vng): `laatsteBijdrage` doesn't say who sent it, so whose turn
                # it is needs the detail of every gesprek.
                if (detail := self.client.haal_gesprek_op(gesprek.uuid)) is None:
                    raise GesprekkenError("A listed gesprek has no detail.")
                gesprekken.append(
                    build_gesprek_in_lijst(gesprek, detail, detail_url(gesprek.uuid))
                )
        return gesprekken

    def gesprek_bij_zaak(
        self,
        uuid: UUID,
        zaak_url: str,
        *,
        zaak: ZaakSamenvatting,
        bijlage_url: Callable[[UUID], str],
    ) -> GesprekWeergave:
        gesprek = self._haal_gesprek_bij_zaak_op(uuid, zaak_url)
        return build_gesprek(gesprek, self.partij_url, zaak, bijlage_url)

    def maak_gesprek_aan(
        self, *, zaak_url: str, onderwerp: str, text: str, files: list[UploadedFile]
    ) -> UUID:
        if self.partij_url is None:
            raise GesprekkenError("The user has no Partij in Klantinteracties.")

        body = GesprekCreate(
            gespreksonderwerp=onderwerp,
            aanleiding_zaak=zaak_url,
            ontvanger=[self.ontvanger],
            eerste_bijdrage=EersteGespreksbijdrageCreate(
                tekst_gespreks_bijdrage=text,
                verzender=VerzenderCreate(
                    nieuwe_deelname=DeelnameCreate(
                        type="partij",
                        partij=self.partij_url,
                        naam=self.user.get_full_name() or _("Inwoner"),
                    )
                ),
                bijlagen=self._upload_bijlagen(files, zaak_url),
            ),
        )
        with _client_errors("The gesprek could not be started."):
            return self.client.maak_gesprek_aan(body).uuid

    def voeg_bijdrage_toe(
        self, uuid: UUID, *, zaak_url: str, text: str, files: list[UploadedFile]
    ) -> None:
        gesprek = self._haal_gesprek_bij_zaak_op(uuid, zaak_url)
        if gesprek.moment_einde_gesprek:
            raise GesprekkenError("The gesprek has ended.")
        own = self._eigen_deelname(gesprek)

        # Added to the gesprek as a whole: `isReactieOp` stays empty, as the inwoner
        # can't pick a bijdrage to answer (nor in the reference MijnOmgeving).
        # TODO(vng): what `isReactieOp` is for in a linear gesprek, and whether a
        # MijnOmgeving should fill it (e.g. with the gemeente's last bijdrage).
        body = GespreksbijdrageCreate(
            gesprek=gesprek.url,
            tekst_gespreks_bijdrage=text,
            verzender=VerzenderCreate(gespreksdeelname=own.url),
            bijlagen=self._upload_bijlagen(files, zaak_url),
        )
        with _client_errors("The bijdrage could not be sent."):
            self.client.maak_gespreksbijdrage_aan(body)

    def markeer_gelezen(self, uuid: UUID, *, zaak_url: str, bijdrage: UUID) -> None:
        """Marks a bijdrage of the gesprek as read by the inwoner; one of their own
        is left alone. One bijdrage at a time, as the API does."""
        gesprek = self._haal_gesprek_bij_zaak_op(uuid, zaak_url)
        gelezen = next(
            (b for b in gesprek.gespreksbijdragen if b.uuid == bijdrage), None
        )
        if gelezen is None:
            raise BijdrageNotFound(bijdrage)
        own = self._eigen_deelname(gesprek)
        if gelezen.verzender == own.url:
            return

        # TODO(vng): no way to see which bijdragen are already read.
        with _client_errors("The bijdrage could not be marked as read."):
            self.client.markeer_gespreksbijdrage_gelezen(
                bijdrage, GelezenGespreksbijdrageCreate(gespreksdeelname=own.url)
            )

    def _eigen_deelname(self, gesprek: GesprekDetail) -> Gespreksdeelname:
        own = next(
            (
                d
                for d in gesprek.gespreksdeelnames
                if is_own_deelname(d, self.partij_url) and not d.moment_einde_deelname
            ),
            None,
        )
        if own is None:
            raise NoActiveDeelname(gesprek.uuid)
        return own

    def _haal_gesprek_bij_zaak_op(self, uuid: UUID, zaak_url: str) -> GesprekDetail:
        with _client_errors("The gesprek could not be fetched."):
            # Via the list: the mock's detail has no `aanleidingZaak` to compare.
            in_zaak = any(
                gesprek.uuid == uuid
                for gesprek in self.client.lijst_gesprekken(aanleiding_zaak=zaak_url)
            )
            gesprek = self.client.haal_gesprek_op(uuid) if in_zaak else None
        if gesprek is None:
            raise GesprekNotFound(uuid)
        return gesprek

    def _upload_bijlagen(
        self, files: list[UploadedFile], zaak_url: str
    ) -> list[BijlageCreate]:
        with _client_errors("A bijlage could not be uploaded."):
            return [
                BijlageCreate(
                    enkelvoudig_informatieobject=self.bijlagen.upload_bijlage(
                        file, zaak_url=zaak_url
                    )
                )
                for file in files
            ]


def gesprekken_enabled() -> bool:
    return settings.ENABLE_MIJN_GESPREKKEN


def get_gesprekken_service(user: User) -> GesprekkenService:
    """Callers check `gesprekken_enabled` first."""
    return GesprekkenService(
        user=user,
        client=MockGesprekkenClient(user),
        bijlagen=MockBijlagenClient(user),
        # From Klantinteracties (OpenKlant2Service) once there is a real client.
        partij_url=mock_partij_url(user),
        # TODO(vng): nothing tells a MijnOmgeving who to address for a zaak.
        ontvanger=DeelnameCreate(
            type="actor", actor=ACTOR_KLANTCONTACT, naam="Team Klantcontact"
        ),
    )
