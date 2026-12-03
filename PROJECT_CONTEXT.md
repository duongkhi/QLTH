# PROJECT_CONTEXT.md
# Cấu trúc dự án autofill — hướng dẫn cho Hermes khi sửa code

Mục đích: giúp Hermes đọc trước mỗi lần thay đổi, tránh thiếu import, thiếu hàm, thiếu liên kết giữa các script.

---

## 1. Cấu trúc thư mục chính

```
autofill/
├── main.py                     # Điểm vào, điều hướng trang (view_mode)
├── config.py                   # Cấu hình, META_KEYS, UserContext, PAGE_PERMISSIONS
├── supabase_adapter.py         # Kết nối Supabase, đọc/ghi JSONB
├── storage.py                  # load_user_profile, save_user_profile
├── user_service.py             # Phân quyền tài khoản
├── profile_service.py          # Xử lý hồ sơ khoa học, sync_bai_bao_cong_bo, merge_and_save
├── journal_service.py          # Quản lý danh mục chất lượng bài báo
├── finance_service.py          # Dữ liệu đề tài/kinh phí
├── chat_agent.py               # Xử lý chat AI (Gemini, Nemotron)
├── chat_ui.py                  # Chat box trong sidebar
├── skill_manager.py            # Kho skill, tạo skill bằng AI
├── ai_client.py                # Gemini/NVIDIA API client
├── docx_utils.py               # Đọc file PDF/DOCX (extract_text_from_pdf_bytes, fix_tcvn3_text, extract_text_from_docx)
├── security.py                 # Bảo mật
├── tool_registry.py            # Registry công cụ
├── requirements.txt            # Danh sách thư viện cần cài
├── pyproject.toml              # Cấu hình project
├── IPO.pdf                     # File PDF mẫu (demo) của PDF-XChange Editor, KHÔNG phải văn bằng SHTT
├── 44TT.pdf                    # File PDF quét (scan), 64 trang, mỗi trang là ảnh, không có text layer
├── ui/
│   ├── journal_admin_ui.py     # Trang Quản lý sản phẩm khoa học (Admin)
│   ├── sidebar.py              # Sidebar, nút điều hướng
│   ├── profile_ui.py           # Hồ sơ cá nhân
│   ├── user_admin_ui.py        # Quản lý người dùng
│   ├── skill_ui.py             # Giao diện skill
│   ├── finance_module.py       # Quản trị tài chính
│   ├── knowledge_ui.py         # Cơ sở kiến thức
│   └── workspace_ui.py         # Không gian làm việc
├── tabs/
│   └── salary/
│       ├── overview.py         # Trang tổng quan lương
│       ├── utils.py            # Hàm tiện ích lương (upload, Gemini extract)
│       └── notice.py           # Thông báo lương
└── skills/                     # Kho skill
```

---

## 2. Các hàm quan trọng và file chứa chúng

| Hàm | File chứa | Mục đích |
|-----|-----------|----------|
| `extract_text_from_pdf_bytes` | `docx_utils.py` | Đọc văn bản từ file PDF (bytes). Ném `ScannedPdfError` nếu là PDF scan ảnh thuần |
| `extract_text_from_docx` | `docx_utils.py` | Đọc văn bản từ file DOCX |
| `fix_tcvn3_text` | `docx_utils.py` | Sửa lỗi font TCVN3 trong văn bản |
| `ScannedPdfError` | `docx_utils.py` | Lỗi ném ra khi PDF là bản scan (không có text layer) |
| `_extract_text_from_image_bytes` | `tabs/salary/utils.py` | Trích xuất văn bản từ ảnh bằng Gemini |
| `generate_gemini_text_real` | `ai_client.py` | Gọi Gemini API để sinh văn bản |
| `load_user_profile` | `storage.py` | Đọc hồ sơ user từ Supabase |
| `save_user_profile` | `storage.py` | Lưu hồ sơ user vào Supabase |
| `render_journal_admin_page` | `ui/journal_admin_ui.py` | Trang Quản lý sản phẩm khoa học (Admin) |
| `_render_degree_tab` | `ui/journal_admin_ui.py` | Tab Văn bằng SHTT (trong journal_admin_ui.py) |
| `_render_salary_upload_section` | `tabs/salary/utils.py` | Upload file và trích xuất biến động lương |

