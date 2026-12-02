from django.core.exceptions import ObjectDoesNotExist
from django.http import HttpRequest

from cms.models import Page
from menus.base import Modifier, NavigationNode
from menus.menu_pool import menu_pool

from open_inwoner.cms.extensions.constants import IndicatorChoices
from open_inwoner.cms.extensions.models import CommonExtension
from open_inwoner.cms.extensions.services import page_hidden_for_user


def lookup_plan_contacts(request, namespace) -> int:
    if request.user.is_authenticated:
        return request.user.get_plan_contact_new_count()
    return 0


def lookup_inbox_messages(request, namespace) -> int:
    if request.user.is_authenticated:
        return request.user.get_new_messages_total()
    return 0


menu_indicator_lookups = {
    IndicatorChoices.plan_new_contacts: lookup_plan_contacts,
    IndicatorChoices.inbox_new_messages: lookup_inbox_messages,
}


class MenuModifier(Modifier):
    default_common = CommonExtension()

    def modify(
        self,
        request: HttpRequest,
        nodes: list[NavigationNode],
        namespace: str | None,
        root_id: str | None,
        post_cut: bool,
        breadcrumb: bool,
    ) -> list[NavigationNode]:
        if post_cut:
            page_nodes = {n.id: n for n in nodes if n.attr["is_page"]}
            pages = Page.objects.filter(id__in=page_nodes.keys()).select_related(
                "commonextension"
            )

            for page in pages:
                node = page_nodes[page.id]
                try:
                    ext = page.commonextension
                except ObjectDoesNotExist:
                    ext = self.default_common

                # keep this if we need it for templates
                node.common = ext

                if page_hidden_for_user(ext, request.user):
                    nodes.remove(node)
                    continue

                # check if we got indicator lookups
                indicator_lookup = menu_indicator_lookups.get(ext.menu_indicator)
                if indicator_lookup:
                    node.indicator = indicator_lookup(request, namespace)
                else:
                    node.indicator = 0

        return nodes


menu_pool.register_modifier(MenuModifier)
