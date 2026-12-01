# Chạy skill (gọi mã Python đã lưu)
from typing import Optional


def run_skill(skill_name: str, args: dict, username: str, allowed_profiles: list[str]) -> dict:
    """
    Chạy một skill đã lưu.

    - skill_name: tên skill
    - args: tham số đầu vào
    - username: người thực thi
    - allowed_profiles: danh sách hồ sơ được phép truy cập

    Trả về dict kết quả: {"ok": True, "data": ...} hoặc {"error": "..."}
    """
    # Placeholder: sau này sẽ load mã skill từ Supabase và exec
    return {
        "ok": True,
        "message": f"Skill '{skill_name}' đã được gọi (chưa có mã thực thi).",
        "data": args,
    }
