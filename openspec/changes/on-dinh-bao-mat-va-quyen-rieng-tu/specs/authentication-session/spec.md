# Spec Delta

## Purpose

Đảm bảo phiên đăng nhập không bị chia sẻ giữa các trình duyệt và cấu hình xác thực không bị thay đổi khi hệ thống chưa đọc được trạng thái dữ liệu hiện có.

## ADDED Requirements

### Requirement: Không xác thực bằng tệp phiên dùng chung
Hệ thống MUST NOT tự động đăng nhập một phiên Streamlit từ tệp dữ liệu dùng chung trên máy chủ.

#### Scenario: Trình duyệt mới mở ứng dụng
- **GIVEN** trên máy chủ từng tồn tại tệp ghi nhớ phiên của quản trị viên
- **WHEN** một trình duyệt mới chưa đăng nhập mở ứng dụng
- **THEN** ứng dụng vẫn ở trạng thái chưa đăng nhập và không nhận vai trò của quản trị viên

### Requirement: Đăng xuất xóa toàn bộ trạng thái nhạy cảm của phiên
Khi đăng xuất, hệ thống SHALL xóa trạng thái đăng nhập, dữ liệu cập nhật đang chờ và lịch sử chat khỏi phiên hiện tại.

#### Scenario: Người khác dùng tiếp cùng phiên sau đăng xuất
- **WHEN** người dùng trước đăng xuất rồi một tài khoản khác đăng nhập trên cùng phiên Streamlit
- **THEN** tài khoản mới không thể xác nhận thao tác ghi hoặc xem dữ liệu chờ của tài khoản trước

### Requirement: Lỗi đọc cấu hình xác thực không được gây ghi đè
Hệ thống MUST phân biệt cấu hình chưa tồn tại với lỗi đọc cơ sở dữ liệu và MUST NOT khởi tạo/ghi cấu hình mặc định khi đọc thất bại.

#### Scenario: Supabase tạm thời không đọc được auth_config
- **GIVEN** auth_config đã tồn tại nhưng truy vấn đọc gặp lỗi
- **WHEN** người dùng mở màn hình đăng nhập
- **THEN** hệ thống hiển thị lỗi kết nối, không tạo admin mặc định và không ghi đè auth_config

### Requirement: Ghi cấu hình xác thực phải được xác nhận kết quả
Thao tác tạo, sửa hoặc xóa tài khoản SHALL chỉ báo thành công khi thao tác ghi cấu hình trả về thành công.

#### Scenario: Ghi auth_config thất bại
- **WHEN** Supabase từ chối hoặc không thực hiện được thao tác ghi
- **THEN** hệ thống trả về trạng thái thất bại và không xác nhận rằng tài khoản đã được thay đổi
