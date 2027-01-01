from django import forms
from accounts.models import Profile
from shop.models import Revision, Variant


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ('first_name', 'last_name')
        labels = {'first_name': 'نام', 'last_name': 'نام خانوادگی'}


class ContentForm(forms.Form):
    expected = forms.IntegerField(required=False, widget=forms.HiddenInput)
    title = forms.CharField(label='عنوان', max_length=160)
    body = forms.CharField(label='متن', max_length=30000, widget=forms.Textarea(attrs={'rows': 9}))


class ProductForm(forms.ModelForm):
    expected = forms.IntegerField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = Revision
        fields = Revision.content_fields
        labels = {'title': 'نام محصول', 'body': 'توضیحات محصول'}
        widgets = {
            'body': forms.Textarea(attrs={'rows': 4}),
            'features': forms.Textarea(attrs={'rows': 3, 'placeholder': 'هر ویژگی در یک خط، مثلاً رنگ: کهربایی'}),
            'category': forms.TextInput(attrs={'list': 'tea-categories'}),
            'grade': forms.TextInput(attrs={'placeholder': 'مثلاً سرگل ممتاز'}),
            'pack_label': forms.TextInput(attrs={'placeholder': 'مثلاً ۵۰۰ گرم'}),
            'image': forms.FileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['grade'].required = True
        self.fields['price'].required = self.fields['pack_label'].required = True

    def clean_image(self):
        photo = self.cleaned_data.get('image')
        if 'image' in self.files and photo and (photo.size > 5242880 or photo.image.format not in ('JPEG', 'PNG', 'WEBP')):
            raise forms.ValidationError('عکس باید JPEG، PNG یا WebP و حداکثر ۵ مگابایت باشد.')
        return photo


class ArticleForm(ContentForm):
    summary = forms.CharField(label='چکیده (اختیاری)', max_length=350, required=False,
                              widget=forms.Textarea(attrs={'rows': 3}))
    field_order = ('title', 'summary', 'body')


class PackForm(forms.ModelForm):
    stamp = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = Variant
        fields = ('sku', 'label', 'price', 'stock', 'active')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['sku'].disabled = True
            self.initial['stamp'] = self.instance.updated.isoformat()

    def clean(self):
        data = super().clean()
        if self.instance.pk and data.get('stamp') != self.instance.updated.isoformat():
            raise forms.ValidationError('اطلاعات بسته تغییر کرده؛ صفحه را دوباره باز کنید.')
        return data
