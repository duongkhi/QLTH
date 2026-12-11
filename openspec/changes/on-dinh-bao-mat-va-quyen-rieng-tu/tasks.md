# Tasks

## 1. Phiên đăng nhập an toàn

- [x] 1.1 Vô hiệu hóa khôi phục/lưu phiên từ tệp dùng chung trong `ui/local_session.py`, bỏ checkbox ghi nhớ trong `ui/auth_ui.py`; xác minh test trình duyệt mới không được đăng nhập tự động.
- [x] 1.2 Xóa tải phiên cục bộ trong `main.py`, dọn dữ liệu chờ khi đăng xuất và xóa tệp phiên cũ nếu có; chạy py_compile và test trạng thái phiên.

## 2. Nền đọc/ghi xác thực và phân loại dữ liệu

- [x] 2.1 Thêm chế độ đọc nghiêm ngặt trong `supabase_adapter.py`, sửa `user_service.py` để không khởi tạo auth khi lỗi đọc và trả đúng kết quả ghi; xác minh test mock lỗi Supabase không gọi save.
- [x] 2.2 Bổ sung đầy đủ khóa hệ thống trong `config.py` và xác minh test danh sách hồ sơ không chứa salary/SMTP/thông báo/biểu mẫu/Skill.

## 3. Quyền dữ liệu và hồ sơ công khai

- [x] 3.1 Sửa `chat_agent.py`: tách quyền từng miền dữ liệu, whitelist tìm kiếm, lọc kết quả công khai và kiểm tra lại quyền khi xác nhận cập nhật; xác minh test guest/user/manager/admin.
- [x] 3.2 Sửa `ui/profile_ui.py` áp dụng Public cho mọi section, khử trùng bài báo, sửa mốc 5 năm và kiểm tra kết quả lưu; thêm test hàm công khai/khử trùng và chạy py_compile.
- [x] 3.3 Sửa `ui/user_admin_ui.py` không tự công khai dữ liệu mới, xử lý danh sách rỗng và lưu đúng hồ sơ liên kết; thêm test cho các hàm thuần liên quan.

## 4. Thông báo lương đúng người nhận

- [x] 4.1 Sửa `tabs/salary/utils.py`: chuẩn hóa loại thông báo, preview trả trạng thái chưa gửi, SMTP chỉ đọc secrets, bổ sung import os và sửa trùng widget key; xác minh test không gửi thật.
- [x] 4.2 Sửa `tabs/salary/notice.py` render email riêng cho từng cán bộ nhận và dùng lựa chọn thông báo đơn; xác minh test nhóm hai cán bộ nhận hai nội dung tương ứng.

## 5. Xác minh tích hợp Gói 1

- [x] 5.1 Chạy py_compile toàn bộ tệp đã sửa, pytest toàn project và Ruff cho phạm vi Gói 1; yêu cầu không còn lỗi cú pháp, test đạt và không phát sinh tham chiếu chưa định nghĩa mới.
- [x] 5.2 Chạy `openspec validate on-dinh-bao-mat-va-quyen-rieng-tu --strict` và đối chiếu từng scenario với mã/test thực tế.

## Workflow follow-up

- Chỉ archive sau khi cả ba gói đã được kiểm tra cùng nhau và không còn lỗi nghiêm trọng.
