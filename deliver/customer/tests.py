import json
from decimal import Decimal
from unittest import mock

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from customer import paypal
from customer.models import Category, MenuItem, OrderModel

VALID_FORM = {
    'name': 'Nguyen Van A',
    'email': 'a@example.com',
    'street': '1 Le Loi',
    'city': 'HCM',
    'district': 'Q1',
    'zip': '070000',
}


def approved_payment(order, total=None, currency='USD', custom=None, state='approved'):
    return {
        'id': 'PAY-1',
        'state': state,
        'transactions': [{
            'amount': {'total': total if total is not None else f'{order.price:.2f}', 'currency': currency},
            'custom': str(order.pk) if custom is None else custom,
        }],
    }


class MenuMixin:
    def setUp(self):
        app = Category.objects.create(name='Appetizers')
        drink = Category.objects.create(name='Drink')
        self.item1 = MenuItem.objects.create(name='Spring roll', description='d', image='a.jpg', price=Decimal('4.99'))
        self.item1.category.add(app)
        self.item2 = MenuItem.objects.create(name='Tea', description='d', image='b.jpg', price=Decimal('1.50'))
        self.item2.category.add(drink)

    def place_order(self, items, client=None, **overrides):
        data = {**VALID_FORM, **overrides, 'items[]': items}
        return (client or self.client).post(reverse('order'), data)


