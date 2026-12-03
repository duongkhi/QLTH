# Proposal

## Why

Hiện tại trường biến động lương (`lich_su_bien_dong_luong`) chứa quá nhiều trường trùng lặp và các trường công thức (vuot_khung, pc_ld_bang_tien, he_so_vuot_khung...) không cần nhập thủ công. Điều này gây nhầm lẫn khi nhập liệu và khó bảo trì. Cần chuẩn hóa lại danh sách trường để chỉ chứa những giá trị thực sự được nhập từ quyết định lương.

## What Changes

- **Gộp:** `truy_linh` và `truy_lĩnh` → `truy_linh` (một trường duy nhất)
- **Thêm:** `ghi_chu_truy_linh` (cờ ghi chú cho tự lĩnh)
- **Giữ riêng:** `he_so_doc_hai` (theo lương) và `he_so_doc_hai_tien` (bằng tiền) — tách thành 2 trường
- **Bỏ (không nhập nữa, là cột công thức):** `vuot_khung`, `he_so_vuot_khung`, `pc_ld_bang_tien`, `he_so_doc_hai_theo_vi_tri`, `truy_lĩnh`
- **Giữ:** `he_so_luong`, `pc_ld` (hệ số), `tien_luong`, `phu_cap`, `tong_cong`, `luong_co_ban`, `bac_luong`, `nam`, `thang`, `ngay_hieu_luc`, `quyet_dinh_so`, `ghi_chu`, `da_truy_linh`

**BREAKING:** Cấu trúc JSON của `lich_su_bien_dong_luong` thay đổi — các trường bị bỏ sẽ không còn được ghi vào Supabase.

## Capabilities

### New Capabilities

- `salary-variation-field-standardization`: Chuẩn hóa danh sách trường biến động lương trong salary_profile.

### Modified Capabilities

- `salary-variation-management`: Yêu cầu thay đổi danh sách trường trong `lich_su_bien_dong_luong` (thêm `ghi_chu_truy_linh`, gộp `truy_linh`, bỏ các trường công thức).

## Impact

- `tabs/salary/overview.py`: Form tạo biến động mới chỉ hiển thị các trường đã chuẩn hóa.
- `tabs/salary/utils.py`: `_render_salary_upload_section` và `_extract_text_from_image_bytes` cập nhật prompt và trường trích xuất.
- `migrate_da_truy_linh.py`: Có thể cần cập nhật nếu muốn chuẩn hóa dữ liệu cũ trên Supabase (tùy chọn).
