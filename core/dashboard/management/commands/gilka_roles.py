from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = 'Create Gilka groups after migrate. Existing permissions and memberships are preserved.'

    @transaction.atomic
    def handle(self, **options):
        roles = {
            'Gilka Sellers': ['shop.submit_product', 'blog.submit_post'],
            'Gilka Managers': ['shop.review_product', 'blog.review_post',
                               'shop.manage_variant', 'orders.manage_order'],
        }
        for name, permissions in roles.items():
            group, _ = Group.objects.get_or_create(name=name)
            for spec in permissions:
                app, code = spec.split('.')
                group.permissions.add(Permission.objects.get(content_type__app_label=app, codename=code))
            self.stdout.write(self.style.SUCCESS(name))
