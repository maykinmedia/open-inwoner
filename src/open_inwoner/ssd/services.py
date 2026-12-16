from datetime import date, datetime, time

from django.core.cache import cache
from django.utils import timezone

import structlog
from dateutil.relativedelta import relativedelta

from open_inwoner.accounts.models import User

from .client import JaaropgaveClient, SSDBaseClient, UitkeringClient
from .exceptions import SSDClientException, SSDServiceFaultException
from .forms import get_monthly_report_dates, get_yearly_report_dates
from .models import SSDConfig

logger = structlog.stdlib.get_logger(__name__)


# Whether a user has an uitkering report to download, for the navigation (the
# 'Mijn uitkeringen' user condition). Written by the check at login and only read
# while the menus are built, so building a menu never calls SSD. Not a cache
# decorator: on a miss that would run the check, one SOAP request per offered
# report, in the menu. The answer holds until the offered reports change, so a
# later login in the same period doesn't ask SSD again.


def _has_benefits_cache_key(user: User) -> str:
    return f"has-benefits:{user.pk}"


def user_has_benefits(user: User) -> bool | None:
    """Whether `user` has an uitkering report; None if that's not known (yet)."""
    return cache.get(_has_benefits_cache_key(user))


def _reports_change_at(now: datetime, config: SSDConfig) -> datetime | None:
    """
    When the reports offered for download next change: the next month's
    maandspecificatie or the next year's jaaropgave becomes available, whichever
    comes first of those enabled. None if neither is.
    """
    today = now.date()
    candidates: list[date] = []

    if config.maandspecificatie_enabled:
        day = config.maandspecificatie_available_from
        this_month = today.replace(day=1) + relativedelta(day=day)
        candidates.append(
            this_month if today < this_month else this_month + relativedelta(months=1)
        )

    if config.jaaropgave_enabled:
        available = datetime.strptime(config.jaaropgave_available_from, "%d-%m")
        this_year = date(today.year, available.month, available.day)
        candidates.append(
            this_year if today < this_year else this_year + relativedelta(years=1)
        )

    if not candidates:
        return None
    return timezone.make_aware(datetime.combine(min(candidates), time.min))


def _any_report(client: SSDBaseClient, bsn: str, report_dates: list[date]) -> bool:
    """Whether there is a report for any of `report_dates`, newest first."""
    return any(
        client.has_reports(bsn, client.format_report_date(report_date.isoformat()))
        for report_date in sorted(report_dates, reverse=True)
    )


def check_user_has_benefits(user: User) -> bool | None:
    """
    Ask SSD whether `user` has a report among those offered for download, and
    remember it until they change. Asks one month at a time, newest first, and
    the years only when no month has one, stopping at the first report. None if
    that's not known: a request failed, or the user has no BSN.
    """
    if not user.bsn:
        return None

    config = SSDConfig.get_solo()
    try:
        has_benefits = _any_report(
            UitkeringClient(),
            user.bsn,
            [report_date for report_date, _label in get_monthly_report_dates()],
        ) or _any_report(
            JaaropgaveClient(),
            user.bsn,
            [report_date for report_date, _label in get_yearly_report_dates()],
        )
    except (SSDClientException, SSDServiceFaultException):
        logger.exception("Failed to check for uitkering reports", user_id=user.pk)
        return None

    if change_at := _reports_change_at(timezone.now(), config):
        timeout = (change_at - timezone.now()).total_seconds()
        cache.set(_has_benefits_cache_key(user), has_benefits, timeout)
    return has_benefits
