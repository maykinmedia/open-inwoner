from typing import Any
from uuid import UUID

from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _
from django.views.generic import FormView, View

import structlog
from django_htmx.http import HttpResponseClientRedirect
from view_breadcrumbs import BaseBreadcrumbMixin

from open_inwoner.gesprekken.forms import (
    GelezenForm,
    GesprekReplyForm,
    GesprekStartForm,
)
from open_inwoner.gesprekken.service import (
    BijdrageNotFound,
    GesprekkenError,
    GesprekkenService,
    GesprekNotFound,
    NoActiveDeelname,
    gesprekken_enabled,
    get_gesprekken_service,
)
from open_inwoner.gesprekken.view_models import GesprekWeergave, ZaakSamenvatting
from open_inwoner.utils.views import CommonPageMixin, get_cms_page_title

from .mixins import CaseAccessMixin, ServiceUnavailableResponse
from .status import CaseDocumentDownloadView

logger = structlog.stdlib.get_logger(__name__)


def _zaak_url_kwargs(kwargs: dict[str, Any]) -> dict[str, Any]:
    """The zaak's part of the URL kwargs: URLs are built from these, never from
    the request's path."""
    return {"api_group_id": kwargs["api_group_id"], "object_id": kwargs["object_id"]}


class GesprekkenEnabledMixin:
    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponseBase:
        # Before CaseAccessMixin calls the Zaken API.
        if not gesprekken_enabled():
            logger.info(
                "gesprekken.access_denied_feature_flag_disabled",
                feature_flag="ENABLE_MIJN_GESPREKKEN",
            )
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    @cached_property
    def service(self) -> GesprekkenService:
        return get_gesprekken_service(self.request.user)


class GesprekUUIDMixin:
    @cached_property
    def gesprek_uuid(self) -> UUID:
        # Through the CMS apphook the `uuid` converter doesn't run: this is a str.
        return UUID(str(self.kwargs["gesprek_uuid"]))


class GesprekStartView(GesprekkenEnabledMixin, CaseAccessMixin, FormView):
    """Initiate a new Gesprek voor a Zaak.

    Posted to from the case page (htmx); answers with the rendered form and validation errors,
    or a redirect to the newly created Gesprek."""

    template_name = "pages/cases/gesprekken/start_form.html"
    form_class = GesprekStartForm
    http_method_names = ["post"]

    def form_valid(self, form: GesprekStartForm) -> HttpResponse:
        try:
            uuid = self.service.maak_gesprek_aan(
                zaak_url=self.zaak.url,
                onderwerp=form.cleaned_data["subject"],
                text=form.cleaned_data["text"],
                files=form.files_to_upload,
            )
        except GesprekkenError:
            logger.exception("gesprekken.start_failed")
            form.add_error(
                None,
                _("Het gesprek kon niet worden gestart. Probeer het later opnieuw."),
            )
            return self.form_invalid(form)

        url = reverse(
            "cases:gesprek_detail",
            kwargs={**_zaak_url_kwargs(self.kwargs), "gesprek_uuid": uuid},
        )
        if self.request.htmx:
            return HttpResponseClientRedirect(url)
        return redirect(url)

    def get_context_data(self, **kwargs) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["hxpost_gesprek_start_action"] = reverse(
            "cases:gesprek_start", kwargs=_zaak_url_kwargs(self.kwargs)
        )
        return context


class GesprekAttachmentDownloadView(GesprekkenEnabledMixin, CaseDocumentDownloadView):
    """Download a bijlage of a gesprek.

    For now a bijlage is served like any case document: it must be linked to the
    zaak and visible under the OpenZaakConfig document rules. The gesprek isn't
    checked yet: its own URL, so that rule can change without touching links.
    """

    # TODO(vng): unclear what authorises serving a bijlage.


class GesprekMarkReadView(
    GesprekUUIDMixin, GesprekkenEnabledMixin, CaseAccessMixin, View
):
    """Mark a bijdrage of a gesprek as read.

    Posted to by the frontend (htmx) with one `bijdrage` UUID, as the API takes
    one at a time: the frontend keeps track of which succeeded. The inwoner's own
    bijdrage is left alone. Answers 204 without content, or else:

    - 400: no bijdrage, or not a UUID;
    - 403: the inwoner no longer takes part in the gesprek;
    - 404: no such gesprek about the zaak, or the bijdrage isn't in it;
    - 503: the API failed (marking again is harmless, so the client may retry).
    """

    http_method_names = ["post"]

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        form = GelezenForm(request.POST)
        if not form.is_valid():
            return HttpResponse(status=400)

        log = logger.bind(
            gesprek_uuid=str(self.gesprek_uuid),
            bijdrage_uuid=str(form.cleaned_data["bijdrage"]),
            zaak_url=self.zaak.url,
        )
        try:
            self.service.markeer_gelezen(
                self.gesprek_uuid,
                zaak_url=self.zaak.url,
                bijdrage=form.cleaned_data["bijdrage"],
            )
        except (GesprekNotFound, BijdrageNotFound):
            log.info("gesprekken.mark_read_not_found")
            return HttpResponse(status=404)
        except NoActiveDeelname:
            log.info("gesprekken.mark_read_no_active_deelname")
            return HttpResponse(status=403)
        except GesprekkenError:
            log.exception("gesprekken.mark_read_failed")
            return HttpResponse(status=503)
        return HttpResponse(status=204)


