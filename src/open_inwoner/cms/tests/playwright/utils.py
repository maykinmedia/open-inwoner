"""
Helpers for browser tests that use the CMS the way an editor does: through the
admin, the page tree, the toolbar and the structure board.
"""

import base64
import io
import re

from django.contrib.contenttypes.models import ContentType
from django.db.models import Model
from django.urls import reverse
from django.utils import translation

from cms.models import CMSPlugin, Page, PageContent, Placeholder
from cms.toolbar.utils import get_object_preview_url
from cms.utils.placeholder import get_declared_placeholders_for_obj
from djangocms_versioning.helpers import version_list_url
from djangocms_versioning.models import Version
from furl import furl
from PIL import Image
from playwright.sync_api import FrameLocator, Locator, Page as BrowserPage, expect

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


def _goto_path(page: BrowserPage, path: str):
    """
    Go to a path on the site the browser is currently on.
    """
    page.goto(furl(page.url).origin + path)


# -- Page tree ----------------------------------------------------------------


def add_page(page: BrowserPage, title: str):
    """
    Add a page from the admin index, ending up in the page tree.

    The first page of a site becomes its homepage.
    """
    cms_group = page.locator("table").filter(
        has=page.locator("caption", has_text="CMS")
    )
    cms_group.locator("a.addlink").click()

    page.locator("input[name='title']").fill(title)
    page.locator("input[name='_save']").click()


def open_page_tree(page: BrowserPage):
    _goto_path(page, reverse("admin:cms_pagecontent_changelist"))
    expect(page.locator(".js-cms-pagetree-page-view").first).to_be_visible()


def get_tree_node(page: BrowserPage, cms_page: Page) -> Locator:
    """
    Find the row of a page in the page tree.

    The rows of its subpages are nested in the same element, but come after it.
    """
    return page.locator(f".cms-tree-node[data-id='{cms_page.pk}']")


def open_in_edit_mode(page: BrowserPage, cms_page: Page | None = None):
    """
    Open a page from the page tree in edit mode, creating a draft if it's
    published.

    Without `cms_page`, the page tree has to consist of a single page.
    """
    row = get_tree_node(page, cms_page) if cms_page else page
    view_link = row.locator(".js-cms-pagetree-page-view")
    (view_link.first if cms_page else view_link).click()
    start_editing(page)


# -- Toolbar --------------------------------------------------------------------


def open_preview(page: BrowserPage, content: Model):
    """
    Open the preview of a version of a page or alias, which has the toolbar.
    """
    _goto_path(page, get_object_preview_url(content, language="nl"))


def start_editing(page: BrowserPage):
    page.locator(".cms-toolbar .cms-versioning-js-edit-btn").click()
    page.wait_for_url("**/edit/**")


def switch_to_structure_mode(page: BrowserPage):
    page.locator(".cms-toolbar-item-cms-mode-switcher a").click()
    expect(page.locator(".cms-structure")).to_be_visible()


def publish(page: BrowserPage):
    page.locator(".cms-toolbar .cms-versioning-js-publish-btn").click()
    page.wait_for_url(lambda url: "/edit/" not in url)


def open_toolbar_menu_item(page: BrowserPage, path: str):
    """
    Click the item linking to `path`, in whichever toolbar menu it is.
    """
    item = page.locator(f".cms-toolbar-item-navigation a[href*='{path}']")
    menu = page.locator(".cms-toolbar-item-navigation > li").filter(has=item)
    menu.locator("> a").click()
    item.click()


# -- Modals -----------------------------------------------------------------------


def get_modal_form(page: BrowserPage) -> FrameLocator:
    """
    Wait for the form in the modal to load.
    """
    form = page.frame_locator(".cms-modal-frame iframe")
    expect(form.locator("#content form")).to_be_attached()
    return form


def submit_modal_form(page: BrowserPage):
    page.locator(".cms-modal-buttons .cms-btn-action").first.click()


def save_modal_form(page: BrowserPage, form: FrameLocator):
    """
    Save the form in the modal, and raise an error if it has validation errors.
    """
    submit_modal_form(page)

    try:
        expect(page.locator(".cms-modal")).to_be_hidden()
    except AssertionError as exc:
        errors = form.locator(".errornote, .errorlist").all_inner_texts()
        # so the failure doesn't block the next plugin's "+" button
        close_modal(page)
        raise AssertionError(f"Saving the form failed: {errors}") from exc


