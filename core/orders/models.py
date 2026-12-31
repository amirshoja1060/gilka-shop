import uuid

from django.conf import settings
from django.db import models


class Order(models.Model):
    class Status(models.TextChoices):
        REQUESTED = 'requested', 'در انتظار تأیید موجودی'
        CONFIRMED = 'confirmed', 'موجودی تأیید شد'
        CANCELLED = 'cancelled', 'لغو شد'

    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    checkout_key = models.UUIDField(unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                             on_delete=models.SET_NULL, related_name='orders')
    guest = models.BooleanField(editable=False)
    full_name = models.CharField('نام و نام خانوادگی', max_length=150)
    phone_number = models.CharField('موبایل گیرنده', max_length=11)
    province = models.CharField('استان', max_length=80)
    city = models.CharField('شهر', max_length=80)
    address = models.CharField('نشانی دقیق', max_length=600)
    postal_code = models.CharField('کد پستی ده‌رقمی', max_length=10)
    subtotal = models.PositiveBigIntegerField('جمع کالاها (تومان)')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    handled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                   related_name='+')

    class Meta:
        ordering = ('-pk',)
        default_permissions = ()
        permissions = [('manage_order', 'بررسی و لغو سفارش‌ها')]
        constraints = [
            models.CheckConstraint(condition=models.Q(guest=False) | models.Q(user__isnull=True),
                                   name='orders_guest_unlinked'),
            models.CheckConstraint(condition=models.Q(subtotal__gt=0), name='orders_positive_total'),
            models.CheckConstraint(condition=models.Q(status__in=['requested', 'confirmed', 'cancelled']),
                                   name='orders_known_status'),
        ]


class OrderLine(models.Model):
    order = models.ForeignKey(Order, related_name='lines', on_delete=models.CASCADE)
    variant = models.ForeignKey('shop.Variant', on_delete=models.PROTECT)
    sku = models.CharField(max_length=60)
    title = models.CharField(max_length=160)
    label = models.CharField(max_length=100)
    unit_price = models.PositiveBigIntegerField()
    quantity = models.PositiveSmallIntegerField()

    @property
    def amount(self):
        return self.unit_price * self.quantity

    class Meta:
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=['order', 'variant'], name='orders_unique_line'),
            models.CheckConstraint(condition=models.Q(quantity__gt=0, unit_price__gt=0),
                                   name='orders_positive_line'),
        ]
