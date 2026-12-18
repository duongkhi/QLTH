# tests/test_finance_regressions.py
import base64
import io

import pandas as pd

import finance_service
from finance_service import validate_and_import_excel
from ui.finance_module import _read_budget_preview


def _workbook_bytes(gn_ids=None):
    dm = pd.DataFrame({
        "Ma de tai": ["DT-A", "DT-B"],
        "Ten de tai": ["De tai A", "De tai B"],
        "Chu nhiem": ["A", "B"],
        "Nhom": ["1", "2"],
    })
    gn = pd.DataFrame({
        "Ma de tai": gn_ids or ["dt-b", "DT-A"],
        "Kinh phi da giai ngan den het thang 12/2025": [200, 100],
        "Luy ke kinh phi giai ngan den het thang 1 ": [20, 10],
        "Ngay cap nhat quyet toan": ["02/01/2026", "01/01/2026"],
    })
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        dm.to_excel(writer, sheet_name="Danh muc de tai", index=False)
        gn.to_excel(writer, sheet_name="Giai ngan 2026", index=False)
    return output.getvalue()


def test_disbursements_join_by_project_id_not_row_order(monkeypatch):
    saved = {}
    monkeypatch.setattr(
        finance_service, "save_finance_data",
        lambda **kwargs: saved.update(kwargs) or True,
    )
    ok, _ = validate_and_import_excel(_workbook_bytes(), "de_tai_iop.xlsx")
    assert ok
    assert saved["disbursements"]["DT-A"]["settled_before_2025"] == 100
    assert saved["disbursements"]["DT-B"]["settled_before_2025"] == 200
    assert saved["disbursements"]["DT-A"]["cumulative"]["1"] == 10


def test_duplicate_project_id_is_rejected(monkeypatch):
    monkeypatch.setattr(finance_service, "save_finance_data", lambda **kwargs: True)
    ok, message = validate_and_import_excel(
        _workbook_bytes(gn_ids=["DT-A", "dt-a"]), "de_tai_iop.xlsx"
    )
    assert not ok
    assert "trùng" in message


def test_save_failure_is_reported(monkeypatch):
    monkeypatch.setattr(finance_service, "save_finance_data", lambda **kwargs: False)
    ok, message = validate_and_import_excel(_workbook_bytes(), "de_tai_iop.xlsx")
    assert not ok
    assert "Không thể lưu" in message


def test_budget_excel_uses_bytesio_and_pdf_is_not_excel(monkeypatch):
    output = io.BytesIO()
    pd.DataFrame([[1, 2]]).to_excel(output, index=False, header=False)
    encoded = base64.b64encode(output.getvalue()).decode()
    seen = {}
    original_read_excel = pd.read_excel

    def checking_read_excel(source, *args, **kwargs):
        seen["type_name"] = type(source).__name__
        seen["has_getvalue"] = hasattr(source, "getvalue")
        return original_read_excel(source, *args, **kwargs)

    monkeypatch.setattr(pd, "read_excel", checking_read_excel)
    frame, status, _ = _read_budget_preview("du_toan.xlsx", encoded)
    assert status == "excel"
    assert seen == {"type_name": "BytesIO", "has_getvalue": True}
    assert frame.iloc[0, 0] == 1

    pdf_bytes, pdf_status, _ = _read_budget_preview(
        "du_toan.pdf", base64.b64encode(b"%PDF-test").decode()
    )
    assert pdf_status == "pdf"
    assert pdf_bytes == b"%PDF-test"
