# dinh-dang-so Specification

## Purpose

TBD - created by archiving change dinh-dang-so-luong-he-so. Update Purpose after archive.

## Requirements

### Requirement: R1 - Hiển thị hệ số lương theo định dạng 1.23
Hệ số lương (he_so_luong, he_so_doc_hai, pc_ld, v.v.) phải hiển thị với 2 chữ số thập phân, dùng dấu chấm làm phân cách thập phân (ví dụ: 1.23, 0.85).

#### Scenario: Hệ số 1.25 hiển thị là 1.25
Given hệ số lương = 1.25
When hiển thị trên giao diện
Then hiển thị "1.25"

#### Scenario: Hệ số 2 hiển thị là 2.00
Given hệ số lương = 2
When hiển thị trên giao diện
Then hiển thị "2.00"

### Requirement: R2 - Hiển thị tiền lương theo định dạng 1 234 567 đ
Số tiền (tien_luong, tong_cong, luong_co_ban, phu_cap, pc_ld, v.v.) phải hiển thị làm tròn nguyên, dùng dấu cách làm phân cách nghìn, thêm đơn vị "đ" ở cuối (ví dụ: 1 234 567 đ).

#### Scenario: Tiền 1234567 hiển thị là 1 234 567 đ
Given tiền lương = 1234567
When hiển thị trên giao diện
Then hiển thị "1 234 567 đ"

#### Scenario: Tiền 0 hiển thị là 0 đ
Given tiền lương = 0
When hiển thị trên giao diện
Then hiển thị "0 đ"
