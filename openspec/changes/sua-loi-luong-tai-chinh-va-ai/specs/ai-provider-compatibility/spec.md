# Spec Delta

## Purpose

Đảm bảo các chức năng văn bản, hình ảnh và OCR tiếp tục hoạt động nhất quán khi ứng dụng dùng đồng thờI NVIDIA cho chat văn bản và Gemini cho phân tích tài liệu.

## ADDED Requirements

### Requirement: Mỗi luồng phải dùng đúng loại client
Hệ thống SHALL phân biệt cấu hình NVIDIA và Gemini client, MUST NOT gọi Gemini API qua dict cấu hình NVIDIA.

#### Scenario: Chỉ có GEMINI_API_KEY khi phân tích tài liệu
- **WHEN** ngườI dùng tải tài liệu cần Gemini
- **THEN** luồng tài liệu được phép chạy và không bị chặn do thiếu NVIDIA_API_KEY

### Requirement: OCR phải dùng hàm tồn tại và dọn file tạm an toàn
Hệ thống SHALL gọi được hàm OCR và xóa file tạm mà không phát sinh lỗi tên module.

#### Scenario: OCR ảnh văn bằng thành công
- **WHEN** ngườI dùng tải ảnh hợp lệ
- **THEN** hệ thống xử lý được ảnh và file tạm cục bộ được dọn dẹp dù thành công hoặc thất bại

### Requirement: Prompt phải chứa nội dung tài liệu thật
Khi phân tích tài liệu đã trích xuất văn bản, hệ thống SHALL đưa nội dung đó vào prompt thay vì chuỗi ký tự đại diện cho biến.

#### Scenario: Phân tích file CSV danh mục
- **WHEN** file có tên tạp chí và ISSN thật
- **THEN** prompt gửi AI chứa các giá trị thật đó, không chứa đoạn nối chuỗi chưa được thực thi