---

## 3. Liên kết giữa các script (quan trọng khi sửa)

### Quy tắc phân quyền trang Văn bằng SHTT (`ui/journal_admin_ui.py`)
- Kiểm tra `can_manage = ctx.role == "admin" or "journal_admin" in (ctx.allowed_tools or [])`:
  - **Admin**: Luôn có quyền (bypass kiểm tra `allowed_tools`)
  - **Manager**: Cần có `"journal_admin"` trong `allowed_tools` (được cấp qua trang Quản trị người dùng)
  - **User / Guest**: Không có quyền, chỉ xem danh sách
- Nếu có quyền: Hiển thị danh sách + form nhập + upload file + xóa (2 nút: Lưu / Hủy)
- Nếu không có quyền: Chỉ hiển thị danh sách (xem, chỉ đọc), thông báo "🔒 Bạn không có quyền thêm/sửa/xóa văn bằng SHTT"

### Quy tắc phân quyền mục 2: Danh mục chất lượng (`_render_publication_tab`)
- `can_manage` được truyền từ `render_journal_admin_page`
- **Admin / Manager có quyền journal_admin**: Xem toàn bộ mục 2 (tìm kiếm, upload file, lưu danh mục)
- **User / Guest / Manager không có quyền**: Chỉ xem mục 1 (thống kê bài báo), bị chặn mục 2 với thông báo "🔒 Bạn không có quyền xem danh mục chất lượng. Chỉ quản trị viên mới có quyền truy cập phần này."

### Luồng phân quyền trong `main.py`
1. `journal_admin` nằm trong `ALLOWED_FOR_ALL` - tất cả người dùng (bao gồm guest chưa đăng nhập) đều có thể vào trang
2. Trong `_render_degree_tab` và `_render_publication_tab`, kiểm tra `can_manage` để quyết định hiển thị form nhập/xóa hay chỉ xem danh sách

### Sidebar (`ui/sidebar.py`)
- Nút "📦 Sản phẩm khoa học" (journal_admin) luôn hiển thị cho tất cả người dùng đã đăng nhập
- Các nút khác (workspace, salary, data_management, user_admin) vẫn được lọc theo `allowed_tools`

### tabs/salary/utils.py
- Import từ: `docx_utils` (extract_text_from_pdf_bytes, fix_tcvn3_text, extract_text_from_docx)
- Hàm chính: `_render_salary_upload_section`, `_extract_text_from_image_bytes`, `extract_text_from_pdf_bytes` (re-export từ docx_utils)

### docx_utils.py
- Không import từ các file dự án khác (chỉ thư viện bên ngoài: pymupdf, docx, ...)
- Cung cấp: `extract_text_from_pdf_bytes`, `extract_text_from_docx`, `fix_tcvn3_text`, `extract_profile_document`, `ScannedPdfError`

### ai_client.py
- Cung cấp: `generate_gemini_text_real`, `get_client`
- Dùng GEMINI_API_KEY từ `.streamlit/secrets.toml`
- `generate_gemini_text_real` có danh sách model fallback (ưu tiên model đã xác nhận tồn tại):
  1. gemini-3.5-flash-lite (7/15 req, ~60K tokens con lai) — ưu tiên đầu
  2. gemini-3.8-flash (3/5 req, ~61K tokens con lai)
  3. gemini-3.6-flash (4/5 req, 231.83K/250K tokens)
  4. gemini-3.1-flash-lite (0/15 req, 0/250K tokens)
  5. gemini-2.5-flash-lite (0/10 req, 0/250K tokens)
  6. gemini-3-flash (0/5 req, 0/250K tokens)
- Hàm trả về tuple `(text, model_name)` thay vì chỉ `text`
- Tự động đổi sang model kế tiếp khi gặp lỗi 429/503/404
- UI hiển thị model đã dùng trong status: "✅ Phân tích thành công bằng model gemini-3.5-flash-lite!"

---

## 4. Xử lý file PDF (quan trọng)

### 4.1. PDF có text layer (PDF thông thường)
- `extract_text_from_pdf_bytes()` đọc được văn bản trực tiếp
- Gemini trích xuất thông tin văn bằng từ văn bản đó

