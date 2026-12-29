# Haru

Trợ lý riêng chạy trên máy Windows của bạn bằng Claude Code, nhận việc qua Telegram, có bộ nhớ lâu dài bằng file `.md`.

- Nhắn Telegram là máy mở session Claude Code để làm. Việc dài chạy ngầm, bạn vẫn chat tiếp được.
- Nhắc tên người hay việc nào thì đúng file về người/việc đó được nạp vào. Chưa có trong file thì tra lại hội thoại cũ.
- Hội thoại dài thì ghi bàn giao rồi mở session mới, không dùng compact.
- Xóa, gửi đi, đổi cấu hình máy: phải chờ bạn bấm **Duyệt** trên Telegram.
- Chạy theo giờ: soát lại cả ngày, dọn bộ nhớ, bản tin sáng.
- Gmail và Google Calendar, nhiều tài khoản cùng lúc.

Chỉ dùng thư viện chuẩn của Python, không phải cài thêm gói nào.

## Cần có

- Windows 11. Phần cất token và tự chạy khi mở máy dùng tính năng riêng của Windows nên chưa chạy được trên Mac, Linux.
- Python 3.13 và Claude Code:

```powershell
winget install --id Python.Python.3.13 --exact
```

```powershell
winget install --id Anthropic.ClaudeCode --exact
```

- Tài khoản Claude **của chính bạn**. Mở PowerShell mới, gõ `claude` một lần để đăng nhập. Mỗi người dùng tài khoản của mình, đừng cho người khác dùng chung qua bot.
- Tài khoản Telegram.

## Bật lần đầu

Mở PowerShell tại thư mục này rồi chạy:

```powershell
.\haru.cmd cai-dat --tu-file
```

1. Notepad mở ra. Lên Telegram tìm **@BotFather**, gửi `/newbot`, chép token nó đưa, dán vào Notepad rồi bấm Ctrl+S. Token được mã hóa bằng tài khoản Windows của bạn, file đó bị xóa ngay.
2. Notepad thứ hai hiện mã 6 số. Mở bot của bạn, bấm Start, gửi mã đó. Từ đó bot chỉ nghe mình bạn.

Ghép xong là Haru tự bật. Muốn nó tự chạy mỗi khi mở máy:

```powershell
.\haru.cmd tu-chay bat
```

Kho nhớ mặc định ở `%USERPROFILE%\Haru-kho-nho`. Muốn để chỗ khác thì sửa `cau-hinh.toml`.

## Dùng hằng ngày

Nhắn cho bot như nhắn với người. Gửi ảnh, file cũng được. Bấm trả lời vào một tin cũ thì Haru nói tiếp đúng việc đó.

| Lệnh | Việc |
|---|---|
| `/viec <đề bài>` | mở session riêng chạy ngầm |
| `/trangthai` | đang chạy gì |
| `/dung 12` | dừng việc số 12 |
| `/moi` | chốt lại, mở cuộc mới |
| `/tim <từ khóa>` | tra hội thoại cũ |
| `/lich` | việc chạy theo giờ và lời nhắc |

Không bấm Duyệt trong 15 phút thì coi như không. Mail chờ duyệt thì để được 24 giờ.

## Nối Gmail và Lịch

1. Vào [console.cloud.google.com](https://console.cloud.google.com), tạo một project, bật **Gmail API** và **Google Calendar API**.
2. Vào **Google Auth Platform**, tạo app loại **External**, rồi ở mục **Audience** bấm **Publish app**. Để ở chế độ Testing thì cứ 7 ngày Google lại bắt đăng nhập lại.
3. Vào **Clients**, tạo client loại **Desktop app**, tải file json về.
4. Nạp file đó, rồi nối từng tài khoản, mỗi tài khoản một tên:

```powershell
.\haru.cmd google khoa "đường dẫn tới file json"
```

```powershell
.\haru.cmd google them ca-nhan
```

Google sẽ cảnh báo app chưa được xác minh, vì đây là app của chính bạn: bấm **Advanced** rồi đi tiếp. Mail công ty hoặc trường có thể bị quản trị viên chặn app ngoài.

Nối xong thì bật `ban-tin-sang` và `theo-doi-viec` trong `lich.toml`.

## Chạy theo giờ

Sửa ở `lich.toml`, đề bài ở `viec-dinh-ky/`. Máy phải bật thì mới chạy. Haru giữ máy không tự ngủ khi cắm điện, nhưng gập màn hình thì máy vẫn ngủ. Lỡ giờ thì mở máy lên sẽ chạy bù.

## Quản lý

`.\haru.cmd khoi-dong-lai` để nhận cấu hình mới, `.\haru.cmd tat` để tắt. Có lỗi thì xem `du-lieu/nhat-ky/haru.log`.

## An toàn và riêng tư

- `du-lieu/` chứa token, database và file bạn gửi. Kho nhớ chứa chuyện riêng của bạn. **Đừng đưa hai chỗ này lên mạng.** `.gitignore` đã loại sẵn `du-lieu/`.
- Session chạy ở chế độ `auto` của Claude Code, thêm một lớp canh riêng. Không lớp nào bắt được hết mọi thứ, nên đừng cho Haru chạy trên máy có dữ liệu bạn không chấp nhận mất, và nhớ sao lưu.
- Haru dùng hạn mức của tài khoản Claude đang đăng nhập trên máy. Mỗi session mới tốn vài chục nghìn token ngay lúc mở.

## Kiểm thử

```powershell
python -X utf8 kiem-thu/chay.py
```

Không đụng dữ liệu thật, không gọi mạng ngoài, không tốn lượt Claude.
