from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from orders.cart import CartError
from orders.models import Order
from orders.services import handle
from publishing.selectors import live
from publishing.services import Conflict, decide
from shop.models import Product, Variant
from .common import review_queue, screen, section
from .forms import PackForm


@login_required
@require_GET
def queue(request, kind):
    model, _, label = section(request, kind, 'review')
    rows = review_queue(request.user, model)
    return screen(request, 'entries', rows=rows, reviewing=True, kind=kind, label=label)


@login_required
@require_POST
def review(request, kind, pk):
    model, _, _ = section(request, kind, 'review')
    try:
        decide(request.user, model, pk, request.POST.get('expected'),
               request.POST.get('decision'), request.POST.get('note', ''))
    except Conflict:
        messages.error(request, 'نسخه را بررسی کنید. برای رد درخواست، توضیح لازم است.')
    else:
        messages.success(request, 'نتیجه بررسی ثبت شد.')
    return redirect('dashboard:queue', kind)


@login_required
@permission_required('orders.manage_order', raise_exception=True)
@require_GET
def orders(request):
    rows = Order.objects.prefetch_related('lines')
    state = request.GET.get('state', '')
    if state in Order.Status.values:
        rows = rows.filter(status=state)
    return screen(request, 'orders', rows=rows, managing=True, states=Order.Status.choices, state=state)


@login_required
@permission_required('orders.manage_order', raise_exception=True)
@require_POST
def process(request, pk):
    try:
        handle(request.user, pk, request.POST.get('action'), request.POST.get('expected'))
    except CartError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, 'وضعیت سفارش ثبت شد.')
    return redirect('dashboard:manage')


@login_required
@permission_required('shop.manage_variant', raise_exception=True)
@require_GET
def inventory(request):
    return screen(request, 'inventory', rows=live(Product).prefetch_related('variants'))


@login_required
@permission_required('shop.manage_variant', raise_exception=True)
@require_http_methods(['GET', 'POST'])
@transaction.atomic
def pack(request, product, pk=None):
    products, variants = live(Product), Variant.objects.all()
    if request.method == 'POST':
        products = products.select_for_update(of=('self',))
        variants = variants.select_for_update()
    item = get_object_or_404(products, pk=product)
    variant = get_object_or_404(variants, pk=pk, product=item) if pk is not None else Variant(product=item)
    form = PackForm(request.POST if request.method == 'POST' else None, instance=variant)
    if form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error(None, 'شناسه کالا یا نوع بسته تکراری است.')
        else:
            messages.success(request, 'موجودی و قیمت ذخیره شد.')
            return redirect('dashboard:inventory')
    return screen(request, 'form', form=form, heading='بسته‌بندی • ' + item.live.title)
