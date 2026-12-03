# Tasks

## 1. Chuẩn bị dữ liệu & cấu hình

- [x] 1.1 Giảm PAGE_PERMISSIONS["manager"] về chỉ trang cơ bản trong config.py và verify py_compile OK

## 2. Thay đổi logic phân quyền trong main.py

- [x] 2.1 Thay kiểm tra quyền trang bằng ctx.allowed_tools (qua mapping tool↔mode) thay vì PAGE_PERMISSIONS theo role và verify py_compile OK

## 3. Thay đổi hiển thị nút trong sidebar

- [x] 3.1 Lọc admin_buttons theo ctx.allowed_tools trong ui/sidebar.py và verify py_compile OK

## 4. Kiểm tra tổng thể

- [x] 4.1 Chạy py_compile trên tất cả file đã sửa, xác nhận 0 lỗi cú pháp

## Workflow follow-up

- Archive change after verification.
