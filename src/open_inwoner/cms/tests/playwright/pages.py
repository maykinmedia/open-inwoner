"""
Page objects for browser tests that use the CMS the way an editor does: through the
admin, the page tree, the toolbar and the structure board.
"""

import base64
import io
import re

from django.db.models import Model
from django.urls import reverse
from django.utils import translation

from cms.models import CMSPlugin, Page, Placeholder
from djangocms_versioning.helpers import version_list_url
from furl import furl
from PIL import Image
from playwright.sync_api import FrameLocator, Locator, Page as BrowserPage, expect

from open_inwoner.cms.tests.playwright.utils import get_version

# Dispatches the events of dragging `fileName` onto `dropzone` (filer's image
# widgets only accept drops, not clicks).
DROP_FILE_JS = """
(dropzone, {fileName, mimeType, base64Content}) => {
    const bytes = Uint8Array.from(atob(base64Content), char => char.charCodeAt(0));
    const dataTransfer = new DataTransfer();
    dataTransfer.items.add(new File([bytes], fileName, {type: mimeType}));
    for (const type of ["dragenter", "dragover", "drop"]) {
        dropzone.dispatchEvent(
            new DragEvent(type, {dataTransfer, bubbles: true, cancelable: true})
        );
    }
}
"""


class PageForm:
    """
    The admin form to add a page or change its settings.

    Which of the fields it has depends on how it was opened.
    """

    def __init__(self, page: BrowserPage):
        self.page = page
        self.title = page.locator("input[name='title']")
        self.slug = page.locator("input[name='slug']")
        self.reverse_id = page.locator("input[name='reverse_id']")
        self.application_urls = page.locator("select[name='application_urls']")
        self.access_level = page.locator("select[name='access_level']")

    def save(self):
        """
        Save the form, ending up in the page tree.
        """
        self.page.locator("input[name='_save']").click()
        _wait_for_page_tree(self.page)


class ModalForm:
    """
    The form in the modal of the CMS, for example of a plugin.
    """

    def __init__(self, page: BrowserPage):
        self.page = page
        self.modal = page.locator(".cms-modal")
        self.form: FrameLocator = page.frame_locator(".cms-modal-frame iframe")

    def locator(self, selector: str) -> Locator:
        return self.form.locator(selector)

    def wait_until_loaded(self):
        expect(self.locator("#content form")).to_be_attached()

    def submit(self):
        self.page.locator(".cms-modal-buttons .cms-btn-action").first.click()

    def save(self):
        """
        Submit the form, and raise an error if it has validation errors.
        """
        self.submit()

        try:
            expect(self.modal).to_be_hidden()
        except AssertionError as exc:
            errors = self.locator(".errornote, .errorlist").all_inner_texts()
            # so the failure doesn't block the next plugin's "+" button
            self.close()
            raise AssertionError(f"Saving the form failed: {errors}") from exc

    def close(self):
        self.modal.locator(".cms-modal-close").click()
        expect(self.modal).to_be_hidden()

    def fill_prosemirror(self, field_name: str, text: str):
        self.locator(f"#id_{field_name}-editor [contenteditable='true']").fill(text)

    def drop_image(self, field_name: str):
        """
        Upload an image to a filer image field, by dropping it onto the widget.
        """
        image = io.BytesIO()
        Image.new("RGB", (16, 16), "teal").save(image, format="PNG")

        hidden_input = self.locator(f"input[name='{field_name}']")
        dropzone = self.locator(".js-filer-dropzone").filter(has=hidden_input)
        dropzone.evaluate(
            DROP_FILE_JS,
            {
                "fileName": f"{field_name}.png",
                "mimeType": "image/png",
                "base64Content": base64.b64encode(image.getvalue()).decode(),
            },
        )
        # filer sets the uploaded file's pk once the upload succeeds
        expect(hidden_input).to_have_value(re.compile(r"^\d+$"))


