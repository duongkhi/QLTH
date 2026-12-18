# 📋 HƯỚNG DẪN CHI TIẾT HỆ THỐNG (PROJECT ARCHITECTURE)

> ⚠️ **QUAN TRỌNG**: Mỗi phiên làm việc mới của Hermes / model mới, hãy ĐỌC LẠI file này trước khi bắt đầu công việc. Nó chứa toàn bộ thông tin cần thiết về cấu trúc, logic, dữ liệu và quy trình vận hành của dự án.

---

# 1. TỔNG QUAN HỆ THỐNG

Dự án là một ứng dụng Streamlit quản lý hồ sơ cán bộ và công trình khoa học cho Viện Vật lý (IOP - VAST). Hệ thống được xây dựng với kiến trúc đơn giản, sử dụng Supabase làm cơ sở dữ liệu key-value (bảng `app_data` với cột `key` và `data` JSONB), và Streamlit làm giao diện.

## 1.1 Mục tiêu
- Quản lý hồ sơ cán bộ Viện Vật lý
- Quản lý công trình khoa học (công báo, bài báo)
- Quản lý tài chính, lương, kế toán
- Trang giới thiệu Viện Vật lý (trang chủ công khai)
- Chatbot AI hỗ trợ tra cứu thông tin

---

# 2. CẤU TRÚC THỰC TẾ DỰ ÁN

## 2.1 Cây thư mục chính

```
autofill/
├── main.py                      # Entry point, định tuyến trang
├── config.py                    # Cấu hình hệ thống, quyền truy cập, biến toàn cục
├── static/style.css             # CSS thiết kế toàn hệ thống
├── institute_data.py            # Dữ liệu chuẩn Viện Vật lý (IOP)
├── fetch_iop_congbo.py          # Script crawl công báo IOP
├── sync_iop_doi.py              # Script tra DOI qua Crossref
├── sync_iop_to_publications_index.py  # Đồng bộ IOP vào publications_index
├── document_upload.py           # Logic xử lý upload tài liệu
├── document_upload.py           # (trùng tên, cần kiểm tra)
├── storage.py                   # Wrapper đọc/ghi Supabase
├── supabase_adapter.py          # Adapter kết nối Supabase
├── profile_service.py           # Xử lý hồ sơ và công trình khoa học
├── journal_service.py           # Quản lý danh mục chất lượng tạp chí
├── name_mapping.py              *Ánh xạ tên hiển thị*
├── security.py                  # Xác thực, bảo mật
├── ai_client.py                 # Gọi AI (Gemini, Nemotron)
├── chat_agent.py                # Xử lý chat AI
├── chat_ui.py                   # Giao diện chat
├── ui/                          # Thư mục giao diện
│   ├── main.py                  # (được import từ gốc)
│   ├── sidebar.py               # Thanh bên trái
│   ├── sidebar.py               # (đã đọc)
│   ├── institute_home.py        # Trang chủ Viện
│   ├── profile_ui.py            # Trang hồ sơ cá nhân
│   ├── profile_list.py          # Danh sách cán bộ
│   ├── institute_admin_ui.py    # Trang quản trị viện
│   ├── document_upload_ui.py    # Trang upload tài liệu (MỚI)
│   ├── admin_dashboard.py       # Trang quản trị tổng hợp
│   ├── finance_module.py        # Quản trị tài chính
│   ├── knowledge_ui.py          # Tri thức nội bộ
│   ├── skill_ui.py              # Quản trị skill
│   ├── auth_ui.py               # Đăng nhập
│   ├── notification_ui.py       # Thông báo
│   ├── local_session.py         # Lưu session cục bộ
│   ├── workspace_ui.py          # Quản trị kế toán
│   ├── chat_ui.py               # Khung chat AI
│   └── upload_common.py         # Tiện ích upload chung
├── tabs/                        # Tab chức năng
│   └── salary/                  # Quản lý lương
│       ├── overview.py
│       ├── utils.py
│       ├── notice.py
│       └── editor.py
├── skills/                      # Kho skill AI
│   ├── groups/
│   │   ├── document.py
│   │   ├── insurance.py
│   │   ├── salary.py
│   │   └── accounting.py
│   └── runner.py
├── chat/                        # Xử lý chat AI
│   ├── groups/
│   │   ├── file.py
│   │   ├── knowledge.py
│   │   ├── finance.py
│   │   ├── salary.py
│   │   ├── profile.py
│   │   └── general.py
│   ├── router.py
│   └── prompt_builder.py
├── openspec/                    # Sketch openspec
│   └── changes/
│       └── trang-gioi-thieu-vien-va-cong-trinh/
├── .streamlit/
│   ├── config.toml              # Cấu hình Streamlit (màu sắc, font)
│   └── secrets.toml             # (KHÔNG commit, chứa API keys)
├── requirements.txt             # Danh sách thư viện
├── pyproject.toml               # Cấu hình dự án
└── README.md                    # Tài liệu dự án
```

