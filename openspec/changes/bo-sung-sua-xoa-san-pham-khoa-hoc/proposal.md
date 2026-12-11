# Bổ sung Sửa/Xóa sản phẩm khoa học

## Vấn đề
Tab Sản phẩm khoa học chỉ hỗ trợ thêm mới; riêng đề tài có xóa nhưng chưa sửa. Người dùng không thể chỉnh hoặc xóa một bài báo, SHTT, sách cụ thể.

## Thay đổi
- Thêm Sửa/Xóa cho từng mục của bốn nhóm bằng `st.dialog`, `st.form` và `st.session_state`.
- Ánh xạ thao tác theo khóa dữ liệu và chỉ số bản ghi gốc, không theo vị trí sau khi lọc.
- Giữ các trường phụ khi sửa, xác nhận trước khi xóa và kiểm tra kết quả lưu Supabase.
- Kiểm thử logic và tương tác bằng Streamlit AppTest.
