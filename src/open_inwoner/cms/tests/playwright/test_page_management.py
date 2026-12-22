import re
from unittest import expectedFailure

from django.test import tag

from cms import api
from cms.cms_wizards import cms_page_wizard
from cms.models import Page, PageContent
from playwright.sync_api import expect

from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.tests.playwright.base import CMSAdminTests
from open_inwoner.cms.tests.playwright.pages import EditorPage
from open_inwoner.cms.tests.playwright.utils import get_draft


@tag("e2e")
class PageManagementTests(CMSAdminTests):
    """
    An editor managing the pages of a site that already has a homepage.
    """

    def setUp(self):
        super().setUp()

        self.homepage = cms_tools.create_homepage()

        self.page = EditorPage(self.get_context(name="editor").new_page())
        self.log_in_to_admin(self.page)

        self.visitor = self.get_context(name="visitor").new_page()

    def assertVisitorGets(self, status: int, path: str):
        response = self.visitor.goto(self.live_url(path))
        self.assertEqual(response.status, status)

    def test_subpage_is_visible_to_visitors_once_published(self):
        self.page.open_page_tree()
        form = self.page.add_subpage(self.homepage)
        form.title.fill("Afspraak maken")
        # the slug is derived from the title
        expect(form.slug).to_have_value("afspraak-maken")
        form.save()

        subpage = PageContent.admin_manager.get(title="Afspraak maken").page
        self.assertEqual(subpage.get_parent_page(), self.homepage)
        path = subpage.get_absolute_url("nl")
        self.assertVisitorGets(404, path)

        self.page.open_page_tree()
        self.page.expand_tree_node(self.homepage)
        self.page.open_in_edit_mode(subpage)
        self.page.publish()

        self.assertVisitorGets(200, path)
        expect(self.visitor).to_have_title(re.compile(r"^Afspraak maken\b"))

    # browser counterpart of the regression tests for #3088 in `test_wizard.py`
    def test_page_can_be_created_through_wizard(self):
        self.page.goto(self.live_url("/"))
        form = self.page.open_wizard()
        form.locator(".choice").filter(
            has=form.locator(f"input[value='{cms_page_wizard.id}']")
        ).click()
        form.submit()

        form.locator("input[name='1-title']").fill("Afspraak maken")
        form.locator("input[name='1-slug']").fill("afspraak")
        form.submit()

        # the wizard ends on the new page
        expect(self.page.page).to_have_title(re.compile(r"^Afspraak maken\b"))
        path = PageContent.admin_manager.get(
            title="Afspraak maken"
        ).page.get_absolute_url("nl")
        self.assertVisitorGets(404, path)

        self.page.publish()

        self.assertVisitorGets(200, path)

    def test_page_title_and_slug_can_be_changed(self):
        # the slug can't be changed anymore once the page is published
        subpage = api.create_page(
            "Oude titel",
            "cms/fullwidth.html",
            "nl",
            slug="oud",
            parent=self.homepage,
            created_by=self.user,
        )

        self.page.open_page_tree()
        self.page.expand_tree_node(self.homepage)
        form = self.page.open_page_settings(subpage)
        form.title.fill("Nieuwe titel")
        form.slug.fill("nieuw")
        form.save()

        self.page.open_page_tree()
        self.page.expand_tree_node(self.homepage)
        self.page.open_in_edit_mode(subpage)
        self.page.publish()

        self.assertVisitorGets(404, "/oud/")
        self.assertVisitorGets(200, "/nieuw/")
        expect(self.visitor).to_have_title(re.compile(r"^Nieuwe titel\b"))

    # Remove `expectedFailure` once django-cms is updated to a version with a fix for
    # https://github.com/django-cms/django-cms/issues/9037: in 5.0.13 the changes are
    # saved, but the modal turns blank and stays open.
    @expectedFailure
    def test_page_settings_modal_closes(self):
        self.page.goto(self.live_url("/"))
        self.page.start_editing()
        draft = get_draft(self.homepage)
        self.page.open_toolbar_menu_item(f"/pagecontent/{draft.pk}/change/")
        form = self.page.get_modal_form()
        form.locator("input[name='title']").fill("Nieuwe titel")
        form.save()

        expect(self.page.page).to_have_title(re.compile(r"^Nieuwe titel\b"))

    def test_unpublished_page_is_hidden_from_visitors(self):
        subpage = cms_tools.create_cms_page_with_content(
            title="Afspraak maken", content="Maak een afspraak"
        )
        path = subpage.get_absolute_url("nl")
        self.assertVisitorGets(200, path)

        content = subpage.get_admin_content("nl")
        self.page.open_version_list(content)
        self.page.unpublish(content)

        self.assertVisitorGets(404, path)

    def test_page_can_be_deleted(self):
        subpage = cms_tools.create_cms_page_with_content(
            title="Afspraak maken", content="Maak een afspraak"
        )
        path = subpage.get_absolute_url("nl")
        self.assertVisitorGets(200, path)

        self.page.open_page_tree()
        self.page.delete_page(subpage)

        expect(self.page.get_tree_node(self.homepage)).to_be_visible()
        expect(self.page.get_tree_node(subpage)).to_have_count(0)
        self.assertFalse(Page.objects.filter(pk=subpage.pk).exists())
        self.assertVisitorGets(404, path)