## 2.2 Cơ sở dữ liệu (Supabase)

### Bảng duy nhất: `app_data`
| Cột | Kiểu | Mô tả |
|-----|------|-------|
| `key` | text (PK) | Khóa duy nhất của bản ghi |
| `data` | jsonb | Dữ liệu JSONB |

### Các khóa (key) chính trong `app_data`:

| Key | Loại | Mô tả |
|-----|------|-------|
| `auth_config` | jsonb | Cấu hình đăng nhập, phân quyền |
| `name_mapping` | jsonb | Ánh xạ tên hiển thị |
| `hermes_skills_registry` | jsonb | Kho skill |
| `ai_settings` | jsonb | Cấu hình AI |
| `journal_quality_catalog_index` | jsonb | Chỉ mục catalog SCImago 2025 |
| `journal_quality_catalog_01` ... `_11` | jsonb | Kho danh mục chất lượng tạp chí SCImago 2025 (32.186 tạp chí) |
| `salary_profiles` | jsonb | Hồ sơ lương nhân viên |
| `salary_monthly_summary` | jsonb | Tổng kết lương tháng |
| `finance_disbursements` | jsonb | Chi tiêu |
| `finance_projects` | jsonb | Đề tài |
| `finance_transactions` | jsonb | Giao dịch |
| `kb_*` | jsonb | Quy chế nội bộ |
| `chat_history_*` | jsonb | Lịch sử chat |
| `_form_template_*` | jsonb | Biểu mẫu |
| `_public_fields` | jsonb | Trường công khai trong hồ sơ |
| `institute_info` | jsonb | Thông tin Viện Vật lý (MỚI) |
| `publications_index` | jsonb | Chỉ mục công trình khoa học (MỚI, chứa cả công báo IOP đã sync) |
| `{username}` | jsonb | Hồ sơ cá nhân của từng cán bộ (VD: `VuDuong`, `BuiNhung`, `PhamHongMing`) |

### Cấu trúc hồ sơ cá nhân (ví dụ `VuDuong`):
```json
{
  "email": "...",
  "chuc_vu": "...",
  "ho_va_ten": "...",
  "ngay_sinh": "...",
  "so_dien_thoai": "...",
  "don_vi_cong_tac": "...",
  "dia_chi_thuong_tru": "...",
  "bai_bao_cong_bo": [
    {
      "ten_cong_trinh": "...",
      "nam_cong_bo": "2008",
      "noi_cong_bo": "...",
      "loai_cong_trinh": "Tạp chí quốc tế",
      "phan_loai": "Tạp chí quốc tế",
      "vai_tro": "Đồng tác giả",
      "tac_gia_dau": false,
      "tac_gia_lien_he": false,
      "dong_tac_gia": true,
      "doi": "",
      "issn": ""
    }
  ],
  "cong_bo": [...],
  "bai_bao_chuan_scopus": [...]
}
```

