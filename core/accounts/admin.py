from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .forms import AdminChangeForm, RegistrationForm
from .models import User, Profile


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    add_form = RegistrationForm
    form = AdminChangeForm
    list_display = ('id', 'phone_number', 'email', 'is_active', 'is_staff', 'is_verified')
    list_filter = ('is_active', 'is_staff', 'is_superuser', 'is_verified')
    search_fields = ('phone_number', 'email', 'user_profile__last_name')
    ordering = ('-created_date',)
    readonly_fields = ('last_login', 'created_date', 'updated_date', 'is_verified')
    fieldsets = (
        (None, {'fields': ('phone_number', 'email', 'password', 'is_verified')}),
        ('دسترسی', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('تاریخ‌ها', {'fields': ('last_login', 'created_date', 'updated_date')}),
    )
    add_fieldsets = ((None, {'fields': ('phone_number', 'password1', 'password2')}),)


@admin.register(Profile)
class CustomProfileAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'first_name', 'last_name')
    search_fields = ('user__phone_number', 'first_name', 'last_name')
    list_select_related = ('user',)
    autocomplete_fields = ('user',)
