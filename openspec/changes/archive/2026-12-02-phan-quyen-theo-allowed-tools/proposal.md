# Proposal

## Why

Hiện tại phân quyền xem trang trong hệ thống dựa trên `PAGE_PERMISSIONS` theo **role cứng** (admin, manager, ke_toan, user, guest) trong `config.py`. Điều này gây ra vấn đề: tất cả user cùng role `manager` đều có quyền xem **tất cả** trang quản lý (lương, tài chính, sản phẩm khoa học, dữ liệu), không thể phân biệt quyền giữa các manager. Admin muốn gán quyền linh hoạt cho từng manager (ví dụ: chỉ xem lương, chỉ xem tài chính, hoặc cả hai) thông qua `allowed_tools` đã có sẵn trong `auth_config`.

## What Changes

- **BREAKING**: Phân quyền xem trang quản lý (`salary`, `finance`, `journal_admin`, `data_management`, `workspace`, `user_admin`, `skill_admin`, `knowledge`) sẽ kiểm tra `allowed_tools` của user thay vì `PAGE_PERMISSIONS` theo role.
- `PAGE_PERMISSIONS` của role `manager` được giảm bớt về chỉ các trang cơ bản (`profile`, `settings`); trang quản lý sẽ được cấp qua `allowed_tools`.
- Sidebar chỉ hiển thị nút quản trị khi user có `allowed_tools` tương ứng.
- Tab "Quyền xem trang" trong Admin UI giữ nguyên chức năng chọn `allowed_tools`, nhưng mapping từ tool sang trang sẽ rõ ràng hơn.

## Capabilities

### New Capabilities

- `user-page-permissions`: Phân quyền xem trang dựa trên `allowed_tools` của từng user, cho phép admin gán quyền linh hoạt theo từng người thay vì theo role cứng.

### Modified Capabilities

- (none)

## Impact

- `main.py`: Kiểm tra quyền vào trang quản lý dựa trên `ctx.allowed_tools` thay vì `PAGE_PERMISSIONS.get(ctx.role, [])`.
- `ui/sidebar.py`: Hiển thị nút quản trị dựa trên `allowed_tools` của user.
- `config.py`: Điều chỉnh `PAGE_PERMISSIONS["manager"]` (giảm bớt trang quản lý).
- `ui/user_admin_ui.py`: Có thể cần điều chỉnh hiển thị tab "Quyền xem trang" để mapping tool ↔ trang rõ ràng.