class EditorPage:
    """
    The browser page of an editor.

    Use `page` for the page of Playwright itself, such as in assertions.
    """

    def __init__(self, page: BrowserPage):
        self.page = page

    def goto(self, url: str):
        self.page.goto(url)

    def _goto_path(self, path: str):
        """
        Go to a path on the site the browser is currently on.
        """
        self.goto(furl(self.page.url).origin + path)

    # -- Admin and page tree --------------------------------------------------------

    def add_page(self) -> PageForm:
        """
        Open the form to add a page from the admin index.

        The first page of a site becomes its homepage.
        """
        cms_group = self.page.locator("table").filter(
            has=self.page.locator("caption", has_text="CMS")
        )
        cms_group.locator("a.addlink").click()
        return PageForm(self.page)

    def open_page_tree(self):
        self._goto_path(reverse("admin:cms_pagecontent_changelist"))
        expect(self.page.locator(".js-cms-pagetree-page-view").first).to_be_visible()

    def get_tree_node(self, cms_page: Page) -> Locator:
        """
        Find a page in the page tree. This doesn't include its buttons, see
        `get_tree_row`.
        """
        return self.page.locator(f".cms-tree-node[data-id='{cms_page.pk}']")

    def get_tree_row(self, cms_page: Page) -> Locator:
        """
        Find the cells with the icons and buttons of a page in the page tree.

        The tree renders these per column, outside of the node of the page.
        """
        anchor = self.get_tree_node(cms_page).locator("> .jstree-anchor")
        node_id = anchor.get_attribute("id").removesuffix("_anchor")
        return self.page.locator(f".jstree-grid-cell[data-jstreegrid='{node_id}']")

    def expand_tree_node(self, cms_page: Page):
        """
        Show the subpages of a page in the page tree, which loads them.
        """
        node = self.get_tree_node(cms_page)
        # the tree remembers which nodes the user expanded before
        if "jstree-closed" in node.get_attribute("class"):
            node.locator("> .jstree-ocl").click()
        expect(node).to_have_class(re.compile(r"\bjstree-open\b"))

    def add_subpage(self, parent: Page) -> PageForm:
        self.get_tree_row(parent).locator(".js-cms-pagetree-add-page").click()
        return PageForm(self.page)

    def open_page_settings(self, cms_page: Page) -> PageForm:
        """
        Open the form with the title, slug, menu placement and access level of a page.
        """
        # despite its class, this button doesn't open the advanced settings
        self.get_tree_row(cms_page).locator(".js-cms-tree-advanced-settings").click()
        return PageForm(self.page)

    def open_advanced_settings(self, cms_page: Page) -> PageForm:
        """
        Open the form with the ID and application of a page.
        """
        self._click_page_option(cms_page, "advanced-settings")
        return PageForm(self.page)

    def delete_page(self, cms_page: Page):
        self._click_page_option(cms_page, "delete")
        self.page.locator("#content form input[type='submit']").click()
        _wait_for_page_tree(self.page)

    def _click_page_option(self, cms_page: Page, action: str):
        row = self.get_tree_row(cms_page)
        row.locator(".js-cms-pagetree-options").click()
        row.locator(f"a[href*='/{cms_page.pk}/{action}/']").click()

    def open_in_edit_mode(self, cms_page: Page | None = None):
        """
        Open a page from the page tree in edit mode, creating a draft if it's
        published.

        Without `cms_page`, the page tree has to consist of a single page.
        """
        self.open_from_page_tree(cms_page)
        # a draft opens in edit mode straight away
        if "/preview/" in self.page.url:
            self.start_editing()

    def open_from_page_tree(self, cms_page: Page | None = None):
        """
        Open a page from the page tree: in edit mode if it's a draft, otherwise in
        preview mode.

        Without `cms_page`, the page tree has to consist of a single page.
        """
        row = self.get_tree_row(cms_page) if cms_page else self.page
        # the menu with the page's status has a link to view it too
        row.locator(".cms-tree-item-preview .js-cms-pagetree-page-view").click()
        self.page.wait_for_url(re.compile(r"/(edit|preview)/\d+/"))

    # -- Versions -------------------------------------------------------------------

    def open_version_list(self, content: Model):
        """
        Open the list of all versions of the page or alias that `content` belongs to.
        """
        self._goto_path(version_list_url(content))
        expect(self.page.locator("#result_list")).to_be_visible()

    def unpublish(self, content: Model):
        self._run_version_action(content, "unpublish")

    def discard(self, content: Model):
        self._run_version_action(content, "discard")

    def revert(self, content: Model):
        """
        Create a draft from the older version with `content`.
        """
        self._run_version_action(content, "revert")

    def _run_version_action(self, content: Model, action: str):
        """
        Run an action from the version list on the version with `content`, and confirm
        it.
        """
        path = f"/{get_version(content).pk}/{action}/"
        self.page.locator(f"#result_list a[href*='{path}']").click()
        self.page.wait_for_url(f"**{path}*")
        self.page.locator("#content input.confirm-link").click()
        self.page.wait_for_url(lambda url: path not in url)

    # -- Toolbar --------------------------------------------------------------------

    def start_editing(self):
        """
        Click the edit button in the toolbar, which creates a draft if needed.
        """
        self.page.locator(".cms-toolbar .cms-versioning-js-edit-btn").click()
        self.page.wait_for_url("**/edit/**")

    def publish(self):
        # After a change in the structure board, the CMS reloads the content.
        # Publishing aborts that request, upon which the CMS may reload the page
        # instead.
        expect(self.page.locator(".cms-content-reloading")).to_have_count(0)
        self.page.locator(".cms-toolbar .cms-versioning-js-publish-btn").click()
        self.page.wait_for_url(lambda url: "/edit/" not in url)

    def open_toolbar_menu_item(self, path: str):
        """
        Click the item linking to `path`, in whichever toolbar menu it is.
        """
        item = self.page.locator(f"a[href*='{path}']")
        menu = self.page.locator(".cms-toolbar-item-navigation > li").filter(has=item)
        menu.locator("> a").click()
        menu.locator(item).click()

    def open_alias(self, static_code: str):
        """
        Open the draft of an alias in edit mode, from the list of aliases in the
        toolbar.
        """
        self.open_toolbar_menu_item(reverse("admin:djangocms_alias_alias_changelist"))
        aliases = self.page.frame_locator(".cms-sideframe-frame iframe")
        row = aliases.locator("#result_list tr").filter(has_text=static_code)
        row.locator("a:has(.cms-icon-view)").click()
        self.page.wait_for_url("**/edit/**")

    def open_wizard(self) -> ModalForm:
        """
        Click the create button in the toolbar.
        """
        self.page.locator(
            f".cms-toolbar a[href*='{reverse('admin:cms_wizard_create')}']"
        ).click()
        return self.get_modal_form()

    def get_modal_form(self) -> ModalForm:
        """
        Wait for the form in the modal to load.
        """
        form = ModalForm(self.page)
        form.wait_until_loaded()
        return form

    def close_modal(self):
        ModalForm(self.page).close()

    # -- Structure board ------------------------------------------------------------

    def switch_to_structure_mode(self):
        self.page.locator(".cms-toolbar-item-cms-mode-switcher a").click()
        expect(self.page.locator(".cms-structure")).to_be_visible()

    def get_dragarea(self, placeholder: Placeholder) -> Locator:
        """
        Find a placeholder in the structure board by the label editors see.
        """
        with translation.override("nl"):
            label = placeholder.get_label()

        return self.page.locator(".cms-dragarea").filter(
            has=self.page.locator(".cms-dragbar").get_by_title(label, exact=True)
        )

    def get_draggable(self, plugin: CMSPlugin) -> Locator:
        """
        Find a plugin in the structure board.
        """
        return self.page.locator(f".cms-structure .cms-draggable-{plugin.pk}")

    def get_plugin_picker(self) -> Locator:
        return self.page.locator(".cms-modal .cms-plugin-picker")

    def add_plugin(
        self, parent: Locator, plugin_type: str, *, picker: bool = True
    ) -> ModalForm:
        """
        Click the "+" of a placeholder or plugin and open the add form of
        `plugin_type`.

        Pass `picker=False` for parents that allow a single plugin: CMS then skips the
        picker and opens its form straight away.
        """
        # the first one is its own, those of the plugins in it come after it
        parent.locator(".cms-submenu-add").first.click()

        if picker:
            self.get_plugin_picker().locator(
                f".cms-submenu-item a[href='{plugin_type}']"
            ).click()

        return self.get_modal_form()

    def edit_plugin(self, plugin: CMSPlugin) -> ModalForm:
        """
        Open the change form of a plugin.
        """
        self.get_draggable(plugin).locator(".cms-submenu-edit").first.click()
        return self.get_modal_form()

    def delete_plugin(self, plugin: CMSPlugin):
        draggable = self.get_draggable(plugin)
        draggable.locator(".cms-submenu-settings.cms-submenu-btn").first.click()
        draggable.locator("a[data-rel='delete']").first.click()

        # the confirmation page has a form too
        self.get_modal_form()
        self.page.locator(".cms-modal-buttons .cms-btn-caution").click()
        expect(self.page.locator(".cms-modal")).to_be_hidden()
        expect(draggable).to_have_count(0)


def _wait_for_page_tree(page: BrowserPage):
    path = re.escape(reverse("admin:cms_pagecontent_changelist"))
    page.wait_for_url(re.compile(rf"{path}(\?.*)?$"))
