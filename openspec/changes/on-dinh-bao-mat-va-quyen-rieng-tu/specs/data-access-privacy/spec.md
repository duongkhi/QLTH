# Spec Delta

## Purpose

Đảm bảo quyền trên giao diện không tự động trở thành quyền đọc dữ liệu nhạy cảm và mọi nội dung hồ sơ công khai đều tuân theo lựa chọn hiển thị của người dùng.

## ADDED Requirements

### Requirement: Quyền dữ liệu phải theo đúng miền nghiệp vụ
Hệ thống SHALL kiểm tra quyền tài chính, lương, hồ sơ và tri thức độc lập. Một công cụ không liên quan MUST NOT cấp quyền xem số liệu tài chính chi tiết.

#### Scenario: Người dùng chỉ có quyền journal_admin
- **GIVEN** người dùng có allowed_tools chỉ chứa journal_admin và không có quyền tài chính
- **WHEN** người dùng yêu cầu số liệu kinh phí qua chat
- **THEN** hệ thống không trả về ngân sách, giải ngân hoặc chứng từ chi tiết

### Requirement: Tìm hồ sơ chỉ dùng trường được phép
Hệ thống SHALL giới hạn trường tìm kiếm theo quyền của người yêu cầu. Khách và người không có quyền xem riêng tư MUST NOT nhận giá trị của trường chưa được công khai.

#### Scenario: Khách tìm theo số điện thoại riêng tư
- **GIVEN** số điện thoại của hồ sơ không nằm trong danh sách công khai
- **WHEN** khách yêu cầu tìm hồ sơ theo số điện thoại
- **THEN** hệ thống từ chối trường tìm kiếm và không trả về số điện thoại

### Requirement: Mọi phần hồ sơ đều tuân thủ cấu hình công khai
Hệ thống SHALL áp dụng cấu hình Public cho thông tin chung, hướng nghiên cứu, đề tài, công bố, văn bằng SHTT, sách và giáo trình.

#### Scenario: Người dùng tắt Public cho đề tài
- **GIVEN** hồ sơ có đề tài nhưng trường de_tai không được phép công khai
- **WHEN** khách mở trang lý lịch khoa học
- **THEN** khách không thấy danh sách đề tài

### Requirement: Dữ liệu mới không tự động được công khai
Khi nhập hoặc trích xuất trường mới, hệ thống MUST giữ trạng thái riêng tư mặc định trừ khi người có thẩm quyền chủ động cho phép công khai.

#### Scenario: Trích xuất CV có thông tin gia đình
- **WHEN** quản trị viên tải CV và lưu thông tin gia đình vào hồ sơ
- **THEN** trường gia đình được lưu nhưng không tự động xuất hiện trên trang công khai

### Requirement: Khóa hệ thống không được nhận là hồ sơ cá nhân
Hệ thống SHALL loại toàn bộ khóa cấu hình, lương, thông báo, biểu mẫu và cây Skill khỏi danh sách hồ sơ cá nhân.

#### Scenario: Liệt kê hồ sơ khi có salary_profiles và smtp_config
- **WHEN** hệ thống lấy danh sách hồ sơ cá nhân
- **THEN** salary_profiles, smtp_config và các khóa hệ thống khác không xuất hiện trong danh sách
