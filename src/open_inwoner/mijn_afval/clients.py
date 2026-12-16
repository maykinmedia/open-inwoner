import requests
import structlog
from ape_pie.client import APIClient
from pydantic import ValidationError

from .api_models import AfvalProfiel
from .exceptions import KlantNotFound, MijnAfvalException

logger = structlog.stdlib.get_logger(__name__)


class OpenAfvalAPIClient(APIClient):
    def get_afval_profiel(
        self,
        bsn: str,
        adressen: list[str] | None = None,
        afval_type: str | None = None,
        startdatum: str | None = None,
        einddatum: str | None = None,
    ) -> AfvalProfiel:
        """
        Fetch AfvalProfiel for a BSN with optional filters.

        Args:
            bsn: BSN of the customer
            adressen: Filter container locations by address (multiple allowed)
            afval_type: Filter containers by waste type description (e.g., 'GFT')
            startdatum: Filter ledigingen from this date (YYYY-MM-DD)
            einddatum: Filter ledigingen until this date (YYYY-MM-DD)

        Returns:
            AfvalProfiel model instance

        Raises:
            KlantNotFound: If the API has no klant for the BSN (HTTP 404)
            MijnAfvalException: On any other API or validation error
        """
        params = {}
        if adressen:
            params["adres"] = adressen
        if afval_type:
            params["afval-type"] = afval_type
        if startdatum:
            params["startdatum"] = startdatum
        if einddatum:
            params["einddatum"] = einddatum

        try:
            response = self.get(f"afval-profiel/{bsn}/", params=params)
            response.raise_for_status()
        except requests.exceptions.HTTPError as exc:
            try:
                body = exc.response.json()
            except requests.exceptions.JSONDecodeError:
                body = None

            match exc.response.status_code, body:
                case 404, {"code": "klant_not_found"}:
                    logger.info("No klant found for BSN")
                    raise KlantNotFound from exc
                case status_code, details:
                    logger.exception(
                        "HTTP error when fetching Afval profiel",
                        status_code=status_code,
                        details=details,
                    )
                    raise MijnAfvalException from exc
        except requests.exceptions.RequestException as exc:
            logger.exception("Network error when fetching Afval profiel")
            raise MijnAfvalException from exc

        try:
            response_json = response.json()
        except requests.exceptions.JSONDecodeError as exc:
            logger.exception("Invalid JSON from OpenAfval API")
            raise MijnAfvalException from exc

        try:
            return AfvalProfiel.model_validate(response_json)
        except ValidationError as exc:
            logger.exception("Invalid data for AfvalProfiel")
            raise MijnAfvalException from exc
