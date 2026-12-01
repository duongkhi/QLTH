# Kho skill chung (lưu trên Supabase)
from typing import Optional


def list_skills(group: str | None = None) -> list[dict]:
    """
    Lấy danh sách skill, lọc theo nhóm nếu có.

    Trả về list các dict: {name, group, description, code, allowed_users, ...}
    """
    # Placeholder: sau này kết nối với Supabase để đọc skill
    return []


def get_skill(name: str) -> Optional[dict]:
    """Lấy chi tiết một skill theo tên."""
    return None


def save_skill(name: str, group: str, description: str, code: str, allowed_users: list[str]) -> bool:
    """Lưu một skill mới vào kho."""
    return True


def delete_skill(name: str) -> bool:
    """Xóa một skill khỏi kho."""
    return True
