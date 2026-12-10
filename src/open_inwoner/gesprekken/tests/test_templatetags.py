from django.template import Context, Template
from django.test import SimpleTestCase

import msgspec


class Payload(msgspec.Struct, rename="camel"):
    some_text: str


class MsgspecJsonScriptTests(SimpleTestCase):
    def test_renames_fields_and_escapes_markup(self):
        template = Template(
            '{% load gesprekken_tags %}{{ value|msgspec_json_script:"data" }}'
        )

        html = template.render(
            Context({"value": Payload(some_text="</script><b>&</b>")})
        )

        self.assertEqual(
            html,
            '<script id="data" type="application/json">'
            '{"someText":"\\u003C/script\\u003E\\u003Cb\\u003E\\u0026\\u003C/b\\u003E"}'
            "</script>",
        )


class MsgspecJsonPrettyTests(SimpleTestCase):
    def test_indents_and_escapes(self):
        template = Template("{% load gesprekken_tags %}{{ value|msgspec_json_pretty }}")

        html = template.render(Context({"value": Payload(some_text="<b>")}))

        self.assertEqual(html, "{\n  &quot;someText&quot;: &quot;&lt;b&gt;&quot;\n}")
