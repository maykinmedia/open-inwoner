from django import forms
from django.conf import settings
from django.contrib.admin.widgets import FilteredSelectMultiple
from django.contrib.auth import authenticate
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.models import Group
from django.core.cache import caches
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.template import loader
from django.utils.translation import gettext_lazy as _

import structlog
from django_registration.forms import RegistrationForm

from open_inwoner.cms.utils.page_display import (
    case_page_is_published,
    collaborate_page_is_published,
    inbox_page_is_published,
)
from open_inwoner.configurations.models import SiteConfiguration
from open_inwoner.pdc.models.category import Category
from open_inwoner.utils.forms import (
    ErrorMessageMixin,
    LimitedUploadFileField,
    PrivateFileWidget,
)
from open_inwoner.utils.validators import CharFieldValidator, DutchPhoneNumberValidator

from .choices import (
    ContactTypeChoices,
    EmptyContactTypeChoices,
    EmptyStatusChoices,
    LoginTypeChoices,
)
from .emails import email_key
from .models import Action, DigitalAddress, Document, Invite, Message, User

logger = structlog.stdlib.get_logger(__name__)


class VerifyTokenForm(forms.Form):
    token = forms.CharField(
        label=_("Code"), max_length=6, widget=forms.TextInput(attrs={"autofocus": True})
    )

    def __init__(self, user=None, request=None, **kwargs):
        self.user_cache = user
        self.request = request

        super().__init__(**kwargs)

    def clean_token(self):
        token = self.cleaned_data.get("token")

        if token:
            user = authenticate(request=self.request, user=self.user_cache, token=token)
            if not user or user != self.user_cache:
                raise forms.ValidationError(
                    _("De opgegeven code is ongeldig of is verlopen.")
                )

        return token

    def clean(self):
        cleaned_data = super().clean()

        if not self.user_cache.is_active:
            raise forms.ValidationError(_("This account is inactive."))

        return cleaned_data


class PhoneNumberForm(forms.Form):
    phonenumber_1 = forms.CharField(
        label=_("Mobiele telefoonnummer"),
        max_length=16,
        help_text=_(
            "Vermeld bij niet-nederlandse telefoonnummers de landcode (bijvoorbeeld: +32 1234567890)"
        ),
        validators=[DutchPhoneNumberValidator()],
    )
    phonenumber_2 = forms.CharField(
        label=_("Mobiele telefoonnummer bevestigen"),
        max_length=16,
        validators=[DutchPhoneNumberValidator()],
    )

    def clean(self):
        cleaned_data = super().clean()

        if cleaned_data.get("phonenumber_1", "") != cleaned_data.get(
            "phonenumber_2", ""
        ):
            raise forms.ValidationError(_("De telefoonnummers komen niet overeen."))

        return cleaned_data


class CustomRegistrationForm(RegistrationForm):
    first_name = forms.CharField(
        label=_("First name"),
        max_length=255,
        required=True,
        validators=[CharFieldValidator()],
    )
    infix = forms.CharField(
        label=_("Infix"),
        max_length=64,
        required=False,
        validators=[CharFieldValidator()],
    )
    last_name = forms.CharField(
        label=_("Last name"),
        max_length=255,
        required=True,
        validators=[CharFieldValidator()],
    )
    invite = forms.ModelChoiceField(
        queryset=Invite.objects.all(),
        to_field_name="key",
        widget=forms.HiddenInput(),
        required=False,
    )

    class Meta:
        model = User
        fields = (
            "email",
            "first_name",
            "infix",
            "last_name",
            "phonenumber",
            "password1",
            "password2",
            "invite",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        config = SiteConfiguration.get_solo()
        if not config.login_2fa_sms:
            del self.fields["phonenumber"]
        else:
            self.fields["phonenumber"].required = True

    def save(self, commit=True):
        user = super().save(commit=commit)
        # A plain ModelForm.save() only writes the flat User fields, but the
        # profile page and OpenKlant sync read from the DigitalAddress rows, so
        # create the standard ones (mirrors NecessaryUserForm.save()).
        # Placeholder emails are skipped, so they are never pushed to OpenKlant.
        if commit:
            if user.has_usable_email:
                user.update_email(user.email)
            if user.phonenumber:
                user.update_phonenumber(user.phonenumber)
        return user


class BaseUserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            "image",
            "cropping",
        )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if user.contact_type != ContactTypeChoices.begeleider:
            del self.fields["image"]
            del self.fields["cropping"]

        if "first_name" in self.fields:
            self.fields["first_name"].validators.append(CharFieldValidator())


