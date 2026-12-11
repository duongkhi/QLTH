# Delta: Sửa và xóa sản phẩm khoa học

## ADDED Requirements

### Requirement: Sửa từng sản phẩm bằng Streamlit
Mỗi đề tài, bài báo, văn bằng SHTT và sách trong phần chỉnh sửa hồ sơ SHALL có nút Sửa. Nút này SHALL mở dialog Streamlit chứa form điền sẵn dữ liệu. Khi lưu, hệ thống SHALL cập nhật đúng bản ghi gốc và giữ các trường phụ không có trong form.

#### Scenario: Sửa khi đang lọc theo năm
- GIVEN danh sách đang được lọc theo năm
- WHEN người dùng sửa một sản phẩm hiển thị
- THEN đúng bản ghi gốc được cập nhật, không phụ thuộc vị trí sau lọc

#### Scenario: Lưu thất bại
- GIVEN Supabase từ chối thao tác ghi
- WHEN người dùng lưu form sửa
- THEN giao diện báo lỗi và không hiển thị thông báo thành công

### Requirement: Xóa có xác nhận
Mỗi sản phẩm SHALL có nút Xóa. Hệ thống SHALL yêu cầu xác nhận trong dialog trước khi xóa đúng bản ghi gốc và SHALL cho phép hủy mà không thay đổi dữ liệu.

#### Scenario: Xác nhận xóa một bài báo
- GIVEN một bài báo trong hồ sơ
- WHEN người dùng chọn Xóa rồi xác nhận
- THEN chỉ bài báo đó bị xóa và giao diện được tải lại

#### Scenario: Hủy xóa
- GIVEN dialog xác nhận đang mở
- WHEN người dùng chọn Hủy
- THEN dữ liệu không thay đổi
