import datetime as dt
from unittest.mock import patch
from uuid import UUID

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from open_inwoner.accounts.models import User
from open_inwoner.gesprekken.api_models import (
    DeelnameCreate,
    GelezenGespreksbijdrageCreate,
    GesprekDetail,
    GesprekInLijst,
    Gespreksbijdrage,
    Gespreksdeelname,
)
from open_inwoner.gesprekken.client import GesprekkenClientError
from open_inwoner.gesprekken.mock import (
    MOCK_BSN,
    MockBijlagenClient,
    MockGesprekkenClient,
    mock_partij_url,
)
from open_inwoner.gesprekken.mock_data import (
    GESPREK_CLOSED,
    GESPREK_OPEN_AWAITING_INWONER,
    GESPREKKEN_ROOT,
)
from open_inwoner.gesprekken.service import (
    BijdrageNotFound,
    GesprekkenError,
    GesprekkenService,
    GesprekNotFound,
    NoActiveDeelname,
)
from open_inwoner.gesprekken.view_models import (
    BijdrageWeergave,
    VerzenderWeergave,
    ZaakSamenvatting,
)
from open_inwoner.openzaak.exceptions import ZgwAPINetworkError

ZAAK_URL = "https://zaken.example.com/api/v1/zaken/1"
OTHER_ZAAK_URL = "https://zaken.example.com/api/v1/zaken/2"
ZAAK = ZaakSamenvatting(title="Zaak", identification="Z-1", url="/zaak/")


def _service(user: User, client=None, bijlagen=None) -> GesprekkenService:
    return GesprekkenService(
        user=user,
        client=client or MockGesprekkenClient(user),
        bijlagen=bijlagen or MockBijlagenClient(user),
        partij_url=mock_partij_url(user),
        ontvanger=DeelnameCreate(
            type="actor",
            actor="https://klantinteracties.example.com/api/v1/actoren/1",
            naam="Team",
        ),
    )


class StubGesprekkenClient:
    def __init__(
        self, gesprek: GesprekDetail, *, in_zaak: bool = True, has_detail: bool = True
    ):
        self.gesprek = gesprek
        self.in_zaak = in_zaak
        self.has_detail = has_detail

    def lijst_gesprekken(self, *, aanleiding_zaak=None):
        if not self.in_zaak:
            return []
        return [
            GesprekInLijst(
                uuid=self.gesprek.uuid,
                url=self.gesprek.url,
                referentie=self.gesprek.referentie,
                gespreksonderwerp=self.gesprek.gespreksonderwerp,
                aanvangsmoment_gesprek=self.gesprek.aanvangsmoment_gesprek,
            )
        ]

    def haal_gesprek_op(self, uuid):
        if not self.has_detail or uuid != self.gesprek.uuid:
            return None
        return self.gesprek


class FailingBijlagenClient:
    """As when the Documenten API can't be reached."""

    def upload_bijlage(self, file, *, zaak_url):
        raise ZgwAPINetworkError("unreachable")


class FailingGesprekkenClient:
    """As when the API can't be reached."""

    def lijst_gesprekken(self, *, aanleiding_zaak=None):
        raise GesprekkenClientError("unreachable")

    def haal_gesprek_op(self, uuid):
        raise GesprekkenClientError("unreachable")

    def maak_gesprek_aan(self, body):
        raise GesprekkenClientError("unreachable")

    def maak_gespreksbijdrage_aan(self, body):
        raise GesprekkenClientError("unreachable")

    def markeer_gespreksbijdrage_gelezen(self, uuid, body):
        raise GesprekkenClientError("unreachable")


def _gesprek(bijdragen: list[Gespreksbijdrage]) -> GesprekDetail:
    return GesprekDetail(
        uuid=UUID("00000000-0000-4000-8000-000000000001"),
        url="https://gesprekken.example.com/api/v1/gesprekken/1",
        referentie="REF-1",
        gespreksonderwerp="Onderwerp",
        aanvangsmoment_gesprek=dt.datetime(2026, 1, 1, tzinfo=dt.UTC),
        gespreksdeelnames=[
            Gespreksdeelname(
                uuid=UUID("00000000-0000-4000-8000-000000000002"),
                url="https://gesprekken.example.com/api/v1/gespreksdeelnames/2",
                gesprek="https://gesprekken.example.com/api/v1/gesprekken/1",
                type="actor",
                naam="Medewerker",
                actor="https://klantinteracties.example.com/api/v1/actoren/1",
                aanvangsmoment_deelname=dt.datetime(2026, 1, 1, tzinfo=dt.UTC),
            )
        ],
        gespreksbijdragen=bijdragen,
    )


class GesprekkenServiceTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.user = User(pk=1, bsn=MOCK_BSN)

    def _get(self, uuid, service=None):
        return (service or _service(self.user)).gesprek_bij_zaak(
            uuid, ZAAK_URL, zaak=ZAAK, bijlage_url=str
        )

    def test_closed_gesprek_awaits_nobody(self):
        gesprek = self._get(GESPREK_CLOSED)

        self.assertEqual(
            (gesprek.status, gesprek.awaiting, gesprek.ended_at),
            ("closed", None, dt.datetime(2026, 11, 17, 12, 5, tzinfo=dt.UTC)),
        )

    def test_other_users_have_no_gesprekken(self):
        service = _service(User(pk=2, bsn="900222086"))

        self.assertEqual(service.gesprekken_bij_zaak(ZAAK_URL, detail_url=str), [])
        with self.assertRaises(GesprekNotFound):
            self._get(GESPREK_OPEN_AWAITING_INWONER, service=service)

    def test_unknown_gesprek(self):
        with self.assertRaises(GesprekNotFound):
            self._get(UUID("00000000-0000-4000-8000-000000000000"))

    def test_gesprek_of_another_zaak(self):
        gesprek = _gesprek([])

        with self.assertRaises(GesprekNotFound):
            self._get(
                gesprek.uuid,
                service=_service(
                    self.user, StubGesprekkenClient(gesprek, in_zaak=False)
                ),
            )

    def test_listed_gesprek_without_detail(self):
        service = _service(
            self.user, StubGesprekkenClient(_gesprek([]), has_detail=False)
        )

        with self.assertRaises(GesprekkenError):
            service.gesprekken_bij_zaak(ZAAK_URL, detail_url=str)

    def test_client_failures_raise_gesprekken_error(self):
        service = _service(self.user, FailingGesprekkenClient())
        uuid = UUID("00000000-0000-4000-8000-000000000001")
        calls = {
            "list": lambda: service.gesprekken_bij_zaak(ZAAK_URL, detail_url=str),
            "get": lambda: self._get(uuid, service=service),
            "start": lambda: service.maak_gesprek_aan(
                zaak_url=ZAAK_URL, onderwerp="Overig", text="Vraag", files=[]
            ),
            "reply": lambda: service.voeg_bijdrage_toe(
                uuid, zaak_url=ZAAK_URL, text="Vraag", files=[]
            ),
            "mark read": lambda: service.markeer_gelezen(
                uuid, zaak_url=ZAAK_URL, bijdrage=uuid
            ),
        }

        for name, call in calls.items():
            with self.subTest(name):
                with self.assertRaises(GesprekkenError) as cm:
                    call()
                # Not mistaken for a missing gesprek: the caller answers differently.
                self.assertNotIsInstance(cm.exception, GesprekNotFound)

    def test_bijdrage_from_unknown_verzender(self):
        gesprek = _gesprek(
            [
                Gespreksbijdrage(
                    uuid=UUID("00000000-0000-4000-8000-000000000003"),
                    url="https://gesprekken.example.com/api/v1/gespreksbijdragen/3",
                    gesprek="https://gesprekken.example.com/api/v1/gesprekken/1",
                    verzender="https://gesprekken.example.com/api/v1/gespreksdeelnames/gone",
                    tekst_gespreks_bijdrage="Tekst",
                    leveringsmoment=dt.datetime(2026, 1, 2, tzinfo=dt.UTC),
                )
            ]
        )

        weergave = self._get(
            gesprek.uuid, service=_service(self.user, StubGesprekkenClient(gesprek))
        )

        self.assertEqual(weergave.awaiting, None)
        self.assertEqual(
            weergave.bijdragen,
            [
                BijdrageWeergave(
                    text="Tekst",
                    sent_at=dt.datetime(2026, 1, 2, tzinfo=dt.UTC),
                    is_automatic=False,
                    verzender=VerzenderWeergave(
                        name="Onbekende deelnemer", is_own=False
                    ),
                    bijlagen=[],
                )
            ],
        )

    def test_user_without_fixtures_starts_a_gesprek_about_a_zaak(self):
        service = _service(User(pk=2, bsn="900222086", first_name="Piet"))

        uuid = service.maak_gesprek_aan(
            zaak_url=ZAAK_URL, onderwerp="Overig", text="Een vraag", files=[]
        )

        self.assertEqual(
            (
                [g.url for g in service.gesprekken_bij_zaak(ZAAK_URL, detail_url=str)],
                service.gesprekken_bij_zaak(OTHER_ZAAK_URL, detail_url=str),
            ),
            ([str(uuid)], []),
        )

    def test_failing_bijlage_upload_raises_gesprekken_error(self):
        service = _service(self.user, bijlagen=FailingBijlagenClient())

        with self.assertRaises(GesprekkenError):
            service.maak_gesprek_aan(
                zaak_url=ZAAK_URL,
                onderwerp="Overig",
                text="Vraag",
                files=[SimpleUploadedFile("foto.jpg", b"jpeg", "image/jpeg")],
            )

    def test_reply_to_closed_gesprek_is_refused(self):
        with self.assertRaises(GesprekkenError):
            _service(self.user).voeg_bijdrage_toe(
                GESPREK_CLOSED, zaak_url=ZAAK_URL, text="Nog een vraag", files=[]
            )

    @patch.object(
        MockGesprekkenClient, "markeer_gespreksbijdrage_gelezen", autospec=True
    )
    def test_mark_read(self, mock_gelezen):
        petra_vraag = UUID("b11d0000-0000-4000-8000-000000000003")

        _service(self.user).markeer_gelezen(
            GESPREK_OPEN_AWAITING_INWONER, zaak_url=ZAAK_URL, bijdrage=petra_vraag
        )

        self.assertEqual(
            [call.args[1:] for call in mock_gelezen.call_args_list],
            [
                (
                    petra_vraag,
                    GelezenGespreksbijdrageCreate(
                        gespreksdeelname=(
                            f"{GESPREKKEN_ROOT}gespreksdeelnames/"
                            "de1e0000-0000-4000-8000-000000000005"
                        )
                    ),
                )
            ],
        )

    @patch.object(
        MockGesprekkenClient, "markeer_gespreksbijdrage_gelezen", autospec=True
    )
    def test_mark_read_leaves_own_bijdrage_alone(self, mock_gelezen):
        _service(self.user).markeer_gelezen(
            GESPREK_OPEN_AWAITING_INWONER,
            zaak_url=ZAAK_URL,
            bijdrage=UUID("b11d0000-0000-4000-8000-000000000004"),
        )

        mock_gelezen.assert_not_called()

    def test_mark_read_with_bijdrage_of_another_gesprek(self):
        with self.assertRaises(BijdrageNotFound):
            _service(self.user).markeer_gelezen(
                GESPREK_OPEN_AWAITING_INWONER,
                zaak_url=ZAAK_URL,
                bijdrage=UUID("00000000-0000-4000-8000-000000000000"),
            )

    def test_mark_read_without_active_deelname(self):
        # Only a medewerker takes part.
        gesprek = _gesprek(
            [
                Gespreksbijdrage(
                    uuid=UUID("00000000-0000-4000-8000-000000000003"),
                    url="https://gesprekken.example.com/api/v1/gespreksbijdragen/3",
                    gesprek="https://gesprekken.example.com/api/v1/gesprekken/1",
                    verzender="https://gesprekken.example.com/api/v1/gespreksdeelnames/2",
                    tekst_gespreks_bijdrage="Tekst",
                    leveringsmoment=dt.datetime(2026, 1, 2, tzinfo=dt.UTC),
                )
            ]
        )

        with self.assertRaises(NoActiveDeelname):
            _service(self.user, StubGesprekkenClient(gesprek)).markeer_gelezen(
                gesprek.uuid,
                zaak_url=ZAAK_URL,
                bijdrage=UUID("00000000-0000-4000-8000-000000000003"),
            )

    def test_mock_keeps_the_first_read_registration(self):
        client = MockGesprekkenClient(self.user)
        body = GelezenGespreksbijdrageCreate(
            gespreksdeelname=(
                f"{GESPREKKEN_ROOT}gespreksdeelnames/de1e0000-0000-4000-8000-000000000005"
            )
        )
        bijdrage = UUID("b11d0000-0000-4000-8000-000000000003")

        self.assertEqual(
            client.markeer_gespreksbijdrage_gelezen(bijdrage, body),
            client.markeer_gespreksbijdrage_gelezen(bijdrage, body),
        )
