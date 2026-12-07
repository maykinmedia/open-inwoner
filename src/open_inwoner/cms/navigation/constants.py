"""
The apphooks and ids the menus are built from. They belong to the
code, not to a deployment: values an installation can configure reach the
builders through ``types.NavigationSettings``.

Pages are matched on their apphook rather than on the URL name their address
resolves to: the apphook is stored on the page, whereas its URL names only
resolve once the apphook URLs are loaded.
"""

from open_inwoner.cms.products.cms_apps import ProductsApphook
from open_inwoner.cms.profile.cms_apps import ProfileApphook
from open_inwoner.cms.sitemap.cms_apps import SitemapApphook

# The page whose children make up the main menu
HOME_REVERSE_ID = "home"

# Pages in the account menu instead of the main menu
ACCOUNT_APPHOOKS = frozenset({ProfileApphook.__name__})

# Pages reached through the footer only: never in the main menu, at any level
# and whatever their page settings
FOOTER_ONLY_APPHOOKS = frozenset({SitemapApphook.__name__})

# The page that lists the topics: menus show the topics there
TOPICS_PAGE_APPHOOK = ProductsApphook.__name__

# The views of the CMS toolbar that render a page in edit, preview or structure
# mode, at an admin URL instead of the page's own
CMS_RENDER_VIEW_NAMES = frozenset(
    {
        "admin:cms_placeholder_render_object_edit",
        "admin:cms_placeholder_render_object_preview",
        "admin:cms_placeholder_render_object_structure",
    }
)
