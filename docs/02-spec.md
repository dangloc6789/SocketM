# Spec sửa lỗi SocketM (BA)

## FR-1 Đặt đơn (`POST /order/`)
- Input: `name`, `email`, `street`, `city`, `district`, `zip`, `items[]` (danh sách id món).
- Rule:
  - `items[]` phải có ít nhất 1 id, mọi id phải là số nguyên và tồn tại trong `MenuItem`. Id trùng chỉ tính 1 lần (checkbox).
  - `email` phải hợp lệ; `name`, `street`, `city`, `district` không rỗng; `zip` tối đa 10 ký tự.
  - Sai input: không tạo đơn, không gửi mail, trả lại trang đặt hàng (HTTP 400) kèm thông báo lỗi.
  - Hợp lệ: tạo `OrderModel` với `price` = tổng giá các món (tính phía server), gắn món, gửi mail xác nhận, lưu id đơn vào session, redirect `order-confirmation`.
  - Lấy món bằng 1 query (`pk__in`), không query trong vòng lặp.

## FR-2 Xem xác nhận đơn (`GET /order-confirmation/<pk>`)
- Chỉ session đã tạo đơn đó được xem. Session khác hoặc đơn không tồn tại: 404.
- Hiển thị món, tổng tiền, trạng thái đã thanh toán; nút PayPal chỉ hiện khi chưa thanh toán.

## FR-3 Xác nhận thanh toán (`POST /order-confirmation/<pk>`)
- Body JSON: `{"paymentID": "..."}`. Không còn chấp nhận `{"isPaid": true}` từ client.
- Rule:
  - Chỉ session sở hữu đơn được gọi (khác: 404).
  - Body sai JSON hoặc thiếu `paymentID`: 400.
  - Đơn đã thanh toán: 409.
  - `paymentID` đã dùng cho đơn khác: 409.
  - Server lấy access token và gọi `GET /v1/payments/payment/{paymentID}` trên PayPal (sandbox/live theo `PAYPAL_MODE`). Chỉ đánh dấu `is_paid=True` khi: `state == "approved"`, có transaction với `amount.total` == giá đơn, `amount.currency == "USD"`, `custom == str(order.pk)`.
  - Không thoả hoặc PayPal lỗi/không gọi được: 402 (không đổi `is_paid`).
  - Thành công: lưu `paypal_payment_id`, trả `{"status": "paid"}` 200.
- Client gửi `custom: <pk>` khi tạo payment, sau khi server trả 200 thì chuyển tới `/payment-confirmation/`; lỗi thì báo người dùng.

## FR-4 Danh sách món (`GET /order/`)
- Hiển thị món theo 4 nhóm Appetizer / Entre / Dessert / Drink. Fixture mẫu có category đúng chính tả "Appetizers".

## NFR
- `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET`, `PAYPAL_MODE` đọc từ biến môi trường; chạy local không cần set gì (có giá trị dev mặc định, `DEBUG` mặc định True chỉ khi không set).
- `.gitignore` cho Python/Django; bỏ `__pycache__`, `db.sqlite3` khỏi git.
- Có `requirements.txt`, README hướng dẫn chạy, fixture `customer/fixtures/menu.json`.
- `OrderModel.email` là `EmailField`, `zip_code` là `CharField(max_length=10)`, thêm `paypal_payment_id` unique nullable.

## Tiêu chí chấp nhận
- AC1: POST không có món → 400, không có đơn mới, không có mail.
- AC2: POST id món không tồn tại / không phải số → 400.
- AC3: POST hợp lệ → 1 đơn, giá đúng, 1 mail, redirect.
- AC4: Session khác GET/POST đơn → 404.
- AC5: POST `{"isPaid": true}` không làm đơn thành đã thanh toán.
- AC6: Payment PayPal hợp lệ → `is_paid=True`; sai số tiền / sai currency / sai custom / state khác approved / PayPal lỗi → không đổi.
- AC7: paymentID dùng lại cho đơn thứ 2 → 409.
- AC8: `manage.py check` và `makemigrations --check` sạch; `loaddata menu` chạy được và `/order/` hiển thị đủ 4 nhóm.
