# Spec Delta

## Purpose

Đảm bảo thông báo lương không tiết lộ dữ liệu giữa các người nhận và trạng thái hiển thị luôn phản ánh đúng việc email đã được gửi hay chỉ được xem trước.

## ADDED Requirements

### Requirement: Nội dung email phải được tạo riêng theo người nhận
Khi gửi theo nhóm, hệ thống SHALL tạo tiêu đề và nội dung từ hồ sơ lương của từng người nhận. Dữ liệu của người được tìm kiếm ban đầu MUST NOT được sao chép cho người khác.

#### Scenario: Gửi thông báo cho một phòng
- **GIVEN** phòng có hai người nhận với dữ liệu lương khác nhau
- **WHEN** người có quyền gửi thông báo cho phòng đó
- **THEN** mỗi người chỉ nhận tên và dữ liệu lương của chính mình

### Requirement: Xem trước không được báo là đã gửi
Nếu chưa có cấu hình SMTP hoặc email chỉ được in xem trước, hệ thống MUST trả về trạng thái chưa gửi và không tính vào số email gửi thành công.

#### Scenario: Chưa cấu hình SMTP
- **WHEN** người dùng yêu cầu gửi email nhưng hệ thống chỉ tạo được bản xem trước
- **THEN** giao diện thông báo chưa gửi được và không hiển thị đã gửi thành công

### Requirement: Loại thông báo phải khớp lựa chọn giao diện
Nội dung thông báo SHALL tương ứng đúng với Biên chế, Hợp đồng hoặc Khác, không phân biệt dấu tiếng Việt trong giá trị lựa chọn.

#### Scenario: Chọn thông báo Biên chế
- **WHEN** người dùng chọn loại Biên chế
- **THEN** nội dung email hiển thị loại hình Biên chế và không rơi về mẫu Khác

### Requirement: Bí mật SMTP không được lưu mới trong dữ liệu nghiệp vụ
Hệ thống SHALL đọc thông tin xác thực SMTP từ kho bí mật và MUST NOT ghi mật khẩu SMTP mới vào app_data.

#### Scenario: Người quản trị kiểm tra cấu hình gửi thư
- **WHEN** hệ thống kiểm tra khả năng gửi email
- **THEN** hệ thống sử dụng cấu hình bí mật có sẵn và không tạo bản ghi chứa mật khẩu SMTP trong app_data
