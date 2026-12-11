# Trang giới thiệu Viện và công trình khoa học

## Vấn đề
Guest hiện đi thẳng vào hồ sơ cá nhân, chưa có trang main giới thiệu Viện Vật lý/VAST và danh mục công trình chung.

## Thay đổi
- Thêm `ui/institute_home.py` với thông tin được tóm tắt từ nguồn chính thức, liên hệ công khai và danh mục công trình từ database.
- Hỗ trợ tìm kiếm, lọc năm/cán bộ, sắp xếp, phân trang, DOI và liên kết hồ sơ public.
- Đặt `institute_home` làm trang mặc định Guest và sau đăng xuất; thêm điều hướng Khám phá cho mọi vai trò.
- Đọc hồ sơ bằng truy vấn gom nhóm, ưu tiên `bai_bao_cong_bo`, không ghi dữ liệu.

## Nguồn
- https://iop.vast.vn/gioithieu.php?l=0
- https://vast.gov.vn/web/guest/gioi-thieu1
- https://vast.gov.vn/web/guest/chuc-nang-nhiem-vu
