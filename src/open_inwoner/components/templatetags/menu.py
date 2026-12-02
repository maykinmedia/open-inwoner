from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def react_sidenav_data(context) -> list[dict]:
    """Serialise the sidenav items for the React SideNavModule component."""
    return [
        {
            "href": item.href,
            "label": item.label,
            "icon": item.icon,
            "current": item.current,
            "counter": item.counter,
        }
        for item in context["navigation"].sidenav
    ]
