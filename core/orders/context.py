from django.urls import reverse


def navigation(request):
    return {
        'cart': request.session.get('basket', {}),
        'login_url': reverse('accounts:login'),
        'cart_url': reverse('orders:cart'),
        'orders_url': reverse('dashboard:orders'),
        'profile_url': reverse('dashboard:home'),
        'search_url': reverse('shop:list'),
    }
