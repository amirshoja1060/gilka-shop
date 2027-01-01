"""Only variant ids and quantities live in the session. Prices always come from the DB."""
import uuid
from dataclasses import dataclass

from django.core import signing

from publishing.selectors import live
from shop.models import Product, Variant
from .models import OrderLine

MAX_QUANTITY = 99
MAX_LINES = 40


class CartError(Exception):
    pass


def change(session, pk, action, quantity):
    cart = session.get('basket', {}).copy()
    key = str(pk)
    if action == 'remove':
        cart.pop(key, None)
    elif action in ('add', 'set'):
        if action == 'set' and key not in cart:
            raise CartError('این بسته دیگر در سبد نیست.')
        if not 1 <= quantity <= MAX_QUANTITY:
            raise CartError('تعداد هر بسته باید بین ۱ تا ۹۹ باشد.')
        if action == 'add':
            quantity += cart.get(key, 0)
        if key not in cart and len(cart) >= MAX_LINES:
            raise CartError('سبد حداکثر ۴۰ نوع بسته می‌پذیرد.')
        if quantity > MAX_QUANTITY or not Variant.objects.filter(
                pk=pk, product__in=live(Product), active=True, stock__gte=quantity).exists():
            raise CartError('این تعداد قابل سفارش نیست. موجودی و تعداد سبد را بررسی کنید.')
        cart[key] = quantity
    else:
        raise CartError('عملیات نامعتبر است.')
    session['basket'] = cart
    session['checkout_key'] = uuid.uuid4().hex


@dataclass
class Basket:
    lines: list
    unavailable: list
    subtotal: int

    @property
    def ready(self):
        return bool(self.lines) and not self.unavailable and self.subtotal <= 2**63 - 1

    def signature(self, key, user_id):
        items = [(r.variant_id, r.sku, r.title, r.label, r.unit_price, r.quantity) for r in self.lines]
        return signing.Signer(salt='orders.quote').signature(repr((key, user_id, items)))


def load(session, *, lock=False):
    cart = session.get('basket', {})
    ids = sorted(map(int, cart))
    products = live(Product)
    if lock:
        # Match the product -> variant lock order used by the inventory editor.
        product_ids = Variant.objects.filter(pk__in=ids).values('product_id')
        products = list(products.filter(pk__in=product_ids).order_by('pk')
                        .select_for_update(of=('self',)).values_list('pk', flat=True))
    rows = Variant.objects.filter(pk__in=ids, product__in=products, active=True).select_related(
        'product__live').order_by('pk')
    if lock:
        rows = rows.select_for_update(of=('self',))
    choices = {v.pk: v for v in rows}
    lines, unavailable = [], []
    for pk in ids:
        variant = choices.get(pk)
        qty = cart[str(pk)]
        if not variant or not 1 <= qty <= min(variant.stock, MAX_QUANTITY):
            unavailable.append((pk, variant))
            continue
        lines.append(OrderLine(variant=variant, sku=variant.sku, title=variant.product.live.title,
                               label=variant.label, unit_price=variant.price, quantity=qty))
    return Basket(lines, unavailable, sum(row.amount for row in lines))
