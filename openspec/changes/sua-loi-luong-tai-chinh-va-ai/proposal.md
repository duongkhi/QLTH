# Proposal

## Why

Các luồng Excel lương đang gọi hàm không tồn tại ở phạm vi sử dụng, nhập tài chính ghép tiền theo vị trí dòng thay vì mã đề tài, phần AI đã chuyển nhà cung cấp nhưng nhiều nơi vẫn dùng sai loại client và một số Skill ghi sai hoặc không ghi được dữ liệu. Những lỗi này có thể làm mất hoặc sai dữ liệu nghiệp vụ.

## What Changes

- Sửa toàn bộ tham chiếu chưa định nghĩa trong xử lý Excel lương và OCR văn bằng.
- Chuẩn hóa trường biến động mới, giữ dữ liệu khi chỉnh sửa và ánh xạ đúng cột/sheet khi xuất Excel.
- Ghép dữ liệu tài chính theo mã đề tài, kiểm tra trùng/thiếu mã và kết quả ghi.
- Tách rõ NVIDIA client config và Gemini client, sửa OCR/tri thức và các prompt tải danh mục.
- Sửa ánh xạ trường Skill M20, cập nhật đúng salary_profiles và quyền phân bố Skill.
- Bổ sung kiểm thử bằng file/dữ liệu giả lập, không gọi AI, Supabase hoặc SMTP thật.

## Capabilities

### New Capabilities

- `salary-excel-processing`: Nạp, so sánh, tạo và chỉnh sửa Excel/lịch sử lương phải giữ đúng trường và đúng dữ liệu.
- `finance-import-integrity`: Nhập đề tài, giải ngân và chứng từ phải đúng mã, kiểm tra được lỗi và không báo thành công khi chưa lưu.
- `ai-provider-compatibility`: Các luồng văn bản, hình ảnh và OCR phải dùng đúng nhà cung cấp/client và nội dung tài liệu thật.
- `approved-skill-execution`: Skill được duyệt phải thao tác đúng dữ liệu, đúng quyền và phản ánh thật kết quả ghi.

### Modified Capabilities

Không thay đổi requirement của capability hiện có.

## Impact

- Lương: `tabs/salary/overview.py`, `tabs/salary/utils.py`.
- Tài chính: `finance_service.py`, `ui/finance_module.py`.
- AI/OCR: `ai_client.py`, `knowledge_service.py`, `finance_agent.py`, `ui/journal_admin_ui.py`.
- Skill: `skill_manager.py`, `tool_registry.py`, `ui/skill_ui.py`, `ui/user_admin_ui.py`.
- Kiểm thử hồi quy bằng dữ liệu giả lập.
