from django.conf import settings
from django.db import models


class State(models.TextChoices):
    DRAFT = 'draft', 'پیش‌نویس'
    WAIT = 'waiting', 'در انتظار بررسی'
    YES = 'approved', 'تأیید شده'
    NO = 'rejected', 'رد شده'
    WITHDRAWN = 'withdrawn', 'پس گرفته شده'


class Document(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    live = models.ForeignKey('Revision', null=True, on_delete=models.PROTECT, related_name='+')
    latest = models.ForeignKey('Revision', null=True, on_delete=models.PROTECT, related_name='+')
    archived = models.BooleanField(default=False)

    class Meta:
        abstract = True
        default_permissions = ()


class Version(models.Model):
    title = models.CharField('عنوان', max_length=160)
    body = models.TextField('متن', max_length=30000)
    removal = models.BooleanField(default=False)
    state = models.CharField(max_length=12, choices=State.choices, default=State.DRAFT, db_index=True)
    note = models.CharField('توضیح مدیر', max_length=500, blank=True)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, related_name='+', on_delete=models.PROTECT)
    updated = models.DateTimeField(auto_now=True)
    submitted = models.DateTimeField(null=True)
    decided = models.DateTimeField(null=True)

    class Meta:
        abstract = True
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=['entry'], condition=models.Q(state='waiting'),
                                    name='%(app_label)s_one_pending'),
        ]
