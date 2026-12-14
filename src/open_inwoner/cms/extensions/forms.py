from django import forms
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from cms.admin.forms import ChangePageForm

from open_inwoner.cms.navigation.conditions import USER_CONDITIONS
from open_inwoner.cms.navigation.manifest import section_choices, user_conditions_for

from .models import CommonExtension, PagePlacement

# fields of the page content's placement, saved per language and version
PLACEMENT_FIELDS = ("in_account_menu", "footer_column", "in_sitemap")
# fields of the page's common extension, saved for the page as a whole
PAGE_OPTION_FIELDS = (
    "section",
    "access_level",
    "user_specific_visibility_condition",
    "menu_icon",
    "menu_indicator",
)


def _model_field(model, name, **kwargs):
    return model._meta.get_field(name).formfield(**kwargs)


def condition_label(page) -> str | None:
    """
    The label of the 'Alleen tonen als ...' setting of `page`, naming the user
    condition of its app or section; None if they have none.
    """
    page_options = CommonExtension.objects.filter(extended_object=page).first()
    section = page_options.section if page_options else None
    names = user_conditions_for(page.application_urls, section)
    if not names:
        return None
    return _("Alleen tonen als {condition}").format(
        condition=_(" en ").join(str(USER_CONDITIONS[n].label) for n in names)
    )


class PageSettingsForm(ChangePageForm):
    """
    The CMS's "Page settings", with where the page is listed and its common
    extension (access level and menu icon), so editors find all of a page's
    settings in one place.
    """

    in_navigation = forms.BooleanField(
        label=_("Hoofdmenu"),
        required=False,
        help_text=_("Toon deze pagina in het hoofdmenu"),
    )
    in_account_menu = _model_field(PagePlacement, "in_account_menu")
    footer_column = _model_field(PagePlacement, "footer_column")
    in_sitemap = _model_field(PagePlacement, "in_sitemap")
    access_level = _model_field(CommonExtension, "access_level")
    user_specific_visibility_condition = _model_field(
        CommonExtension, "user_specific_visibility_condition"
    )
    menu_icon = _model_field(CommonExtension, "menu_icon")
    menu_indicator = _model_field(CommonExtension, "menu_indicator")
    # choices set per form: the sections are known once the apphooks are loaded
    section = forms.ChoiceField(
        label=CommonExtension._meta.get_field("section").verbose_name,
        help_text=CommonExtension._meta.get_field("section").help_text,
        required=False,
    )

    fieldsets = (
        *ChangePageForm.fieldsets,
        (
            _("Tonen in"),
            {"fields": ("in_navigation", *PLACEMENT_FIELDS)},
        ),
        (
            _("Toegang en menu"),
            {
                "fields": PAGE_OPTION_FIELDS,
                "description": _(
                    "Deze instellingen gelden voor de pagina in alle talen en "
                    "versies, en gaan direct in bij opslaan, ook voor de "
                    "gepubliceerde versie."
                ),
            },
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["in_navigation"].initial = self.instance.in_navigation
        self.fields["section"].choices = [("", "---------"), *section_choices()]

        placement = PagePlacement.objects.filter(extended_object=self.instance).first()
        page_options = CommonExtension.objects.filter(
            extended_object=self.instance.page
        ).first()
        for names, obj in (
            (PLACEMENT_FIELDS, placement),
            (PAGE_OPTION_FIELDS, page_options),
        ):
            if obj is not None:
                for name in names:
                    self.fields[name].initial = getattr(obj, name)

        self._set_up_condition()

        self.fields["menu_icon"].help_text = format_html(
            '{} <a href="{}" target="_blank">{}</a>',
            self.fields["menu_icon"].help_text,
            reverse("admin:cms_extensions_menu_icons"),
            _("click here to view all available icons"),
        )

    def _set_up_condition(self):
        """
        Name the user condition of the page's app or section in the label, or
        hide the field when they have none (the CMS takes the fieldsets from the
        form class, so it stays in the form).
        """
        field = self.fields["user_specific_visibility_condition"]
        if label := condition_label(self.instance.page):
            field.label = label
        else:
            field.widget = forms.HiddenInput()

    def clean_section(self):
        section = self.cleaned_data["section"]
        if section and self.instance.page.application_urls:
            raise forms.ValidationError(
                _(
                    "Een pagina met een applicatie kan niet voor een onderdeel "
                    "staan: kies een gewone pagina."
                )
            )
        if section and self.instance.page.is_home:
            # it would lead away from the homepage
            raise forms.ValidationError(
                _(
                    "De homepage kan niet voor een onderdeel staan: kies een "
                    "andere pagina."
                )
            )
        return section

    def save(self, commit=True):
        # not fields of the page content: the CMS's save would set them on it
        placement = {name: self.cleaned_data.pop(name) for name in PLACEMENT_FIELDS}
        page_options = {
            name: self.cleaned_data.pop(name) for name in PAGE_OPTION_FIELDS
        }

        page_content = super().save(commit=commit)

        PagePlacement.objects.update_or_create(
            extended_object=page_content, defaults=placement
        )
        extension, _created = CommonExtension.objects.get_or_create(
            extended_object=page_content.page
        )
        for name, value in page_options.items():
            setattr(extension, name, value)
        # also keeps the deprecated flags in step with the access level
        extension.save()

        return page_content
