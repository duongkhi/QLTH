# 📋 SESSION WORKLOG — Phiên làm việc Streamlit Cloud + Réorganisasi dự án

## 📅 Thời gian
01/12/2026 (UTC+7)

## 🎯 Mục tiêu phiên
1. Sửa lỗi `ModuleNotFoundError: No module named 'supabase'` trên Streamlit Cloud.
2. Sửa lỗi `ImportError: libtk8.6.so` (tkinter) trên Streamlit Cloud.
3. Réorganisasi dự án: phân cấp `main.py`, phân quyền trang, chia tab/script riêng, phân nhóm chat, phân nhóm skill.
4. Phân biệt rõ **Quyền (trang)** và **Skill (chức năng)**.

---

## 📁 Trạng thái Git (trước khi commit)

### 6 file đã sửa (modified):
| File | Nội dung chính |
|------|---------------|
| `config.py` | Thêm `PAGE_PERMISSIONS`, `DEFAULT_PAGE_BY_ROLE`, `CHAT_GROUPS`, `SKILL_GROUPS` |
| `main.py` | Import trang mới, kiểm tra `PAGE_PERMISSIONS`, CSS động font size theo độ phân giải, xóa import skeleton `user_admin` |
| `ui/sidebar.py` | Xóa mục "Bảng điều khiển", hiển thị skill đã enable của user, phân quyền công cụ |
| `ui/salary_management.py` | Xóa import `tkinter` (lỗi Streamlit Cloud), sửa indentation |
| `ui/chat_ui.py` | Thêm `classify_intent()` phân loại nhóm chat trước khi gửi AI |
| `ui/user_admin_ui.py` | Thêm phân bố skill cho mỗi user (checkbox, chọn hết/bỏ chọn hết, nút lưu) |

### 4 thư mục mới (untracked, chưa commit):
| Thư mục | Nội dung |
|---------|----------|
| `pages/` | 9 trang skeleton: dashboard, profile, salary, finance, journal, user_admin, knowledge, settings |
| `tabs/salary/` | 5 tab: utils, overview, editor, notice, import_excel |
| `chat/` | router.py, prompt_builder.py, 6 nhóm chat (general, profile, salary, finance, knowledge, file) |
| `skills/` | registry.py, runner.py, 4 nhóm skill (accounting, salary, insurance, document) |

### ⚠️ File cần xóa (quan trọng):
- `uv.lock` — đã xóa trên máy local nhưng **chưa commit**. Streamlit Cloud đọc `uv.lock` trống → không cài `supabase`. Phải xóa và commit để Cloud dùng `requirements.txt`.

---

## ✅ Đã kiểm tra (0 lỗi)
- `python -m py_compile` trên tất cả 40 file đã sửa/tạo mới: OK.
- Không còn `st.mark` (sai) trong bất kỳ file nào, đều là `st.markdown`.
- Tất cả import chain đã kiểm tra tồn tại (skill_manager, docx_utils, storage, user_service, config, security, ai_client, skills/groups/*).

---

## ⚠️ Còn cần làm (trước khi commit/push)

### 1. Commit xóa `uv.lock`
```bash
git add uv.lock
git commit -m "fix: xoa uv.lock de Streamlit Cloud su dung requirements.txt"
```

### 2. Commit tất cả thay đổi mới
```bash
git add config.py main.py ui/ chat/ pages/ skills/ tabs/
git commit -m "feat: reorganize du an, phan quyen trang, chia tab/skill/chat, sua loi streamlit cloud"
```

### 3. Push lên GitHub
```bash
git push origin main
```
*(Nếu lỗi xác thực GitHub, hãy dùng Personal Access Token thay vì mật khẩu thường.)*

### 4. Redeploy trên Streamlit Cloud
- Truy cập https://share.streamlit.io → App `qlth` → Settings → Branch `main` → **Redeploy**.

---

## 🔧 Các lỗi đã sửa (tham khảo)

| Lỗi | Nguyên nhân | Cách sửa |
|-----|-------------|----------|
| `No module named 'supabase'` | Streamlit Cloud đọc `uv.lock` trống thay vì `requirements.txt` | Xóa `uv.lock`, commit, redeploy |
| `ImportError: libtk8.6.so` | `ui/salary_management.py` import `tkinter` (chỉ chạy local) | Xóa code tkinter, thay bằng thông báo |
| `AttributeError: module 'streamlit' has no attribute 'mark'` | Sai gọi `st.mark` thay vì `st.markdown` | Sửa 8 file `pages/` |
| `UnboundLocalError: load_json_from_db` | Import `load_json_from_db` trong hàm khiến Python coi là biến cục bộ | Xóa import thừa trong hàm, giữ import ở đầu file |
| Font chữ quá bé | CSS tĩnh cỡ cố định | Thêm JavaScript tính toán `root.style.fontSize` theo độ phân giải + CSS `rem` |
| Trang Quản trị Người Dùng trống | `main.py` gọi skeleton `pages/user_admin.py` thay vì hàm đầy đủ `ui/user_admin_ui.py` | Sửa `main.py` gọi `render_user_admin_page`, `pages/user_admin.py` delegate |

---

## 🗺️ Cấu trúc mới (tóm tắt)

```
main.py                          # Quản lý chung: đăng nhập, phân quyền, routing
config.py                        # PAGE_PERMISSIONS, DEFAULT_PAGE_ROLE, CHAT_GROUPS, SKILL_GROUPS
pages/                           # Mỗi trang 1 file (dashboard, profile, salary, finance, journal, user_admin, knowledge, settings)
tabs/salary/                     # Mỗi tab 1 script (overview, editor, notice, import_excel, utils)
chat/                            # router.py (phân loại ý định), 6 nhóm chat, prompt_builder.py
skills/                          # registry.py, runner.py, 4 nhóm skill (accounting, salary, insurance, document)
ui/                              # Sidebar, chat_ui, profile_ui, salary_management, ...
```

---

## 🚦 Quy tắc khi tiếp tục trên máy khác

1. **Luôn đọc toàn bộ file trước khi `patch`/`write_file`** (quy tắc an toàn dự án).
2. **Chia nhỏ tác vụ:** không sửa quá 2 file lớn cùng lúc.
3. **Đồng bộ cả 2 đầu:** khi đổi hàm, sửa khớp ở mọi file gọi hàm đó.
4. **Chạy `python -m py_compile <file>`** trước khi báo xong.
5. **Không commit/push** `.streamlit/secrets.toml`, `.env`, `thu_muc_cau_hinh_ke_toan/`.

---

## 💬 Lưu ý cho phiên tiếp theo

- Nếu sau redeploy Streamlit Cloud vẫn báo thiếu module (ví dụ `python-docx`, `google-genai`), hãy kiểm tra `requirements.txt` trên GitHub đã có đủ dòng chưa.
- Nếu muốn phát triển thêm skill thực thi (hiện chỉ là danh mục khung), hãy viết mã vào `skills/groups/*` và kết nối với `skills/runner.py`.
- Nếu muốn chỉnh tên skill hoặc nhóm skill, sửa `config.py` (`SKILL_GROUPS`) và `skills/groups/*.py` (`SKILL_LIST`).

---

## 🔐 Bảo mật (quy tắc dự án)

**TUYỆT ĐỐI KHÔNG** commit/push:
- `.streamlit/secrets.toml`
- `.env`
- `thu_muc_cau_hinh_ke_toan/`

---