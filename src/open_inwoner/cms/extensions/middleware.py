from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .services import get_common_extension, may_access


class PageAccessMiddleware:
    """
    Block CMS pages for users below the page's access level: anonymous users are
    sent to the login page, logged-in users to the homepage (as the views that
    require DigiD or eHerkenning do).

    Only the page's own address is checked. The other views of an apphook page
    keep their own checks: some of them are steps a user must be able to
    finish (e.g. completing the registration), whatever the page's level.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        user = request.user
        if user.is_staff:
            return None

        match = request.resolver_match
        if match is not None and "admin" in match.namespaces:
            return None

        # a lazy object, so `is None` doesn't work
        page = getattr(request, "current_page", None)
        if not page or request.path != page.get_absolute_url():
            return None

        if may_access(get_common_extension(page), user):
            return None

        if not user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if page.is_home:
            # redirecting to the homepage would loop
            raise PermissionDenied
        return redirect("pages-root")
