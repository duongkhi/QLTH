# OpenSpec Change: Tao bang luong thang moi & Quan ly tai lieu bien dong (chay local Hermes)

## Thay doi da thuc hien

### 1. File: `skill_manager.py`
- Thay the code skill `tao_bang_luong_thang_m20` (Mau so 20, chay local):
  - Sao chep file thang gan nhat (`mm_yyyy.xlsx`), doi ten thanh thang moi.
  - Neu file thang moi da ton tai -> tra loi loi yeu cau xac nhan ghi de (khong tu dong ghi de).
  - Doc `salary_profiles` tu Supabase, lay **lan bien dong gan nhat TRUOC thang muc tieu** (khong phai lan cuoi cung).
  - So sanh theo ho ten (trung ten -> them email).
  - Cap nhat cac cot khong chua cong thuc, to mau chu do o da thay doi.
  - Bo qua o chua cong thuc (bat dau bang `=`).
- Them skill moi `quan_ly_tai_lieu_bien_dong` (chay ngang):
  - Quet thu muc `bien_dong/` (pdf, jpg, png, docx, doc).
  - Dung Gemini phan tai noi dung, trích thong tin bien dong (ho ten, ngay co hieu luc, ngay tao, ly do, tien luong, tong cong, he so luong).
  - Tim can bo trong `salary_profiles` (theo ho ten).
  - Tao ban ghi bien dong moi trong `lich_su_bien_dong_luong` voi truong `so_thu_tu_bien_dong` co dinh dang `STT_mm_yyyy` (vd: `001_12_2026`).
  - Luu len Supabase.
  - Doi ten file thanh `STT_mm_yyyy.ext` va di chuyen sang thu muc `luu_tru_bien_dong`.

### 2. File: `main.py`
- Import va goi `ensure_tao_bang_luong_thang_m20_skill()` va `ensure_quan_ly_tai_lieu_bien_dong_skill()` khi khoi dong.

### 3. File: `openspec/specs/tao_bang_luong_thang_m20.md` (da cap nhat)
- Cap nhat spec theo 4 yeu cua ke toan:
  1. Ke toan chon duong dan, luu lai lan sau khong hoi (trung doi).
  2. Ten file chuan `mm_yyyy.xlsx`.
  3. Ho ten trong Excel so voi database, trung ten -> so them email.
  4. O cong thuc khong ghi de, de tu tinh; o thay doi to mau do.
  5. Skill cho admin, manager/ke toan (phan quyen).
  6. Hoi truoc khi ghi de file thang da co.
  7. Lay bien dung truoc thang muc tieu.
  8. Quan ly thu muc tai lieu bien dong (moi + luu tru).
  9. Bo sung truong `so_thu_tu_bien_dong` (`STT_mm_yyyy`) trong Supabase.

## Kiem tra
- `python -m py_compile skill_manager.py main.py` -> OK, khong loi cu phap.

## Luu y bao mat
- Skill chay local tren may ke toan, khong chay tren Streamlit Cloud.
- Khong luu so tai khoan ngan hang len Supabase.
- Thu muc `thu_muc_cau_hinh_ke_toan/` va file `.env` khong duoc len GitHub.
