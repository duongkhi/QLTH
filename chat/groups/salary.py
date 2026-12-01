# Nhóm chat: Lương (tra cứu lương, biến động lương)
from typing import Optional


def handle(user_input: str, context: Optional[dict] = None) -> str:
    """Xử lý câu hỏi thuộc nhóm 'salary'."""
    return ("Đây là nhóm tra cứu lương. "
            "Bạn có thể hỏi về lương tháng, biến động lương, thông báo lương, hoặc bảng lương mẫu 20. "
            "Vui lòng nhập tên cán bộ và thông tin bạn cần tra cứu.")
