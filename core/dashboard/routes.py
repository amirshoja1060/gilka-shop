from django.urls import include, path

urlpatterns = [
    path('shop/', include('shop.urls')),
    path('blog/', include('blog.urls')),
    path('orders/', include('orders.urls')),
    path('dashboard/', include('dashboard.urls')),
]
