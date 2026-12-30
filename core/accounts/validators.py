import re
from django.core.exceptions import ValidationError


def validate_iranian_cellphone_number(value):
    if not re.fullmatch(r'09[0-9]{9}', str(value)):
        raise ValidationError('شماره موبایل معتبر وارد کنید؛ مثال: 09123456789', code='invalid_phone')


def normalize_phone(value):
    digits = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')
    phone = str(value or '').strip().translate(digits).replace(' ', '').replace('-', '')
    phone = re.sub(r'^(?:\+98|0098)', '0', phone)
    validate_iranian_cellphone_number(phone)
    return phone
