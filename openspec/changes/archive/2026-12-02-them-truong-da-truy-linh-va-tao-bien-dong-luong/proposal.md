# Proposal

## Why

Hiện tại salary_profile trên Supabase chưa có trường `da_truy_linh` để đánh dấu biến động lương đã được tính vào bảng lương tháng (truy lĩnh). Ngoài lại, mục tạo biến động lương mới cần được hoàn thiện: cho phép kế toán upload minh chứng (PDF/DOCX/ảnh), hệ thống dùng Gemini trích xuất thông tin biến động, hiển thị để kế toán chỉnh sửa trước khi lưu vào Supabase.

## What Changes

- Thêm trường `da_truy_linh` (boolean) vào mỗi mục trong `lich_su_bien_dong_luong` của salary_profile trên Supabase. Mọi mục biến động hiện có sẽ được gán `da_truy_linh = true` (tạm thời coi tất cả đã truy lĩnh).
- Hoàn thiện form tạo biến động lương mới: thêm khung upload minh chứng, gọi Gemini để đọc văn bản/ảnh và trích ra các trường biến động (hệ số lương, tiền lương, phụ cấp, ngày hiệu lực, số QD...), hiển thị kết quả trích xuất để kế toán chỉnh sửa, khi bấm Lưu thì bổ sung vào `lich_su_bien_dong_luong` trên Supabase.

## Capabilities

### New Capabilities

- `salary-variation-management`: Quản lý biến động lương (tạo mới, trích xuất từ minh chứng, đánh dấu đã truy lĩnh) trên salary_profile của Supabase.

### Modified Capabilities

- (none)

## Impact

- `tabs/salary/overview.py`: Thêm trường `da_truy_linh` khi tạo hồ sơ lương mới và khi lưu biến động mới.
- `tabs/salary/utils.py`: Cập nhật `_render_salary_upload_section` để hiển thị dữ liệu trích xuất cho kế toán chỉnh sửa trước khi áp dụng vào biểu mẫu.
- Supabase key `salary_profiles`: cấu trúc dữ liệu của `lich_su_bien_dong_luong` thêm trường `da_truy_linh`.
