from django import template
from django.urls import translate_url

register = template.Library()


@register.simple_tag(takes_context=True, name="translate_url")
def translated(context, code):
    """This page's path in another language. Empty for pages that have none."""
    request = context.get("request")
    if not request or not getattr(request, "resolver_match", None):
        return ""
    return translate_url(request.path, code)
