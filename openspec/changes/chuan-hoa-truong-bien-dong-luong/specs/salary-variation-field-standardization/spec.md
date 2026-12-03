# Spec: salary-variation-field-standardization

## Purpose

Chuẩn hóa danh sách trường trong `lich_su_bien_dong_luong` của salary_profile: chỉ giữ những trường được nhập thủ công từ quyết định lương, bỏ các trường công thức, gộp trường trùng lặp, thêm trường ghi chú cho tự lĩnh.

## ADDED Requirements

### Requirement: Gộp trường tự lĩnh
Hệ thống SHALL gộp `truy_linh` và `truy_lĩnh` thành một trường duy nhất là `truy_linh` khi lưu biến động lương mới.

#### Scenario: Lưu biến động với trường truy_linh
- **GIVEN** user nhập biến động lương với trường `truy_linh`
- **WHEN** hệ thống lưu vào Supabase
- **THEN** chỉ có trường `truy_linh` được lưu, không còn trường `truy_lĩnh`

### Requirement: Thêm trường ghi chú cho tự lĩnh
Hệ thống SHALL có trường `ghi_chu_truy_linh` (chuỗi văn bản) để lưu ghi chú bổ sung cho tự lĩnh.

#### Scenario: Lưu biến động với ghi_chu_truy_linh
- **GIVEN** user nhập biến động lương với trường `ghi_chu_truy_linh`
- **WHEN** hệ thống lưu vào Supabase
- **THEN** trường `ghi_chu_truy_linh` được lưu kèm theo

### Requirement: Tách hệ số độc hại
Hệ thống SHALL tách `he_so_doc_hai` (theo lương) và `he_so_doc_hai_tien` (bằng tiền) thành 2 trường riêng biệt.

#### Scenario: Lưu biến động với hai hệ số độc hại
- **GIVEN** user nhập cả `he_so_doc_hai` và `he_so_doc_hai_tien`
- **WHEN** hệ thống lưu vào Supabase
- **THEN** cả 2 trường được lưu riêng biệt

## MODIFIED Requirements

### Requirement: Danh sách trường nhập trong form biến động lương
Hệ thống SHALL chỉ hiển thị và nhập các trường sau trong form tạo biến động lương mới: `nam`, `thang`, `ngay_hieu_luc`, `quyet_dinh_so`, `bac_luong`, `he_so_luong`, `luong_co_ban`, `pc_ld`, `tien_luong`, `phu_cap`, `tong_cong`, `ghi_chu`, `ly_do_bien_dong`, `da_truy_linh`, `he_so_doc_hai`, `he_so_doc_hai_tien`, `truy_linh`, `ghi_chu_truy_linh`.

#### Scenario: Form tạo biến động hiển thị đúng trường
- **GIVEN** user mở form tạo biến động lương mới
- **WHEN** form hiển thị
- **THEN** chỉ có các trường trong danh sách trên, không có `vuot_khung`, `he_so_vuot_khung`, `pc_ld_bang_tien`, `he_so_doc_hai_theo_vi_tri`, `truy_lĩnh`

## REMOVED Requirements

### Requirement: Trường công thức vuot_khung
**Reason:** Trường này được tính bằng công thức, không cần nhập thủ công.
**Migration:** Dữ liệu cũ trên Supabase giữ nguyên trường, không bị xóa; chỉ không hiển thị trong form nhập mới.

### Requirement: Trường công thức he_so_vuot_khung
**Reason:** Trường này được tính bằng công thức, không cần nhập thủ công.
**Migration:** Dữ liệu cũ trên Supabase giữ nguyên trường, không bị xóa; chỉ không hiển thị trong form nhập mới.

### Requirement: Trường công thức pc_ld_bang_tien
**Reason:** Trường này là tiền (công thức), không phải hệ số, không cần nhập thủ công.
**Migration:** Dữ liệu cũ trên Supabase giữ nguyên trường, không bị xóa; chỉ không hiển thị trong form nhập mới.

### Requirement: Trường he_so_doc_hai_theo_vi_tri
**Reason:** Trường này không được sử dụng trong quy trình mới.
**Migration:** Dữ liệu cũ trên Supabase giữ nguyên trường, không bị xóa; chỉ không hiển thị trong form nhập mới.

### Requirement: Trường truy_lĩnh (biến thể có dấu)
**Reason:** Trùng lặp với `truy_linh` (không dấu).
**Migration:** Dữ liệu cũ có trường `truy_lĩnh` giữ nguyên, nhưng form mới chỉ ghi vào `truy_linh`.
