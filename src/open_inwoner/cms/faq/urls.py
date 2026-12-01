from django.urls import path

from open_inwoner.pdc.views import FAQView

app_name = "faq"

urlpatterns = [
    path("", FAQView.as_view(), name="index"),
]
