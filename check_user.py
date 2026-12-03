"""
Script tra cứu thông tin user từ Supabase (key: auth_config).

Cách dùng:
    python check_user.py <ten_user>

Ví dụ:
    python check_user.py PhanLinh
    python check_user.py admin
"""

import sys
import os

# Đảm bảo import được các module trong thư mục gốc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from supabase_adapter import load_json_from_db


def get_user_info(username: str | None = None):
    """
    Lấy thông tin user từ auth_config trên Supabase.
    Nếu username=None, in danh sách tất cả user.
    """
    auth_cfg = load_json_from_db("auth_config") or {}
    users = auth_cfg.get("users", {})

    if not users:
        print("Không tìm thấy dữ liệu user nào trong auth_config (Supabase).")
        return

    if username:
        rec = users.get(username)
        if rec:
            print(f"\nThông tin user: {username}")
            print(f"  - Vai trò (role): {rec.get('role', 'Không rõ')}")
            print(f"  - Hồ sơ gắn kết (own_profile): {rec.get('own_profile', 'Không có')}")
            print(f"  - Có mật khẩu: {'Có' if rec.get('password_hash') else 'Không'}")
        else:
            print(f"\nKhông tìm thấy user '{username}' trong hệ thống.")
            print("Danh sách user hiện có:")
            for name in sorted(users.keys()):
                print(f"  - {name}")
    else:
        print(f"\nTổng số user: {len(users)}")
        for name in sorted(users.keys()):
            rec = users[name]
            print(f"\n  - {name}")
            print(f"    Vai trò: {rec.get('role', 'Không rõ')}")
            print(f"    Hồ sơ: {rec.get('own_profile', 'Không có')}")


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else None
    get_user_info(name)
