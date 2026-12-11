# Delta: Tối ưu hiển thị Streamlit

## ADDED Requirements

### Requirement: Typography dùng một cơ chế responsive
Giao diện SHALL dùng CSS làm nguồn duy nhất cho cỡ chữ responsive và SHALL NOT thay đổi cỡ chữ gốc bằng JavaScript đo màn hình.

#### Scenario: Mở ứng dụng trên desktop và mobile
- WHEN người dùng thay đổi kích thước cửa sổ
- THEN media query CSS điều chỉnh typography mà không phụ thuộc script tính toán lại `rem`

### Requirement: Avatar đúng chủ hồ sơ public
Header trang public SHALL hiển thị ảnh đại diện hoặc chữ viết tắt của chính hồ sơ đang xem, độc lập với avatar tài khoản trong sidebar.

#### Scenario: Xem hồ sơ người khác
- GIVEN người dùng mở một hồ sơ public khác hồ sơ của mình
- WHEN header được hiển thị
- THEN avatar thuộc hồ sơ đang xem, không lấy từ tài khoản đăng nhập

### Requirement: Nút thao tác rõ thứ bậc
Nút xác nhận xóa SHALL dùng kiểu secondary để không giống hành động primary tích cực. Nút Sửa/Xóa trong danh sách SHALL được căn giữa theo chiều dọc với nội dung sản phẩm.

#### Scenario: Mở danh sách và hộp thoại xóa
- GIVEN hồ sơ có ít nhất một sản phẩm khoa học
- WHEN người dùng mở danh sách sản phẩm hoặc hộp thoại xác nhận xóa
- THEN bố cục nút không thay đổi hành vi lưu/xóa hiện có và vùng cảnh báo xóa vẫn hiển thị rõ