### Cấu trúc `publications_index` (chỉ mục công trình):
```json
{
  "doi:10.3390/app10155232": {
    "doi": "10.3390/app10155232",
    "issn": "2076-3417",
    "year": "2020",
    "title": "Size Determination of Polystyrene Sub-Microspheres...",
    "units": ["Viện Vật Lý, VAST"],
    "authors": "",
    "quartile": "ISI/SCI-EE",
    "index_type": "ISI/SCI-EE",
    "source_title": "Applied. Science",
    "document_type": "journal-article",
    "internal_authors": ["VuDuong"],
    "first_author": true,
    "corresponding_author": false
  }
}
```

---

# 3. QUY TRÌNH HOẠT ĐỘNG

## 3.1 Luồng xử lý upload tài liệu (MỚI)

```
File upload (PDF/DOCX/TXT)
    ↓
Trích xuất text từ file
    ↓
Phân loại tài liệu (CV / bài báo) qua Gemini
    ↓
Nếu là CV: Trích xuất danh sách bài báo từ CV qua Gemini
    ↓
Đối với mỗi bài báo: tra Crossref API để lấy metadata
    ↓
Nếu không lấy được Crossref: giữ nguyên dữ liệu gốc
    ↓
Dùng Gemini chuẩn hóa dữ liệu (ten_cong_trinh, tac_gia, noi_cong_bo, nam_cong_bo, doi, issn, loai_cong_trinh, phan_loai, tac_gia_chinh, tac_gia_lien_he, dong_tac_gia)
    ↓
Hiển thị form chỉnh sửa cho user
    ↓
User chỉnh sửa (nếu cần) → Đồng bộ vào publications_index trên Supabase
```

### Các hàm chính trong `document_upload.py`:
- `classify_document(text)`: Phân loại CV hay bài báo
- `extract_publications_from_cv(text)`: Trích xuất bài báo từ CV qua Gemini
- `query_crossref_by_title(title)`: Tra metadata từ Crossref API
- `normalize_publication_with_gemini(raw_pub)`: Chuẩn hóa dữ liệu qua Gemini
- `sync_normalized_publication_to_index(normalized_pub, profile_key)`: Đồng bộ vào `publications_index`
- `process_uploaded_document(text, filename, profile_key)`: Hàm chính điều phối toàn bộ quy trình
- `extract_text_from_uploaded_file(uploaded_file)`: Trích xuất text từ PDF/DOCX/TXT

### Giao diện `ui/document_upload_ui.py`:
- Hàm `render_document_upload(ctx)`: Hiển thị form upload, xử lý và hiển thị kết quả
- Có form chỉnh sửa từng trường (tên công trình, tác giả, nơi công bố, năm, loại, phân loại, DOI, ISSN, vai trò tác giả)
- Có nút "Cập nhật bài này" để đồng bộ từng bài riêng lẻ

---

# 4. QUYỀN TRUY CẬP (PAGE_PERMISSIONS)

Định nghĩa trong `config.py`:

| Role | Trang được phép truy cập |
|------|--------------------------|
| `admin` | profile, profile_list, salary, finance, user_admin, workspace, journal_admin, data_management, settings, institute_admin, document_upload |
| `manager` | profile, profile_list, settings, journal_admin, institute_admin, document_upload |
| `ke_toan` | salary |
| `user` | profile, profile_list, settings |
| `guest` | institute_home, profile, profile_list |

### Trang mặc định theo role:
| Role | Trang mặc định |
|------|----------------|
| admin | profile |
| manager | profile |
| ke_toan | salary |
| user | profile |
| guest | institute_home |

