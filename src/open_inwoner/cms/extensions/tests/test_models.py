from unittest import mock

from django.test import SimpleTestCase

from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.extensions.models import CommonExtension


class CommonExtensionSaveTests(SimpleTestCase):
    @mock.patch("cms.extensions.PageExtension.save")
    def test_deprecated_flags_follow_access_level(self, _save):
        # for code of the previous release, which reads the flags
        cases = {
            AccessLevel.ANONYMOUS: (False, False),
            AccessLevel.LOGGED_IN: (True, False),
            AccessLevel.VERIFIED: (True, True),
            AccessLevel.STAFF: (True, True),
        }
        for level, expected in cases.items():
            with self.subTest(level=level):
                extension = CommonExtension(access_level=level)

                extension.save()

                self.assertEqual(
                    (extension.requires_auth, extension.requires_auth_bsn_or_kvk),
                    expected,
                )
