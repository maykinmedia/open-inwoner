from django.urls import include, path
from django.views.generic import TemplateView

# Profile URLs (needed for exclude_urls_from_menu check)
profile_patterns = [
    path("detail/", TemplateView.as_view(), name="detail"),
]

# Products URLs (needed for the mobile menu replacement check)
products_patterns = [
    path("", TemplateView.as_view(), name="category_list"),
]

# Minimal URL configuration for CMS tests
urlpatterns = [
    # Add profile namespace to prevent NoReverseMatch in exclude_urls_from_menu
    path("profile/", include((profile_patterns, "profile"), namespace="profile")),
    path(
        "onderwerpen/",
        include((products_patterns, "products"), namespace="products"),
    ),
    # Add FAQ URL for extra menu items
    path("faq/", TemplateView.as_view(), name="general_faq"),
    # CMS URLs (must be last to catch all remaining patterns)
    path("", include("cms.urls")),
]
