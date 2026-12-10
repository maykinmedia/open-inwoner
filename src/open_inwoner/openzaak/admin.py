import datetime

from django.conf import settings
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import (
    Count,
    Exists,
    IntegerField,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
)
from django.db.models.functions import Coalesce
from django.forms import Form, ModelForm, Textarea
from django.forms.models import BaseInlineFormSet
from django.http import HttpResponseRedirect, StreamingHttpResponse
from django.template.defaultfilters import filesizeformat
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html, format_html_join
from django.utils.text import smart_split, unescape_string_literal
from django.utils.translation import gettext_lazy as _, ngettext

import structlog
from privates.storages import private_media_storage
from solo.admin import SingletonModelAdmin

from maykin_config_checks.api.api import with_config_checks
from open_inwoner.openzaak.config_checks.fetch_cases import FetchCasesCheck
from open_inwoner.openzaak.import_export import ZGWConfigExport, ZGWConfigImport
from open_inwoner.openzaak.services import ZGWService
from open_inwoner.openzaak.utils import normalize_file_extensions
from open_inwoner.utils.forms import LimitedUploadFileField

from .models import (
    CatalogusConfig,
    OpenZaakConfig,
    UserCaseInfoObjectNotification,
    UserCaseStatusNotification,
    ZaakTypeConfig,
    ZaakTypeInformatieObjectTypeConfig,
    ZaakTypeResultaatTypeConfig,
    ZaakTypeStatusTypeConfig,
    ZGWApiGroupConfig,
)

logger = structlog.stdlib.get_logger(__name__)


class ZGWApiGroupConfig(admin.StackedInline):
    model = ZGWApiGroupConfig
    extra = 0

    fieldsets = (
        (
            _("Basic configuration"),
            {
                "fields": [
                    "name",
                    "zrc_service",
                    "drc_service",
                    "ztc_service",
                    "form_service",
                ]
            },
        ),
        (
            _("Caching"),
            {
                "fields": [
                    "cache_zaken_timeout",
                    "cache_catalogi_timeout",
                ]
            },
        ),
        (
            _("Backend-specific flags"),
            {
                "fields": [
                    "fetch_eherkenning_zaken_with_rsin",
                    "fetch_eherkenning_zaken_with_openzaak_120_params",
                    "fetch_rollen_with_betrokkene_type",
                    "klant_backend",
                ]
            },
        ),
    )


class OpenZaakConfigAdminForm(ModelForm):
    class Meta:
        model = OpenZaakConfig
        fields = "__all__"

    def clean_allowed_file_extensions(self):
        return normalize_file_extensions(self.cleaned_data["allowed_file_extensions"])


@admin.register(OpenZaakConfig)
@with_config_checks(FetchCasesCheck)
class OpenZaakConfigAdmin(SingletonModelAdmin):
    form = OpenZaakConfigAdminForm
    inlines = [ZGWApiGroupConfig]
    readonly_fields = ("config_check_links",)

    fieldsets = (
        (
            "Advanced options",
            {
                "classes": ("collapse",),
                "fields": [
                    "zaak_max_confidentiality",
                    "document_max_confidentiality",
                    "document_visible_statuses",
                    "action_required_deadline_days",
                    "notification_frequency_limit",
                    "max_upload_size",
                    "allowed_file_extensions",
                    "title_text",
                ],
            },
        ),
        (
            "Feature flags",
            {
                "classes": ("collapse",),
                "fields": (
                    "enable_categories_filtering_with_zaken",
                    "zaken_filter_enabled",
                    "show_cases_without_status",
                    "order_statuses_by_date_set",
                    "limit_user_visible_cases_to_role",
                ),
            },
        ),
        (
            _("API behaviour override options"),
            {
                "fields": [
                    "skip_notification_statustype_informeren",
                    "reformat_esuite_zaak_identificatie",
                    "derive_zaak_titel_from",
                ],
            },
        ),
        (
            _("Performance"),
            {
                "classes": ("collapse",),
                "fields": [
                    "case_list_num_workers",
                    "case_list_fetch_timeout",
                ],
            },
        ),
        (
            _("Zaakdetail dashboard labels"),
            {
                "classes": ("collapse",),
                "fields": [
                    "zaak_identificatie_label",
                    "zaak_start_date_label",
                    "zaak_end_date_label",
                    "zaak_expected_end_date_label",
                ],
            },
        ),
        (
            _("Checks"),
            {
                "fields": ("config_check_links",),
            },
        ),
    )


