# Nhóm chat: Xử lý file (CV, PDF, trích xuất thông tin)
from typing import Optional


def handle(user_input: str, context: Optional[dict] = None) -> str:
    """Xử lý câu hỏi thuộc nhóm 'file'."""
    return ("Đây là nhóm xử lý file đính kèm. "
            "Bạn có thể tải lên CV hoặc file PDF để AI trích xuất thông tin và cập nhật hồ sơ cá nhân. "
            "Vui lòng đính kèm file vào hộp chat.")
