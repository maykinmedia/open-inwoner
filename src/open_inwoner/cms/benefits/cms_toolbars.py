from cms.cms_toolbars import PAGE_MENU_IDENTIFIER
from cms.toolbar_base import CMSToolbar
from cms.toolbar_pool import toolbar_pool

from open_inwoner.cms.benefits.cms_apps import SSDApphook


@toolbar_pool.register
class UitkeringenPageMenuToolbar(CMSToolbar):
    """
    Enable the page menu on all views of 'Mijn Uitkeringen'.

    The CMS disables the menu below the root of an apphook, but the views of this
    app are tabs of the same page.
    """

    def populate(self):
        page = self.request.current_page
        if not page or page.application_urls != SSDApphook.__name__:
            return

        if page_menu := self.toolbar.get_menu(PAGE_MENU_IDENTIFIER):
            page_menu.disabled = False