### Các trang (view_mode) và module xử lý:
| Mode | File | Chức năng |
|------|------|-----------|
| `institute_home` | `ui/institute_home.py` | Trang chủ Viện Vật lý |
| `public_profile` | `ui/profile_ui.py` | Trang hồ sơ cá nhân công khai |
| `profile_list` | `ui/profile_list.py` | Danh sách cán bộ |
| `settings` | `ui/profile_ui.py` | Cài đặt hồ sơ cá nhân |
| `profile` | `ui/profile_ui.py` | Hồ sơ cá nhân |
| `salary` | `ui/workspace_ui.py` / `tabs/salary/` | Quản trị lương |
| `finance` | `ui/finance_module.py` | Quản trị tài chính |
| `journal_admin` | `ui/journal_admin_ui.py` | Quản trị sản phẩm khoa học |
| `data_management` | - | Quản lý dữ liệu (chưa phát triển) |
| `user_admin` | `ui/user_admin_ui.py` | Quản trị người dùng |
| `workspace` | `ui/workspace_ui.py` | Quản trị tài chính |
| `admin_dashboard` | `ui/admin_dashboard.py` | Bảng điều khiển admin |
| `data_management` | - | Quản lý dữ liệu (chưa phát triển) |
| `notification` | `ui/notification_ui.py` | Thông báo |
| `skill_admin` | `ui/skill_ui.py` | Quản trị skill |
| `skill` | `ui/skill_ui.py` | Chạy skill |
| `skill_run` | `main.py:_render_skill_run_page()` | Chạy skill với tham số |
| `journal_admin` | `ui/journal_admin_ui.py` | Quản trị sản phẩm khoa học |
| `institute_admin` | `ui/institute_admin_ui.py` | Quản trị thông tin Viện |
| `document_upload` | `ui/document_upload_ui.py` | Tải lên tài liệu (MỚI) |

---

# 5. CẤU TRÚC GIAO DIỆN (CSS)

File: `static/style.css`

### Biến màu sắc (Design Tokens):
- `--color-primary: #0F4C81` (Xanh Navy đậm - màu chủ đạo)
- `--color-primary-hover: #1E3A8A`
- `--color-primary-light: #EFF6FF`
- `--color-accent: #2563EB` (Xanh dương nhấn)
- `--color-bg-body: #F1F5F9` (Nền trang - xám xanh nhạt)
- `--color-bg-card: #FFFFFF` (Nền thẻ - trắng tinh)
- `--color-text-main: #0F172A` (Chữ chính - đen than)
- `--color-text-muted: #64748B` (Chữ phụ - xám xanh)
- `--color-border: #E2E8F0` (Viền mảnh)

