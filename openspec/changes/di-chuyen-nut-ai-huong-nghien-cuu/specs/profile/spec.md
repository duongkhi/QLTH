# Delta: Nút AI hướng nghiên cứu

## ADDED Requirements

### Requirement: Nút AI chỉ nằm trong phần chỉnh sửa hồ sơ
Trang cá nhân public SHALL chỉ hiển thị nội dung hướng nghiên cứu. Nút tạo/cập nhật nội dung bằng AI SHALL nằm cạnh ô nội dung nghiên cứu trong phần chỉnh sửa hồ sơ của chính người dùng.

#### Scenario: Xem trang public
- GIVEN một hồ sơ public có dữ liệu nghiên cứu
- WHEN người dùng mở trang public
- THEN không có nút tạo nội dung bằng AI

#### Scenario: Chỉnh sửa hồ sơ của chính mình
- GIVEN người dùng mở phần chỉnh sửa hồ sơ cá nhân
- WHEN ô nội dung nghiên cứu được hiển thị
- THEN nút AI nằm cạnh ô này

### Requirement: Điều kiện dữ liệu nguồn tối thiểu
Nút AI SHALL chỉ được bật khi hồ sơ có ít nhất một mục có nội dung thuộc một trong các nhóm: đề tài, bài báo, văn bằng SHTT, sách/giáo trình. Hàm tổng hợp SHALL từ chối tạo nội dung khi không có dữ liệu nguồn hợp lệ.

#### Scenario: Hồ sơ không có sản phẩm nghiên cứu
- GIVEN tất cả bốn nhóm dữ liệu đều rỗng hoặc chỉ chứa giá trị không có nghĩa
- WHEN người dùng mở phần chỉnh sửa hồ sơ
- THEN nút AI bị khóa và hiển thị lý do

#### Scenario: Có ít nhất một sản phẩm hợp lệ
- GIVEN hồ sơ có ít nhất một đề tài, bài báo, SHTT hoặc sách có nội dung
- WHEN người dùng mở phần chỉnh sửa hồ sơ
- THEN nút AI được bật
