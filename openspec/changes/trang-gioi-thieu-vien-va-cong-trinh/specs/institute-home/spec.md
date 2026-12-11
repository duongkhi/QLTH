# Delta: Trang giới thiệu Viện

## ADDED Requirements

### Requirement: Guest mặc định vào trang giới thiệu
Ứng dụng SHALL hiển thị `institute_home` khi Guest mở main hoặc đăng xuất. Guest SHALL chuyển được giữa trang giới thiệu và hồ sơ public; trang mặc định sau đăng nhập của các vai trò khác SHALL được giữ nguyên.

#### Scenario: Guest mở ứng dụng
- GIVEN phiên chưa đăng nhập và không có yêu cầu xem hồ sơ cụ thể
- WHEN trang main được hiển thị
- THEN nội dung giới thiệu Viện xuất hiện thay vì tự động mở hồ sơ cá nhân

### Requirement: Nội dung công khai có nguồn
Trang SHALL tóm tắt thông tin VAST và Viện Vật lý từ nguồn chính thức, kèm đường dẫn nguồn và thông tin liên hệ công khai.

#### Scenario: Người đọc kiểm chứng thông tin
- GIVEN trang giới thiệu đang hiển thị
- WHEN người đọc chọn đường dẫn nguồn
- THEN họ có thể mở trang chính thức tương ứng của VAST hoặc Viện Vật lý

### Requirement: Danh mục công trình từ database
Trang SHALL đọc công trình từ hồ sơ bằng truy vấn gom nhóm, ưu tiên `bai_bao_cong_bo` và chỉ dùng trường cũ khi trường chuẩn không có dữ liệu. Hệ thống SHALL khử trùng theo DOI hoặc tên kết hợp năm và SHALL NOT ghi dữ liệu.

#### Scenario: Hai cán bộ cùng tham gia một công trình
- GIVEN hai hồ sơ có cùng DOI
- WHEN danh mục được tổng hợp
- THEN công trình chỉ xuất hiện một lần và liên kết tới cả hai hồ sơ public

#### Scenario: Hồ sơ có trường công trình chuẩn và trường cũ
- WHEN dữ liệu được tổng hợp
- THEN chỉ `bai_bao_cong_bo` được dùng để tránh nhân đôi dữ liệu

### Requirement: Tra cứu công trình trên Streamlit
Danh mục SHALL hỗ trợ tìm kiếm, lọc năm/cán bộ, sắp xếp và phân trang 10 mục bằng widget native Streamlit.

#### Scenario: Tìm một công trình
- GIVEN danh mục có nhiều công trình
- WHEN người dùng nhập từ khóa khớp tên hoặc tạp chí
- THEN chỉ các công trình phù hợp được hiển thị và số trang được giới hạn theo kết quả

#### Scenario: Mở hồ sơ từ công trình
- WHEN người dùng chọn tên cán bộ trong một công trình
- THEN ứng dụng chuyển tới đúng hồ sơ public của cán bộ đó
