# Đặt nút AI hướng nghiên cứu đúng phạm vi chỉnh sửa

## Vấn đề
Nút tổng hợp AI đang xuất hiện trên trang cá nhân public, trong khi đây là thao tác thay đổi hồ sơ. Nút cũng chưa bị ràng buộc bởi dữ liệu nguồn tối thiểu.

## Thay đổi
- Trang public chỉ hiển thị hướng nghiên cứu, không có nút AI.
- Đặt nút AI cạnh ô nội dung nghiên cứu trong phần chỉnh sửa hồ sơ cá nhân.
- Chỉ bật nút khi hồ sơ có ít nhất một mục hợp lệ thuộc đề tài, bài báo, SHTT hoặc sách/giáo trình.
- Hàm tạo nội dung cũng từ chối khi không có dữ liệu nguồn, tránh lỗi chỉ khóa ở giao diện.