class ImportZGWExportFileForm(Form):
    MAX_UPLOAD_SIZE = 1024**2 * 25  # 25MB
    zgw_export_file = LimitedUploadFileField(
        label=_("ZGW export bestand"),
        help_text=_(
            "Upload a file generated by the export function on the 'Catalogus Config' administration page. The maximum size of this file is %(file_size)s"
            % {"file_size": filesizeformat(MAX_UPLOAD_SIZE)}
        ),
        allow_empty_file=False,
        required=True,
        max_upload_size=MAX_UPLOAD_SIZE,
        min_upload_size=1,
        allowed_mime_types=["application/json", "text/plain"],
    )


class ZGWImportExportMixin:
    """Mixin for admin classes that provide a ZGW config import view."""

    zgw_import_redirect_url_name: (
        str  # e.g. "admin:openzaak_catalogusconfig_changelist"
    )
    zgw_import_path: str  # e.g. "import-catalogus-dump/"
    zgw_import_name: str  # e.g. "upload_catalogus_import_file"

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                self.zgw_import_path,
                self.admin_site.admin_view(self.process_file_view),
                name=self.zgw_import_name,
            ),
        ]
        return custom_urls + urls

    def process_file_view(self, request):
        if not self.has_change_permission(request):
            raise PermissionDenied

        form = ImportZGWExportFileForm()

        if request.method == "POST":
            form = ImportZGWExportFileForm(request.POST, request.FILES)
            if form.is_valid():
                storage = private_media_storage
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d-%H-%M-%S")
                target_file_name = f"zgw_import_dump_{timestamp}.json"
                storage.save(target_file_name, request.FILES["zgw_export_file"])

                try:
                    import_result = (
                        ZGWConfigImport.import_from_jsonl_file_in_django_storage(
                            target_file_name,
                            storage,
                        )
                    )
                    self.message_user(
                        request,
                        _(
                            "%(num_rows)d item(s) processed in total, with %(error_rows)d failing row(s)."
                        )
                        % {
                            "num_rows": import_result.total_rows_processed,
                            "error_rows": len(import_result.import_errors),
                        },
                        (
                            messages.SUCCESS
                            if not import_result.import_errors
                            else messages.WARNING
                        ),
                    )
                    if errors := import_result.import_errors:
                        msgs_deduped = set(error.__str__() for error in errors)
                        error_msg_iterator = ([msg] for msg in msgs_deduped)

                        error_msg_html = format_html_join(
                            "\n", "<p> - {}</p>", error_msg_iterator
                        )
                        error_msg_html = format_html(
                            _("It was not possible to import the following items:")
                            + f"<div>{error_msg_html}</div>"
                        )
                        self.message_user(request, error_msg_html, messages.ERROR)

                    return HttpResponseRedirect(
                        reverse(self.zgw_import_redirect_url_name)
                    )
                except Exception:
                    logger.exception("Unable to process ZGW import")
                    self.message_user(
                        request,
                        _(
                            "We were unable to process your upload. Please regenerate the file and try again."
                        ),
                        messages.ERROR,
                    )
                finally:
                    storage.delete(target_file_name)

        return TemplateResponse(
            request, "admin/import_zgw_export_form.html", {"form": form}
        )


@admin.register(CatalogusConfig)
class CatalogusConfigAdmin(ZGWImportExportMixin, admin.ModelAdmin):
    change_list_template = "admin/catalogusconfig_change_list.html"
    zgw_import_redirect_url_name = "admin:openzaak_catalogusconfig_changelist"
    zgw_import_path = "import-catalogus-dump/"
    zgw_import_name = "upload_catalogus_import_file"

    list_display = [
        "domein",
        "rsin",
        "url",
        "service",
        "found_in_api",
    ]
    fields = [
        "url",
        "domein",
        "rsin",
        "service",
        "found_in_api",
    ]
    readonly_fields = fields
    search_fields = [
        "domein",
        "rsin",
        "url",
    ]
    ordering = ("domein", "rsin")
    list_filter = (
        "service",
        "found_in_api",
    )

    actions = ["export_catalogus_configs"]

    @admin.action(description=_("Export to file"))
    def export_catalogus_configs(self, request, queryset):
        export = ZGWConfigExport.from_catalogus_configs(queryset)
        response = StreamingHttpResponse(
            export.as_jsonl_iter(),
            content_type="application/json",
        )
        response["Content-Disposition"] = (
            'attachment; filename="zgw-catalogi-export.json"'
        )
        return response


