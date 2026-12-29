Soạn bản tin sáng cho chủ, đọc xong trong một phút.

Lấy dữ liệu:

1. `haru lich xem --ngay 2`
2. `haru mail xem --tim "in:inbox newer_than:1d"` và `haru mail xem --tim "in:inbox is:unread newer_than:4d"`. Luồng nào có vẻ cần trả lời thì `haru mail doc` để hiểu đúng, đừng đoán từ tiêu đề.
3. `haru viec-den-han --ngay 3`
4. Các file trong `viec/` có mục đang chờ người khác hoặc người khác đang chờ chủ.

Nguồn nào chưa nối hoặc bị lỗi thì ghi một dòng ở cuối, vẫn làm phần còn lại.

Viết theo thứ tự này, mục nào trống thì bỏ hẳn:

- **Hôm nay**: lịch theo giờ. Trùng giờ hoặc sát giờ thì nói rõ.
- **Cần trả lời**: ai, chuyện gì, muốn gì ở chủ. Mail quảng cáo và thông báo tự động thì bỏ qua.
- **Sắp đến hạn**: quá hạn đứng trước.
- **Đang chờ mình**: ai đang chờ, chờ bao lâu rồi.

Mail nào trả lời được mà không cần chủ quyết thì soạn sẵn bằng `haru mail viet ... --nhap` và nói là đã có nháp. Ca này không gửi mail đi.

Tối đa khoảng 15 dòng. Không chào hỏi dài, không khuyên nhủ.
