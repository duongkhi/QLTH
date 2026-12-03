# Design

## Context

Hiện tại salary_profile trên Supabase lưu `lich_su_bien_dong_luong` là danh sách các mục biến động, mỗi mục có các trường như `nam`, `thang`, `he_so_luong`, `tien_luong`, `tong_cong`, `ngay_hieu_luc`, `quyet_dinh_so`, v.v. Chưa có trường `da_truy_linh` để đánh dấu đã tính vào bảng lương tháng.

Mục tạo biến động lương mới trong `tabs/salary/overview.py` đã có form nhập thủ công và khung upload minh chứng (`_render_salary_upload_section` trong `tabs/salary/utils.py`). Khung upload hiện dùng Gemini để trích xuất văn bản từ PDF/DOCX, hiển thị JSON thô trong expander, và có nút "Áp dụng vào biểu mẫu" để gán dữ liệu vào `st.session_state` rồi rerun.

## Goals / Non-Goals

**Goals:**
- Thêm trường `da_truy_linh` (boolean, mặc định true) vào mỗi mục biến động trong salary_profile.
- Migration: gán `da_truy_linh = true` cho mọi mục biến động hiện có trên Supabase.
- Hoàn thiện form tạo biến động mới: upload minh chứng → Gemini trích xuất → hiển thị form chỉnh sửa (các trường ngày, số QD, hệ số, tiền lương, phụ cấp, tổng cộng, lý do...) → bấm Lưu thì ghi vào Supabase.
- Khi lưu biến động mới, gán `da_truy_linh = true`.

**Non-Goals:**
- Không tạo skill xuất bảng lương trên máy local (sau này).
- Không thay đổi cấu trúc lưu trữ ngoài trường `da_truy_linh`.
- Không tích hợp duyệt biến động qua email.

## Decisions

### D1: Trường `da_truy_linh` lưu ở cấp mục biến động
Lưu trực tiếp trong mỗi phần tử của `lich_su_bien_dong_luong` thay vì lưu riêng ở cấp profile. Lý do: mỗi biến động có thể có trạng thái truy lĩnh khác nhau (ví dụ: tháng 10 đã truy limb, tháng 11 chưa).

### D2: Migration một lần
Chạy script hoặc code trong lần khởi động đầu tiên để duyệt qua toàn bộ `salary_profiles` trên Supabase, gán `da_truy_linh = true` cho mọi mục biến động chưa có trường này. Tạm thời coi tất cả đã truy limb.

### D3: Sử dụng lại `_render_salary_upload_section`
Khung upload hiện đã có sẵn: đọc file → fix_tcvn3_text → gọi `generate_gemini_text_real` → parse JSON → lưu vào session_state stage "review" → hiển thị expander JSON + nút Áp dụng/Hủy. Thiết kế sẽ mở rộng phần "review" để hiển thị các trường dưới dạng text input (không chỉ JSON thô) để kế toán chỉnh sửa, rồi nút "Lưu biến động" ghi vào Supabase.

### D4: Trường trích xuất từ Gemini ánh xạ sang fields Supabase
Gemini trích xuất ra: `ngay` (dd/mm/yyyy), `so_quyet_dinh`, `ma_ngach`, `he_so_luong`, `luong_co_ban`, `phu_cap`, `tien_luong`, `tong_cong`, `ghi_chu`. Ánh xạ sang fields Supabase: `ngay_hieu_luc`, `quyet_dinh_so`, `he_so_luong`, `luong_co_ban`, `phu_cap`, `tien_luong`, `tong_cong`, `ly_do_bien_dong`. Trường `nam`, `thang` tách từ `ngay_hieu_luc`. Trường `bac_luong`, `pc_ld` để trống nếu Gemini không trích xuất.

## Risks / Trade-offs

- [Risk] Gemini có thể trích xuất sai định dạng ngày hoặc số. → [Mitigation] Hiển thị form chỉnh sửa cho kế toán trước khi lưu, cho phép sửa lỗi OCR.
- [Risk] File ảnh chụp handwriting Gemini có thể đọc kém. → [Mitigation] Thông báo cho kế toán kiểm tra kỹ trước khi lưu.
- [Risk] Migration gán `da_truy_linh = true` cho dữ liệu cũ có thể không đúng nếu một số biến động chưa thực tế được tính lương. → [Mitigation] Đây là giả định tạm thời theo yêu cầu người dùng, có thể sửa sau bằng form chỉnh sửa chi tiết biến động.

## Migration Plan

1. Triển khai code thêm trường `da_truy_linh` vào form tạo biến động mới.
2. Chạy script migration một lần duyệt toàn bộ `salary_profiles` trên Supabase, gán `da_truy_linh = true` cho mọi mục biến động chưa có trường này, lưu lại.
3. Kiểm tra bằng script tra cứu vài profile mẫu.

## Open Questions

- Có cần thêm nút "Đánh dấu đã truy limb" cho mỗi mục biến động trong danh sách lịch sử không? (Có thể làm sau)
