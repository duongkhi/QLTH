# Spec Delta

## Purpose

Đảm bảo các luồng nạp, so sánh, tạo và chỉnh sửa Excel lương không dừng do lỗi mã nguồn và không làm sai/mất dữ liệu lịch sử.

## ADDED Requirements

### Requirement: Luồng Excel phải gọi được toàn bộ hàm cần thiết
Hệ thống SHALL định nghĩa đúng phạm vi các hàm/hằng số dùng khi nạp và tạo Excel lương, không phát sinh lỗi tên chưa định nghĩa.

#### Scenario: Mở file Excel lương hợp lệ
- **WHEN** người có quyền chọn file .xlsx và bắt đầu so sánh
- **THEN** hệ thống đọc được các sheet phù hợp và hiển thị kết quả mà không lỗi tên hàm

### Requirement: Trường lương mới phải thống nhất không dấu
Dữ liệu biến động mới SHALL dùng `truy_linh` và MUST NOT tạo thêm biến thể `truy_lĩnh`.

#### Scenario: Lưu biến động có tự lĩnh
- **WHEN** ngườI dùng tạo biến động từ Excel hoặc form
- **THEN** giá trị được ghi vào `truy_linh` và các phần đọc sau đều dùng cùng trường này

### Requirement: Sửa một biến động không được xóa trường khác
Khi sửa một mục lịch sử, hệ thống SHALL giữ lại các trường không được ngườI dùng thay đổi.

#### Scenario: Sửa ghi chú của biến động có truy thu và độc hại
- **WHEN** ngườI dùng chỉ thay đổi ghi chú rồi lưu
- **THEN** truy thu, độc hại và các trường khác vẫn được giữ nguyên

### Requirement: Xuất thay đổi phải đúng sheet và cột
Hệ thống SHALL ghi giá trị mới vào đúng sheet và cột tương ứng với nguồn đã phát hiện thay đổi.

#### Scenario: Hai sheet có thay đổi ở hai cột khác nhau
- **WHEN** ngườI dùng tải file bảng lương mới
- **THEN** mỗi thay đổi được ghi vào đúng sheet/cột nguồn, không gom vào một sheet duy nhất
