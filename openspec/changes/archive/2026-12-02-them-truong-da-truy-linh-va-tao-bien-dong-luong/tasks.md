# Tasks

## 1. Migration trường da_truy_linh trên Supabase

- [x] 1.1 Viết script migration: duyệt toàn bộ salary_profiles trên Supabase, gán da_truy_linh = true cho mọi mục biến động chưa có trường này, lưu lại và verify py_compile OK

## 2. Hoàn thiện form tạo biến động lương mới

- [x] 2.1 Sửa _render_salary_upload_section trong utils.py: phần review hiển thị các trường trích xuất dưới dạng text input (ngày hiệu lực, số QD, hệ số lương, tiền lương, phụ cấp, tổng cộng, lý do...) thay vì chỉ JSON thô, verify py_compile OK
- [x] 2.2 Thêm nút "Lưu biến động mới" trong phần review của overview.py: khi bấm, lấy dữ liệu từ các text input, gán da_truy_linh = true, bổ sung vào lich_su_bien_dong_luong của profile tương ứng trên Supabase, verify py_compile OK

## 3. Kiểm tra tổng thể

- [x] 3.1 Chạy py_compile trên tabs/salary/overview.py, tabs/salary/utils.py, xác nhận 0 lỗi cú pháp
- [x] 3.2 Chạy script migration trên Supabase, xác nhận trường da_truy_linh đã có trong các mục biến động

## Workflow follow-up

- Archive change after verification.
