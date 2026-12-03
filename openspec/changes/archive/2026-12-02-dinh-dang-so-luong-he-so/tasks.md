# Tasks

## 1. Cập nhật hàm format trong utils.py

- [ ] 1.1 Sửa `_fmt_he_so`: dùng dấu chấm phân cách thập phân (1.23) và verify py_compile OK
- [ ] 1.2 Thêm `_fmt_tien`: định dạng tiền với dấu cách phân cách nghìn và đơn vị đ (1 234 567 đ) và verify py_compile OK

## 2. Áp dụng định dạng trong overview.py

- [x] 2.1 Cột "Lương thực nhận" dùng `_fmt_tien` và verify py_compile OK
- [x] 2.2 Các expander chi tiết biến động dùng `_fmt_tien`/`_fmt_he_so` cho tiền và hệ số và verify py_compile OK

## 3. Áp dụng định dạng trong notice.py

- [x] 3.1 Hiển thị biến động gần nhất dùng `_fmt_tien`/`_fmt_he_so` và verify py_compile OK

## 4. Kiểm tra tổng thể

- [x] 4.1 Chạy py_compile trên tất cả file đã sửa, xác nhận 0 lỗi cú pháp
