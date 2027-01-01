from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.crypto import constant_time_compare

from .cart import CartError, load
from .models import Order, OrderLine
from shop.models import Product, Variant


@transaction.atomic
def place(session, user, quote, address):
    key = session.get('checkout_key')
    basket = load(session, lock=True)
    customer = user if user.is_authenticated else None
    if not key or not basket.ready or not constant_time_compare(
            quote, basket.signature(key, customer.pk if customer else None)):
        raise CartError('اقلام، قیمت یا موجودی تغییر کرده است. سبد را دوباره بررسی کنید.')
    # An anonymous request must not reserve inventory indefinitely. Fulfilment
    # begins only after an operator confirms the entire order under row locks.
    order, created = Order.objects.get_or_create(checkout_key=key, defaults={
        'user': customer, 'guest': customer is None, 'subtotal': basket.subtotal,
        **{k: address[k] for k in ('full_name', 'phone_number', 'province', 'city', 'postal_code', 'address')},
    })
    if not created:
        raise CartError('این سبد قبلاً ثبت شده است؛ سفارش دیگری ساخته نشد.')
    for row in basket.lines:
        row.order = order
    OrderLine.objects.bulk_create(basket.lines)
    return order


@transaction.atomic
def handle(actor, pk, action, expected):
    if not actor.has_perm('orders.manage_order'):
        raise PermissionDenied
    order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
    status = Order.Status
    if expected != order.status or order.status == status.CANCELLED:
        raise CartError('وضعیت سفارش تغییر کرده است. صفحه را به‌روز کنید.')
    if action == 'confirm' and order.status == status.REQUESTED:
        target, sign = status.CONFIRMED, -1
    elif action == 'cancel':
        target, sign = status.CANCELLED, int(order.status == status.CONFIRMED)
    else:
        raise CartError('تغییر وضعیت مجاز نیست.')
    if sign:
        amounts = dict(order.lines.values_list('variant_id', 'quantity'))
        # Follow checkout's product -> variant order, including archived products
        # when returning inventory after cancellation.
        product_ids = Variant.objects.filter(pk__in=amounts).values('product_id')
        list(Product.objects.filter(pk__in=product_ids).order_by('pk')
             .select_for_update().values_list('pk', flat=True))
        variants = (Variant.objects.filter(pk__in=amounts).order_by('pk')
                    .select_related('product').select_for_update(of=('self',)))
        for item in variants:
            item.stock += sign * amounts[item.pk]
            if sign < 0 and (item.stock < 0 or not item.active or item.product.archived or not item.product.live_id):
                raise CartError(f'بستهٔ {item.sku} فعال نیست یا موجودی کافی ندارد.')
            if item.stock > 2147483647:
                raise CartError('موجودی پس از برگشت از سقف مجاز بیشتر می‌شود.')
            item.save(update_fields=['stock', 'updated'])
    order.status, order.handled_by = target, actor
    order.save(update_fields=['status', 'handled_by', 'updated'])
