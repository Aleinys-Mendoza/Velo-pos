from decimal import Decimal, InvalidOperation
from django import template

register = template.Library()


@register.filter
def money(value):
    """Formatea número como moneda COP: 20000 -> 20.000"""
    if value is None or value == '':
        return '0'
    try:
        n = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return value
    # quitar decimales si son .00
    if n == n.to_integral_value():
        s = str(int(n.quantize(Decimal('1'))))
        dec = ''
    else:
        q = n.quantize(Decimal('0.01'))
        s, dec = str(q).split('.')
        dec = ',' + dec.rstrip('0')
    sign = ''
    if s.startswith('-'):
        sign = '-'
        s = s[1:]
    # separador de miles con punto
    parts = []
    while s:
        parts.append(s[-3:])
        s = s[:-3]
    return sign + '.'.join(reversed(parts)) + dec
