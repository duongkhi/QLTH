# user-page-permissions Specification

## Purpose

TBD - created by archiving change phan-quyen-theo-allowed-tools. Update Purpose after archive.

## Requirements

### Requirement: R1 - Phân quyền xem trang dựa trên allowed_tools của user
Mỗi user có danh sách `allowed_tools` lưu trong `auth_config`. Khi truy cập trang quản lý, hệ thống kiểm tra xem tool tương ứng có trong danh sách này hay không, không dựa trên `PAGE_PERMISSIONS` theo role.

#### Scenario: Manager chỉ có tool salary truy cập trang lương
Given user có role là "manager" và allowed_tools = ["salary"]
When user truy cập trang "salary"
Then hệ thống cho phép truy cập

#### Scenario: Manager không có tool finance truy cập trang tài chính bị chặn
Given user có role là "manager" và allowed_tools = ["salary"]
When user truy cập trang "finance"
Then hệ thống từ chối truy cập và hiển thị thông báo không có quyền

### Requirement: R2 - Sidebar chỉ hiển thị nút quản trị khi user có tool tương ứng
Nút trong nhóm "CÔNG CỦ QUẢN TRỊ" chỉ hiển thị nếu user có `allowed_tools` chứa key tương ứng.

#### Scenario: Sidebar hiển thị nút "Quản trị lương" khi user có tool salary
Given user có allowed_tools = ["salary"]
When sidebar render
Then nút "💰 Quản trị lương" được hiển thị

#### Scenario: Sidebar không hiển thị nút "Quản trị lương" khi user không có tool salary
Given user có allowed_tools = ["journal_admin"]
When sidebar render
Then nút "💰 Quản trị lương" không được hiển thị

### Requirement: R3 - Role chỉ dùng để hiển thị, không dùng để phân quyền trang
Trường `role` trong `auth_config` chỉ dùng để hiển thị vai trò (admin, manager, user...) trên giao diện, không ảnh hưởng đến quyền truy cập trang quản lý.

#### Scenario: Hai manager có quyền khác nhau
Given user A có role "manager", allowed_tools = ["salary"]
Given user B có role "manager", allowed_tools = ["journal_admin"]
When user A và user B truy cập trang "salary"
Then user A được phép, user B bị chặn