class UserForm(ErrorMessageMixin, BaseUserForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = kwargs.pop("user")
        for field_name in ("infix", "last_name"):
            self.fields[field_name].validators.append(CharFieldValidator())

    class Meta:
        model = User
        fields = (
            "first_name",
            "infix",
            "last_name",
            "street",
            "housenumber",
            "postcode",
            "city",
            "image",
            "cropping",
        )


class BrpUserForm(BaseUserForm):
    pass


class DigitalAddressForm(forms.ModelForm):
    class Meta:
        model = DigitalAddress
        fields = ("value", "is_standard_for_type")
        labels = {"is_standard_for_type": _("Primair")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["value"].required = False
        self.fields["is_standard_for_type"].required = False


class EmailDigitalAddressForm(DigitalAddressForm):
    class Meta(DigitalAddressForm.Meta):
        labels = {"value": _("E-mailadres")}
        widgets = {"value": forms.EmailInput()}

    def clean_value(self):
        value = self.cleaned_data.get("value")
        if value:
            validate_email(value)
        return value


class PhoneDigitalAddressForm(DigitalAddressForm):
    class Meta(DigitalAddressForm.Meta):
        labels = {"value": _("Telefoonnummer")}
        widgets = {"value": forms.TextInput(attrs={"type": "tel"})}

    def clean_value(self):
        value = self.cleaned_data.get("value")
        if value:
            DutchPhoneNumberValidator()(value)
        return value


class BaseDigitalAddressFormSet(BaseInlineFormSet):
    """
    Inline formset for a single DigitalAddress type (email or phone).

    Validates:
    - No duplicate values within the formset (case-insensitive).
    - Exactly one active entry is marked is_standard_for_type when any entries exist.
    - Any checks of the new or changed addresses implemented by subclasses in
      ``clean_addresses``.
    """

    def clean_addresses(
        self, forms_and_values: list[tuple[forms.BaseForm, str]]
    ) -> None:
        """Hook for subclasses to validate the new or changed addresses."""

    def clean(self):
        super().clean()
        if any(self.errors):
            return

        seen_values = set()
        standard_count = 0
        active_count = 0
        to_check = []

        for form in self.forms:
            if self._should_delete_form(form):
                continue
            value = form.cleaned_data.get("value", "")
            if not value:
                continue
            active_count += 1
            if value.lower() in seen_values:
                raise forms.ValidationError(_("Duplicate addresses are not allowed."))
            seen_values.add(value.lower())
            if form.cleaned_data.get("is_standard_for_type"):
                standard_count += 1
            # Unchanged addresses are skipped, so that a pre-existing conflict
            # in the data doesn't block the user from saving unrelated changes.
            # An existing address that is newly marked as primary does count
            # as a change: it is about to be written to the user's flat field
            # (for email: the address the user logs in with).
            made_standard = (
                form.cleaned_data.get("is_standard_for_type")
                and "is_standard_for_type" in form.changed_data
            )
            if (
                form.instance.pk is None
                or "value" in form.changed_data
                or made_standard
            ):
                to_check.append((form, value))

        self.clean_addresses(to_check)

        if active_count > 0 and standard_count == 0:
            raise forms.ValidationError(
                _("At least one address must be marked as primary.")
            )
        if standard_count > 1:
            raise forms.ValidationError(_("Only one address can be marked as primary."))


_da_formset_kwargs = dict(
    formset=BaseDigitalAddressFormSet,
    fields=("value", "is_standard_for_type"),
    extra=0,
    min_num=1,
    can_delete=True,
    can_delete_extra=False,
)


class BaseEmailDigitalAddressFormSet(BaseDigitalAddressFormSet):
    def clean_addresses(
        self, forms_and_values: list[tuple[forms.BaseForm, str]]
    ) -> None:
        taken = self.instance.emails_taken_by_other_users(
            value for _form, value in forms_and_values
        )
        for form, value in forms_and_values:
            if email_key(value) in taken:
                form.add_error("value", _("This email is already taken."))


EmailDigitalAddressFormSet = inlineformset_factory(
    User,
    DigitalAddress,
    form=EmailDigitalAddressForm,
    **{**_da_formset_kwargs, "formset": BaseEmailDigitalAddressFormSet},
)

PhoneDigitalAddressFormSet = inlineformset_factory(
    User, DigitalAddress, form=PhoneDigitalAddressForm, **_da_formset_kwargs
)


class NecessaryUserForm(ErrorMessageMixin, forms.ModelForm):
    invite = forms.ModelChoiceField(
        queryset=Invite.objects.all(),
        to_field_name="key",
        widget=forms.HiddenInput(),
        required=False,
    )

    class Meta:
        model = User
        fields = (
            "first_name",
            "infix",
            "last_name",
            "email",
            "invite",
            "cases_notifications",
            "messages_notifications",
            "plans_notifications",
            "case_notification_channel",
        )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)

        config = SiteConfiguration.get_solo()

        self.fields["first_name"].required = True
        self.fields["infix"].required = False
        self.fields["last_name"].required = True

        # notifications
        if (
            not config.notifications_cases_enabled
            or not config.enable_notification_channel_choice
        ):
            del self.fields["case_notification_channel"]

        if (
            user.login_type
            not in [
                LoginTypeChoices.digid,
                LoginTypeChoices.eherkenning,
                LoginTypeChoices.eidas_person_bsn,
            ]
            or not config.notifications_cases_enabled
            or not case_page_is_published()
        ):
            del self.fields["cases_notifications"]
        if not config.notifications_messages_enabled or not inbox_page_is_published():
            del self.fields["messages_notifications"]
        if (
            not config.notifications_plans_enabled
            or not collaborate_page_is_published()
        ):
            del self.fields["plans_notifications"]

        if user.is_bsn_user_with_brp:
            self.fields["first_name"].disabled = True
            self.fields["infix"].disabled = True
            self.fields["last_name"].disabled = True

            # this is for the rare case of retrieving partial data from haalcentraal
            if not user.first_name:
                del self.fields["first_name"]
            if not user.last_name:
                del self.fields["last_name"]
            if not user.infix:
                del self.fields["infix"]
        elif user.login_type == LoginTypeChoices.eherkenning:
            for field_name in ["first_name", "infix", "last_name"]:
                del self.fields[field_name]
        else:
            for field_name in ("first_name", "infix", "last_name"):
                self.fields[field_name].validators.append(CharFieldValidator())

    def save(self, commit=True):
        user = super().save(commit=commit)
        # A plain ModelForm.save() only writes User.email, but the profile page
        # and OpenKlant sync read from the DigitalAddress rows. Route the email
        # through update_email so the standard email DigitalAddress is created
        # and kept in sync (mirrors the profile edit flow).
        if commit and user.email:
            user.update_email(user.email)
        return user


class GroupAdminForm(forms.ModelForm):
    """
    Add the ability to add/remove 'managed_categories' to the GroupAdmin.
    """

    managed_categories = forms.ModelMultipleChoiceField(
        label=_("Restricted PDC categories"),
        queryset=Category.objects.all(),
        required=False,
        widget=FilteredSelectMultiple(verbose_name=_("Category"), is_stacked=False),
    )

    class Meta:
        model = Group
        fields = ("name", "permissions")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance and self.instance.pk:
            self.fields[
                "managed_categories"
            ].initial = self.instance.managed_categories.all()

    def _save_m2m(self):
        super()._save_m2m()
        self.instance.managed_categories.set(self.cleaned_data["managed_categories"])


class CustomPasswordResetForm(PasswordResetForm):
    def get_users(self, email):
        users = super().get_users(email)
        # filter regular email login users
        return [u for u in users if u.login_type == LoginTypeChoices.default]

    def send_mail(
        self,
        subject_template_name,
        email_template_name,
        context,
        from_email,
        to_email,
        html_email_template_name=None,
    ):
        """
        Send a django.core.mail.EmailMultiAlternatives to `to_email`.

        Note: the context has the user specific information / tokens etc
        """
        subject = loader.render_to_string(subject_template_name, context)
        # Email subject *must not* contain newlines
        subject = "".join(subject.splitlines())
        body = loader.render_to_string(email_template_name, context)

        email_message = EmailMultiAlternatives(
            subject,
            body,
            from_email,
            [to_email],
            headers={"X-Mail-Queue-Priority": "now"},
        )
        if html_email_template_name is not None:
            html_email = loader.render_to_string(html_email_template_name, context)
            email_message.attach_alternative(html_email, "text/html")

        email_message.send()


class CategoriesForm(forms.ModelForm):
    selected_categories = forms.ModelMultipleChoiceField(
        queryset=Category.objects.published(),
        widget=forms.widgets.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = User
        fields = ("selected_categories",)


class UserNotificationsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            "cases_notifications",
            "messages_notifications",
            "plans_notifications",
            "case_notification_channel",
        )

    def __init__(self, user, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)

        siteconfig = SiteConfiguration.get_solo()
        self.any_notifications_enabled = siteconfig.any_notifications_enabled

        if (
            not siteconfig.notifications_cases_enabled
            or not siteconfig.enable_notification_channel_choice
        ):
            del self.fields["case_notification_channel"]

        if (
            not siteconfig.notifications_cases_enabled
            or not case_page_is_published()
            or user.login_type
            not in [LoginTypeChoices.digid, LoginTypeChoices.eherkenning]
        ):
            del self.fields["cases_notifications"]

        if (
            not siteconfig.notifications_messages_enabled
            or not inbox_page_is_published()
        ):
            del self.fields["messages_notifications"]

        if (
            not siteconfig.notifications_plans_enabled
            or not collaborate_page_is_published()
        ):
            del self.fields["plans_notifications"]


class ContactFilterForm(forms.Form):
    type = forms.ChoiceField(
        label=_("Type contact"), choices=EmptyContactTypeChoices.choices, required=False
    )


class ContactCreateForm(forms.Form):
    first_name = forms.CharField(
        label=_("First name"), max_length=255, validators=[CharFieldValidator()]
    )
    last_name = forms.CharField(
        label=_("Last name"), max_length=255, validators=[CharFieldValidator()]
    )
    email = forms.EmailField(label=_("Email"))

    # Placeholder field that will be constructed in the clean() method below based on
    # the other form inputs
    added_contacts = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(),
        widget=forms.HiddenInput(),
        required=False,
    )

    # minimum time (in seconds) between two contact requests of the same user
    throttle_period = 60

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        """
        Note cleaning and lookup is a bit convoluted as we have to deal with non-unique emails:
         - adding multiple contacts at same time
         - users adding their own email, to add their other account as contact

        But we still want to provide some error feedback
        """
        cleaned_data = super().clean()

        if self.errors:
            return cleaned_data

        email = cleaned_data.get("email")
        # use sets for simplicity, and use .only("id")
        existing_users = set(User.objects.filter(email__iexact=email))
        user_contacts = set(self.user.user_contacts.all().only("id"))
        contacts_for_approval = set(self.user.contacts_for_approval.all().only("id"))

        # check if this was our own email and if we just found ourselves
        if self.user in existing_users:
            existing_users.remove(self.user)
            if not existing_users:
                raise ValidationError(_("You cannot add yourself as a contact."))

        if not existing_users:
            raise ValidationError(
                _(
                    "Only registered users can be added as a contact. Ask your "
                    "contact to create an account using the e-mail you provided."
                )
            )

        inactive_users: set[User] = set()
        already_added_users: set[User] = set()
        added_contacts: set[User] = set()

        # check if these users are valid and not already added
        for contact_user in existing_users:
            if not contact_user.is_active:
                inactive_users.add(contact_user)
            elif contact_user in user_contacts or contact_user in contacts_for_approval:
                already_added_users.add(contact_user)
            else:
                # User is a valid candidate to be a contact
                added_contacts.add(contact_user)

        if inactive_users:
            logger.warning(
                "User attempted to add inactive users as contacts",
                inactive_users=inactive_users,
            )

        if already_added_users:
            logger.warning(
                "User attempted to add contacts that are already added",
                already_added_users=already_added_users,
            )

        if not added_contacts:
            if already_added_users:
                raise ValidationError(
                    _(
                        "Het ingevoerde e-mailadres komt al voor in uw contactpersonen. Pas de gegevens aan en probeer het opnieuw."
                    )
                )
            elif inactive_users:
                raise ValidationError(
                    _("The user cannot be added, their account has been deleted.")
                )

        if self.is_throttled():
            raise ValidationError(
                _("You've made too many requests. Please try again later.")
            )

        cleaned_data["added_contacts"] = added_contacts
        return cleaned_data

    def is_throttled(self) -> bool:
        """
        If the cache is unavailable, the request is allowed: with
        IGNORE_EXCEPTIONS=True, django-redis returns None instead of
        raising, so only an explicit False counts as throttled.
        """
        cache = caches["notification_throttle"]
        key = f"contact_request_{self.user.pk}"
        return cache.add(key, True, timeout=self.throttle_period) is False


