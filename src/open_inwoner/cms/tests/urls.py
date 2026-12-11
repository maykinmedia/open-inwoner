from django.urls import include, path

from open_inwoner.urls import urlpatterns as root_urlpatterns

urlpatterns = [
    path("cases/", include("open_inwoner.cms.cases.urls")),
    path("profile/", include("open_inwoner.cms.profile.urls")),
    path("products/", include("open_inwoner.cms.products.urls")),
    path("inbox/", include("open_inwoner.cms.inbox.urls")),
    path("collaborate/", include("open_inwoner.cms.collaborate.urls")),
    path("uitkeringen/", include("open_inwoner.cms.benefits.urls")),
    path("faq/", include("open_inwoner.cms.faq.urls")),
    path("sitemap/", include("open_inwoner.cms.sitemap.urls")),
    path("openklant/", include("open_inwoner.openklant.urls")),
    path("mijn_afval/", include("open_inwoner.mijn_afval.urls")),
] + root_urlpatterns