class HasDocNotifyListFilter(admin.SimpleListFilter):
    title = _("notify document attachment")
    parameter_name = "doc_notify"

    def lookups(self, request, model_admin):
        return [
            ("yes", _("Yes")),
            ("no", _("No")),
        ]

    def queryset(self, request, queryset):
        v = self.value()
        if v == "yes":
            queryset = queryset.filter(has_doc_notify=True)
        elif v == "no":
            queryset = queryset.filter(has_doc_notify=False)
        return queryset


class CatalogUsedListFilter(admin.SimpleListFilter):
    title = _("Catalogus")
    parameter_name = "catalogus"

    def lookups(self, request, model_admin):
        qs = model_admin.get_queryset(request)
        catalogs = CatalogusConfig.objects.filter(
            id__in=qs.values_list("catalogus_id", flat=True).distinct()
        )
        return [(c.id, str(c)) for c in catalogs]

    def queryset(self, request, queryset):
        v = self.value()
        if v:
            if v == "none":
                v = None
            queryset = queryset.filter(catalogus=v)
        return queryset


class ZaakTypeInformatieObjectTypeConfigFormset(BaseInlineFormSet):
    def clean(self):
        instance_doc_upload = self.instance.document_upload_enabled

        for form in self.forms:
            inline_doc_upload = form.cleaned_data["document_upload_enabled"]
            if instance_doc_upload and inline_doc_upload:
                raise ValidationError(
                    _(
                        "Enabling both zaaktype and zaaktypeinformatieobject upload is not allowed. Only one of them should be enabled."
                    )
                )


class ZaakTypeInformatieObjectTypeConfigInline(admin.TabularInline):
    formset = ZaakTypeInformatieObjectTypeConfigFormset
    model = ZaakTypeInformatieObjectTypeConfig
    fields = [
        "omschrijving",
        "document_upload_enabled",
        "document_notification_enabled",
        "informatieobjecttype_uuid",
        "zaaktype_uuids",
        "found_in_api",
    ]
    readonly_fields = [
        "omschrijving",
        "informatieobjecttype_url",
        "informatieobjecttype_uuid",
        "zaaktype_uuids",
        "found_in_api",
    ]
    ordering = ("omschrijving",)

    def has_add_permission(self, request, obj):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class ZaakTypeStatusTypeConfigInlineAdminForm(ModelForm):
    class Meta:
        model = ZaakTypeStatusTypeConfig
        fields = "__all__"
        widgets = {
            "status_indicator_text": Textarea(attrs={"cols": 40, "rows": 10}),
        }


class ZaakTypeStatusTypeConfigInline(admin.StackedInline):
    model = ZaakTypeStatusTypeConfig
    classes = ["collapse"]
    fields = [
        "found_in_api",
        "statustekst",
        "omschrijving",
        "statustype_url",
        "zaaktype_uuids",
        "status_indicator",
        "status_indicator_text",
        "notify_status_change",
        "action_required",
        "document_upload_enabled",
        "document_upload_description",
        "description",
        "call_to_action_url",
        "call_to_action_text",
        "case_link_text",
    ]
    readonly_fields = [
        "found_in_api",
        "statustekst",
        "omschrijving",
        "statustype_url",
        "zaaktype_uuids",
    ]
    ordering = (
        "zaaktype_uuids",
        "omschrijving",
    )
    form = ZaakTypeStatusTypeConfigInlineAdminForm

    def has_add_permission(self, request, obj):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class ZaakTypeResultaattypeConfigInline(admin.StackedInline):
    model = ZaakTypeResultaatTypeConfig
    classes = ["collapse"]
    fields = [
        "found_in_api",
        "omschrijving",
        "resultaattype_url",
        "zaaktype_uuids",
        "esuite_compat_naam",
        "description",
    ]
    readonly_fields = [
        "found_in_api",
        "omschrijving",
        "resultaattype_url",
        "esuite_compat_naam",
        "zaaktype_uuids",
    ]
    ordering = (
        "zaaktype_uuids",
        "omschrijving",
    )

    def has_add_permission(self, request, obj):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    @admin.display(description=_("Externe naam (eSuite)"))
    def esuite_compat_naam(self, instance) -> str:
        if not settings.ZGW_ADMIN_SHOW_ESUITE_COMPAT_NAAM:
            return _("Niet van toepassing")

        try:
            result_type = ZGWService().fetch_single_resultaat_type_for_service(
                instance.resultaattype_url,
                instance.zaaktype_config.catalogus.service,
            )
        except Exception:
            logger.exception("Error fetching resultaattype for zaaktype_config admin.")
            return ""
        return getattr(result_type, "esuite_compat_naam", "")


