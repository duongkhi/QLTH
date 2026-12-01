# DRAFT SPEC: Tạo bảng lương tháng mới (Skill M20 Local)

**File:** `openspec/specs/tao_bang_luong_thang_m20.md`

---

## 1. Mục đích

Kế toán cần tạo bảng lương tháng mới (ví dụ tháng 12/2026) dựa trên bảng tháng gần nhất (tháng 11/2026). Skill sẽ:

- Sao chép bảng tháng cũ (giữ nguyên format, công thức, màu sắc, bố cục in).
- Đổi tên thành tháng mới theo chuẩn `mm_yyyy.xlsx` (ví dụ `12_2026.xlsx`).
- Đọc **lần biến động gần nhất** từ `salary_profiles` trên Supabase (không nhất thiết là tháng mới nhất).
- So sánh với nội dung bảng Excel vừa copy; nếu khác → sửa và tô màu đỏ, nếu giống hoặc database không có giá trị → để nguyên.
- Chỉ cập nhật các ô **không chứa công thức**, để công thức Excel tự tính.
- Chạy hoàn toàn trên máy tính của kế toán (local), không gửi thông tin nhạy cảm lên cloud.

---

## 2. Phạm vi

| Bao gồm | Không bao gồm |
|---------|---------------|
| Skill lưu trong `skill_manager.py` (key `hermes_skills_registry` trên Supabase) | Tạo bảng Supabase mới |
| Giao diện nút bấm trong `ui/salary_management.py` (tab Quản trị Lương) | Gửi email thông báo lương |
| Phân quyền: admin, manager, kế toán (được phân quyền vào trang Quản trị Lương) | Lưu số tài khoản ngân hàng lên cloud |
| Kiểm tra skill đã tồn tại hay chưa trước khi tải/cài đặt | Tự động ký bản in |
| Lưu đường dẫn thư mục quản lý bảng lương (không hỏi lại trừ khi đổi) | Tự động lấy ngày ký từ file Excel |

---

## 3. Cấu trúc dữ liệu

### 3.1 Nguồn dữ liệu
- `salary_profiles` (key trên Supabase, bảng `app_data`): mỗi entry có `lich_su_bien_dong_luong` (danh sách các lần biến động, mỗi lần có `nam`, `thang`, `tien_luong`, `tong_cong`, `he_so_luong`, ...).
- File Excel mẫu tháng gần nhất (ví dụ `11_2026.xlsx`) trong thư mục quản lý bảng lương trên máy kế toán.

### 3.2 Lần biến động gần nhất
Từ mỗi entry trong `salary_profiles`, lấy phần tử cuối cùng của `lich_su_bien_dong_luong` (sắp xếp theo nam/thang) làm dữ liệu tham chiếu so sánh.

### 3.3 Trường cần cập nhật từ database vào Excel
Chỉ cập nhật các ô **không chứa công thức**, ví dụ:
- `tien_luong`, `tong_cong`, `he_so_luong`, `phu_cap`, `pc_ld`, ...

Các ô chứa công thức Excel (ví dụ `=SUM(...)`) **không được ghi đè**, để Excel tự tính khi mở file.

### 3.4 Quy tắc so sánh và sửa
- So sánh theo **họ và tên** trong Excel với database; nếu trùng tên thì so thêm **email** để xác định đúng người.
- Nếu giá trị trong database khác giá trị trong ô Excel → ghi giá trị mới, tô màu chữ đỏ.
- Nếu giá trị giống nhau → để nguyên, không tô màu.
- Nếu database không có giá trị cho trường đó (rỗng/không có) → để nguyên ô Excel, không tô màu.

### 3.5 Đánh dấu thay đổi
- Ô đã sửa → tô màu chữ đỏ.
- ô không thay đổi → giữ nguyên màu đen.

---

## 4. Flow mới (luồng hoạt động)

### 4.1 Khi kế toán vào Streamlit
1. Kế toán signin vào Hermes (Streamlit chạy local trên máy của họ).
2. Vào trang **Quản trị Lương** (chỉ user có quyền: admin, manager, kế toán).
3. Trong tab quản trị lương, có phần **"Tạo bảng lương tháng mới"**.
4. Hiện nút:
   - **📁 Chọn thư mục quản lý bảng lương**: chọn folder chứa file Excel lương. Đường dẫn được lưu lại (localStorage/cấu hình cục bộ), lần sau không hỏi lại trừ khi kế toán đổi thư mục.
5. Hiện nút:
   - **⬇️ Tải/Cài đặt skill tạo bảng lương tháng**: chỉ hiển thị nếu skill `tao_bang_luong_thang_m20` chưa tồn tại trong Hermes của họ. Khi nhấn, hệ thống thêm skill vào skill registry và phân quyền cho user này.
6. Sau khi có skill, nhấn **"📋 Tạo bảng lương tháng"**:
   - Nhập tháng/năm mục tiêu (mặc định là tháng sắp tới gần nhất, ví dụ 12/2026).
   - Skill chạy local:
     a. Tìm file Excel tháng gần nhất trong thư mục đã lưu (ví dụ `11_2026.xlsx`).
     b. Copy file, đổi tên thành `12_2026.xlsx` (chuẩn `mm_yyyy.xlsx`).
     c. Đọc `salary_profiles` từ Supabase, lấy **lần biến động gần nhất** của mỗi cán bộ.
     d. So sánh theo họ tên (trùng tên thì thêm email) với dữ liệu trong file Excel vừa copy.
     e. Ghi vào các ô không chứa công thức nếu giá trị khác.
     f. Tô màu đỏ các ô đã sửa.
     g. Lưu file.

### 4.2 Kiểm tra skill trước khi chạy
- Nếu skill `tao_bang_luong_thang_m20` đã tồn tại trong registry và user có quyền → chạy ngay.
- Nếu chưa có → hiển thị nút tải/cài đặt, sau khi cài xong mới cho chạy.

---

## 5. File ảnh hưởng

| File | Vai trò |
|------|---------|
| `skill_manager.py` | Thêm code skill `tao_bang_luong_thang_m20` và hàm `ensure_tao_bang_luong_thang_m20_skill()` |
| `main.py` | Import và gọi hàm ensure khi khởi động (đăng ký skill mặc định nếu cần) |
| `ui/salary_management.py` | Thêm nút chọn thư mục (lưu đường dẫn), nút tải skill, nút tạo bảng lương tháng |
| `openspec/specs/tao_bang_luong_thang_m20.md` | Spec này |
| `openspec/changes/archive/tao_bang_luong_thang_m20.md` | Ghi lại sau khi code xong |

---

## 6. Ràng buộc / Ngoài phạm vi

- **Không** lưu số tài khoản ngân hàng của cán bộ lên Supabase hoặc cloud.
- **Không** gửi email.
- **Không** tạo bảng mới trên Supabase.
- **Không** xác định trước ô nào chứa công thức; chỉ ghi đè vào ô không chứa công thức, để công thức tự tính.
- Skill chỉ chạy khi Kế toán đã signin Hermes và có quyền vào trang Quản trị Lương.
- Đường dẫn thư mục được lưu cục bộ trên máy kế toán, không gửi lên cloud.
- Chỉ đọc lần biến động gần nhất, không đọc theo tháng mục tiêu.

---

Bạn xem xét spec này sao? Có điểm nào cần thêm, bỏ, hoặc sửa không?

Nếu bạn đồng ý, tôi sẽ lưu file này vào `openspec/specs/tao_bang_luong_thang_m20.md` và sau đó mới bắt đầu viết code (theo quy trình openspec-quick-path).
