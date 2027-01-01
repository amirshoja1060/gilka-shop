from django import forms
from accounts.validators import normalize_phone
from .models import Order


class CheckoutForm(forms.ModelForm):
    phone_number = forms.CharField(label='موبایل گیرنده', max_length=24,
        widget=forms.TextInput(attrs={'dir': 'ltr', 'inputmode': 'tel', 'autocomplete': 'tel'}))
    postal_code = forms.RegexField(label='کد پستی ده‌رقمی', regex=r'\A[0-9۰-۹٠-٩]{10}\Z',
        widget=forms.TextInput(attrs={'dir': 'ltr', 'inputmode': 'numeric', 'autocomplete': 'postal-code'}))
    quote = forms.CharField(widget=forms.HiddenInput, max_length=128)

    class Meta:
        model = Order
        fields = ('full_name', 'phone_number', 'province', 'city', 'address', 'postal_code')
        widgets = {'address': forms.Textarea(attrs={'rows': 3})}

    def clean_phone_number(self):
        return normalize_phone(self.cleaned_data['phone_number'])

    def clean_postal_code(self):
        return ''.join(str(int(d)) for d in self.cleaned_data['postal_code'])


class TrackingForm(forms.Form):
    code = forms.UUIDField(label='کد خصوصی پیگیری', widget=forms.TextInput(
        attrs={'dir': 'ltr', 'autocomplete': 'off', 'maxlength': 36}))
    phone = forms.CharField(label='موبایل گیرنده', max_length=24,
        widget=forms.TextInput(attrs={'dir': 'ltr', 'inputmode': 'tel'}))

    def clean_phone(self):
        return normalize_phone(self.cleaned_data['phone'])
