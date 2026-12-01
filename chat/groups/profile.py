# Nhóm chat: Hồ sơ cá nhân (tra cứu thông tin cán bộ)
from typing import Optional


def handle(user_input: str, context: Optional[dict] = None) -> str:
    """Xử lý câu hỏi thuộc nhóm 'profile'."""
    return ("Đây là nhóm tra cứu hồ sơ cá nhân. "
            "Bạn có thể hỏi về thông tin một cán bộ, công bố khoa học, hoặc sơ yếu lý lịch. "
            "Vui lòng nhập tên cán bộ bạn muốn tra cứu.")
