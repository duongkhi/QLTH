# Proposal

## Why

Ứng dụng đang có các lỗi có thể đăng nhập nhầm phiên trên máy chủ dùng chung, lộ dữ liệu cá nhân/tài chính qua chat và hồ sơ công khai, ghi đè cấu hình người dùng khi đọc dữ liệu lỗi, cùng nguy cơ gửi thông tin lương của một người cho cả nhóm. Các lỗi này cần được xử lý trước mọi thay đổi tính năng khác.

## What Changes

- Loại bỏ cơ chế tự đăng nhập từ tệp dùng chung trên máy chủ.
- Áp dụng quyền riêng cho từng miền dữ liệu và chỉ cho phép truy vấn trường hồ sơ được công khai khi người dùng không có quyền xem đầy đủ.
- Áp dụng cấu hình Public cho toàn bộ nội dung hồ sơ, tránh tự động công khai dữ liệu mới từ CV.
- Phân biệt dữ liệu không tồn tại với lỗi đọc Supabase; không ghi cấu hình xác thực khi trạng thái dữ liệu chưa chắc chắn.
- Tạo nội dung thông báo lương riêng cho từng người nhận và không báo đã gửi khi mới chỉ xem trước.
- Bổ sung đầy đủ khóa hệ thống và kiểm thử hồi quy bằng dữ liệu giả lập.

## Capabilities

### New Capabilities

- `authentication-session`: Phiên đăng nhập phải gắn với từng người dùng/trình duyệt và không dùng tệp chia sẻ trên máy chủ để xác thực tự động.
- `data-access-privacy`: Quyền truy cập dữ liệu chi tiết, tìm kiếm hồ sơ và hiển thị công khai phải được thực thi nhất quán.
- `salary-notification-delivery`: Xem trước và gửi thông báo lương phải đúng người nhận, đúng nội dung và đúng trạng thái gửi.

### Modified Capabilities

Không thay đổi requirement của capability hiện có; quyền trang vẫn giữ nguyên, quyền dữ liệu được quy định bởi capability mới.

## Impact

- Xác thực và điều hướng: `main.py`, `ui/auth_ui.py`, `ui/local_session.py`.
- Quyền dữ liệu: `chat_agent.py`, `config.py`, `supabase_adapter.py`, `user_service.py`, `ui/profile_ui.py`, `ui/user_admin_ui.py`.
- Thông báo lương: `tabs/salary/notice.py`, `tabs/salary/utils.py`.
- Kiểm thử: bổ sung test hồi quy, không ghi Supabase hoặc gửi email thật.
