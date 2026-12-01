from django.urls import path

from open_inwoner.core.views import sitemap

app_name = "sitemap"

urlpatterns = [
    path("", sitemap, name="index"),
]
