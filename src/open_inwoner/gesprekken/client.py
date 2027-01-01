"""Clients for the APIs behind Mijn Gesprekken. There is no MijnGesprekken API yet,
only a draft spec ("next"), so these are implemented by mocks (see `mock`)."""

from typing import Protocol
from uuid import UUID

from django.core.files.uploadedfile import UploadedFile

from open_inwoner.utils.api import APIError

from .api_models import (
    GelezenGespreksbijdrage,
    GelezenGespreksbijdrageCreate,
    Gesprek,
    GesprekCreate,
    GesprekDetail,
    GesprekInLijst,
    Gespreksbijdrage,
    GespreksbijdrageCreate,
)


class GesprekkenClientError(APIError):
    """A request failed: refused (a 4xx), or the API could not be reached or failed.

    A client built on `BaseAPIClient` raises it for `requests` errors by setting its
    error types to this class."""


class GesprekkenClient(Protocol):
    """The MijnGesprekken API, for one inwoner.

    Not used yet: `POST /gesprekken/{uuid}/eindigen` and `GET /events`.
    """

    def lijst_gesprekken(
        self, *, aanleiding_zaak: str | None = None
    ) -> list[GesprekInLijst]:
        """`GET /gesprekken`, following `next`."""
        ...

    def haal_gesprek_op(self, uuid: UUID) -> GesprekDetail | None:
        """`GET /gesprekken/{uuid}`; `None` on 404 (also when the caller is no deelnemer)."""
        ...

    def maak_gesprek_aan(self, body: GesprekCreate) -> Gesprek:
        """`POST /gesprekken`."""
        ...

    def maak_gespreksbijdrage_aan(
        self, body: GespreksbijdrageCreate
    ) -> Gespreksbijdrage:
        """`POST /gespreksbijdragen`."""
        ...

    def markeer_gespreksbijdrage_gelezen(
        self, uuid: UUID, body: GelezenGespreksbijdrageCreate
    ) -> GelezenGespreksbijdrage:
        """`POST /gespreksbijdragen/{uuid}/gelezen`."""
        ...


class BijlagenClient(Protocol):
    def upload_bijlage(self, file: UploadedFile, *, zaak_url: str) -> str:
        """Documenten API: `POST /enkelvoudiginformatieobjecten` (type "Gespreksbijlage"),
        then Zaken API: `POST /zaakinformatieobjecten`. Returns the document's URL."""
        ...
