"""Run against a separate Django test DB: manage.py test dashboard.tests"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse

from blog.models import Post
from orders.cart import CartError, change, load
from orders.models import Order
from orders.services import handle, place
from publishing.selectors import live
from publishing.services import Conflict, decide, write
from shop.models import Product, Variant


ADDRESS = dict(full_name='مشتری آزمایشی', phone_number='09120000001', province='گیلان',
               city='رشت', postal_code='1234567890', address='نشانی خصوصی برای آزمون')


def fixtures():
    call_command('gilka_roles', verbosity=0)
    user = get_user_model().objects.create_user
    buyer = user(ADDRESS['phone_number'], 'test-only')
    seller = user('09120000002', 'test-only')
    manager = user('09120000003', 'test-only')
    seller.groups.add(Group.objects.get(name='Gilka Sellers'))
    manager.groups.add(Group.objects.get(name='Gilka Managers'))
    product = write(seller, Product, 'submit', data={'title': 'چای نمونه', 'body': 'متن نمونه'})
    decide(manager, Product, product.pk, product.latest_id, 'approve')
    pack = Variant.objects.create(product=product, sku='TEA', label='صد گرم', stock=3, price=100000)
    return buyer, seller, manager, pack


class GilkaFlow(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.buyer, cls.seller, cls.manager, cls.pack = fixtures()

    def checkout(self, qty=1):
        url = reverse('orders:update', args=[self.pack.pk])
        self.assertEqual(self.client.post(url, {'action': 'add', 'quantity': qty}).status_code, 302)
        form = self.client.get(reverse('orders:checkout')).context['form']
        return dict(ADDRESS, quote=form.initial['quote'], price='1', phone_number='+۹۸۹۱۲۰۰۰۰۰۰۱',
                    postal_code='۱۲۳۴۵۶۷۸۹۰')

    def test_guest_private_tracking_not_linked_to_matching_account(self):
        data = self.checkout(2)
        response = self.client.post(reverse('orders:checkout'), data)
        order = Order.objects.get()
        self.assertContains(response, str(order.reference))
        self.assertIn('no-store', response['Cache-Control'])
        self.assertTrue(order.guest)
        self.assertIsNone(order.user_id)
        self.assertEqual(get_user_model().objects.count(), 3)
        self.assertEqual(order.subtotal, 200000)
        self.assertEqual(order.phone_number, ADDRESS['phone_number'])
        self.assertEqual(order.postal_code, ADDRESS['postal_code'])
        self.assertNotIn('basket', self.client.session)
        self.pack.refresh_from_db()
        self.assertEqual(self.pack.stock, 3)
        url = reverse('orders:track')
        code = str(order.reference)
        self.assertNotContains(self.client.post(url, dict(code=code, phone='09120000002')), 'چای نمونه')
        tracked = self.client.post(url, dict(code=code, phone=order.phone_number))
        self.assertContains(tracked, 'چای نمونه')
        for secret in (order.address, order.full_name, order.phone_number, code, order.postal_code):
            self.assertNotContains(tracked, secret)
        self.client.force_login(self.buyer)
        self.assertNotContains(self.client.get(reverse('dashboard:orders')), order.address)

    def test_customer_order_not_public(self):
        self.client.force_login(self.buyer)
        self.client.post(reverse('orders:checkout'), self.checkout())
        order = Order.objects.get()
        self.assertFalse(order.guest)
        self.assertEqual(order.user, self.buyer)
        self.assertContains(self.client.get(reverse('dashboard:orders')), order.address)
        self.client.force_login(self.seller)
        self.assertNotContains(self.client.get(reverse('dashboard:orders')), order.address)
        result = self.client.post(reverse('orders:track'), {'code': order.reference, 'phone': order.phone_number})
        self.assertNotContains(result, 'چای نمونه')

    def test_changed_price_or_stock_and_invalid_quote(self):
        url = reverse('orders:checkout')
        data = self.checkout(2)
        self.client.post(url, dict(data, quote='wrong'))
        Variant.objects.update(price=200000)
        self.client.post(url, data)
        Variant.objects.update(stock=1)
        self.client.post(url, data)
        self.assertFalse(Order.objects.exists())
        self.assertContains(self.client.get(reverse('orders:cart')), 'موجود نیست')
        self.client.post(reverse('orders:update', args=[self.pack.pk]), {'action': 'remove', 'quantity': ''})
        self.assertFalse(self.client.session['basket'])

    def test_duplicate_and_cancel_once(self):
        session = {}
        change(session, self.pack.pk, 'add', 2)
        quote = load(session).signature(session['checkout_key'], None)
        args = session, AnonymousUser(), quote, ADDRESS
        order = place(*args)
        with self.assertRaises(CartError):
            place(*args)
        with self.assertRaises(PermissionDenied):
            handle(self.seller, order.pk, 'confirm', 'requested')
        handle(self.manager, order.pk, 'confirm', 'requested')
        self.pack.refresh_from_db()
        self.assertEqual(self.pack.stock, 1)
        handle(self.manager, order.pk, 'cancel', 'confirmed')
        with self.assertRaises(CartError):
            handle(self.manager, order.pk, 'cancel', 'confirmed')
        self.pack.refresh_from_db()
        self.assertEqual(self.pack.stock, 3)

    def test_post_moderation_and_optimistic_lock(self):
        original = dict(title='نوشته اول', body='متن اصلی', summary='چکیده')
        item = write(self.seller, Post, 'submit', data=original)
        url = reverse('blog:detail', args=[item.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        old = item.latest_id
        decide(self.manager, Post, item.pk, old, 'approve')
        item = write(self.seller, Post, 'submit', data=dict(original, title='ویرایش محرمانه'),
                     pk=item.pk, expected=old)
        self.assertNotContains(self.client.get(url), 'ویرایش محرمانه')
        with self.assertRaises(Conflict):
            decide(self.manager, Post, item.pk, old, 'approve')
        with self.assertRaises(Conflict):
            decide(self.manager, Post, item.pk, item.latest_id, 'reject')
        decide(self.manager, Post, item.pk, item.latest_id, 'reject', 'اصلاح شود')
        self.assertContains(self.client.get(url), 'نوشته اول')
        item = write(self.seller, Post, 'remove', pk=item.pk, expected=item.latest_id)
        self.assertContains(self.client.get(reverse('blog:list')), 'نوشته اول')
        decide(self.manager, Post, item.pk, item.latest_id, 'approve')
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_role_and_object_boundaries(self):
        mine = reverse('dashboard:mine', args=['products'])
        edit = reverse('dashboard:edit', args=['products', self.pack.product_id])
        self.assertEqual(self.client.get(mine).status_code, 302)
        self.client.force_login(self.buyer)
        for name, args in [('mine', ['posts']), ('manage', []), ('inventory', []), ('queue', ['products'])]:
            self.assertEqual(self.client.get(reverse('dashboard:' + name, args=args)).status_code, 403)
        self.buyer.groups.add(Group.objects.get(name='Gilka Sellers'))
        self.assertEqual(self.client.get(edit).status_code, 404)
        self.client.force_login(self.seller)
        self.assertEqual(self.client.get(edit).status_code, 200)
        self.assertEqual(self.client.get(reverse('dashboard:queue', args=['posts'])).status_code, 403)
        self.seller.groups.add(Group.objects.get(name='Gilka Managers'))
        actor = get_user_model().objects.get(pk=self.seller.pk)
        item = write(actor, Product, 'submit', data={'title': 'خصوصی', 'body': 'تست'})
        with self.assertRaises(PermissionDenied):
            decide(actor, Product, item.pk, item.latest_id, 'approve')
        self.assertTrue(live(Product).filter(pk=item.pk).exists())

    def test_manager_direct_publish_and_review_counts(self):
        self.client.force_login(self.manager)
        for kind, model in [('posts', Post), ('products', Product)]:
            url = reverse('dashboard:new', args=[kind])
            self.assertContains(self.client.get(url), 'انتشار مستقیم')
            item = write(self.manager, model, 'submit', data={'title': 'انتشار', 'body': 'شرح'})
            self.assertEqual(item.live_id, item.latest_id)
            write(self.seller, model, 'submit', data={'title': 'بررسی', 'body': 'شرح'})
        page = self.client.get(reverse('dashboard:queue', args=['products']))
        self.assertEqual(page.context['review_counts'], {'products': 1, 'posts': 1})
        self.assertContains(page, '۱ محصول در انتظار بررسی')

    def test_shop_price_range_and_pack_selection(self):
        other = Variant.objects.create(product=self.pack.product, sku='LARGE', label='یک کیلو',
                                       stock=2, price=500000)
        response = self.client.get(reverse('shop:list'), {'minimum': 400000, 'sort': 'low'})
        self.assertContains(response, 'یک کیلو')
        self.assertNotContains(response, 'صد گرم')
        self.client.post(reverse('orders:update', args=[self.pack.pk]), {'action': 'add', 'pack': other.pk})
        self.assertEqual(self.client.session['basket'], {str(other.pk): 1})

    def test_dashboard_views_and_pack_stamp(self):
        self.client.force_login(self.seller)
        new = reverse('dashboard:new', args=['products'])
        self.assertContains(self.client.get(new), 'قیمت (تومان)')
        response = self.client.post(new, {'title': 'محصول جدید', 'body': 'شرح', 'action': 'submit',
                                          'category': 'چای سیاه', 'grade': 'سرگل', 'origin': 'گیلان',
                                          'pack_label': '۵۰۰ گرم', 'price': 480000, 'stock': 8,
                                          'seo_title': 'چای ممتاز گیلکا'})
        self.assertEqual(response.status_code, 302)
        item = Product.objects.get(live__isnull=True)
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse('dashboard:queue', args=['products'])), 'محصول جدید')
        self.client.post(reverse('dashboard:review', args=['products', item.pk]),
                         {'expected': item.latest_id, 'decision': 'approve'})
        self.assertContains(self.client.get(reverse('dashboard:inventory')), 'محصول جدید')
        self.assertEqual(item.variants.get().stock, 8)
        self.assertEqual(item.variants.get().price, 480000)
        detail = self.client.get(reverse('shop:detail', args=[item.pk]))
        self.assertContains(detail, 'چای ممتاز گیلکا')
        self.assertContains(detail, 'سرگل')
        self.assertEqual(self.client.get(reverse('dashboard:manage')).status_code, 200)
        url = reverse('dashboard:pack', args=[self.pack.product_id, self.pack.pk])
        stamp = self.client.get(url).context['form'].initial['stamp']
        data = dict(stamp=stamp, stock=4, label='صد گرم', price=123, active='on')
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertContains(self.client.post(url, dict(data, stock=50)), 'اطلاعات بسته تغییر کرده')
        self.pack.refresh_from_db()
        self.assertEqual(self.pack.stock, 4)

    def test_htmx_filter_and_csrf(self):
        url = reverse('shop:list')
        result = self.client.get(url, {'q': 'نمونه'}, HTTP_HX_TARGET='catalog-results')
        self.assertContains(result, 'چای نمونه')
        self.assertNotContains(result, '<html')
        self.assertIn('HX-Target', result['Vary'])
        Variant.objects.update(active=False)
        self.assertNotContains(self.client.get(url, {'available': '1'}), 'چای نمونه')
        change_url = reverse('orders:update', args=[self.pack.pk])
        self.assertEqual(self.client.get(change_url).status_code, 405)
        self.assertEqual(Client(enforce_csrf_checks=True).post(change_url, {'action': 'add'}).status_code, 403)


@skipUnless(connection.vendor == 'postgresql', 'PostgreSQL row locking')
class StockRace(TransactionTestCase):
    def test_only_one_of_two_orders_can_take_remaining_stock(self):
        _, _, manager, pack = fixtures()
        def request_order():
            session = {}
            change(session, pack.pk, 'add', 2)
            quote = load(session).signature(session['checkout_key'], None)
            return place(session, AnonymousUser(), quote, ADDRESS).pk

        ids = [request_order(), request_order()]
        barrier = Barrier(2, timeout=10)

        def confirm(pk):
            try:
                actor = get_user_model().objects.get(pk=manager.pk)
                barrier.wait()
                handle(actor, pk, 'confirm', 'requested')
                return True
            except CartError:
                return False
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(confirm, ids), [True, False])
        pack.refresh_from_db()
        self.assertEqual(pack.stock, 1)
        self.assertEqual(Order.objects.filter(status='confirmed').count(), 1)