class PlaceOrderTests(MenuMixin, TestCase):
    def test_ac1_no_items_returns_400_without_order_or_mail(self):
        resp = self.place_order([])
        self.assertEqual(resp.status_code, 400)
        self.assertContains(resp, 'chọn ít nhất một món', status_code=400)
        self.assertEqual(OrderModel.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_ac2_unknown_item_returns_400(self):
        resp = self.place_order([str(self.item1.pk), '9999'])
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(OrderModel.objects.count(), 0)

    def test_ac2_non_numeric_item_returns_400(self):
        resp = self.place_order(['abc'])
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(OrderModel.objects.count(), 0)

    def test_invalid_email_returns_400(self):
        resp = self.place_order([str(self.item1.pk)], email='not-an-email')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(OrderModel.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_missing_required_field_returns_400(self):
        resp = self.place_order([str(self.item1.pk)], street='')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(OrderModel.objects.count(), 0)

    def test_zip_too_long_returns_400(self):
        resp = self.place_order([str(self.item1.pk)], zip='12345678901')
        self.assertEqual(resp.status_code, 400)

    def test_ac3_valid_order_created_with_server_side_price(self):
        resp = self.place_order([str(self.item1.pk), str(self.item2.pk)])
        order = OrderModel.objects.get()
        self.assertRedirects(resp, reverse('order-confirmation', args=[order.pk]))
        self.assertEqual(order.price, Decimal('6.49'))
        self.assertEqual(set(order.items.values_list('pk', flat=True)), {self.item1.pk, self.item2.pk})
        self.assertEqual(order.zip_code, '070000')  # leading zero kept
        self.assertFalse(order.is_paid)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['a@example.com'])
        self.assertIn('6.49', mail.outbox[0].body)

    def test_duplicate_item_ids_counted_once(self):
        self.place_order([str(self.item1.pk), str(self.item1.pk)])
        self.assertEqual(OrderModel.objects.get().price, Decimal('4.99'))

    def test_menu_page_shows_appetizers(self):
        resp = self.client.get(reverse('order'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Spring roll')
        self.assertContains(resp, 'Tea')


class OrderAccessTests(MenuMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.place_order([str(self.item1.pk)])
        self.order = OrderModel.objects.get()
        self.url = reverse('order-confirmation', args=[self.order.pk])

    def test_owner_can_view_confirmation(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Spring roll')
        self.assertContains(resp, '4.99')

    def test_ac4_other_session_get_404(self):
        self.assertEqual(self.client_class().get(self.url).status_code, 404)

    def test_ac4_other_session_post_404(self):
        other = self.client_class()
        resp = other.post(self.url, json.dumps({'paymentID': 'PAY-1'}), content_type='application/json')
        self.assertEqual(resp.status_code, 404)

    def test_nonexistent_order_404(self):
        self.assertEqual(self.client.get(reverse('order-confirmation', args=[9999])).status_code, 404)

    @override_settings(PAYPAL_CLIENT_ID='')
    def test_paypal_button_hidden_without_client_id(self):
        self.assertNotContains(self.client.get(self.url), 'paypal.Button.render')

    @override_settings(PAYPAL_CLIENT_ID='TestClientId123')
    def test_paypal_button_uses_configured_client_and_order_custom(self):
        resp = self.client.get(self.url)
        self.assertContains(resp, 'TestClientId123')
        self.assertContains(resp, f"custom: '{self.order.pk}'")
        self.assertNotContains(resp, 'AYS5tUIqH7')  # old hardcoded id is gone


class PaymentTests(MenuMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.place_order([str(self.item1.pk)])
        self.order = OrderModel.objects.get()
        self.url = reverse('order-confirmation', args=[self.order.pk])

    def pay(self, body, client=None):
        return (client or self.client).post(self.url, body if isinstance(body, str) else json.dumps(body),
                                            content_type='application/json')

    def test_ac5_client_is_paid_flag_is_ignored(self):
        resp = self.pay({'isPaid': True})
        self.assertEqual(resp.status_code, 400)
        self.order.refresh_from_db()
        self.assertFalse(self.order.is_paid)

    def test_malformed_json_400(self):
        self.assertEqual(self.pay('{not json').status_code, 400)

    def test_non_string_payment_id_400(self):
        self.assertEqual(self.pay({'paymentID': 123}).status_code, 400)

    def test_ac6_valid_payment_marks_paid(self):
        with mock.patch.object(paypal, 'fetch_payment', return_value=approved_payment(self.order)) as fetch:
            resp = self.pay({'paymentID': 'PAY-1'})
        fetch.assert_called_once_with('PAY-1')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {'status': 'paid'})
        self.order.refresh_from_db()
        self.assertTrue(self.order.is_paid)
        self.assertEqual(self.order.paypal_payment_id, 'PAY-1')
        self.assertContains(self.client.get(self.url), 'This order has been paid.')

    def _assert_rejected(self, payment):
        with mock.patch.object(paypal, 'fetch_payment', return_value=payment):
            resp = self.pay({'paymentID': 'PAY-1'})
        self.assertEqual(resp.status_code, 402)
        self.order.refresh_from_db()
        self.assertFalse(self.order.is_paid)
        self.assertIsNone(self.order.paypal_payment_id)

    def test_ac6_wrong_amount_rejected(self):
        self._assert_rejected(approved_payment(self.order, total='0.01'))

    def test_ac6_wrong_currency_rejected(self):
        self._assert_rejected(approved_payment(self.order, currency='VND'))

    def test_ac6_wrong_custom_rejected(self):
        self._assert_rejected(approved_payment(self.order, custom='999'))

    def test_ac6_not_approved_rejected(self):
        self._assert_rejected(approved_payment(self.order, state='created'))

    def test_ac6_garbage_payload_rejected(self):
        self._assert_rejected({'state': 'approved', 'transactions': [{'amount': {'total': 'abc'}}]})

    def test_ac6_paypal_error_returns_402(self):
        with mock.patch.object(paypal, 'fetch_payment', side_effect=paypal.PayPalError('down')):
            resp = self.pay({'paymentID': 'PAY-1'})
        self.assertEqual(resp.status_code, 402)
        self.order.refresh_from_db()
        self.assertFalse(self.order.is_paid)

    @override_settings(PAYPAL_CLIENT_ID='', PAYPAL_CLIENT_SECRET='')
    def test_missing_credentials_returns_402_without_network(self):
        with mock.patch('urllib.request.urlopen') as urlopen:
            resp = self.pay({'paymentID': 'PAY-1'})
        urlopen.assert_not_called()
        self.assertEqual(resp.status_code, 402)

    def test_already_paid_returns_409(self):
        OrderModel.objects.filter(pk=self.order.pk).update(is_paid=True)
        self.assertEqual(self.pay({'paymentID': 'PAY-2'}).status_code, 409)

    def test_ac7_payment_id_reuse_on_second_order_409(self):
        OrderModel.objects.filter(pk=self.order.pk).update(is_paid=True, paypal_payment_id='PAY-1')
        self.place_order([str(self.item1.pk)])  # same session, same price
        order2 = OrderModel.objects.latest('pk')
        url2 = reverse('order-confirmation', args=[order2.pk])
        with mock.patch.object(paypal, 'fetch_payment', return_value=approved_payment(order2)):
            resp = self.client.post(url2, json.dumps({'paymentID': 'PAY-1'}), content_type='application/json')
        self.assertEqual(resp.status_code, 409)
        order2.refresh_from_db()
        self.assertFalse(order2.is_paid)


class PayPalClientTests(TestCase):
    @override_settings(PAYPAL_CLIENT_ID='id', PAYPAL_CLIENT_SECRET='secret',
                       PAYPAL_API_BASE='https://api-m.sandbox.paypal.com')
    def test_fetch_payment_calls_token_then_payment_endpoint(self):
        responses = [{'access_token': 'TOKEN'}, {'id': 'PAY-1', 'state': 'approved'}]
        calls = []

        def fake_request(url, headers, data=None):
            calls.append((url, headers, data))
            return responses[len(calls) - 1]

        with mock.patch.object(paypal, '_request', side_effect=fake_request):
            result = paypal.fetch_payment('PAY-1')
        self.assertEqual(result['id'], 'PAY-1')
        self.assertEqual(calls[0][0], 'https://api-m.sandbox.paypal.com/v1/oauth2/token')
        self.assertTrue(calls[0][1]['Authorization'].startswith('Basic '))
        self.assertEqual(calls[1][0], 'https://api-m.sandbox.paypal.com/v1/payments/payment/PAY-1')
        self.assertEqual(calls[1][1]['Authorization'], 'Bearer TOKEN')

    @override_settings(PAYPAL_CLIENT_ID='id', PAYPAL_CLIENT_SECRET='secret')
    def test_payment_id_is_url_encoded(self):
        with mock.patch.object(paypal, '_request', side_effect=[{'access_token': 'T'}, {}]) as req:
            paypal.fetch_payment('../x?y')
        self.assertTrue(req.call_args_list[1].args[0].endswith('/v1/payments/payment/..%2Fx%3Fy'))


class FixtureTests(TestCase):
    def test_ac8_menu_fixture_loads_and_shows_all_groups(self):
        call_command('loaddata', 'menu', verbosity=0)
        self.assertEqual(MenuItem.objects.count(), 8)
        resp = self.client.get(reverse('order'))
        for name in ('App 1', 'Entre 1', 'Dess 1', 'Drink 1'):
            self.assertContains(resp, name)
