import structlog
from celery_once import QueueOnce

from open_inwoner.accounts.models import User
from open_inwoner.celery import app

from .services import check_user_has_benefits

logger = structlog.stdlib.get_logger(__name__)


@app.task(
    base=QueueOnce,
    once={"keys": ["user_id"], "graceful": True},
)
def check_benefits_for_user(user_id: int) -> None:
    """
    Look up on login whether a user has an uitkering report to download, and
    remember it for the navigation (see `ssd.services.user_has_benefits`).
    """
    log = logger.bind(user_id=user_id)

    try:
        user = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        log.info("Skipping benefits check: user no longer exists")
        return

    if not user.bsn:
        log.info("Skipping benefits check: user has no bsn")
        return

    log.info("Checked benefits", has_benefits=check_user_has_benefits(user))
