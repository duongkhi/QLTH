# Tối ưu typography, avatar và nút

## Vấn đề
Cỡ chữ đang được điều khiển chồng bằng JavaScript và CSS; trang public thiếu avatar của chủ hồ sơ; nút Sửa/Xóa và breakpoint chưa đồng nhất.

## Thay đổi
- Gộp typography responsive về CSS, bỏ script đo màn hình và đổi cỡ chữ gốc.
- Chuẩn hóa kích thước chữ, nút, focus ring và avatar theo ngữ cảnh.
- Hiển thị avatar của đúng hồ sơ trong header public bằng một khối HTML hoàn chỉnh.
- Căn giữa nút Sửa/Xóa theo chiều dọc; nút xác nhận xóa dùng kiểu secondary thay vì primary.

## Phạm vi an toàn
Không đổi dữ liệu, quyền truy cập, API, lưu hồ sơ, điều hướng hay cấu trúc sidebar.
