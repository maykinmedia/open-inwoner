from django.utils.translation import gettext_lazy as _

from cms.app_base import CMSApp
from cms.apphook_pool import apphook_pool

from open_inwoner.cms.navigation.manifest import AppNavigation, PageDefaults, Section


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
        sections=(
            Section(
                "zelftest",
                _("Zelftest"),
                "products:questionnaire_list",
                routes=frozenset({"products:root_step", "products:descendent_step"}),
                requires="zelftest_available",
            ),
        ),
        # the topics are listed in the main menu on their own
        defaults=PageDefaults(in_main_menu=False, menu_icon="description"),
    )

    def get_urls(self, page=None, language=None, **kwargs):
        return ["open_inwoner.cms.products.urls"]
