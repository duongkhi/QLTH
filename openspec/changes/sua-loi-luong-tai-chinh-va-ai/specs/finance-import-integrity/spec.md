# Spec Delta

## Purpose

Đảm bảo dữ liệu đề tài và giải ngân được liên kết đúng bằng mã, các lỗi đầu vào được phát hiện trước khi ghi và kết quả lưu được báo cáo trung thực.

## ADDED Requirements

### Requirement: Giải ngân phải được ghép theo mã đề tài
Hệ thống SHALL liên kết dòng đề tài và dòng giải ngân bằng mã đề tài, MUST NOT ghép theo vị trí dòng.

#### Scenario: Hai sheet đảo thứ tự đề tài
- **GIVEN** sheet đề tài xếp A rồi B và sheet giải ngân xếp B rồi A
- **WHEN** ngườI dùng nhập dữ liệu
- **THEN** giải ngân của A vẫn vào A và giải ngân của B vẫn vào B

### Requirement: Dữ liệu thiếu hoặc trùng mã phải bị từ chối
Hệ thống SHALL từ chối ghi khi mã đề tài bị thiếu, trùng hoặc không thể liên kết đầy đủ.

#### Scenario: Sheet giải ngân có mã không tồn tại ở sheet đề tài
- **WHEN** ngườI dùng nhập dữ liệu có mã giải ngân lạ
- **THEN** hệ thống báo lỗi mã không khớp và không ghi dữ liệu mới

### Requirement: Kết quả lưu phải được kiểm tra
Hệ thống SHALL chỉ báo thành công khi toàn bộ dữ liệu cần thiết đã được ghi thành công.

#### Scenario: Ghi danh sách giải ngân thất bại
- **WHEN** đề tài đã lưu nhưng giải ngân không lưu được
- **THEN** hệ thống báo thất bại/không hoàn tất và không hiển thị thành công toàn bộ
