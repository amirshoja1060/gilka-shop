from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from .cart import CartError, change, load
from .forms import CheckoutForm, TrackingForm
from .models import Order
from .services import place


@never_cache
@require_GET
def cart(request):
    return render(request, 'orders/cart.html', {'basket': load(request.session)})


@require_POST
def update(request, pk):
    try:
        if 'pack' in request.POST:
            from shop.models import Variant
            selected = int(request.POST['pack'])
            if not 0 < selected <= 2**63 - 1 or not Variant.objects.filter(
                    pk=selected, product_id=Variant.objects.filter(pk=pk).values('product_id')[:1]).exists():
                raise ValueError
            pk = selected
        if pk > 2**63 - 1:
            raise ValueError
        qty = 1 if request.POST.get('action') == 'remove' else int(request.POST.get('quantity', '1'))
        change(request.session, pk, request.POST.get('action'), qty)
    except ValueError:
        messages.error(request, 'ورودی نامعتبر است.')
    except CartError as error:
        messages.error(request, str(error))
    return redirect('orders:cart')


@never_cache
@sensitive_post_parameters()
@require_http_methods(['GET', 'POST'])
def checkout(request):
    basket = load(request.session)
    key = request.session.get('checkout_key')
    if not key or not basket.ready:
        messages.error(request, 'قبل از ثبت سفارش، سبد خرید را بررسی کنید.')
        return redirect('orders:cart')
    user = request.user
    initial = {'quote': basket.signature(key, user.pk)}
    if user.is_authenticated:
        initial['phone_number'] = user.phone_number
        profile = getattr(user, 'user_profile', None)
        if profile:
            initial['full_name'] = f'{profile.first_name} {profile.last_name}'.strip()
    form = CheckoutForm(request.POST if request.method == 'POST' else None, initial=initial)
    if form.is_valid():
        try:
            order = place(request.session, user, form.cleaned_data['quote'], form.cleaned_data)
        except CartError as error:
            messages.error(request, str(error))
            return redirect('orders:cart')
        request.session.pop('basket', None)
        request.session.pop('checkout_key', None)
        # Render once rather than storing a guest credential in a URL or browser history.
        return render(request, 'orders/result.html', {'order': order, 'created': True})
    return render(request, 'orders/checkout.html', {'form': form, 'basket': basket})


@never_cache
@sensitive_post_parameters()
@require_http_methods(['GET', 'POST'])
def track(request):
    form = TrackingForm(request.POST if request.method == 'POST' else None)
    if form.is_valid():
        order = Order.objects.filter(reference=form.cleaned_data['code'],
                                     phone_number=form.cleaned_data['phone'], guest=True).first()
        if order:
            return render(request, 'orders/result.html', {'order': order})
        form.add_error(None, 'سفارش مهمانی با این مشخصات پیدا نشد.')
    return render(request, 'orders/track.html', {'form': form})
