# Haru

Thư mục này là phần máy của trợ lý Haru. Luật làm việc, hồ sơ chủ và hiện trạng được hook nạp lúc mở session, lấy từ kho bộ nhớ (đường dẫn ở `cau-hinh.toml`, bản mẫu ở `kho-nho-mau/`). Bộ nhớ của Haru ghi vào kho đó, không ghi vào auto memory của Claude Code.

| File | Việc |
|---|---|
| `haru/cau.py` | tiến trình chính: Telegram, điều phối session, lịch, nút duyệt |
| `haru/phien.py` | mở một session `claude -p` |
| `haru/nho.py`, `haru/luutru.py` | gợi nhớ, lưu và tra hội thoại |
| `haru/canh.py`, `haru/duyet.py`, `hook.py` | bộ canh và xin duyệt |
| `haru/google.py` | Gmail, Google Calendar nhiều tài khoản |
| `haru/lich.py`, `lich.toml`, `viec-dinh-ky/` | việc theo giờ |
| `cong-cu/` | công cụ Haru tự viết thêm |
| `du-lieu/` | dữ liệu riêng của máy: database, token, log, file nhận được. Không đưa lên mạng |

Khi sửa code: chỉ dùng thư viện chuẩn của Python, chạy `python -X utf8 kiem-thu/chay.py` trước khi báo xong. Sửa xong thì `haru khoi-dong-lai` mới có hiệu lực.
