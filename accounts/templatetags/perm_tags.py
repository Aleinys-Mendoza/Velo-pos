from django import template

register = template.Library()


@register.filter
def has_perm(user, codename):
    return user.has_permission(codename)
