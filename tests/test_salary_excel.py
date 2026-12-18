# tests/test_salary_excel.py
import io

from openpyxl import Workbook, load_workbook

from tabs.salary.overview import (
    TRUONG_DAC_BIET_MOI,
    _apply_excel_changes,
    _merge_salary_item_changes,
    _sheet_duoc_chon_new,
    _tim_key_boi_ten_email_new,
)


def test_sheet_selection_and_identity_lookup():
    assert _sheet_duoc_chon_new("Luong BC-KB")
    assert _sheet_duoc_chon_new("Thường xuyên")
    assert not _sheet_duoc_chon_new("M20")
    data = {
        "A": {"ho_va_ten": "Nguyen Van A", "email": "a@example.invalid"},
        "B": {"ho_va_ten": "Nguyen Van A", "email": "b@example.invalid"},
    }
    assert _tim_key_boi_ten_email_new(data, "Nguyen Van A", "b@example.invalid") == "B"


def test_new_fields_only_use_unaccented_truy_linh():
    assert "truy_linh" in dict(TRUONG_DAC_BIET_MOI)
    assert "truy_lĩnh" not in dict(TRUONG_DAC_BIET_MOI)


def test_edit_history_preserves_unedited_fields():
    original = {
        "nam": 2026,
        "thang": 11,
        "ghi_chu": "Cu",
        "truy_thu": "123",
        "he_so_doc_hai_tien": "0.2",
        "da_truy_linh": True,
    }
    result = _merge_salary_item_changes(original, {"ghi_chu": "Moi"})
    assert result["ghi_chu"] == "Moi"
    assert result["truy_thu"] == "123"
    assert result["he_so_doc_hai_tien"] == "0.2"
    assert result["da_truy_linh"] is True


def test_apply_changes_writes_exact_sheet_row_and_column():
    wb = Workbook()
    first = wb.worksheets[0]
    first.title = "Luong BC-KB"
    second = wb.create_sheet("Khac")
    first["A2"] = "old-a"
    second["C4"] = "old-b"
    stream = io.BytesIO()
    wb.save(stream)

    changes = [
        {"changes": [{
            "sheet_name": "Luong BC-KB",
            "row_idx": 2,
            "excel_col_idx": 1,
            "gia_tri_moi": "new-a",
        }]},
        {"changes": [{
            "sheet_name": "Khac",
            "row_idx": 4,
            "excel_col_idx": 3,
            "gia_tri_moi": "new-b",
        }]},
    ]
    updated, applied, missed = _apply_excel_changes(stream.getvalue(), changes)
    assert (applied, missed) == (2, 0)
    assert updated["Luong BC-KB"]["A2"].value == "new-a"
    assert updated["Khac"]["C4"].value == "new-b"