class GesprekDetailView(
    GesprekUUIDMixin,
    GesprekkenEnabledMixin,
    CommonPageMixin,
    BaseBreadcrumbMixin,
    CaseAccessMixin,
    FormView,
):
    """A gesprek about a zaak, with a reply form.

    The reply is posted with htmx: the answer is the gesprek again (the partial
    `detail_inner.html`), with the new bijdrage, or with the form's errors. Without
    htmx the page redirects to itself after a reply."""

    template_name = "pages/cases/gesprekken/detail.html"
    form_class = GesprekReplyForm
    gesprek: GesprekWeergave

    def get_template_names(self) -> list[str]:
        if self.request.htmx:
            return ["pages/cases/gesprekken/detail_inner.html"]
        return super().get_template_names()

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if failed := self._load_gesprek():
            return failed
        return super().get(request, *args, **kwargs)

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if failed := self._load_gesprek():
            return failed
        return super().post(request, *args, **kwargs)

    def _load_gesprek(self) -> HttpResponse | None:
        """Sets `self.gesprek`; on an API failure, returns the response instead."""
        try:
            self.gesprek = self.get_gesprek()
        except GesprekNotFound as exc:
            logger.info(
                "gesprekken.not_found_for_zaak",
                gesprek_uuid=str(self.gesprek_uuid),
                zaak_url=self.zaak.url,
            )
            raise Http404 from exc
        except GesprekkenError:
            logger.exception(
                "gesprekken.fetch_failed", gesprek_uuid=str(self.gesprek_uuid)
            )
            return ServiceUnavailableResponse(self.request)
        return None

    def get_gesprek(self) -> GesprekWeergave:
        return self.service.gesprek_bij_zaak(
            self.gesprek_uuid,
            self.zaak.url,
            zaak=ZaakSamenvatting(
                title=self.zaak.description,
                identification=self.zaak.identification,
                url=self.case_url,
            ),
            bijlage_url=lambda info_uuid: reverse(
                "cases:gesprek_attachment_download",
                kwargs={
                    **self.gesprek_url_kwargs,
                    "info_id": info_uuid,
                },
            ),
        )

    def form_valid(self, form: GesprekReplyForm) -> HttpResponse:
        if self.gesprek.status == "closed":
            form.add_error(None, _("Dit gesprek is afgesloten."))
            return self.form_invalid(form)
        try:
            self.service.voeg_bijdrage_toe(
                self.gesprek_uuid,
                zaak_url=self.zaak.url,
                text=form.cleaned_data["text"],
                files=form.files_to_upload,
            )
        except GesprekkenError:
            logger.exception("gesprekken.reply_failed")
            form.add_error(
                None,
                _("Uw bericht kon niet worden verstuurd. Probeer het later opnieuw."),
            )
            return self.form_invalid(form)

        if not self.request.htmx:
            return redirect(self.gesprek_url)
        # The gesprek again, with the new bijdrage, and an empty form.
        if failed := self._load_gesprek():
            return failed
        return self.render_to_response(self.get_context_data(form=self.form_class()))

    @cached_property
    def gesprek_url_kwargs(self) -> dict[str, Any]:
        return {**_zaak_url_kwargs(self.kwargs), "gesprek_uuid": self.gesprek_uuid}

    @cached_property
    def gesprek_url(self) -> str:
        return reverse("cases:gesprek_detail", kwargs=self.gesprek_url_kwargs)

    @cached_property
    def case_url(self) -> str:
        return reverse(
            "cases:case_detail",
            kwargs=_zaak_url_kwargs(self.kwargs),
        )

    @cached_property
    def crumbs(self) -> list[tuple[str, str]]:
        return [
            (get_cms_page_title(self.request, _("Mijn zaken")), reverse("cases:index")),
            (f"{self.zaak.description} - {_('Status')}", self.case_url),
        ]

    @property
    def page_title(self) -> str:
        return f"{self.gesprek.onderwerp} - {self.zaak.description}"

    def get_context_data(self, **kwargs) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        context["gesprek"] = self.gesprek
        context["hxpost_gesprek_reply_action"] = self.gesprek_url
        context["hxpost_gesprek_gelezen_action"] = reverse(
            "cases:gesprek_gelezen", kwargs=self.gesprek_url_kwargs
        )
        return context
