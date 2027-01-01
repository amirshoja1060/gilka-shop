from django.urls import path
from publishing import views
from .models import Post

app_name = 'blog'
urlpatterns = [
    path('', views.listing, {'model': Post}, name='list'),
    path('<int:pk>/', views.detail, {'model': Post}, name='detail'),
]