def _count_per_zaaktype_config(queryset: QuerySet) -> Coalesce:
    return Coalesce(
        Subquery(
            queryset.filter(zaaktype_config=OuterRef("pk"))
            .order_by()
            .values("zaaktype_config")
            .annotate(count=Count("pk"))
            .values("count"),
            output_field=IntegerField(),
        ),
        0,
    )


@admin.register(ZaakTypeConfig)
class ZaakTypeConfigAdmin(ZGWImportExportMixin, admin.ModelAdmin):
    change_list_template = "admin/zaaktypeconfig_change_list.html"
    zgw_import_redirect_url_name = "admin:openzaak_zaaktypeconfig_changelist"
    zgw_import_path = "import-zaaktype-dump/"
    zgw_import_name = "upload_zaaktype_import_file"
    inlines = [
        ZaakTypeInformatieObjectTypeConfigInline,
        ZaakTypeStatusTypeConfigInline,
        ZaakTypeResultaattypeConfigInline,
    ]
    actions = [
        "mark_as_notify_status_changes",
        "mark_as_not_notify_status_changes",
        "export_zaaktype_configs",
    ]
    fields = [
        "found_in_api",
        "urls",
        "catalogus",
        "identificatie",
        "omschrijving",
        "contact_form_enabled",
        "contact_subject_code",
        "notify_status_changes",
        "document_upload_enabled",
        "external_document_upload_url",
        "description",
        "relevante_zaakperiode",
        "zaken_visible_from",
    ]
    readonly_fields = [
        "found_in_api",
        "urls",
        "catalogus",
        "identificatie",
        "omschrijving",
        "num_infotypes",
        "num_statustypes",
        "num_resulttypes",
    ]
    list_display = [
        "identificatie",
        "omschrijving",
        "catalogus",
        "notify_status_changes",
        "has_doc_notify",
        "contact_form_enabled",
        "contact_subject_code",
        "document_upload_enabled",
        "num_infotypes",
        "num_statustypes",
        "num_resulttypes",
        "found_in_api",
    ]
    list_display_links = [
        "identificatie",
        "omschrijving",
    ]
    list_filter = [
        "notify_status_changes",
        HasDocNotifyListFilter,
        CatalogUsedListFilter,
        "found_in_api",
    ]
    search_fields = [
        "identificatie",
        "omschrijving",
        "catalogus__domein",
        "catalogus__rsin",
        "contact_subject_code",
    ]
    # Searched through per-model subqueries in get_search_results (see #3227)
    related_search_fields = [
        (ZaakTypeStatusTypeConfig, ["statustype_url", "omschrijving"]),
        (ZaakTypeResultaatTypeConfig, ["resultaattype_url", "omschrijving"]),
        (
            ZaakTypeInformatieObjectTypeConfig,
            ["informatieobjecttype_url", "omschrijving"],
        ),
    ]
    ordering = ("identificatie", "catalogus__domein")

    @admin.action(description=_("Export to file"))
    def export_zaaktype_configs(self, request, queryset):
        export = ZGWConfigExport.from_zaaktype_configs(queryset)
        response = StreamingHttpResponse(
            export.as_jsonl_iter(),
            content_type="application/json",
        )
        response["Content-Disposition"] = (
            'attachment; filename="zgw-zaaktype-export.json"'
        )
        return response

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def get_queryset(self, request):
        # Subqueries rather than joins: joining several multi-valued relations
        # multiplies rows per zaaktype (and inflates the counts).
        return (
            super()
            .get_queryset(request)
            .annotate(
                num_infotypes=_count_per_zaaktype_config(
                    ZaakTypeInformatieObjectTypeConfig.objects.all()
                ),
                num_statustypes=_count_per_zaaktype_config(
                    ZaakTypeStatusTypeConfig.objects.all()
                ),
                num_resulttypes=_count_per_zaaktype_config(
                    ZaakTypeResultaatTypeConfig.objects.all()
                ),
                has_doc_notify=Exists(
                    ZaakTypeInformatieObjectTypeConfig.objects.filter(
                        zaaktype_config=OuterRef("pk"),
                        document_notification_enabled=True,
                    )
                ),
            )
        )

    def get_search_results(self, request, queryset, search_term):
        # Like Django's search, but related fields are matched in subqueries
        # instead of joins (see get_queryset). Every term must match some field.
        if not search_term:
            return queryset, False

        search_fields = self.get_search_fields(request)
        term_queries = []
        for bit in smart_split(search_term):
            if bit.startswith(('"', "'")) and bit[0] == bit[-1]:
                bit = unescape_string_literal(bit)
            term_query = Q.create(
                [(f"{field}__icontains", bit) for field in search_fields],
                connector=Q.OR,
            )
            for model, fields in self.related_search_fields:
                matching = model.objects.filter(
                    Q.create(
                        [(f"{field}__icontains", bit) for field in fields],
                        connector=Q.OR,
                    )
                )
                term_query |= Q(pk__in=matching.values("zaaktype_config"))
            term_queries.append(term_query)

        return queryset.filter(*term_queries), False

    def num_infotypes(self, obj=None):
        if not obj or not obj.pk:
            return "-"
        else:
            return getattr(obj, "num_infotypes", 0)

    num_infotypes.admin_order_field = "num_infotypes"

    def num_statustypes(self, obj=None):
        if not obj or not obj.pk:
            return "-"
        else:
            return getattr(obj, "num_statustypes", 0)

    num_statustypes.admin_order_field = "num_statustypes"

    def num_resulttypes(self, obj=None):
        if not obj or not obj.pk:
            return "-"
        else:
            return getattr(obj, "num_resulttypes", 0)

    num_resulttypes.admin_order_field = "num_resulttypes"

    def has_doc_notify(self, obj=None):
        if not obj or not obj.pk:
            return False
        else:
            return getattr(obj, "has_doc_notify", False)

    has_doc_notify.boolean = True
    has_doc_notify.admin_order_field = "has_doc_notify"

    @admin.action(description="Set selected Zaaktypes to notify on status changes")
    def mark_as_notify_status_changes(self, request, qs):
        count = qs.update(notify_status_changes=True)
        self.message_user(
            request,
            ngettext(
                "%d zaaktype was successfully set to notify on status changes.",
                "%d zaaktypes were successfully set to notify on status changes.",
                count,
            )
            % count,
            level=messages.SUCCESS,
        )

    @admin.action(description="Set selected Zaaktypes to not notify on status changes")
    def mark_as_not_notify_status_changes(self, request, qs):
        count = qs.update(notify_status_changes=False)
        self.message_user(
            request,
            ngettext(
                "%d zaaktype was successfully set to not notify on status changes.",
                "%d zaaktypes were successfully set to not notify on status changes.",
                count,
            )
            % count,
            level=messages.SUCCESS,
        )


@admin.register(UserCaseStatusNotification)
class UserCaseStatusNotificationAdmin(admin.ModelAdmin):
    raw_id_fields = ["user"]
    search_fields = [
        "user__first_name",
        "user__last_name",
        "user__email",
        "user__id",
        "case_uuid",
        "status_uuid",
    ]
    list_display = [
        "user",
        "case_uuid",
        "status_uuid",
        "created_on",
        "is_sent",
    ]
    list_filter = [
        "is_sent",
    ]

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(UserCaseInfoObjectNotification)
class UserCaseInfoObjectNotificationAdmin(admin.ModelAdmin):
    raw_id_fields = ["user"]
    search_fields = [
        "user__first_name",
        "user__last_name",
        "user__email",
        "user__id",
        "case_uuid",
        "zaak_info_object_uuid",
    ]
    list_display = [
        "user",
        "case_uuid",
        "zaak_info_object_uuid",
        "created_on",
        "is_sent",
    ]
    list_filter = [
        "is_sent",
    ]

    def has_change_permission(self, request, obj=None):
        return False
