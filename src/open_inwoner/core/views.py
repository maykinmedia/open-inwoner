from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils.translation import gettext as _

from open_inwoner.accounts.models import User
from open_inwoner.pdc.models.category import Category
from open_inwoner.utils.views import get_cms_page_title


def _get_category_data_for_user(cat: Category, user: User) -> dict:
    return {
        "category": cat,
        "sub_categories": [
            _get_category_data_for_user(child, user)
            for child in cat.get_children()
            .filter(published=True)
            .visible_for_user(user)
        ],
        "products": cat.products.filter(published=True),
    }


def sitemap(request: HttpRequest) -> HttpResponse:
    """
    The sitemap: the pages set to be in it as the page tree, in groups
    (`site_navigation.sitemap`, from the context processor), followed by the
    topics tree.
    """
    template_name = "pages/sitemap/sitemap.html"

    # Add onderwerpen/categories
    root_categories = (
        Category.get_root_nodes().published().visible_for_user(request.user)
    )
    context = {
        "page_title": get_cms_page_title(request, _("Sitemap")),
        "category_nodes": [
            _get_category_data_for_user(category, request.user)
            for category in root_categories
        ],
    }

    return render(request, template_name, context)
