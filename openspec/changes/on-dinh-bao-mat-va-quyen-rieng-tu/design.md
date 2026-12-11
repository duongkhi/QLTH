# Design

## Context

Ứng dụng Streamlit dùng chung một tiến trình máy chủ cho nhiều phiên trình duyệt, trong khi cơ chế ghi nhớ hiện tại lại dựa vào một tệp toàn cục. Quyền trang và quyền dữ liệu đang bị trộn lẫn ở chat, còn Public chỉ được áp dụng cho một phần hồ sơ. Các thao tác ghi Supabase chủ yếu là đọc-toàn-bộ/sửa/ghi-lại nên cần tránh ghi khi dữ liệu nguồn không chắc chắn.

## Goals / Non-Goals

**Goals:**
- Sửa các lỗi bảo mật có thể kiểm chứng mà không thay đổi cấu trúc app_data hiện có.
- Giữ tương thích các hàm đang được gọi ở nhiều mô-đun.
- Dùng mock cho Supabase, AI và SMTP trong test.

**Non-Goals:**
- Không xây hệ thống cookie/token mới trong thay đổi này; vô hiệu hóa ghi nhớ phiên không an toàn.
- Không di chuyển hoặc xóa dữ liệu SMTP cũ trên Supabase; chỉ ngừng đọc/ghi mật khẩu mới từ app_data.
- Không giải quyết giao dịch đồng thời toàn hệ thống; chỉ chặn ghi đè do lỗi đọc và kiểm tra kết quả ghi.

## Decisions

### D1: Vô hiệu hóa hoàn toàn khôi phục phiên từ local_session.json
`load_local_session` sẽ không được dùng để xác thực, `save_local_session` trở thành thao tác không ghi và `clear_local_session` chỉ dọn dẹp tệp cũ. Giao diện không còn checkbox ghi nhớ. Cách này an toàn hơn việc giữ một tệp dùng chung rồi cố phân chia theo phiên vốn không có định danh trình duyệt tin cậy.

### D2: Bổ sung đọc nghiêm ngặt cho dữ liệu xác thực
Thêm chế độ đọc có ngoại lệ cho auth_config để phân biệt lỗi mạng/Supabase với dữ liệu rỗng thật. Các đường đọc khác giữ hành vi tương thích trong giai đoạn này. Mọi hàm ghi auth_config phải trả về kết quả Supabase thật.

### D3: Tập trung quyền dữ liệu trong chat
Quyền tài chính chỉ dành cho admin/manager hoặc người có workspace/finance. Quyền lương vẫn theo hồ sơ của chính mình hoặc tool salary. Tìm hồ sơ dùng whitelist theo vai trò; khách chỉ được tìm trên các trường công khai mặc định và kết quả phải qua bộ lọc công khai.

### D4: Một hàm quyết định phần hồ sơ được công khai
Thêm hàm kiểm tra một trường có được phép công khai hay không, dùng chung cho thông tin chung và từng section. Header cơ bản giữ tối thiểu họ tên; các trường mở rộng phải có trong Public. Dữ liệu mới không tự thêm vào `_public_fields`.

### D5: Email nhóm được render cho từng người nhận
Chuẩn hóa loại thông báo bằng bỏ dấu trước khi chọn mẫu. Với từng email nhận, tra đúng salary record rồi tạo tiêu đề/nội dung riêng. Hàm gửi trả về trạng thái boolean thật; chế độ preview không được gọi là gửi. SMTP chỉ đọc từ Streamlit secrets, không ghi app_data.

### D6: Xóa dữ liệu chờ khi đổi phiên
Đăng xuất phải xóa pending update, lịch sử và các trạng thái trích xuất nhạy cảm. Khi xác nhận cập nhật hồ sơ, kiểm tra lại username, hồ sơ được phép và quyền hiện tại.

## Risks / Trade-offs

- [Risk] Người dùng mất tiện ích tự đăng nhập → Chấp nhận để loại bỏ nguy cơ đăng nhập nhầm; có thể thiết kế cookie an toàn sau.
- [Risk] Dữ liệu SMTP cũ không còn được dùng → Hiển thị hướng dẫn chuyển vào secrets, không tự đọc hoặc in bí mật cũ.
- [Risk] Một số trường trước đây công khai sẽ bị ẩn → Đây là hành vi an toàn mặc định; quản trị viên có thể bật Public chủ động.
- [Risk] Thay đổi hàm được nhiều nơi gọi → Kiểm tra toàn bộ import/call site và chạy test sau mỗi nhóm tối đa hai tệp lớn.

## Migration Plan

1. Triển khai mã mới, không cần migration dữ liệu bắt buộc.
2. Xóa tệp phiên cục bộ cũ khi ứng dụng khởi chạy nếu tồn tại; không đọc nội dung tệp.
3. Hướng dẫn người quản trị khai báo SMTP qua secrets nếu muốn gửi thật.
4. Rollback bằng cách khôi phục mã nguồn; không có thay đổi schema dữ liệu.