class UserField(forms.ModelChoiceField):
    user = None

    def label_from_instance(self, obj: User) -> str:
        return obj.get_full_name()

    def has_changed(self, initial, data):
        # consider 'user' as empty value
        if initial == self.user.id and not data:
            return False

        if data == self.user.id and not initial:
            return False

        return super().has_changed(initial, data)


class ActionForm(forms.ModelForm):
    is_for = UserField(
        label=_("Action for"),
        queryset=User.objects.all(),
        empty_label=_("Myself"),
        required=False,
    )
    file = LimitedUploadFileField(
        label=_("Add a file"),
        required=False,
        widget=PrivateFileWidget(url_name="profile:action_download"),
    )
    # Disable has file state inside this form.
    file.widget.is_initial = lambda _: False

    class Meta:
        model = Action
        fields = (
            "name",
            "description",
            "status",
            "end_date",
            "is_for",
            "file",
        )

    def __init__(self, user, plan=None, *args, **kwargs):
        self.user = user
        self.plan = plan
        super().__init__(*args, **kwargs)

        if plan:
            # action can be assigned to somebody in the plan
            self.fields["is_for"].queryset = plan.get_other_users(user=user)
        else:
            # otherwise it's always assigned to the user
            # options are not limited to None for old actions support
            self.fields["is_for"].disabled = True

        self.fields["is_for"].user = user

    def clean_end_date(self):
        data = self.cleaned_data["end_date"]
        if data and self.plan and data > self.plan.end_date:
            self.add_error(
                "end_date", _("The action can not end after the plan end date")
            )
        return data

    def save(self, user, commit=True):
        if not self.instance.pk:
            self.instance.created_by = user
        if not self.instance.is_for:
            self.instance.is_for = user
        if self.plan:
            self.instance.plan = self.plan
        return super().save(commit=commit)


