from django.test import tag

from cms.models import CMSPlugin
from playwright.sync_api import expect

from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.tests.playwright.base import CMSAdminTests
from open_inwoner.cms.tests.playwright.pages import EditorPage
from open_inwoner.cms.tests.playwright.utils import get_draft, get_placeholder


@tag("e2e")
class PluginEditingTests(CMSAdminTests):
    """
    An editor changing the plugins of a published page with a text on it.
    """

    def setUp(self):
        super().setUp()

        cms_tools.create_homepage()
        self.cms_page = cms_tools.create_cms_page_with_content(
            title="Afspraak maken", content="Bel ons"
        )

        self.page = EditorPage(self.get_context(name="editor").new_page())
        self.log_in_to_admin(self.page)
        self.page.open_page_tree()
        self.page.open_in_edit_mode(self.cms_page)
        self.page.switch_to_structure_mode()

        self.placeholder = get_placeholder(get_draft(self.cms_page), "content")
        self.dragarea = self.page.get_dragarea(self.placeholder)

        self.visitor = self.get_context(name="visitor").new_page()

    def get_plugin(self, plugin_type: str) -> CMSPlugin:
        return CMSPlugin.objects.get(
            placeholder=self.placeholder, plugin_type=plugin_type
        )

    def open_as_visitor(self):
        self.visitor.goto(self.live_url(self.cms_page.get_absolute_url("nl")))

    def test_added_text_is_shown_to_visitors(self):
        form = self.page.add_plugin(self.dragarea, "TextPlugin")
        form.fill_prosemirror("body", "Of kom langs")
        form.save()
        self.page.publish()

        self.open_as_visitor()
        content = self.visitor.locator("main")
        expect(content).to_contain_text("Bel ons")
        expect(content).to_contain_text("Of kom langs")

    def test_plugin_can_be_edited(self):
        form = self.page.edit_plugin(self.get_plugin("TextPlugin"))
        form.fill_prosemirror("body", "Mail ons")
        form.save()
        self.page.publish()

        self.open_as_visitor()
        content = self.visitor.locator("main")
        expect(content).to_contain_text("Mail ons")
        expect(content).not_to_contain_text("Bel ons")

    def test_plugin_can_be_deleted(self):
        self.page.delete_plugin(self.get_plugin("TextPlugin"))
        self.page.publish()

        self.open_as_visitor()
        content = self.visitor.locator("main")
        expect(content).to_be_visible()
        expect(content).not_to_contain_text("Bel ons")

    def test_link_can_be_nested_in_link_plugin(self):
        form = self.page.add_plugin(self.dragarea, "CMSLinkPlugin")
        form.locator("input[name='title']").fill("Handige links")
        form.save()

        link_plugin = self.page.get_draggable(self.get_plugin("CMSLinkPlugin"))
        # links are the only plugins allowed in it
        form = self.page.add_plugin(link_plugin, "LinkPlugin", picker=False)
        form.fill_prosemirror("name", "Voorbeeld")
        form.locator("select.js-link-widget-selector").select_option("external_link")
        form.locator(".external_link input").fill("https://example.com/")
        form.save()
        self.page.publish()

        # the plugin is only shown to users who are logged in, like the editor
        self.page.goto(self.live_url(self.cms_page.get_absolute_url("nl")))
        links = self.page.page.locator("main .external-links")
        expect(links).to_contain_text("Handige links")
        expect(links.get_by_role("link", name="Voorbeeld")).to_have_attribute(
            "href", "https://example.com/"
        )
