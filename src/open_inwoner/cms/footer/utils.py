from cms.models import Page

from open_inwoner.cms.sitemap.cms_apps import SitemapApphook
from open_inwoner.cms.utils.page_display import get_published_apphook_page
from open_inwoner.configurations.models import SiteConfiguration


def get_footer_cms_pages() -> list[Page]:
    """
    Return the footer pages from the site configuration, followed by the
    sitemap page if it is published and not already listed.
    """
    pages = SiteConfiguration.get_solo().get_ordered_cms_pages()

    sitemap_page = get_published_apphook_page(SitemapApphook)
    if sitemap_page and sitemap_page not in pages:
        pages.append(sitemap_page)

    return pages
