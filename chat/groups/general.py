# Nhóm chat: Trả lời chung (chào hỏi, hỏi về hệ thống)
from typing import Optional


def handle(user_input: str, context: Optional[dict] = None) -> str:
    """Xử lý câu hỏi thuộc nhóm 'general'."""
    text = user_input.lower()

    if any(k in text for k in ["xin chào", "chào", "hello", "hi"]):
        return "Xin chào! Tôi là trợ lý AI của hệ thống. Bạn cần giúp gì hôm nay?"

    if any(k in text for k in ["giúp", "hỗ trợ", "làm gì"]):
        return ("Tôi có thể hỗ trợ bạn tra cứu hồ sơ cá nhân, lương, tài chính, "
                "tri thức nội bộ hoặc xử lý file đính kèm. Hãy nhập câu hỏi của bạn.")

    return "Tôi đang học hỏi để trả lời câu hỏi của bạn. Bạn có thể hỏi thêm chi tiết hơn không?"
