from django.urls import path
from . import views

app_name = 'orders'
urlpatterns = [
    path('cart/', views.cart, name='cart'),
    path('cart/<int:pk>/', views.update, name='update'),
    path('checkout/', views.checkout, name='checkout'),
    path('track/', views.track, name='track'),
]
