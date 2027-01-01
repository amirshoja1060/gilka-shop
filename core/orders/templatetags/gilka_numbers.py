from django import template

register = template.Library()
DIGITS = str.maketrans('0123456789,', '۰۱۲۳۴۵۶۷۸۹٬')


@register.filter
def fa_number(value):
    if value is None:
        return ''
    return format(int(value), ',').translate(DIGITS)
