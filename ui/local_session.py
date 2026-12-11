# ui/local_session.py
"""Dọn dẹp tệp phiên cũ, không dùng tệp máy chủ để xác thực.

Một tệp local_session.json trên máy chủ Streamlit được chia sẻ giữa mọi
trình duyệt. Vì vậy không thể dùng nó làm phiên đăng nhập an toàn.
"""
import os

SESSION_PATH = ".streamlit/local_session.json"


def save_local_session(username: str | None, password_hash: str) -> None:
    """Không còn lưu phiên đăng nhập vào tệp dùng chung trên máy chủ."""
    return None


def clear_local_session() -> None:
    """Xóa tệp phiên cũ nếu còn tồn tại, không đọc nội dung tệp."""
    try:
        if os.path.exists(SESSION_PATH):
            os.remove(SESSION_PATH)
    except OSError:
        # Việc dọn tệp cũ không được làm gián đoạn ứng dụng.
        pass


def load_local_session() -> dict | None:
    """Luôn trả về None để không tự đăng nhập từ tệp dùng chung."""
    return None
