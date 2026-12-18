# tests/test_skill_regressions.py
import json
from pathlib import Path

import openpyxl
from docx import Document
from openpyxl import Workbook

import skill_manager
import storage
from tool_registry import _thong_ke_bai_bao_impl


def _execute_skill(code, args, ctx=None):
    namespace = {}
    exec(code, namespace)
    return namespace["execute"](args, ctx or {})


def test_m20_maps_excel_headers_to_salary_fields(tmp_path, monkeypatch):
    source = tmp_path / "10_2026.xlsx"
    wb = Workbook()
    ws = wb.worksheets[0]
    ws.title = "Luong BC-KB"
    ws.append(["Họ và tên", "Email", "Hệ số lương", "Tiền lương", "Tổng cộng"])
    ws.append(["Nguyen Van A", "a@example.invalid", 1, 100, 200])
    wb.save(source)
    profiles = {
        "A": {
            "ho_va_ten": "Nguyen Van A",
            "email": "a@example.invalid",
            "lich_su_bien_dong_luong": [{
                "nam": 10, "thang": 10,
                "he_so_luong": "4.4",
                "tien_luong": "10000000",
                "tong_cong": "12000000",
            }],
        }
    }
    monkeypatch.setattr(storage, "load_json_from_db", lambda key: profiles)

    result = _execute_skill(
        skill_manager.TAO_BANG_LUONG_THANG_CODE,
        {"thang": 11, "nam": 2026, "folder_path": str(tmp_path)},
    )
    assert "error" not in result, result
    output = openpyxl.load_workbook(result["dst_file"], data_only=False)
    row = list(output["Luong BC-KB"].iter_rows(min_row=2, max_row=2, values_only=True))[0]
    assert row[2:5] == ("4.4", "10000000", "12000000")


def test_salary_document_skill_saves_salary_profiles_and_moves(tmp_path, monkeypatch):
    source_dir = tmp_path / "bien_dong"
    archive_dir = tmp_path / "archive"
    source_dir.mkdir()
    doc = Document()
    doc.add_paragraph("Bien dong luong Nguyen Van A")
    source = source_dir / "a.docx"
    doc.save(source)
    profiles = {"A": {"ho_va_ten": "Nguyen Van A", "email": "a@example.invalid"}}
    saved = {}
    monkeypatch.setattr(storage, "load_json_from_db", lambda key: profiles if key == "salary_profiles" else {})
    monkeypatch.setattr(
        storage, "save_json_to_db",
        lambda key, data: saved.update(key=key, data=data) or True,
    )
    import ai_client
    monkeypatch.setattr(
        ai_client, "generate_gemini_text_real",
        lambda prompt: (json.dumps({
            "ho_ten": "Nguyen Van A",
            "ngay_co_hieu_luc": "01/11/2026",
            "tien_luong": "123",
        }), "fake"),
    )

    result = _execute_skill(
        skill_manager.QUAN_LY_TAI_LIEU_BIEN_DONG_CODE,
        {"bien_dong_dir": str(source_dir), "luu_tru_dir": str(archive_dir), "thang": 11, "nam": 2026},
    )
    assert result["processed"] == 1, result
    assert saved["key"] == "salary_profiles"
    assert saved["data"]["A"]["lich_su_bien_dong_luong"][0]["tien_luong"] == "123"
    assert not source.exists()
    assert len(list(archive_dir.glob("*.docx"))) == 1


def test_salary_document_save_failure_does_not_move(tmp_path, monkeypatch):
    source_dir = tmp_path / "bien_dong"
    source_dir.mkdir()
    doc = Document()
    doc.add_paragraph("Bien dong luong Nguyen Van A")
    source = source_dir / "a.docx"
    doc.save(source)
    profiles = {"A": {"ho_va_ten": "Nguyen Van A"}}
    monkeypatch.setattr(storage, "load_json_from_db", lambda key: profiles)
    monkeypatch.setattr(storage, "save_json_to_db", lambda key, data: False)
    import ai_client
    monkeypatch.setattr(
        ai_client, "generate_gemini_text_real",
        lambda prompt: ('{"ho_ten":"Nguyen Van A","tien_luong":"123"}', "fake"),
    )

    result = _execute_skill(
        skill_manager.QUAN_LY_TAI_LIEU_BIEN_DONG_CODE,
        {"bien_dong_dir": str(source_dir), "luu_tru_dir": str(tmp_path / "archive")},
    )
    assert result["processed"] == 0
    assert "error" in result
    assert source.exists()


def test_statistics_group_shared_publication_in_both_implementations():
    publication = {
        "ten_cong_trinh": "Bai chung",
        "nam_cong_bo": "2026",
        "noi_cong_bo": "Tap chi",
        "phan_loai": "Scopus Q1",
        "doi": "10.0/test",
    }
    profiles = {
        "A": {"ho_va_ten": "A", "bai_bao_cong_bo": [{**publication, "tac_gia_dau": True}]},
        "B": {"ho_va_ten": "B", "bai_bao_cong_bo": [{**publication, "dong_tac_gia": True}]},
    }
    ctx = {
        "allowed_profiles": ["A", "B"],
        "load_profile": lambda key: profiles[key],
        "get_name": lambda key: profiles[key]["ho_va_ten"],
    }
    direct = _thong_ke_bai_bao_impl({}, ctx)
    assert direct["summary"]["Tong so"] == 1
    assert direct["summary"]["Tong luot dong hop"] == 2
    assert direct["rows"][0]["So tac gia noi bo"] == 2

    embedded = _execute_skill(skill_manager.STATISTICS_SKILL_CODE, {}, ctx)
    assert embedded["summary"]["Tong so bai duy nhat"] == 1
    assert embedded["summary"]["Tong luot dong hop"] == 2
    assert embedded["rows"][0]["So tac gia noi bo"] == 2


def test_grant_and_revoke_sync_tree_and_permission(monkeypatch):
    registry = {"demo": {"allowed_users": ["admin"], "description": "Demo"}}
    database = {"hermes_skills_registry": registry}
    monkeypatch.setattr(
        skill_manager, "load_json_from_db",
        lambda key: database.get(key, {}),
    )
    monkeypatch.setattr(
        skill_manager, "save_json_to_db",
        lambda key, data: database.__setitem__(key, data) or True,
    )
    assert skill_manager.add_allowed_user("demo", "user1")
    assert skill_manager.add_skill_to_user_tree("user1", "demo", "salary")
    tree = skill_manager.get_user_skill_tree("user1")
    assert tree[0]["skills"][0]["name"] == "demo"
    assert skill_manager.remove_allowed_user("demo", "user1")
    assert skill_manager.remove_skill_from_user_tree("user1", "demo")
    assert skill_manager.get_user_skill_tree("user1") == []
