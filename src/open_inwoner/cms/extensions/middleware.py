from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from open_inwoner.cms.navigation.manifest import classify, qualified_url_name
from open_inwoner.cms.navigation.services import section_href

from .services import get_common_extension, may_access, section_page_extensions


class PageAccessMiddleware:
    """
    Block CMS pages for users below the page's access level: anonymous users are
    sent to the login page, logged-in users to the homepage (as the views that
    require DigiD or eHerkenning do).

    For an apphook page, this covers every view of the app except its flows:
    steps a user must be able to finish (e.g. completing the registration),
    whatever the page's level. The views of a section are also covered by the
    level of the pages standing for that section.

    A page standing for a section leads there: its own path redirects to the
    section's entry view.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        if match is None or "admin" in match.namespaces:
            return None

        # a lazy object, so `is None` doesn't work
        page = getattr(request, "current_page", None)
        on_page = bool(page) and request.path == page.get_absolute_url()
        route = classify(qualified_url_name(match))

        extensions = []
        if page and (on_page or self._is_app_view(page, route)):
            extensions.append(get_common_extension(page))
        if route.section and not route.is_flow:
            extensions += section_page_extensions(route.section)

        user = request.user
        if not user.is_staff and not all(may_access(ext, user) for ext in extensions):
            return self._deny(request, page)

        if on_page and (extension := get_common_extension(page)) and extension.section:
            # a page at the section's own path is current there too: the app's
            # view serves it, so leading on would loop
            if (href := section_href(extension.section)) and href != request.path:
                return redirect(href)
        return None

    @staticmethod
    def _is_app_view(page, route) -> bool:
        """Whether the view is one of the app of `page` that isn't a flow."""
        return route.app == page.application_urls and not route.is_flow

    @staticmethod
    def _deny(request, page):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if page and page.is_home:
            # redirecting to the homepage would loop
            raise PermissionDenied
        return redirect("pages-root")
