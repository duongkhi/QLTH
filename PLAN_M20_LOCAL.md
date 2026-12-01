# KẾ HOẠCH TRIỂN KHAI SKILL M20 CHẠY LOCAL (KẾ TOÁN)

## 1. YÊU CẦU BẮT BUỘC TRUỚC KHI VIẾT CODE

**Phải chạy quy trình `openspec-quick-path` trước khi bắt đầu viết code.**

Theo quy tắc trong `HERMES.md` (mục 1. Tổng quan Hệ thống):
> "Khi người dùng yêu cầu thêm tính năng mới hoặc thay đổi logic nghiệp vụ, luôn tự động kích hoạt và chạy theo skill `openspec-quick-path` trước khi sửa mã nguồn."

Tài liệu tham khảo: https://hermes-agent.nousresearch.com/docs

---

## 2. MỤC TIÊU

Tạo công cụ xuất file Excel Mẫu số 20 (danh sách thanh toán lương cho Kho bạc) **chạy hoàn toàn local trên máy kế toán**:
- Không kết nối Supabase
- Không gửi thông tin tài khoản ngân hàng lên internet/cloud
- Đọc dữ liệu từ thư mục `2026LUONG` (file Excel tháng 1→11 năm 2026)
- Xuất ra file `.xlsx` đúng bố cục M20

---

## 3. CÁC BƯỚC THỰC HIỆN (THEO QUY TRÌNH)

| Bước | Nội dung | Trạng thái |
|------|----------|------------|
| 1 | Chạy `openspec-quick-path` để phân tích yêu cầu và xác định kế hoạch chi tiết | ⏳ Chưa làm |
| 2 | Nghiên cứu mẫu M20 (công thức, bố cục, font chữ) trong file `2026LUONG/11-2026.xlsx` sheet `M20` | ✅ Đã làm |
| 3 | Xác định cấu trúc dữ liệu đầu vào từ các sheet lương (`Luong BC-KB`, `Khac`, `Thuong xuyen`, `VLQT`) | ✅ Đã làm |
| 4 | Viết script Python local (`export_m20_local.py`) đọc file Excel và xuất file M20 | ⏳ Chờ openspec |
| 5 | Kiểm tra thử nghiệm trên máy local với file tháng 11/2026 | ⏳ Chưa làm |
| 6 | Handover hướng dẫn sử dụng cho kế toán | ⏳ Chưa làm |

---

## 4. ĐIỀU KIỆN KỸ THUẬT (LOCAL)

- Ngôn ngữ: Python
- Thư viện: `openpyxl` (đã có trong `requirements.txt`), `tkinter` (có sẵn trong Python)
- Không cần: Supabase, API key, internet, Streamlit Cloud
- Không lưu: thông tin tài khoản ngân hàng trên cloud

---

## 5. FILE ĐÃ THAY ĐỔI (HOÀN TÁC ĐỂ KHÔNG CHẠY TRÊN CLOUD)

- `main.py`: đã xóa import và đăng ký skill M20
- `ui/salary_management.py`: đã xóa nút xuất M20 khỏi giao diện web
- `skill_manager.py`: code skill M20 không được đăng ký, không được gọi

---

## 6. LƯU Ý BẢO MẬT

Tuyệt đối không đưa thông tin sau lên GitHub/Supabase/Streamlit Cloud:
- `.streamlit/secrets.toml`
- `.env`
- Thư mục `thu_muc_cau_hình_ke_toan/`
- File Excel chứa số tài khoản ngân hàng của cán bộ

---

Ghi lại lần cập nhật cuối: 30/11/2026
