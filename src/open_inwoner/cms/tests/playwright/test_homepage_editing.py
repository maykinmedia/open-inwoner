import re
from urllib.parse import parse_qs, urlparse

from django.conf import settings
from django.test import tag
from django.urls import reverse

from cms.models import CMSPlugin, Page, PageContent
from maykin_common.csp.constants import CSPDirective
from maykin_common.csp.models import CSPSetting
from playwright.sync_api import expect

from open_inwoner.cms.navigation.constants import HOME_REVERSE_ID
from open_inwoner.cms.tests.playwright.base import CMSAdminTests
from open_inwoner.cms.tests.playwright.pages import EditorPage, ModalForm
from open_inwoner.cms.tests.playwright.utils import (
    get_homepage_draft,
    get_placeholder,
    get_placeholder_slots,
)


@tag("e2e")
class HomepageEditingTests(CMSAdminTests):
    """
    An editor building the homepage from scratch, through the admin.
    """

    def setUp(self):
        super().setUp()

        # like any installation using the video plugin, which embeds Vimeo
        CSPSetting.objects.create(
            directive=CSPDirective.FRAME_SRC, value="https://player.vimeo.com"
        )

        # these tests start without any CMS content, so nothing should create it
        self.assertFalse(Page.objects.exists())

        self.page = EditorPage(self.get_context(name="editor").new_page())
        self.log_in_to_admin(self.page)
        form = self.page.add_page()
        form.title.fill("Home")
        form.save()

    def get_allowed_plugins(self, slot: str) -> list[str]:
        return sorted(settings.CMS_PLACEHOLDER_CONF[slot]["plugins"])

    def fill_plugin_form(self, form: ModalForm, plugin_type: str):
        """
        Fill in what an editor has to, for the plugin to be saved.
        """
        match plugin_type:
            case "TextPlugin":
                form.fill_prosemirror("body", "Welkom op de homepage")
            case "BannerTextPlugin":
                form.locator("input[name='title']").fill("Welkom")
            case "BannerImagePlugin":
                form.drop_image("image")
            case "PicturePlugin":
                form.drop_image("picture")
            case "VideoPlayerPlugin":
                self.add_video(form)

    def add_video(self, form: ModalForm):
        """
        Add a video to the catalog, from the plugin form's video field.
        """
        with self.page.page.expect_popup() as popup_info:
            form.locator("#add_id_video").click()
        popup = popup_info.value

        popup.locator("input[name='link_id']").fill("123456789")
        with popup.expect_event("close"):
            popup.locator("input[name='_save']").click()

        expect(form.locator("select[name='video']")).not_to_have_value("")

    def test_new_homepage_can_be_published(self):
        self.page.open_in_edit_mode()
        self.page.publish()

        visitor = self.get_context(name="visitor").new_page()
        response = visitor.goto(self.live_url("/"))

        self.assertEqual(response.status, 200)
        expect(visitor).to_have_title(re.compile(r"^Home\b"))

    def test_subpage_is_shown_in_menu(self):
        homepage = Page.objects.get(is_home=True)

        # the menu consists of the pages below the page with this ID, which a new
        # homepage doesn't have yet
        form = self.page.open_advanced_settings(homepage)
        form.reverse_id.fill(HOME_REVERSE_ID)
        form.save()

        self.page.open_in_edit_mode(homepage)
        self.page.publish()

        self.page.open_page_tree()
        form = self.page.add_subpage(homepage)
        form.title.fill("Afspraak maken")
        form.save()

        subpage = PageContent.admin_manager.get(title="Afspraak maken").page
        self.page.open_page_tree()
        self.page.expand_tree_node(homepage)
        self.page.open_in_edit_mode(subpage)
        self.page.publish()

        visitor = self.get_context(name="visitor").new_page()
        visitor.goto(self.live_url("/"))
        # the menu is collapsed on some screen sizes, so it's not always visible
        menu_link = visitor.locator(
            f"header a[href='{subpage.get_absolute_url('nl')}']"
        )
        expect(menu_link.first).to_contain_text("Afspraak maken")

    def test_homepage_with_toolbar_works_under_csp(self):
        self.page.open_in_edit_mode()
        self.page.publish()

        # unlike the admin, the frontend applies the CSP to staff, who get the toolbar
        self.page.goto(self.live_url("/"))
        expect(self.page.page.locator(".cms-toolbar")).to_be_visible()
        # let the toolbar's scripts finish before tearDown checks for violations
        self.page.page.wait_for_load_state("networkidle")

    # regression test for the global `CMS_PLACEHOLDER_CONF[None]["plugins"]`
    # restricting the picker of every placeholder since django-cms 5
    def test_plugin_picker_offers_all_allowed_plugins(self):
        self.page.open_in_edit_mode()
        self.page.switch_to_structure_mode()

        draft = get_homepage_draft()
        slots = get_placeholder_slots(draft)
        self.assertNotEqual(slots, [])

        add_plugin_path = reverse("admin:cms_placeholder_add_plugin")

        for slot in slots:
            allowed_plugins = self.get_allowed_plugins(slot)
            dragarea = self.page.get_dragarea(get_placeholder(draft, slot))
            add_button = dragarea.locator(".cms-dragbar .cms-submenu-add")

            with self.subTest(slot=slot):
                if len(allowed_plugins) == 1:
                    # with a single choice, CMS skips the picker and goes straight
                    # to the add form of that plugin
                    with self.page.page.expect_request(
                        lambda request: add_plugin_path in request.url
                    ) as request_info:
                        add_button.click()
                    query = parse_qs(urlparse(request_info.value.url).query)
                    offered_plugins = query["plugin_type"]
                else:
                    add_button.click()
                    picker = self.page.get_plugin_picker()
                    expect(picker).to_be_visible()
                    offered_plugins = sorted(
                        picker.locator(
                            ".cms-submenu-item:not(.cms-submenu-item-title) a"
                        ).evaluate_all(
                            "links => links.map(a => a.getAttribute('href'))"
                        )
                    )

                # close the modal before asserting, so a failure doesn't block
                # the next placeholder's "+" button
                self.page.close_modal()

                self.assertEqual(offered_plugins, allowed_plugins)

    def test_all_allowed_plugins_can_be_added_and_saved(self):
        self.page.open_in_edit_mode()
        self.page.switch_to_structure_mode()

        draft = get_homepage_draft()
        slots = get_placeholder_slots(draft)
        self.assertNotEqual(slots, [])

        for slot in slots:
            allowed_plugins = self.get_allowed_plugins(slot)
            placeholder = get_placeholder(draft, slot)
            dragarea = self.page.get_dragarea(placeholder)

            for plugin_type in allowed_plugins:
                with self.subTest(slot=slot, plugin_type=plugin_type):
                    form = self.page.add_plugin(
                        dragarea,
                        plugin_type,
                        picker=len(allowed_plugins) > 1,
                    )
                    self.fill_plugin_form(form, plugin_type)
                    form.save()

                    plugin = CMSPlugin.objects.get(
                        placeholder=placeholder, plugin_type=plugin_type
                    )
                    expect(
                        dragarea.locator(f".cms-draggable-{plugin.pk}")
                    ).to_be_attached()

        added_plugins = {
            slot: sorted(
                CMSPlugin.objects.filter(
                    placeholder=get_placeholder(draft, slot)
                ).values_list("plugin_type", flat=True)
            )
            for slot in slots
        }
        self.assertEqual(
            added_plugins, {slot: self.get_allowed_plugins(slot) for slot in slots}
        )

        # the page, with all of its plugins, renders for visitors
        self.page.publish()
        visitor = self.get_context(name="visitor").new_page()
        response = visitor.goto(self.live_url("/"))
        self.assertEqual(response.status, 200)
