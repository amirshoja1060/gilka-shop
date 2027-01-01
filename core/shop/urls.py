from django.urls import path
from publishing import views
from .models import Product

app_name = 'shop'
urlpatterns = [
    path('', views.listing, {'model': Product}, name='list'),
    path('<int:pk>/', views.detail, {'model': Product}, name='detail'),
]
