from django import template
from django.template import Context

from open_inwoner.cms.navigation.services import RequestNavigation

register = template.Library()


@register.simple_tag(takes_context=True)
def react_sidenav_data(context: Context) -> list[dict]:
    """
    Serialise the main menu for the React SideNavModule (the desktop sidebar);
    nothing where the desktop sidebar isn't shown.
    """
    navigation = RequestNavigation.from_context(context)
    if not navigation.show_desktop_sidebar:
        return []
    return [
        {
            "href": item.href,
            "label": item.label,
            "icon": item.icon,
            "current": item.current,
            "counter": item.counter,
        }
        for item in navigation.main_menu
    ]
