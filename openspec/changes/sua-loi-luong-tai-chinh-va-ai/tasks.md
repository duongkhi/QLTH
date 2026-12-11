# Tasks

## 1. Excel lương

- [x] 1.1 Sửa phạm vi helper/hằng số và toàn bộ tham chiếu chưa định nghĩa trong `tabs/salary/overview.py`; chạy Ruff F821 và test workbook giả lập.
- [x] 1.2 Chuẩn hóa `truy_linh`, dùng ngày từ tài liệu, giữ trường khi sửa lịch sử và ghi thay đổi đúng sheet/cột; thêm test hồi quy và py_compile.

## 2. Tài chính

- [x] 2.1 Sửa `finance_service.py` ghép giải ngân theo mã, từ chối thiếu/trùng mã và kiểm tra kết quả ghi; test hai sheet đảo thứ tự và lỗi ghi.
- [x] 2.2 Sửa `ui/finance_module.py` đọc file dự toán bằng BytesIO, không đọc PDF như Excel và báo trạng thái thật; chạy py_compile/test hàm liên quan.

## 3. AI và OCR

- [x] 3.1 Tách Gemini client khỏi NVIDIA config trong `ai_client.py`, sửa `knowledge_service.py` và các UI kiểm tra khóa Gemini; test không có NVIDIA nhưng có Gemini vẫn chạy được.
- [x] 3.2 Sửa `finance_agent.py` gọi sai tham số, `ui/journal_admin_ui.py` OCR thiếu hàm, prompt thiếu nội dung, vòng rerun và preview bị bỏ qua; chạy Ruff F821 và test helper.

## 4. Skill và thống kê

- [x] 4.1 Sửa `skill_manager.py`: ánh xạ M20, ghi đúng salary_profiles, nạp parser và kiểm tra kết quả lưu; test execute với mock.
- [x] 4.2 Đồng bộ quyền Skill trong `ui/user_admin_ui.py`/`ui/skill_ui.py`, sửa thống kê đồng tác giả trong `skill_manager.py` và `tool_registry.py`; test cấp/gỡ và khử trùng.

## 5. Xác minh Gói 2

- [x] 5.1 Chạy py_compile, pytest và Ruff phạm vi Gói 2; không còn tham chiếu chưa định nghĩa trong phạm vi đã sửa.
- [x] 5.2 Chạy `openspec validate sua-loi-luong-tai-chinh-va-ai --strict` và đối chiếu từng scenario với mã/test.

## Workflow follow-up

- Chỉ archive sau khi cả ba gói đã được kiểm tra cùng nhau.
