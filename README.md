# SocketM

Web đặt đồ ăn giao tận nơi viết bằng Django 4.2 (project Django nằm trong `deliver/`).

## Chạy local

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cd deliver
python manage.py migrate
python manage.py loaddata menu          # 4 category + 8 món mẫu
python manage.py createsuperuser        # để vào /admin
python manage.py runserver
```

Mở http://127.0.0.1:8000/ . Email xác nhận đơn được in ra console.

Chạy test: `cd deliver && python manage.py test`

## Biến môi trường

| Biến | Mặc định | Ghi chú |
|------|----------|---------|
| `DJANGO_DEBUG` | `True` | Đặt `False` khi deploy |
| `DJANGO_SECRET_KEY` | key dev | Bắt buộc khi `DJANGO_DEBUG=False` |
| `DJANGO_ALLOWED_HOSTS` | rỗng | Phân cách bằng dấu phẩy |
| `DJANGO_EMAIL_BACKEND` | console | |
| `DJANGO_DEFAULT_FROM_EMAIL` | `no-reply@example.com` | |
| `PAYPAL_MODE` | `sandbox` | `sandbox` hoặc `live` |
| `PAYPAL_CLIENT_ID` | rỗng | Không set thì nút PayPal bị ẩn |
| `PAYPAL_CLIENT_SECRET` | rỗng | Dùng để server xác thực giao dịch |

## Thanh toán

Nút PayPal (checkout.js) gửi `paymentID` về server. Server gọi PayPal REST v1 để kiểm tra giao dịch `approved`, đúng số tiền, USD và đúng mã đơn rồi mới đánh dấu đã thanh toán.

Tài liệu sửa lỗi: `docs/01-plan.md`, `docs/02-spec.md`, `docs/03-test-report.md`.
