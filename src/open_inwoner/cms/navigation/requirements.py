"""
Site-wide requirements: whether a feature is available at all, the same for
every user. Apps and sections name the requirement they depend on in their
manifest (``AppNavigation.requires``, ``Section.requires``); while it isn't
met, their pages are listed nowhere.

Requirements only affect listing: whether a user may open a page is up to its
access level.
"""

from collections.abc import Callable

from open_inwoner.cms.profile.cms_appconfig import ProfileConfig
from open_inwoner.cms.utils.page_display import products_page_is_published
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.openklant.models import KlantenSysteemConfig
from open_inwoner.pdc.models import Question
from open_inwoner.questionnaire.models import QuestionnaireStep
from open_inwoner.ssd.models import SSDConfig


def faq_questions_exist() -> bool:
    return Question.objects.general().exists()


def contact_registration_enabled() -> bool:
    return KlantenSysteemConfig.get_solo().contact_registration_enabled


def ssd_configured() -> bool:
    return SSDConfig.get_solo().service_id is not None


def login_shown() -> bool:
    return SiteConfiguration.get_solo().login_show


def _profile_section(field_name: str) -> Callable[[], bool]:
    """A section of the profile page, switched on or off in its app config."""

    def section_enabled() -> bool:
        if config := ProfileConfig.objects.first():
            return getattr(config, field_name)
        return ProfileConfig._meta.get_field(field_name).get_default()

    return section_enabled


def notifications_enabled() -> bool:
    """
    The notification preferences can be set: the profile shows them, and the
    site sends at least one kind of notification.
    """
    return (
        _profile_section("notifications")()
        and SiteConfiguration.get_solo().any_notifications_enabled
    )


def zelftest_available() -> bool:
    """
    The self-diagnosis questionnaires can be taken: switched on in the profile
    config (which also shows them on the profile), and one is published.
    """
    return (
        _profile_section("selfdiagnose")()
        and QuestionnaireStep.objects.filter(published=True).exists()
    )


REQUIREMENTS: dict[str, Callable[[], bool]] = {
    "faq_questions_exist": faq_questions_exist,
    "contact_registration_enabled": contact_registration_enabled,
    "ssd_configured": ssd_configured,
    "login_shown": login_shown,
    "products_published": products_page_is_published,
    "profile_section:questions": _profile_section("questions"),
    "profile_section:appointments": _profile_section("appointments"),
    "profile_section:notifications": notifications_enabled,
    "zelftest_available": zelftest_available,
}


class Requirements:
    """The requirements met, each checked at most once (e.g. once per request)."""

    def __init__(self):
        self._met: dict[str, bool] = {}

    def met(self, name: str) -> bool:
        if name not in self._met:
            self._met[name] = REQUIREMENTS[name]()
        return self._met[name]

    def all_met(self, names) -> bool:
        return all(self.met(name) for name in names)
