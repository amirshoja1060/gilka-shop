from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.views.decorators.http import require_GET, require_http_methods

from accounts.models import Profile
from orders.models import Order
from .common import screen
from .forms import ProfileForm


@login_required
@require_GET
def home(request):
    orders = Order.objects.filter(user=request.user, guest=False)
    return screen(request, 'home', recent=orders[:3], total=orders.count(),
                  pending=orders.filter(status=Order.Status.REQUESTED).count())


@login_required
@require_GET
def orders(request):
    rows = Order.objects.filter(user=request.user, guest=False).prefetch_related('lines')
    return screen(request, 'orders', rows=rows)


@login_required
@require_http_methods(['GET', 'POST'])
def profile(request):
    profile = getattr(request.user, 'user_profile', None) or Profile(user=request.user)
    form = ProfileForm(request.POST if request.method == 'POST' else None, instance=profile)
    if form.is_valid():
        form.save()
        messages.success(request, 'اطلاعات شما ذخیره شد.')
        return redirect('dashboard:home')
    return screen(request, 'form', form=form, heading='ویرایش مشخصات')
