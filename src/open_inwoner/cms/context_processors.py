from django.http import HttpRequest

from open_inwoner.cms.navigation.services import CONTEXT_NAME, RequestNavigation


def site_navigation(request: HttpRequest) -> dict[str, RequestNavigation]:
    """
    add the navigation for all menus to the context, as ``site_navigation``

    Lazy on purpose: building a menu walks the CMS menu tree and queries the
    database, which should not happen on requests that never render it, such
    as the admin. `RequestNavigation` only builds a list on first use.
    """
    return {CONTEXT_NAME: RequestNavigation(request)}
