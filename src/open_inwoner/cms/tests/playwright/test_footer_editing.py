from django.test import tag

from djangocms_alias.models import AliasContent
from playwright.sync_api import expect

from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.tests.playwright.base import CMSAdminTests
from open_inwoner.cms.tests.playwright.pages import EditorPage


@tag("e2e")
class FooterEditingTests(CMSAdminTests):
    """
    An editor changing the footer, which consists of aliases shown on every page.
    """

    def test_footer_text_is_shown_to_visitors_once_published(self):
        homepage = cms_tools.create_homepage()
        page = EditorPage(self.get_context(name="editor").new_page())
        self.log_in_to_admin(page)
        visitor = self.get_context(name="visitor").new_page()

        # the aliases get their content when an editor first previews or edits a page
        # with the footer
        page.open_page_tree()
        page.open_from_page_tree(homepage)
        page.open_alias("footer_left")
        page.switch_to_structure_mode()

        content = AliasContent.admin_manager.get(alias__static_code="footer_left")
        form = page.add_plugin(page.get_dragarea(content.placeholder), "TextPlugin")
        form.fill_prosemirror("body", "Bezoek ons op het gemeentehuis")
        form.save()

        footer = visitor.locator("footer .footer__left")
        visitor.goto(self.live_url("/"))
        expect(footer).not_to_contain_text("Bezoek ons")

        page.publish()

        visitor.goto(self.live_url("/"))
        expect(footer).to_contain_text("Bezoek ons op het gemeentehuis")
