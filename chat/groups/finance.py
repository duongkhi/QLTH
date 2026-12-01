# Nhóm chat: Tài chính (tra cứu đề tài, kinh phí, sổ chứng từ)
from typing import Optional


def handle(user_input: str, context: Optional[dict] = None) -> str:
    """Xử lý câu hỏi thuộc nhóm 'finance'."""
    return ("Đây là nhóm tra cứu tài chính. "
            "Bạn có thể hỏi về đề tài nghiên cứu, kinh phí giải ngân, sổ chứng từ chi tiêu. "
            "Vui lòng nhập tên đề tài hoặc thông tin bạn cần tra cứu.")
