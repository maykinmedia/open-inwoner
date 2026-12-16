from unittest import mock

from django.test import SimpleTestCase, TestCase

from cms import api
from cms.models import PageContent
from djangocms_versioning.models import Version

from open_inwoner.accounts.tests.factories import UserFactory
from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.extensions.models import CommonExtension, PagePlacement
from open_inwoner.cms.tests import cms_tools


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


class PagePlacementVersioningTests(TestCase):
    def test_new_draft_keeps_placement(self):
        cms_tools.reset_versionables_content_type_cache()
        user = UserFactory(is_staff=True, is_superuser=True)
        page = api.create_page("Pagina", "cms/fullwidth.html", "nl")
        published = PageContent._original_manager.get(page=page)
        PagePlacement.objects.create(extended_object=published, in_account_menu=True)
        cms_tools.publish_page(page, "nl")

        draft = Version.objects.get_for_content(published).copy(user).content

        self.assertNotEqual(draft.pk, published.pk)
        self.assertTrue(
            PagePlacement.objects.get(extended_object=draft).in_account_menu
        )
