from django.db import models
from publishing.models import Document, Version


class Post(Document):
    class Meta(Document.Meta):
        permissions = [('submit_post', 'ثبت مقاله'), ('review_post', 'بررسی مقاله')]


class Revision(Version):
    entry = models.ForeignKey(Post, related_name='versions', on_delete=models.CASCADE)
    summary = models.CharField('چکیده', max_length=350, blank=True)
    content_fields = ('title', 'body', 'summary')