def close_modal(page: BrowserPage):
    modal = page.locator(".cms-modal")
    modal.locator(".cms-modal-close").click()
    expect(modal).to_be_hidden()


# -- Versions ---------------------------------------------------------------------


def get_version(content: Model) -> Version:
    return Version.objects.get(
        content_type=ContentType.objects.get_for_model(content), object_id=content.pk
    )


def open_version_list(page: BrowserPage, content: Model):
    """
    Open the list of all versions of the page or alias that `content` belongs to.
    """
    _goto_path(page, version_list_url(content))
    expect(page.locator("#result_list")).to_be_visible()


def run_version_action(page: BrowserPage, content: Model, action: str):
    """
    Run an action from the version list on the version with `content`, and confirm
    it.

    `action` is the name in the URL of the action: unpublish, discard or revert.
    """
    version = get_version(content)
    path = f"/{version.pk}/{action}/"
    page.locator(f"#result_list a[href*='{path}']").click()
    page.wait_for_url(f"**{path}*")
    page.locator("#content input.confirm-link").click()
    page.wait_for_url(lambda url: path not in url)


# -- Structure board --------------------------------------------------------------


def get_homepage_draft() -> PageContent:
    return Page.objects.get(is_home=True).get_admin_content("nl")


def get_placeholder_slots(content: PageContent) -> list[str]:
    return [declared.slot for declared in get_declared_placeholders_for_obj(content)]


def get_placeholder(content: Model, slot: str) -> Placeholder:
    return Placeholder.objects.get_for_obj(content).get(slot=slot)


def get_dragarea(page: BrowserPage, placeholder: Placeholder) -> Locator:
    """
    Find a placeholder in the structure board by the label editors see.
    """
    with translation.override("nl"):
        label = placeholder.get_label()

    return page.locator(".cms-dragarea").filter(
        has=page.locator(".cms-dragbar").get_by_title(label, exact=True)
    )


def get_draggable(page: BrowserPage, plugin: CMSPlugin) -> Locator:
    """
    Find a plugin in the structure board.
    """
    return page.locator(f".cms-structure .cms-draggable-{plugin.pk}")


def get_plugin_picker(page: BrowserPage) -> Locator:
    return page.locator(".cms-modal .cms-plugin-picker")


def open_plugin_form(
    page: BrowserPage, parent: Locator, plugin_type: str, *, picker=True
) -> FrameLocator:
    """
    Click the "+" of a placeholder or plugin and open the add form of `plugin_type`.

    Pass `picker=False` for parents that allow a single plugin: CMS then skips the
    picker and opens its form straight away.
    """
    # the first one is its own, those of the plugins in it come after it
    parent.locator(".cms-submenu-add").first.click()

    if picker:
        get_plugin_picker(page).locator(
            f".cms-submenu-item a[href='{plugin_type}']"
        ).click()

    return get_modal_form(page)


def edit_plugin(page: BrowserPage, plugin: CMSPlugin) -> FrameLocator:
    """
    Open the change form of a plugin.
    """
    get_draggable(page, plugin).locator(".cms-submenu-edit").first.click()
    return get_modal_form(page)


def delete_plugin(page: BrowserPage, plugin: CMSPlugin):
    draggable = get_draggable(page, plugin)
    draggable.locator(".cms-submenu-settings.cms-submenu-btn").first.click()
    draggable.locator("a[data-rel='delete']").first.click()

    # the confirmation page has a form too
    get_modal_form(page)
    submit_modal_form(page)
    expect(page.locator(".cms-modal")).to_be_hidden()
    expect(draggable).to_have_count(0)


# -- Form widgets -------------------------------------------------------------------


def fill_prosemirror(form: FrameLocator, field_name: str, text: str):
    form.locator(f"#id_{field_name}-editor [contenteditable='true']").fill(text)


def drop_image(form: FrameLocator, field_name: str):
    """
    Upload an image to a filer image field, by dropping it onto the widget.
    """
    image = io.BytesIO()
    Image.new("RGB", (16, 16), "teal").save(image, format="PNG")

    hidden_input = form.locator(f"input[name='{field_name}']")
    dropzone = form.locator(".js-filer-dropzone").filter(has=hidden_input)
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
