# Nhóm chat: Tri thức nội bộ (tra cứu quy định, văn bản)
from typing import Optional


def handle(user_input: str, context: Optional[dict] = None) -> str:
    """Xử lý câu hỏi thuộc nhóm 'knowledge'."""
    return ("Đây là nhóm tra cứu tri thức nội bộ. "
            "Bạn có thể hỏi về quy chế, thông tư, định mức chi tiêu, hoặc các văn bản pháp quy trong hệ thống. "
            "Vui lòng nhập nội dung bạn cần tra cứu.")
