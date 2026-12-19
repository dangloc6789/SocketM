import json

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from . import paypal
from .forms import OrderForm
from .models import MenuItem, OrderModel

SESSION_ORDERS_KEY = 'order_ids'


def _owned_order_or_404(request, pk):
    """Only the browser session that placed the order may see or pay it."""
    if pk not in request.session.get(SESSION_ORDERS_KEY, []):
        raise Http404
    return get_object_or_404(OrderModel, pk=pk)


class Index(View):
    def get(self, request, *args, **kwargs):
        return render(request, 'customer/index.html')


class About(View):
    def get(self, request, *args, **kwargs):
        return render(request, 'customer/about.html')


class Order(View):
    template_name = 'customer/order.html'

    def _menu_context(self):
        return {
            'appetizers': MenuItem.objects.filter(category__name__contains='Appetizer'),
            'entres': MenuItem.objects.filter(category__name__contains='Entre'),
            'desserts': MenuItem.objects.filter(category__name__contains='Dessert'),
            'drinks': MenuItem.objects.filter(category__name__contains='Drink'),
        }

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, self._menu_context())

    def post(self, request, *args, **kwargs):
        form = OrderForm(request.POST)
        errors = []
        if not form.is_valid():
            errors.extend(f'{field}: {msg}' for field, msgs in form.errors.items() for msg in msgs)

        raw_ids = request.POST.getlist('items[]')
        try:
            item_ids = {int(i) for i in raw_ids}
        except ValueError:
            item_ids = set()
            errors.append('Món ăn không hợp lệ.')
        menu_items = list(MenuItem.objects.filter(pk__in=item_ids)) if item_ids else []
        if not raw_ids:
            errors.append('Vui lòng chọn ít nhất một món.')
        elif item_ids and len(menu_items) != len(item_ids):
            errors.append('Có món không tồn tại.')

        if errors:
            context = self._menu_context()
            context['errors'] = errors
            return render(request, self.template_name, context, status=400)

        data = form.cleaned_data
        price = sum((item.price for item in menu_items), start=0)
        with transaction.atomic():
            order = OrderModel.objects.create(
                price=price,
                name=data['name'],
                email=data['email'],
                street=data['street'],
                city=data['city'],
                district=data['district'],
                zip_code=data['zip'],
            )
            order.items.add(*menu_items)

        request.session[SESSION_ORDERS_KEY] = request.session.get(SESSION_ORDERS_KEY, []) + [order.pk]

        body = ('Cảm ơn bạn đã đặt hàng! Đơn hàng của bạn đang được chế biến và sẽ được gửi đến chỗ bạn nhanh thôi\n'
                f'Tổng cộng: {price}\n'
                'Cảm ơn đã đặt hàng')
        send_mail('Cảm ơn bạn đã đặt hàng', body, settings.DEFAULT_FROM_EMAIL, [order.email], fail_silently=False)

        return redirect('order-confirmation', pk=order.pk)


class OrderConfirmation(View):
    def get(self, request, pk, *args, **kwargs):
        order = _owned_order_or_404(request, pk)
        context = {
            'pk': order.pk,
            'items': order.items.all(),
            'price': order.price,
            'is_paid': order.is_paid,
            'paypal_client_id': settings.PAYPAL_CLIENT_ID,
            'paypal_env': 'production' if settings.PAYPAL_MODE == 'live' else 'sandbox',
        }
        return render(request, 'customer/order_confirmation.html', context)

    def post(self, request, pk, *args, **kwargs):
        order = _owned_order_or_404(request, pk)
        try:
            data = json.loads(request.body)
            payment_id = data['paymentID']
        except (ValueError, KeyError, TypeError):
            return JsonResponse({'error': 'paymentID is required'}, status=400)
        if not isinstance(payment_id, str) or not payment_id.strip() or len(payment_id) > 64:
            return JsonResponse({'error': 'invalid paymentID'}, status=400)

        if order.is_paid:
            return JsonResponse({'error': 'order already paid'}, status=409)
        if OrderModel.objects.filter(paypal_payment_id=payment_id).exists():
            return JsonResponse({'error': 'payment already used'}, status=409)

        try:
            verified = paypal.verify_payment(payment_id, order)
        except paypal.PayPalError:
            return JsonResponse({'error': 'could not verify payment'}, status=402)
        if not verified:
            return JsonResponse({'error': 'payment does not match order'}, status=402)

        try:
            with transaction.atomic():
                updated = OrderModel.objects.filter(pk=order.pk, is_paid=False).update(
                    is_paid=True, paypal_payment_id=payment_id)
        except IntegrityError:
            return JsonResponse({'error': 'payment already used'}, status=409)
        if not updated:
            return JsonResponse({'error': 'order already paid'}, status=409)
        return JsonResponse({'status': 'paid'})


class OrderPayConfirmation(View):
    def get(self, request, *args, **kwargs):
        return render(request, 'customer/order_pay_confirmation.html')
