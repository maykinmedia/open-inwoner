from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from open_inwoner.ssd.models import SSDConfig
from open_inwoner.ssd.validators import parse_day_month, validate_day_month


class DayMonthTests(SimpleTestCase):
    def test_valid(self):
        for value, expected in (
            ("29-01", (29, 1)),
            ("1-1", (1, 1)),
            ("31-12", (31, 12)),
        ):
            with self.subTest(value=value):
                validate_day_month(value)

                self.assertEqual(parse_day_month(value), expected)

    def test_invalid(self):
        for value in ("29-02", "31-04", "01-13", "01/02", "2901", "29-1x", ""):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validate_day_month(value)


class SSDConfigValidationTests(SimpleTestCase):
    def _invalid_fields(self, **config) -> set[str]:
        try:
            SSDConfig(**config).clean_fields()
        except ValidationError as exc:
            return set(exc.message_dict)
        return set()

    def test_defaults_are_valid(self):
        self.assertEqual(self._invalid_fields(), set())

    def test_valid_values(self):
        for field, values in {
            "maandspecificatie_delta": (1, 24),
            "jaaropgave_delta": (1, 10),
            "maandspecificatie_available_from": (1, 31),
            "jaaropgave_available_from": ("01-01", "31-12"),
        }.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assertEqual(self._invalid_fields(**{field: value}), set())

    def test_invalid_values(self):
        for field, values in {
            "maandspecificatie_delta": (0, -1),
            "jaaropgave_delta": (0, -1),
            "maandspecificatie_available_from": (0, -1, 32),
            "jaaropgave_available_from": ("29-02", "29-1x"),
        }.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assertEqual(self._invalid_fields(**{field: value}), {field})