### Các thành phần chính:
- `.ui-hero`: Banner chính (gradient xanh navy, căn giữa, chữ trắng)
- `.ui-card`: Thẻ thông tin chung (trắng, bo góc 12px, padding 20px)
- `.ui-card h3/h4`: Tiêu đề thẻ (xanh #0F4C81)
- `.ui-card .muted`: Chữ phụ (xám #64748B)
- `.ui-card .desc`: Mô tả (xám đen #334155)
- `.ui-group-card`: Thẻ nhóm nghiên cứu
- `.ui-pub-card`: Thẻ công trình (viền trái 4px xanh)
- `.ui-pub-card .meta-chip`: Chip phân loại (màu theo Q1-Q4)
- `.sb-container`: Thanh bên (sidebar)
- `.sb-account-card`: Thẻ tài khoản
- `.sb-section`: Mục trong sidebar
- `.sb-divider`: Đường ngăn cách

---

# 6. QUY TRÌNH XỬ LÝ CHÍNH

## 6.1 Luồng đăng nhập
1. User nhập tài khoản mật khẩu
2. `main.py` đọc `auth_config` từ Supabase
3. Tạo `UserContext` với role, own_profile, allowed_profiles, allowed_tools
4. Chuyển hướng về trang mặc định theo role

## 6.2 Luồng xử lý hồ sơ cá nhân
1. Đọc dữ liệu hồ sơ từ Supabase key `{username}`
2. Hiển thị thông tin cá nhân, công trình khoa học
3. Khi sửa hồ sơ: gọi `merge_and_save()` để chuẩn hóa bài báo
4. `merge_and_save()` tự động gọi `sync_bai_bao_cong_bo()` để chuẩn hóa bài báo
5. `sync_publications_index()` cập nhật chỉ mục công trình

## 6.3 Luồng xử lý upload tài liệu (MỚI)
1. User upload file (PDF/DOCX/TXT)
2. Trích xuất text từ file
3. `classify_document()` phân loại CV hay bài báo
4. Nếu CV: `extract_publications_from_cv()` trích xuất danh sách bài báo
5. Đối với mỗi bài báo: `query_crossref_by_title()` tra metadata
6. `normalize_publication_with_gemini()` chuẩn hóa dữ liệu
7. Hiển thị form chỉnh sửa cho user
8. `sync_normalized_publication_to_index()` đồng bộ vào `publications_index`

---

# 7. CÁCH THỨC HOẠT ĐỘNG CỦA TỪNG MODULE

## 7.1 `main.py` - Entry point
- Khởi tạo Streamlit, nạp CSS, thiết lập session state
- Xác định user, role, profile
- Điều hướng trang dựa trên `view_mode`
- Xử lý query parameter `?profile=...`

## 7.2 `ui/sidebar.py` - Thanh bên
- Hiển thị tài khoản, nút điều hướng, công cụ quản trị
- Khi chưa đăng nhập: form sign in trực tiếp trong sidebar (3 hàng: Tên đăng nhập / Mật khẩu / Nút 🔐 Đăng nhập)
- Nút "📤 Tải lên tài liệu" (MỚI, chỉ admin/manager)
- Nút "🏛️ Quản lý thông tin Viện" (institute_admin)
- Khung chat AI (trong expander)

## 7.3 `ui/institute_home.py` - Trang chủ Viện
- Banner chia 2 cột: trái 75% (thông tin viện: tên, motto, liên hệ - căn giữa), phải 25% (form đăng nhập: VIE/ENG, username, password, nút 🔐 Đăng nhập)
- 2 cột cùng màu nền gradient, trông như 1 khối duy nhất
- Nút ngôn ngữ VIE/ENG ở trên cùng cột phải
- Form sign in: 3 hàng (Tên đăng nhập / Mật khẩu / Nút Đăng nhập)
- Sửa KeyError 'en' → 'eng': dữ liệu institute_data.py dùng key "eng", code đọc query_params và nút ENG cũng dùng "eng"
- Ban lãnh đạo, thống kê, nhóm nghiên cứu
- Bảng tin hoạt động
- Tab "Công báo khoa học" (từ hồ sơ cá nhân)
- Tab "Công báo IOP" (từ crawl iop.vast.vn)

## 7.4 `ui/profile_ui.py` - Trang hồ sơ cá nhân
- Thông tin cá nhân, avatar
- Danh sách công trình khoa học
- Thêm đề tài, công bố mới
- Form upload tài liệu (MỚI - trong expander)

## 7.5 `ui/institute_admin_ui.py` - Trang quản trị viện
- Chỉnh sửa thông tin cơ quan (tên, motto, địa chỉ, điện thoại, email, website)
- Chỉnh sửa ban lãnh đạo
- Chỉnh sửa thống kê (số cán bộ, GS/TS, công bố năm trước)
- Chỉnh sửa các phòng ban trực thuộc
- Lưu vào Supabase key `institute_info`

---

# 8. CÁCH THỨC HOẠT ĐỘNG CỦA TỪNG FEATURE

## 8.1 Upload tài liệu (MỚI)
```
User upload file PDF/DOCX/TXT
    ↓
extract_text_from_uploaded_file() trích xuất text
    ↓
classify_document() phân loại CV hay PAPER qua Gemini
    ↓
Nếu CV: extract_publications_from_cv() trích xuất danh sách bài báo
    ↓
Đối với mỗi bài báo:
    query_crossref_by_title() tra metadata từ Crossref
    normalize_publication_with_gemini() chuẩn hóa qua Gemini
    Hiển thị form chỉnh sửa
    sync_normalized_publication_to_index() đồng bộ vào publications_index
```

## 8.2 Đồng bộ hồ sơ công trình (`sync_publications_index`)
1. Đọc `publications_index` từ Supabase
2. Đọc `bai_bao_cong_bo` từ hồ sơ cá nhân
3. Chuyển đổi cấu trúc từ `bai_bao_cong_bo` sang `publications_index`
4. Tính pub_key (doi hoặc title+year)
5. Nếu đã tồn tại: nối thêm profile_key vào `internal_authors`, nối đơn vị vào `units`
6. Nếu chưa tồn tại: tạo entry mới
7. Lưu lại vào Supabase

---

# 8. HƯỚNG DẪN SỬ DỤNG CHO SESSION MỚI

Khi bắt đầu phiên làm việc mới (mới mở Hermes, đổi model, hoặc bắt đầu công việc mới):

1. **Đọc file này** (`PROJECT_ARCHITECTURE.md`) để hiểu toàn bộ hệ thống
2. **Đọc `config.py`** để hiểu cấu hình, quyền truy cập, biến môi trường
3. **Đọc `main.py`** để hiểu luồng điều hướng trang
4. **Đọc `ui/document_upload_ui.py`** và `document_upload.py` để hiểu quy trình upload tài liệu
5. **Đọc `profile_service.py`** để hiểu logic xử lý hồ sơ và công trình
6. **Kiểm tra Supabase** xem có dữ liệu gì đã có sẵn (key `publications_index`, `iop_publications`, `institute_info`, các profile cá nhân)

## Các lệnh hữu ích:
```bash
# Crawl dữ liệu IOP
uv run --with pandas --with requests python fetch_iop_congbo.py

# Tra DOI và đồng bộ vào publications_index
uv run --with supabase python sync_iop_to_publications_index.py

# Chạy ứng dụng
streamlit run main.py
```

---

# 9. GHI CHÚ QUAN TRỌNG

- **Không lưu file PDF/DOCX**: Chỉ trích xuất text từ file upload, không lưu file gốc
- **Mọi thay đổi dữ liệu phải ghi vào Supabase**: Sử dụng `save_json_to_db(key, data)` và `load_json_from_db(key)`
- **Luôn kiểm tra quyền truy cập**: Sử dụng `PAGE_PERMISSIONS` và `ctx.role`/`ctx.allowed_tools`
- **Luôn chạy `py_compile` trước khi hoàn thành**: Đảm bảo không có lỗi cú pháp
- **Dữ liệu công báo IOP**: Lưu trong `congbo_iop.json` và Supabase key `publications_index` (key duy nhất, đã gộp từ `iop_publications`)
- **Dữ liệu chỉ mục công trình**: Lưu trong Supabase key `publications_index`
- **Dữ liệu Viện Vật lý**: Lưu trong Supabase key `institute_info` và file `institute_data.py`
- **Trang giới thiệu IOP (`institute_home`)**: Không hiển thị sidebar, vùng chính rộng tối đa (tỷ lệ cột 0.01/0.99) để tập trung nội dung giới thiệu Viện Vật lý

---

# 10. LIÊN HỆ & TÀI LIỆU THAM KHẢO

- Cổng thông tin Viện Vật lý: https://iop.vast.vn
- Cổng thông tin VAST: https://vast.gov.vn
- Catalog SCImago 2025: 32.186 tạp chí
- Supabase: https://kvymgzfdgotogzlnphfm.supabase.co

# 11. YÊU CẦU ĐỌC FILE MÔ TẢ CHO MỌI PHIÊN LÀM VIỆC MỚI

> ⚠️ **BẮT BUỘC**: Mỗi phiên làm việc mới của Hermes / model mới, hoặc khi bắt đầu công việc mới trong dự án, hãy đọc lại toàn bộ file `PROJECT_ARCHITECTURE.md` trước khi thực hiện bất kỳ thay đổi nào. Đây là tài liệu tham khảo duy nhất chứa toàn bộ thông tin về cấu trúc, logic, dữ liệu và quy trình vận hành của hệ thống.

> 📝 **CẬP NHẬT FILE KHI THAY ĐỔI**: Bất kỳ khi nào bạn sửa, thêm, xóa bất kỳ cấu trúc thư mục, file giao diện (UI), script xử lý, cấu trúc dữ liệu (JSON/Supabase), hàm, module, quyền truy cập, hoặc màu sắc/style, bạn **PHẢI cập nhật ngay** file `PROJECT_ARCHITECTURE.md` để phản ánh thay đổi đó. Điều này đảm bảo phiên làm việc sau có thông tin chính xác và đầy đủ nhất.