class MessageFileInputWidget(forms.ClearableFileInput):
    template_name = "utils/widgets/message_file_input.html"
    user = None  # set by InboxForm.__init__ to enforce ownership

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)

        context["widget"].update(
            {
                "init_name": name + "-init",
                "init_id": name + "-init-id",
            }
        )
        return context

    def value_from_datadict(self, data, files, name):
        upload = super().value_from_datadict(data, files, name)

        if upload:
            return upload

        # check if there is initial file
        init_value = forms.TextInput().value_from_datadict(data, files, name + "-init")
        if init_value and self.user is not None:
            document = Document.objects.filter(uuid=init_value, owner=self.user).first()
            if document:
                return document.file

        return False


class InboxForm(forms.ModelForm):
    receiver = forms.ModelChoiceField(
        label=_("Contactpersoon"),
        queryset=User.objects.none(),
        to_field_name="uuid",
        widget=forms.HiddenInput(
            attrs={"placeholder": _("Voer de naam in van uw contactpersoon")}
        ),
    )
    content = forms.CharField(
        label="",
        required=False,
        widget=forms.Textarea(attrs={"placeholder": _("Schrijf een bericht...")}),
    )
    file = LimitedUploadFileField(
        required=False,
        label="",
        widget=MessageFileInputWidget(
            attrs={"accept": ",".join(settings.UPLOAD_FILE_TYPES)}
        ),
    )

    class Meta:
        model = Message
        fields = ("receiver", "content", "file")

    def __init__(self, user, **kwargs):
        self.user = user
        self.config = SiteConfiguration.get_solo()

        super().__init__(**kwargs)

        contact_users = self.user.get_active_contacts()
        choices = [[str(u.uuid), u.get_full_name()] for u in contact_users]
        self.fields["receiver"].choices = choices
        self.fields["receiver"].queryset = contact_users

        if not self.config.allow_messages_file_sharing:
            del self.fields["file"]
        else:
            self.fields["file"].widget.user = user

    def clean(self):
        cleaned_data = super().clean()

        content = cleaned_data.get("content")
        file = cleaned_data.get("file")

        if self.config.allow_messages_file_sharing:
            if not content and not file:
                self.add_error(
                    "content", _("Either message content or file should be filled in")
                )
        else:
            if not content:
                self.add_error("content", _("Content should be filled in"))

        return cleaned_data

    def save(self, commit=True):
        self.instance.sender = self.user

        return super().save(commit)


class InviteForm(forms.ModelForm):
    accepted = forms.CharField(initial=True, widget=forms.HiddenInput())

    class Meta:
        model = Invite
        fields = ("accepted",)


class ActionListForm(forms.ModelForm):
    is_for = forms.ModelChoiceField(
        queryset=User.objects.all(), required=False, empty_label="Door"
    )
    end_date = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"placeholder": _("Deadline")})
    )
    status = forms.ChoiceField(choices=EmptyStatusChoices.choices, required=False)

    class Meta:
        model = Action
        fields = ("status", "end_date", "is_for")

    def __init__(self, users, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["is_for"].queryset = User.objects.filter(pk__in=users)
