from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path, reverse_lazy
from django.views.generic import CreateView
from .forms import PhoneLoginForm, RegistrationForm

app_name = 'accounts'

urlpatterns = [
    path('login/', LoginView.as_view(template_name='accounts/auth.html',
                                    authentication_form=PhoneLoginForm), name='login'),
    path('register/', CreateView.as_view(template_name='accounts/auth.html',
         form_class=RegistrationForm, extra_context={'register': True},
         success_url=reverse_lazy('accounts:login')), name='register'),
    path(
        "logout/",
        LogoutView.as_view(
            next_page=reverse_lazy("website:index")
        ),
        name="logout",
    ),
]
