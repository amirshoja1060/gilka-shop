from django.core.validators import MinValueValidator
from django.db import models
from publishing.models import Document, Version


class Product(Document):
    class Meta(Document.Meta):
        permissions = [('submit_product', 'ثبت محصول'), ('review_product', 'بررسی محصول')]

    def __str__(self):
        return f'#{self.pk} • {self.live.title if self.live_id else "منتشر نشده"}'


class Revision(Version):
    entry = models.ForeignKey(Product, related_name='versions', on_delete=models.CASCADE)
    content_fields = ('title', 'body')


class Variant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='variants',
                                limit_choices_to={'archived': False, 'live__isnull': False})
    sku = models.CharField('شناسه کالا', max_length=60, unique=True)
    label = models.CharField('نوع بسته', max_length=100)
    price = models.PositiveBigIntegerField('قیمت (تومان)', validators=[MinValueValidator(1)])
    stock = models.PositiveIntegerField('موجودی قابل فروش', default=0)
    active = models.BooleanField('فعال', default=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        default_permissions = ()
        permissions = [('manage_variant', 'مدیریت بسته‌بندی، قیمت و موجودی')]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gt=0), name='shop_positive_price'),
            models.UniqueConstraint(fields=['product', 'label'], name='shop_unique_pack'),
        ]

    def __str__(self):
        return f'{self.sku} · {self.label}'
