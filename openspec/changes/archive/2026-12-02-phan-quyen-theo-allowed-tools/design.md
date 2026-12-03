# Design

## Context

Hiện tại phân quyền xem trang trong `main.py` dùng `PAGE_PERMISSIONS.get(ctx.role, [])` — role cứng trong `config.py`. Các user cùng role `manager` đều có quyền xem đầy đủ trang quản lý (`salary`, `finance`, `journal_admin`, `data_management`, `workspace`). Trường `allowed_tools` đã có trong `auth_config` và được Admin UI chọn, nhưng chưa được dùng để phân quyền trang.

## Goals / Non-Goals

**Goals:**
- Phân quyền trang quản lý dựa trên `allowed_tools` của từng user.
- Sidebar chỉ hiển thị nút quản trị khi user có tool tương ứng.
- Role chỉ dùng để hiển thị, không ảnh hưởng phân quyền trang.

**Non-Goals:**
- Không thay đổi cấu trúc `auth_config` trên Supabase.
- Không thay đổi UI tab "Quyền xem trang" (đã có sẵn chọn `allowed_tools`).
- Không phân quyền theo từng trường dữ liệu bên trong trang.

## Decisions

### D1: Mapping tool ↔ trang quản lý
Dùng mapping trực tiếp giữa key trong `SYSTEM_TOOLS` và `view_mode` trong `main.py`:
- `salary` → trang `salary` (Quản trị lương)
- `workspace` → trang `workspace` (Quản trị kế toán / tài chính)
- `journal_admin` → trang `journal_admin` (Sản phẩm khoa học)
- `data_management` → trang `data_management` (Quản lý dữ liệu)
- `user_admin` → trang `user_admin` (Quản trị người dùng, chỉ admin)
- `skill_admin` → trang `skill_admin` (Quản trị skill, chỉ admin)
- `knowledge` → trang `knowledge` (Tri thức)
- `form_batch` → trang `workspace` (Thư viện biểu mẫu, nằm trong workspace)

**Rationale:** Dễ hiểu, mapping 1-1 với `SYSTEM_TOOLS` đã có trong `config.py`. Không cần tạo bảng mapping mới.

### D2: Kiểm tra quyền trong main.py
Thay `allowed_pages = PAGE_PERMISSIONS.get(ctx.role, [])` bằng danh sách hợp nhất:
- Luôn cho phép: `public_profile`, `settings`, `skill_run`
- Nếu `ctx.role == "admin"`: cho phép mọi trang
- Nếu không: kiểm tra `mode` có trong `ctx.allowed_tools` hay không (qua mapping tool→mode)

**Rationale:** Admin giữ quyền hết mọi trang. User thường chỉ cần `profile`, `settings`. Manager/ke_toan được cấp quyền qua `allowed_tools`.

### D3: Sidebar hiển thị nút dựa trên allowed_tools
Trong `_render_admin_tools`, lọc `admin_buttons` theo `ctx.allowed_tools` thay theo `PAGE_PERMISSIONS`.

**Rationale:** Ngay ngắn gọn, không cần đổi cấu trúc UI.

## Risks / Trade-offs

- [Risk] Nếu admin quên gán tool cho manager, manager sẽ không vào được trang quản lý nào. → [Mitigation] Admin UI đã có tab "Quyền xem trang" để gán tool, và thông báo lỗi rõ ràng khi chặn.
- [Risk] `allowed_tools` có thể chứa tool không có trang tương ứng (ví dụ: `form_batch`). → [Mitigation] Chỉ hiển thị nút nếu tool có trong danh sách mapping `admin_buttons`.
