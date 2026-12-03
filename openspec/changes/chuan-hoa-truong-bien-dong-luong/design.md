# Design

## Context

Hiện tại `lich_su_bien_dong_luong` trong `salary_profile` chứa 33 trường, trong đó nhiều trường là công thức (vuot_khung, he_so_vuot_khung, pc_ld_bang_tien...) và nhiều trường trùng lặp (truy_linh/truy_lĩnh). Form tạo biến động mới hiện hiển thị tất cả các trường này, gây nhầm lẫn khi nhập liệu.

## Goals / Non-Goals

**Goals:**
- Chỉ hiển thị các trường thực sự được nhập từ quyết định lương trong form tạo biến động mới.
- Gộp `truy_linh` và `truy_lĩnh` thành `truy_linh`.
- Thêm `ghi_chu_truy_linh`.
- Giữ riêng `he_so_doc_hai` và `he_so_doc_hai_tien`.
- Bỏ hiển thị các trường công thức: `vuot_khung`, `he_so_vuot_khung`, `pc_ld_bang_tien`, `he_so_doc_hai_theo_vi_tri`, `truy_lĩnh`.

**Non-Goals:**
- Không xóa dữ liệu cũ trên Supabase (các trường cũ vẫn tồn tại trong JSON cũ, chỉ không được ghi mới).
- Không di chuyển dữ liệu cũ sang cấu trúc mới (tùy chọn sau này).
- Không thay đổi cấu trúc lưu trữ Supabase (key `salary_profiles` giữ nguyên).

## Decisions

### D1: Chỉ chỉnh sửa form nhập, không xóa dữ liệu cũ
Dữ liệu cũ trên Supabase giữ nguyên tất cả trường. Chỉ form tạo biến động mới được cập nhật để không ghi các trường bị bỏ.

**Rationale:** Rủi ro thấp, không ảnh hưởng dữ liệu lịch sử đã lưu.

### D2: Áp dụng thay đổi ở 2 nơi
- `tabs/salary/utils.py`: Hàm `_extract_text_from_image_bytes` (prompt Gemini) và `_render_salary_upload_section` (form chỉnh sửa).
- `tabs/salary/overview.py`: Phần tạo biến động mới (form nhập tay và lưu vào Supabase).

**Rationale:** Hai nơi này là nơi tạo biến động lương mới.

## Risks / Trade-offs

- [Risk] Dữ liệu cũ có trường `truy_lĩnh` sẽ không bị xóa, có thể gây nhầm lẫn khi xem lịch sử cũ.
- [Mitigation] Có thể thêm chú thích trong UI hoặc dọn dẹp dữ liệu cũ sau này.

## Migration Plan

1. Triển khai code thay đổi form tạo biến động mới.
2. Khởi động lại ứng dụng và kiểm tra form hiển thị đúng trường.
3. (Tùy chọn) Chạy script để xóa các trường không cần từ dữ liệu cũ trên Supabase.

## Open Questions

- Có cần dọn dẹp dữ liệu cũ trên Supabase (xóa các trường `vuot_khung`, `he_so_vuot_khung`, `pc_ld_bang_tien`, `he_so_doc_hai_theo_vi_tri`, `truy_lĩnh`) không?
