# Spec Delta

## Purpose

Đảm bảo các Skill được duyệt thực hiện đúng thao tác nghiệp vụ, chỉ ngườI có quyền được chạy và kết quả hiển thị phản ánh thật việc ghi dữ liệu.

## ADDED Requirements

### Requirement: Skill M20 phải cập nhật được trường có dữ liệu
Hệ thống SHALL dùng cùng tên khóa giữa dữ liệu lương và cột Excel cần cập nhật.

#### Scenario: Hệ số lương thay đổi ở tháng trước
- **WHEN** Skill tạo bảng tháng mới từ dữ liệu tháng trước
- **THEN** ô hệ số lương nhận giá trị mới thay vì luôn bị để trống

### Requirement: Skill tài liệu phải ghi đúng salary_profiles
Hệ thống SHALL cập nhật lịch sử trong phần tử tương ứng của `salary_profiles` và MUST NOT ghi lịch sử lương sang hồ sơ cá nhân khác.

#### Scenario: Trích xuất quyết định của một cán bộ
- **WHEN** Skill xác định được cán bộ và dữ liệu hợp lệ
- **THEN** lịch sử được thêm vào đúng phần tử trong `salary_profiles` và kết quả ghi được kiểm tra

### Requirement: Quyền hiển thị và quyền chạy phải đồng bộ
Khi cấp Skill, hệ thống SHALL cập nhật cả cây hiển thị và danh sách ngườI được chạy; khi gỡ Skill SHALL thu hồi đồng bộ.

#### Scenario: Admin cấp Skill cho một ngườI dùng
- **WHEN** ngườI dùng mở sidebar và chạy Skill được cấp
- **THEN** Skill xuất hiện và kiểm tra quyền chạy cũng cho phép

### Requirement: Thống kê bài báo phải khử trùng
Thống kê SHALL phân biệt số bài duy nhất với lượt đóng góp và đọc thống nhất vai trò tác giả.

#### Scenario: Hai hồ sơ cùng đồng tác giả một bài
- **WHEN** thống kê toàn hệ thống
- **THEN** bài được tính một lần ở số bài duy nhất và hai lần ở lượt đóng góp
