# Design

## Context

Hiện tại các hàm `_fmt_num` và `_fmt_he_so` trong `tabs/salary/utils.py` định dạng số theo locale Python (dấu phẩy phân cách nghien, dấu phẩy phân cách thâp phan). Yêu cầu mới: hệ số hiển thị dấu chấm thâp phan (1.23), tiền hiển thị dấu cách phân cách nghien với đơn vị đ (1 234 567 đ).

## Goals / Non-Goals

**Goals:**
- `_fmt_he_so`: 2 chữ số thâp phan, dấu chấm phân cách thâp phan.
- `_fmt_tien` (mới): số nguyên, dấu cách phân cách nghien, thêm "đ" ở cuoí.
- Áp dụng `_fmt_he_so`/_fmt_tien` vào mọi nơi hiển thị hệ số và tiền trong `overview.py`, `notice.py`, `utils.py`.

**Non-Goals:**
- Không đổi cấu trúc dữ liệu lưu trên Supabase.
- Không đổi định dạng xuất file Excel (nếu có).

## Decisions

### D1: Sửa `_fmt_num` thành định dạng tiền
`_fmt_num` hiện chỉ dùng trong các thông báo chi tiết bien che/hop dong/khac. Sửa nó để trả về định dạng tiền (dấu cách + đ), đồng nghĩa tất cả các trường gọi `_fmt_num` cho tiền sẽ hiển thị đúng.

### D2: Thêm `_fmt_tien`
Tạo hàm mới cho rõ ràng ý định, dùng ở các nơi hiển thị tiền (DataFrame, expander, notice).

### D3: Phân biệt hệ số vs tiền trong thông báo chi tiết
Trong `_build_notice_detail`, các trường hệ số (pc_ld, he_so_vk, hs_dh_vt, hs_dh_tien) dùng `_fmt_he_so`; các trường tiền (tien_luong, doc_hai_luong, doc_hai_tien, truy_linh, bhiem, truy_thu, tong_cong) dùng `_fmt_num` (định dạng tiền).

## Risks / Trade-offs

- [Risk] `_fmt_num` đổi hành vi (thêm đơn vị đ, dấu cách) có thể ảnh hưởng các nơi khác gọi hàm này. → [Mitigation] Tìm kiếm toàn bộ thấy `_fmt_num` chỉ dùng trong `utils.py` (thông báo chi tiết) và đã được xem xét.
- [Risk] DataFrame cột "Lương thực nhận" đổi từ số sang text → không sắp xếp được theo số. → [Mitigation] Cho phép, vì ưu tiên hiển thị đúng định dạng yêu cầu.
