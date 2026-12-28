"""
Find the app config of the CMS page that is being rendered.

Replaces `get_app_instance` and `AppConfigMixin` of `aldryn_apphooks_config`. Those
derive the namespace from the URL of the request, but the CMS renders pages in edit
and preview mode on URLs of its own (in the `admin` namespace), so there they don't
find the app config.
"""

from django.http import HttpRequest

from aldryn_apphooks_config.models import AppHookConfig
from cms.apphook_pool import apphook_pool


def get_page_app_config(request: HttpRequest) -> tuple[str, AppHookConfig | None]:
    """
    Return the namespace and the app config of the current page's apphook.

    The namespace is empty if the current page has no apphook with an app config.
    """
    page = getattr(request, "current_page", None)
    if not page or not page.application_urls:
        return "", None

    app = apphook_pool.get_apphook(page.application_urls)
    if not app.app_config:
        return "", None

    # the CMS falls back to the app name in the same way
    namespace = page.application_namespace or app.app_name
    return namespace, app.get_config(namespace)


class PageAppConfigMixin:
    """
    Set the `namespace` and app `config` of the current page on the view.
    """

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.namespace, self.config = get_page_app_config(request)
        request.current_app = self.namespace