### 4.2. PDF quét (scan) — không có text layer
- `extract_text_from_pdf_bytes()` ném `ScannedPdfError` (dưới 50 ký tự)
- Hệ thống tự động:
  1. Trích xuất ảnh từ mỗi trang PDF bằng `fitz` (pymupdf)
  2. Gửi từng ảnh lên Gemini OCR (`_extract_text_from_image_bytes`)
  3. Nối tất cả text từ các trang lại
  4. Gửi văn bản đã OCR lên Gemini để trích xuất thông tin văn bằng SHTT

### 4.3. 2 file PDF trong project
| File | Loại | Mô tả |
|------|------|-------|
| `IPO.pdf` | PDF mẫu (demo) | Chỉ có "Click to BUY NOW!" + watermark PDF-XChange Editor, KHÔNG phải văn bằng SHTT |
| `44TT.pdf` | PDF quét (scan) | 64 trang, mỗi trang là ảnh, không có text layer → cần OCR |

---

## 5. Quy tắc bắt buộc khi sửa code

### 5.1. Đọc file đầy đủ trước khi ghi
Luôn gọi `read_file` đọc toàn bộ file từ đầu đến cuối trước khi `patch` hoặc `write_file`. Không đọc một phần.

### 5.2. Kiểm tra import trước khi dùng hàm
Khi dùng hàm từ file khác, phải kiểm tra xem hàm đó đã được import trong file hiện tại chưa. Ví dụ:
- Nếu dùng `extract_text_from_pdf_bytes` → phải import từ `docx_utils`
- Nếu dùng `_extract_text_from_image_bytes` → phải import từ `tabs.salary.utils`
- Nếu dùng `generate_gemini_text_real` → phải import từ `ai_client`
- Nếu dùng `pymupdf` (pymupdf/fitz) → phải import `import pymupdf`

### 5.3. Chạy py_compile trước khi commit
```bash
python -m py_compile <file_đã_sửa>
```
Nếu báo lỗi, sửa ngay trước khi `git commit`.

### 5.4. Không dùng emoji trong st.form_submit_button
Emoji có thể gây lỗi encoding trên Streamlit Cloud. Dùng text thuần túy (ví dụ: "Luu van bang" thay vì "💾 Lưu văn bằng").

### 5.5. st.form_submit_button phải nằm trong st.form
Không đặt `st.form_submit_button` ngoài khối `with st.form(...):`.

---

## 6. Các lỗi thường gặp và cách sửa

| Lỗi | Nguyên nhân | Cách sửa |
|-----|-------------|----------|
| `name 'extract_text_from_pdf_bytes' is not defined` | Chưa import từ `docx_utils` | Thêm `from docx_utils import extract_text_from_pdf_bytes` |
| `name 'jt' is not defined` | Thiếu dòng `jt = generate_gemini_text_real(prompt)` | Thêm dòng gọi Gemini trước khi dùng `jt` |
| `st.form_submit_button() must be used inside an st.form()` | Nút submit nằm ngoài form | Đặt vào trong `with st.form(key=...):` |
| `unterminated f-string literal` | Dấu ngoặc đơn trong f-string không khớp | Dùng nối chuỗi `+` thay vì f-string chứa dấu ngoặc phức tạp |
| `NameError: name '_render_book_tab' is not defined` | Hàm bị xóa khi viết lại file | Thêm lại hàm vào cuối file |
| `ScannedPdfError` | File PDF là bản scan (không có text layer) | Đã xử lý tự động trong `_render_degree_tab`: trích xuất ảnh + OCR bằng Gemini |

---

## 7. Cách chạy ứng dụng local

```bash
cd "D:/OneDrive/Personal/Programing/Python/autofill"
uv run streamlit run main.py
```

Ứng dụng chạy tại `http://localhost:8501` (hoặc 8502 nếu cổng bị trùng).

---

## 8. Cách commit lên GitHub

```bash
git add <file_đã_sửa>
git commit -m "mô tả ngắn gọn thay đổi"
git push origin main
```

Không commit: `.streamlit/secrets.toml`, `.env`, `thu_muc_cau_hình_ke_toan/`, `.venv/`.

---

**Lưu ý:** File này cần được cập nhật mỗi khi có thay đổi cấu trúc project, thêm/moá file, hoặc thay đổi liên kết giữa các script.
