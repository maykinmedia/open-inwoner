from django import forms
from django.core.files.uploadedfile import UploadedFile
from django.utils.translation import gettext_lazy as _

from open_inwoner.utils.forms import LimitedUploadFileField
from open_inwoner.utils.validators import NoVirusValidator

# Placeholder until it is known where the onderwerpen come from.
SUBJECTS = [
    "Status van mijn zaak",
    "Vraag over een document",
    "Aanvullende informatie",
    "Overig",
]
MAX_TEXT_LENGTH = 250
MAX_FILE_SIZE_MB = 50
ALLOWED_MIME_TYPES = ["application/pdf", "image/png", "image/gif", "image/jpeg"]


class GesprekReplyForm(forms.Form):
    text = forms.CharField(
        label=_("Schrijf uw bericht"),
        max_length=MAX_TEXT_LENGTH,
        widget=forms.Textarea,
        help_text=_("U kunt maximaal %(max)d karakters typen")
        % {"max": MAX_TEXT_LENGTH},
    )
    # Named `file`: the FileInput component posts its input under that name.
    file = LimitedUploadFileField(
        label=_("Document toevoegen (optioneel)"),
        required=False,
        max_upload_size=MAX_FILE_SIZE_MB * 1024**2,
        allowed_mime_types=ALLOWED_MIME_TYPES,
        help_text=_("Upload pdf, png, gif of jpg bestanden van maximaal %(max)d MB.")
        % {"max": MAX_FILE_SIZE_MB},
    )

    def clean_file(self) -> UploadedFile | None:
        if file := self.cleaned_data.get("file"):
            NoVirusValidator()(file)
        return file

    @property
    def files_to_upload(self) -> list[UploadedFile]:
        return [self.cleaned_data["file"]] if self.cleaned_data.get("file") else []


class GelezenForm(forms.Form):
    """The bijdrage of a gesprek to mark as read."""

    bijdrage = forms.UUIDField()


class GesprekStartForm(GesprekReplyForm):
    subject = forms.ChoiceField(
        label=_("Onderwerp"),
        choices=[("", "")] + [(subject, subject) for subject in SUBJECTS],
    )
    field_order = ["subject", "text", "file"]

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["text"].label = _("Vraag of opmerking")

    @property
    def subject_options(self):
        return [
            {"value": value, "label": str(label)}
            for value, label in self.fields["subject"].choices
        ]
