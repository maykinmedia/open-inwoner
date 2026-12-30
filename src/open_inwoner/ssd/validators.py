from datetime import datetime

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


def parse_day_month(value: str) -> tuple[int, int]:
    """
    Parse a yearly recurring date (dd-mm) into day and month.

    Raises `ValueError` if this isn't a date in every year, so also for 29-02.
    """
    # any year that isn't a leap year will do
    parsed = datetime.strptime(f"{value}-2001", "%d-%m-%Y")
    return parsed.day, parsed.month


def validate_day_month(value: str) -> None:
    try:
        parse_day_month(value)
    except ValueError as exc:
        raise ValidationError(
            _("Enter a day and month that exist in every year, for example 29-01."),
            code="invalid",
        ) from exc
