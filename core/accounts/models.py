from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from .validators import normalize_phone, validate_iranian_cellphone_number


class UserType(models.IntegerChoices):
    customer = 1, 'مشتری'
    admin = 2, 'مدیر'
    superuser = 3, 'مدیر کل'


class UserManager(BaseUserManager):
    def get_by_natural_key(self, username):
        try:
            phone = normalize_phone(username)
        except ValidationError:
            raise self.model.DoesNotExist from None
        return self.get(phone_number=phone)

    def create_user(self, phone_number, password, **extra_fields):
        if not password:
            raise ValueError('رمز عبور الزامی است.')
        user = self.model(phone_number=normalize_phone(phone_number), **extra_fields)
        user.set_password(password)
        with transaction.atomic(using=self.db):
            user.save(using=self.db)
        return user

    def create_superuser(self, phone_number, password, **extra_fields):
        for field in ('is_staff', 'is_superuser', 'is_active'):
            if extra_fields.setdefault(field, True) is not True:
                raise ValueError(f'{field} must be True')
        extra_fields['type'] = UserType.superuser
        return self.create_user(phone_number, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    phone_number = models.CharField('شماره موبایل', max_length=11, unique=True,
                                    validators=[validate_iranian_cellphone_number])
    email = models.EmailField('ایمیل', unique=True, null=True, blank=True)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_verified = models.BooleanField(default=False)
    type = models.IntegerField(choices=UserType.choices, default=UserType.customer)
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)
    USERNAME_FIELD = 'phone_number'
    REQUIRED_FIELDS = []
    objects = UserManager()

    def save(self, *args, **kwargs):
        self.phone_number = normalize_phone(self.phone_number)
        self.email = UserManager.normalize_email((self.email or '').strip()) or None
        super().save(*args, **kwargs)

    def __str__(self):
        return self.phone_number


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='user_profile')
    first_name = models.CharField(max_length=255, blank=True)
    last_name = models.CharField(max_length=255, blank=True)
    image = models.ImageField(upload_to='profile/', default='profile/default.png', blank=True)
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    def get_fullname(self):
        return f'{self.first_name} {self.last_name}'.strip() or 'کاربر جدید'

    def __str__(self):
        return self.get_fullname()


@receiver(post_save, sender=User)
def create_profile(sender, instance, created, raw, using, **kwargs):
    if created and not raw:
        Profile.objects.using(using).get_or_create(user=instance)
