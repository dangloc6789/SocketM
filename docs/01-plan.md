# Kế hoạch sửa lỗi SocketM (PM)

## Mục tiêu
Sửa các lỗi bảo mật, lỗi logic và vấn đề vệ sinh repo của web đặt đồ ăn Django (`deliver/`), không thêm tính năng mới (không làm socket/realtime).

## Phạm vi
| # | Hạng mục | Trong phạm vi |
|---|----------|---------------|
| 1 | Xác thực thanh toán PayPal phía server, chặn xem/sửa đơn của người khác | Có |
| 2 | Bug đặt đơn không chọn món (`NameError`), id món không hợp lệ (500) | Có |
| 3 | Lookup sai `pk__contains`, query trong vòng lặp | Có |
| 4 | Category "Appretizers" sai chính tả nên món khai vị không bao giờ hiển thị | Có |
| 5 | Secret/config hardcode (`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, PayPal client id) | Có |
| 6 | Repo: `.gitignore` sai, commit `__pycache__` và `db.sqlite3` (chứa dữ liệu đơn hàng thật + hash mật khẩu admin), thiếu `requirements.txt`, README | Có |
| 7 | Kiểu field `email`/`zip_code`, test tự động | Có |
| - | Đổi UI, nâng cấp PayPal SDK lên v2, realtime | Không |

## Các bước
1. PM: file này.
2. BA: `docs/02-spec.md`.
3. Dev: sửa code + migration + fixture menu mẫu.
4. Tester: viết test độc lập theo spec, chạy, ghi `docs/03-test-report.md`.
5. Mở PR vào `main`.

## Rủi ro
- Không có credential PayPal sandbox thật: phần gọi PayPal API được test bằng mock; cần anh chạy thử với sandbox account trước khi tin hoàn toàn.
- Xoá `db.sqlite3` khỏi git chỉ có hiệu lực từ commit này; dữ liệu cũ vẫn còn trong lịch sử git (muốn xoá hẳn phải rewrite history, ngoài phạm vi).
- Đơn cũ trong DB local có `zip_code` kiểu số, migration sang chuỗi giữ nguyên giá trị.
- Người clone repo phải tự `migrate` + `loaddata` vì không còn DB đi kèm.
