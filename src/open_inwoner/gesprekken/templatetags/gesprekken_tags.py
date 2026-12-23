from django import template
from django.utils.html import format_html
from django.utils.safestring import SafeString, mark_safe

import msgspec

register = template.Library()

# As Django's `json_script`, so the payload can't close the <script> element.
_JSON_SCRIPT_ESCAPES = {
    ord(">"): "\\u003E",
    ord("<"): "\\u003C",
    ord("&"): "\\u0026",
}


@register.filter
def msgspec_json_script(value: object, element_id: str) -> SafeString:
    """`json_script`, encoded with msgspec (so Struct renames apply)."""
    payload = msgspec.json.encode(value).decode().translate(_JSON_SCRIPT_ESCAPES)
    return format_html(
        '<script id="{}" type="application/json">{}</script>',
        element_id,
        mark_safe(payload),  # noqa: S308 - escaped above, as in json_script
    )


@register.filter
def msgspec_json_pretty(value: object) -> str:
    """The same JSON as `msgspec_json_script`, indented for reading."""
    return msgspec.json.format(msgspec.json.encode(value), indent=2).decode()
