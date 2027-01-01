from django.urls import path
from . import customer, manager, seller

app_name = 'dashboard'
urlpatterns = [
    path('', customer.home, name='home'),
    path('profile/', customer.profile, name='profile'),
    path('orders/', customer.orders, name='orders'),
    path('seller/<str:kind>/', seller.listing, name='mine'),
    path('seller/<str:kind>/new/', seller.edit, name='new'),
    path('seller/<str:kind>/<int:pk>/', seller.edit, name='edit'),
    path('seller/<str:kind>/<int:pk>/action/', seller.transition, name='transition'),
    path('manager/review/<str:kind>/', manager.queue, name='queue'),
    path('manager/review/<str:kind>/<int:pk>/', manager.review, name='review'),
    path('manager/orders/', manager.orders, name='manage'),
    path('manager/orders/<int:pk>/', manager.process, name='process'),
    path('manager/inventory/', manager.inventory, name='inventory'),
    path('manager/inventory/<int:product>/new/', manager.pack, name='add-pack'),
    path('manager/inventory/<int:product>/<int:pk>/', manager.pack, name='pack'),
]
