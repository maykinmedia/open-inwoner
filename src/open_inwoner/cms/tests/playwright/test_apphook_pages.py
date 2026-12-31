from django.test import override_settings, tag
from django.urls import reverse

from djangocms_versioning.constants import DRAFT, PUBLISHED
from playwright.sync_api import expect

from open_inwoner.cms.extensions.constants import AccessLevel
from open_inwoner.cms.faq.cms_apps import FAQApphook
from open_inwoner.cms.tests import cms_tools
from open_inwoner.cms.tests.playwright.base import CMSAdminTests
from open_inwoner.cms.tests.playwright.pages import EditorPage
from open_inwoner.cms.tests.playwright.utils import (
    get_draft,
    get_version,
)
from open_inwoner.openklant.cms_apps import OpenklantApphook
from open_inwoner.openklant.models import KlantenSysteemConfig
from open_inwoner.pdc.tests.factories import QuestionFactory


@tag("e2e")
class ApphookPageTests(CMSAdminTests):
    """
    An editor managing the pages that show a part of the application.
    """

    def setUp(self):
        super().setUp()

        self.homepage = cms_tools.create_homepage()

        self.page = EditorPage(self.get_context(name="editor").new_page())
        self.log_in_to_admin(self.page)

        self.visitor = self.get_context(name="visitor").new_page()

    # attaching an apphook makes the CMS reload the root URLconf, but not the ones it
    # includes: `cms.tests.urls` would keep the old URLs
    @override_settings(ROOT_URLCONF="open_inwoner.urls")
    def test_apphook_can_be_attached_to_page(self):
        QuestionFactory(question="Hoe maak ik een afspraak?")
        cms_page = cms_tools.create_cms_page_with_content(
            title="Hulp", content="Binnenkort"
        )
        url = self.live_url(cms_page.get_absolute_url("nl"))
        self.visitor.goto(url)
        expect(self.visitor.locator("main")).to_contain_text("Binnenkort")

        self.page.open_page_tree()
        form = self.page.open_advanced_settings(cms_page)
        form.application_urls.select_option(FAQApphook.__name__)
        form.save()

        self.visitor.goto(url)
        expect(self.visitor.locator("main")).to_contain_text(
            "Hoe maak ik een afspraak?"
        )

    # browser counterpart of the regression tests for #3075 in
    # `extensions/tests/test_toolbar.py`
    def test_published_apphook_page_can_be_edited(self):
        cms_page = cms_tools.create_apphook_page(FAQApphook, title="Vragen")
        url = self.live_url(cms_page.get_absolute_url("nl"))

        self.page.goto(url)
        self.page.start_editing()
        draft = get_draft(cms_page)
        self.assertEqual(get_version(draft).state, DRAFT)
        self.page.publish()

        self.assertEqual(get_version(draft).state, PUBLISHED)
        self.visitor.goto(url)
        expect(self.visitor.locator("main h1")).to_have_text("Vragen")

    # regression test for #2969
    def test_contact_form_description_can_be_edited_in_page_settings(self):
        config = KlantenSysteemConfig.get_solo()
        config.register_contact_email = "contact@example.com"
        config.save()
        cms_page = cms_tools.create_apphook_page(OpenklantApphook, title="Contact")
        url = self.live_url(cms_page.get_absolute_url("nl"))
        self.page.goto(url)
        self.page.start_editing()
        draft = get_draft(cms_page)
        settings_path = reverse("admin:cms_pagecontent_change", args=[draft.pk])

        self.page.open_toolbar_menu_item(settings_path)
        form = self.page.get_modal_form()
        form.fill_prosemirror("description_anonymous_user", "Stel uw vraag")
        form.fill_prosemirror("description_authenticated_user", "Welkom terug")
        # not `form.save()`: the modal stays open after saving page settings
        with self.page.page.expect_response(
            lambda response: response.request.method == "POST"
            and settings_path in response.url
        ):
            form.submit()
        self.page.page.reload()

        # the editor is logged in
        expect(self.page.page.locator("main")).to_contain_text("Welkom terug")
        self.visitor.goto(url)
        content = self.visitor.locator("main")
        expect(content.locator("form [name='question']")).to_be_visible()
        expect(content).not_to_contain_text("Stel uw vraag")

        # the saved text is in the form, also outside of the modal
        admin_page = self.page.page.context.new_page()
        admin_page.goto(self.live_url(settings_path))
        expect(
            admin_page.locator("#id_description_anonymous_user-editor")
        ).to_contain_text("Stel uw vraag")

        self.page.publish()

        self.visitor.goto(url)
        expect(content).to_contain_text("Stel uw vraag")
        expect(content.locator("form [name='question']")).to_be_visible()

    def test_page_requiring_login_is_hidden_from_menu_for_visitors(self):
        # without questions, the FAQ page isn't in the menu for anyone
        QuestionFactory()
        cms_page = cms_tools.create_apphook_page(
            FAQApphook, title="Vragen", parent_page=self.homepage
        )
        # the menu is collapsed on some screen sizes, so it's not always visible
        menu_link = f"header a[href='{cms_page.get_absolute_url('nl')}']"
        self.visitor.goto(self.live_url("/"))
        expect(self.visitor.locator(menu_link)).not_to_have_count(0)

        self.page.goto(self.live_url(cms_page.get_absolute_url("nl")))
        self.page.start_editing()
        self.page.open_page_tree()
        self.page.expand_tree_node(self.homepage)
        form = self.page.open_page_settings(cms_page)
        form.access_level.select_option(str(AccessLevel.LOGGED_IN.value))
        form.save()

        # the access level applies to the published version too, without publishing
        self.visitor.goto(self.live_url("/"))
        expect(self.visitor.locator("header")).to_be_visible()
        expect(self.visitor.locator(menu_link)).to_have_count(0)
