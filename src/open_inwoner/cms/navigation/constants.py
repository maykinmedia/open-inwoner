"""
The apphooks, URL names and ids the menus are built from. They belong to the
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

# Pages reached through the footer only: never in the main menu (or the
# sidenav), at any level and whatever their page settings
FOOTER_ONLY_APPHOOKS = frozenset({SitemapApphook.__name__})

# The page that lists the topics: menus show the topics there
TOPICS_PAGE_APPHOOK = ProductsApphook.__name__

# Views that also mark a page as current, keyed by that page's URL name (detail
# views that keep the menu item of their overview active)
CURRENT_FOR_VIEW_NAMES: dict[str, frozenset[str]] = {
    "ssd:uitkeringen": frozenset(
        {"ssd:yearly_benefits_index", "ssd:monthly_benefits_index"}
    ),
}

# Views outside normal navigation: a forced step the user hasn't completed yet,
# a way out of the site, or a view revisited outside the regular flow (e.g.
# switching eHerkenning branch)
SIDENAV_HIDDEN_VIEW_NAMES = frozenset(
    {
        "kvk:branches",
        "logout_confirm",
        "profile:registration_necessary",
        "profile:email_verification_user",
    }
)
