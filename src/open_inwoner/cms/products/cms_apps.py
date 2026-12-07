from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.navigation.manifest import AppNavigation


@apphook_pool.register
class ProductsApphook(CMSApp):
    app_name = "products"
    name = _("Products Application")

    navigation = AppNavigation(
        help_texts={
            "products:category_list": "theme_help_text",
            "products:category_product_detail": "product_help_text",
            "products:product_detail": "product_help_text",
            "products:product_form": "product_help_text",
            "products:questionnaire_list": "questionnaire_help_text",
        },
    )

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.products.urls"]
