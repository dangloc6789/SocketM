# Test report (Tester)

Môi trường: Python 3.13, Django 4.2 (latest 4.2.x), SQLite. Lệnh: `cd deliver && python manage.py test`.
Test viết theo `docs/02-spec.md`, gọi qua HTTP test client (không gọi thẳng hàm view). PayPal API được mock vì không có credential sandbox.

## Kết quả: 31/31 pass (sau 1 lần sửa test)

| ID | Test case | AC | Kết quả |
|----|-----------|----|---------|
| T01 | Đặt đơn không chọn món → 400, không có đơn, không có mail | AC1 | Pass |
| T02 | Id món không tồn tại → 400 | AC2 | Pass |
| T03 | Id món không phải số → 400 | AC2 | Pass |
| T04 | Email sai định dạng → 400, không có mail | FR-1 | Pass |
| T05 | Thiếu trường bắt buộc (street) → 400 | FR-1 | Pass |
| T06 | Zip dài hơn 10 ký tự → 400 | FR-1 | Pass |
| T07 | Đơn hợp lệ: giá tính phía server (6.49), gắn đủ món, giữ số 0 đầu zip, 1 mail, redirect | AC3 | Pass |
| T08 | Id món trùng chỉ tính 1 lần | FR-1 | Pass |
| T09 | Trang menu hiển thị món nhóm Appetizers | FR-4 | Pass |
| T10 | Chủ đơn xem được trang xác nhận | FR-2 | Pass |
| T11 | Session khác GET đơn → 404 | AC4 | Pass |
| T12 | Session khác POST thanh toán → 404 | AC4 | Pass |
| T13 | Đơn không tồn tại → 404 | FR-2 | Pass |
| T14 | Không cấu hình `PAYPAL_CLIENT_ID` → ẩn nút PayPal | NFR | Pass |
| T15 | Nút PayPal dùng client id từ env, gửi `custom` = mã đơn, không còn client id hardcode | FR-3 | Pass (sau sửa test) |
| T16 | POST `{"isPaid": true}` không làm đơn thành đã thanh toán | AC5 | Pass |
| T17 | Body không phải JSON → 400 | FR-3 | Pass |
| T18 | `paymentID` không phải chuỗi → 400 | FR-3 | Pass |
| T19 | Payment hợp lệ → `is_paid=True`, lưu `paypal_payment_id`, trang hiện "đã thanh toán" | AC6 | Pass |
| T20 | Sai số tiền → 402, không đổi | AC6 | Pass |
| T21 | Sai currency → 402 | AC6 | Pass |
| T22 | Sai `custom` (payment của đơn khác) → 402 | AC6 | Pass |
| T23 | State khác `approved` → 402 | AC6 | Pass |
| T24 | Payload PayPal rác (total không phải số) → 402, không crash | AC6 | Pass |
| T25 | PayPal lỗi/timeout → 402 | AC6 | Pass |
| T26 | Thiếu credential PayPal → 402, không gọi mạng | AC6 | Pass |
| T27 | Đơn đã thanh toán → 409 | FR-3 | Pass |
| T28 | Dùng lại `paymentID` cho đơn thứ 2 cùng giá → 409 | AC7 | Pass |
| T29 | Client PayPal gọi token rồi `/v1/payments/payment/{id}` với Bearer token | FR-3 | Pass |
| T30 | `paymentID` có ký tự đặc biệt được URL-encode (chặn path traversal) | FR-3 | Pass |
| T31 | `loaddata menu` nạp 8 món, `/order/` hiện đủ 4 nhóm | AC8 | Pass |

## Kiểm tra ngoài unit test

| Kiểm tra | Kết quả |
|----------|---------|
| `manage.py check` | Không lỗi |
| `makemigrations --check` | No changes detected |
| `DJANGO_DEBUG=False` không có `DJANGO_SECRET_KEY` | Dừng với `ImproperlyConfigured` (đúng) |
| `DJANGO_DEBUG=False` + secret + allowed hosts | `check` sạch |
| Chạy migration 0004 trên bản sao `db.sqlite3` cũ (7 đơn) | OK, zip NULL → `''`, zip số → chuỗi, `is_paid` giữ nguyên |

## Lỗi tìm được và cách sửa

| # | Lỗi | Nguồn | Cách sửa |
|---|-----|-------|----------|
| 1 | Category trong DB là "Appretizers" nên filter `Appetizer` không khớp, món khai vị không bao giờ hiện | Đọc dữ liệu khi soạn fixture | Fixture dùng "Appetizers"; DB cũ cần sửa tên trong /admin |
| 2 | T15 fail lần đầu: `escapejs` đổi `-` thành `\u002D` nên chuỗi `test-client-id` không xuất hiện nguyên văn | Lỗi của test, không phải code (JS vẫn giải mã đúng) | Đổi giá trị test thành `TestClientId123` |
| 3 | `makemigrations` hỏi tương tác khi đổi `zip_code` từ Integer null sang Char không null | Dev | Viết migration tay 2 bước + RunPython chuyển NULL → `''` |

## Chưa kiểm được
- Luồng PayPal sandbox thật trên trình duyệt (cần `PAYPAL_CLIENT_ID`/`PAYPAL_CLIENT_SECRET` sandbox). `checkout.js` là SDK cũ của PayPal; nên chuyển sang JS SDK v2 + Orders API nếu dùng tiếp.
- Dữ liệu cũ (đơn hàng thật, hash mật khẩu admin) vẫn còn trong lịch sử git.
