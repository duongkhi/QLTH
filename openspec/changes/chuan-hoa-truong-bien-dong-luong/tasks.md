# Tasks

## 1. Cập nhật hàm trích xuất ảnh (utils.py)

- [x] 1.1 Sửa `_extract_text_from_image_bytes`: Prompt Gemini chỉ yêu cầu trích xuất các trường chuẩn hóa (thêm `ghi_chu_truy_linh`, giữ `he_so_doc_hai` và `he_so_doc_hai_tien` riêng, không trích xuất `vuot_khung`, `he_so_vuot_khung`, `pc_ld_bang_tien`, `he_so_doc_hai_theo_vi_tri`, `truy_lĩnh`), verify py_compile OK

## 2. Cập nhật form chỉnh sửa trích xuất (utils.py)

- [x] 2.1 Sửa `_render_salary_upload_section`: Phần review chỉ hiển thị các trường chuẩn hóa (ngày_hieu_luc, quyet_dinh_so, he_so_luong, luong_co_ban, phu_cap, tien_luong, tong_cong, ghi_chu, ly_do_bien_dong, he_so_doc_hai, he_so_doc_hai_tien, pc_ld, truy_linh, ghi_chu_truy_linh, da_truy_linh), verify py_compile OK

## 3. Cập nhật form tạo biến động mới (overview.py)

- [x] 3.1 Sửa form tạo biến động mới: Chỉ hiển thị các trường chuẩn hóa, khi lưu chỉ ghi các trường đó vào Supabase, verify py_compile OK

## 4. Kiểm tra tổng thể

- [x] 4.1 Chạy py_compile trên tabs/salary/overview.py, tabs/salary/utils.py, xác nhận 0 lỗi cú pháp

## Workflow follow-up

- Archive change after verification.
