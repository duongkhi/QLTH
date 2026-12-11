# Design

## Context

Các lỗi độc lập về mặt chức năng nhưng có chung rủi ro ghi sai dữ liệu. Excel lương có hàm hỗ trợ bị đặt nhầm phạm vi cục bộ; AI vừa chuyển `get_client()` sang cấu hình NVIDIA nhưng nhiều nơi vẫn mong đợi Gemini client; Skill nhúng mã dưới dạng chuỗi nên Ruff không kiểm tra được các tên sai bên trong.

## Goals / Non-Goals

**Goals:**
- Sửa tận gốc, thêm test cho dữ liệu thay vì chỉ py_compile.
- Giữ tương thích tên hàm public hiện có và schema Supabase hiện tại.
- Không chạy AI/Supabase thật trong test.

**Non-Goals:**
- Không thay đổi sang hệ quản trị giao dịch mới.
- Không viết lại toàn bộ Skill engine hoặc giao diện Excel.
- Không chạy migration dữ liệu thật.

## Decisions

### D1: Đưa helper Excel ra phạm vi module
Các hàm/hằng số bị gọi bởi cả hai luồng sẽ nằm ngoài `render_overview`. Có thể giữ wrapper nếu cần tương thích. Test trực tiếp helper với workbook tạo bằng openpyxl.

### D2: Giữ sheet nguồn trong từng thay đổi
Mỗi thay đổi phải mang thông tin sheet và cột Excel thực tế. Khi tải xuống, cập nhật bằng `(sheet_name, row_index, column_index)`, không suy diễn lại từ nhãn trường.

### D3: Join tài chính bằng mã chuẩn hóa
Chuẩn hóa khoảng trắng/chữ hoa của mã nhưng giữ nguyên mã hiển thị. Kiểm tra trùng/thiếu trước khi ghi; nếu một phần ghi lỗi, trả trạng thái không hoàn tất rõ ràng.

### D4: Hai hàm client riêng
`get_client()` giữ tương thích cấu hình NVIDIA cho chat. Thêm `get_gemini_client()` cho tài liệu và `has_gemini_api_key()` cho UI. Các hàm tri thức dùng `get_gemini_client`; các kiểm tra Gemini không phụ thuộc NVIDIA.

### D5: Skill dùng khóa nội bộ thống nhất
M20 dùng map nhãn cột -> khóa dữ liệu. Skill tài liệu ghi lại toàn bộ `salary_profiles` chỉ sau khi cập nhật đúng entry và nhận `save_json_to_db=True`. Dynamic Skill chỉ chạy khi username thuộc allowed_users hoặc admin; mã AI không được mở rộng quyền.

### D6: Quyền Skill hai đầu
Khi cấp/gỡ cây Skill, đồng thờI gọi thao tác cấp/gỡ username trong registry. Nếu một bước lỗi, báo không hoàn tất thay vì hiển thị đã cấp đủ.

## Risks / Trade-offs

- [Risk] Workbook thật có cột ngoài dự kiến → Chỉ cập nhật cột đã ánh xạ được, ghi cảnh báo cho cột không rõ.
- [Risk] File tài chính thiếu mã ở dữ liệu cũ → Từ chối ghi thay vì đoán theo dòng.
- [Risk] Một số nơi vẫn gọi get_client cho Gemini → Truy vết toàn bộ call site và dùng hàm Gemini riêng.
- [Risk] Sửa chuỗi Skill không được Ruff kiểm tra → Biên dịch/extract và test execute với mock.

## Migration Plan

1. Triển khai mã và test giả lập.
2. Không thay đổi schema hoặc dữ liệu thật; trường `truy_linh` được chuẩn hóa khi ghi mới.
3. Khi mở ứng dụng thật, kiểm thử trên bản sao file Excel trước.
4. Rollback chỉ cần khôi phục mã nguồn.
