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
    category = models.CharField('دسته‌بندی', max_length=80, default='چای سیاه')
    grade = models.CharField('نوع یا درجهٔ کیفیت', max_length=80, blank=True)
    origin = models.CharField('محل تولید', max_length=120, default='گیلان')
    harvest = models.CharField('زمان برداشت', max_length=80, blank=True)
    flavor = models.CharField('عطر و طعم', max_length=150, blank=True)
    brewing = models.CharField('روش دم‌آوری', max_length=250, blank=True)
    features = models.TextField('ویژگی‌های دیگر', max_length=2000, blank=True)
    image = models.ImageField('عکس محصول', upload_to='products/%Y/%m/', blank=True)
    image_alt = models.CharField('توضیح عکس', max_length=150, blank=True)
    seo_title = models.CharField('عنوان در نتایج جستجو', max_length=60, blank=True)
    seo_description = models.CharField('توضیح در نتایج جستجو', max_length=160, blank=True)
    pack_label = models.CharField('نوع بسته', max_length=100, blank=True)
    price = models.PositiveBigIntegerField('قیمت (تومان)', null=True, blank=True, validators=[MinValueValidator(1)])
    stock = models.PositiveIntegerField('موجودی (تعداد بسته)', default=0)
    content_fields = ('title', 'body', 'category', 'grade', 'origin', 'harvest', 'flavor', 'brewing',
                      'features', 'image', 'image_alt', 'seo_title', 'seo_description', 'pack_label', 'price', 'stock')

    def publish_pack(self):
        if self.price and not self.entry.variants.exists():
            self.entry.variants.create(sku=f'GILKA-{self.entry_id}', label=self.pack_label,
                                       price=self.price, stock=self.stock)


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
