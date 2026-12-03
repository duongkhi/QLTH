# salary-variation-management Specification

## Purpose

Quản lý biến động lương trên salary_profile: tạo mới biến động từ minh chứng (PDF/DOCX/ảnh) bằng Gemini, hiển thị để kế toán chỉnh sửa, lưu vào Supabase, và đánh dấu trường `da_truy_linh` cho từng mục biến động.

## Requirements

### Requirement: Salary profile có trường da_truy_linh
Mỗi mục trong `lich_su_bien_dong_luong` của salary_profile SHALL có trường `da_truy_linh` (boolean) để đánh dấu đã tính vào bảng lương tháng hay chưa.

#### Scenario: Mục biến động hiện có được gán da_truy_linh = true
- **GIVEN** salary_profile trên Supabase đã có dữ liệu biến động cũ
- **WHEN** hệ thống khởi tạo trường `da_truy_linh`
- **THEN** mọi mục biến động hiện có được gán `da_truy_linh = true`

### Requirement: Tạo biến động lương mới từ minh chứng
Kế toán SHALL có thể upload file minh chứng (PDF/DOCX/ảnh), hệ thống dùng Gemini trích xuất thông tin biến động và hiển thị để chỉnh sửa trước khi lưu.

#### Scenario: Upload PDF minh chứng và trích xuất thông tin
- **GIVEN** kế toán upload file PDF chứa quyết định tăng lương
- **WHEN** hệ thống gọi Gemini để đọc và trích xuất
- **THEN** hiển thị các trường đã trích xuất (hệ số lương, tiền lương, ngày hiệu lực, số QD...) cho kế toán xem và chỉnh sửa

#### Scenario: Kế toán chỉnh sửa rồi bấm Lưu
- **GIVEN** dữ liệu trích xuất đã hiển thị trên form chỉnh sửa
- **WHEN** kế toán sửa một số trường và bấm nút Lưu
- **THEN** hệ thống bổ sung mục biến động mới vào `lich_su_bien_dong_luong` trên Supabase với `da_truy_linh = true`

### Requirement: Hiển thị biến động theo trạng thái da_truy_linh
Hệ thống SHALL phân biệt các biến động đã truy lĩnh (da_truy_linh = true) và chưa truy limb (da_truy_linh = false) khi hiển thị bảng lương tháng và thông báo lương.

#### Scenario: Lọc biến động đã truy lĩnh
- **GIVEN** có nhiều mục biến động với giá trị `da_truy_linh` khác nhau
- **WHEN** render bảng lương tháng hoặc thông báo lương
- **THEN** chỉ lấy mục biến động có `da_truy_linh = true` làm cơ sở hiển thị lương hiện tại
