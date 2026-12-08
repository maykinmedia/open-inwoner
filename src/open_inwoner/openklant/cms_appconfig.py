from django.utils.translation import gettext_lazy as _

from aldryn_apphooks_config.models import AppHookConfig
from django_prosemirror.fields import ProsemirrorModelField
from django_prosemirror.schema import MarkType, NodeType

DESCRIPTION_NODE_TYPES = [NodeType.HARD_BREAK, NodeType.PARAGRAPH]
DESCRIPTION_MARK_TYPES = [
    MarkType.STRONG,
    MarkType.ITALIC,
    MarkType.UNDERLINE,
    MarkType.LINK,
]


class ContactFormAppConfig(AppHookConfig):
    description_authenticated_user = ProsemirrorModelField(
        _("Description authenticated users"),
        allowed_node_types=DESCRIPTION_NODE_TYPES,
        allowed_mark_types=DESCRIPTION_MARK_TYPES,
        null=True,
        blank=True,
        help_text=_("Description of the contact form for authenticated users"),
    )
    description_anonymous_user = ProsemirrorModelField(
        _("Description anonymous users"),
        allowed_node_types=DESCRIPTION_NODE_TYPES,
        allowed_mark_types=DESCRIPTION_MARK_TYPES,
        null=True,
        blank=True,
        help_text=_(
            "Description of the contact form for anonymous/non-authenticated users"
        ),
    )

    class Meta(AppHookConfig.Meta):
        verbose_name = _("Contact form apphook configuration")
        verbose_name_plural = _("Contact form apphook configurations")

    def get_description(self, user) -> dict | None:
        """Return the description shown to `user` (authenticated or anonymous)."""
        if user.is_authenticated:
            return self.description_authenticated_user
        return self.description_anonymous_user
