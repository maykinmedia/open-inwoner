import re

from django.test import tag

from cms.models import CMSPlugin, Page
from djangocms_versioning.constants import DRAFT, PUBLISHED
from playwright.sync_api import expect

from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.tests.playwright.base import CMSAdminTests
from open_inwoner.cms.tests.playwright.pages import EditorPage
from open_inwoner.cms.tests.playwright.utils import (
    get_draft,
    get_placeholder,
    get_version,
)
from open_inwoner.cms.utils import page_setup


@tag("e2e")
class PageVersionTests(CMSAdminTests):
    """
    An editor working on a new version of a page that is already published.
    """

    def setUp(self):
        super().setUp()

        cms_tools.create_homepage()
        self.cms_page = cms_tools.create_cms_page_with_content(
            title="Oude titel", content="Maak een afspraak"
        )
        self.published = get_draft(self.cms_page)

        self.page = EditorPage(self.get_context(name="editor").new_page())
        self.log_in_to_admin(self.page)

        self.visitor = self.get_context(name="visitor").new_page()

    def open_as_visitor(self):
        self.visitor.goto(self.live_url(self.cms_page.get_absolute_url("nl")))

    def assertVisitorSeesTitle(self, title: str):
        self.open_as_visitor()
        expect(self.visitor).to_have_title(re.compile(rf"^{title}\b"))

    def test_changes_are_hidden_from_visitors_until_published(self):
        self.page.open_page_tree()
        self.page.open_in_edit_mode(self.cms_page)

        draft = get_draft(self.cms_page)
        self.assertNotEqual(draft, self.published)

        self.page.switch_to_structure_mode()
        plugin = CMSPlugin.objects.get(placeholder=get_placeholder(draft, "content"))
        form = self.page.edit_plugin(plugin)
        form.fill_prosemirror("body", "Kom gerust langs")
        form.save()

        content = self.visitor.locator("main")
        self.open_as_visitor()
        expect(content).to_contain_text("Maak een afspraak")
        expect(content).not_to_contain_text("Kom gerust langs")

        self.page.publish()

        self.open_as_visitor()
        expect(content).to_contain_text("Kom gerust langs")
        expect(content).not_to_contain_text("Maak een afspraak")

    def test_draft_can_be_discarded(self):
        draft = get_version(self.published).copy(self.user).content
        draft.title = "Nieuwe titel"
        draft.save()

        self.page.open_version_list(draft)
        self.page.discard(draft)

        remaining = get_draft(self.cms_page)
        self.assertEqual(remaining, self.published)
        self.assertEqual(get_version(remaining).state, PUBLISHED)
        self.assertVisitorSeesTitle("Oude titel")

    def test_older_version_can_be_reverted_to(self):
        page_setup.update_page_title(
            Page.objects.get(pk=self.cms_page.pk), "Nieuwe titel", user=self.user
        )
        self.assertVisitorSeesTitle("Nieuwe titel")

        self.page.open_version_list(self.published)
        self.page.revert(self.published)

        # reverting creates a draft, which still has to be published
        draft = get_draft(self.cms_page)
        self.assertEqual(get_version(draft).state, DRAFT)
        self.assertVisitorSeesTitle("Nieuwe titel")

        self.page.open_page_tree()
        self.page.open_in_edit_mode(self.cms_page)
        self.page.publish()

        self.assertVisitorSeesTitle("Oude titel")
