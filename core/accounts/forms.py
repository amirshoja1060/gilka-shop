from django import forms
from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm, UserChangeForm
from .models import User
from .validators import normalize_phone


class PhoneField(forms.CharField):
    def __init__(self, **kwargs):
        super().__init__(label='شماره موبایل', max_length=32, widget=forms.TextInput(attrs={
            'dir': 'ltr', 'inputmode': 'tel', 'autocomplete': 'username', 'placeholder': '09123456789',
        }), **kwargs)

    def to_python(self, value):
        value = super().to_python(value)
        return normalize_phone(value) if value else value


class PhoneLoginForm(AuthenticationForm):
    username = PhoneField()
    error_messages = {**AuthenticationForm.error_messages,
                      'invalid_login': 'شماره موبایل یا رمز عبور صحیح نیست.'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs['maxlength'] = 32


class RegistrationForm(BaseUserCreationForm):
    phone_number = PhoneField()

    class Meta:
        model = User
        fields = ('phone_number',)


class AdminChangeForm(UserChangeForm):
    phone_number = PhoneField()

    class Meta(UserChangeForm.Meta):
        model = User

    def clean(self):
        data = super().clean()
        if 'phone_number' in self.changed_data:
            self.instance.is_verified = False
        return data
