from django.urls import include, path

# Minimal URL configuration for CMS tests
urlpatterns = [
    path("", include("cms.urls")),
]
