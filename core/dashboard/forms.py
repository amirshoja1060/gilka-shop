from django.forms import ModelForm
from accounts.models import Profile

class ProfileForm(ModelForm):
    class Meta:
        model=Profile
        fields=('first_name','last_name')
        labels={'first_name':'نام','last_name':'نام خانوادگی'}
