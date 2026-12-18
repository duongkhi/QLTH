# tests/test_security_regressions.py
"""Kiểm thử hồi quy bảo mật và quyền riêng tư, không dùng dịch vụ thật."""

from unittest.mock import patch

import pytest

import storage
import user_service
from supabase_adapter import SupabaseReadError
from ui import local_session


def test_local_session_never_restores_or_writes(tmp_path):
    session_file = tmp_path / "local_session.json"
    session_file.write_text(
        '{"username": "admin", "password_hash": "gia-lap", "expiry": "2999-01-01"}',
        encoding="utf-8",
    )

    with patch.object(local_session, "SESSION_PATH", str(session_file)):
        assert local_session.load_local_session() is None
        local_session.save_local_session("admin", "bam-mat-khau")
        assert session_file.read_text(encoding="utf-8").startswith('{"username"')
        local_session.clear_local_session()
        assert not session_file.exists()


def test_auth_read_failure_never_writes_default_admin():
    with (
        patch.object(
            user_service,
            "load_json_from_db_strict",
            side_effect=SupabaseReadError("loi doc gia lap"),
        ),
        patch.object(user_service, "save_json_to_db") as save_mock,
    ):
        with pytest.raises(SupabaseReadError):
            user_service.load_auth_config()
        save_mock.assert_not_called()


def test_create_user_reports_write_failure():
    with (
        patch.object(user_service, "load_auth_config", return_value={"users": {}}),
        patch.object(user_service, "save_auth_config", return_value=False),
        patch.object(user_service, "hash_password", return_value="bam-mat-khau"),
    ):
        ok, message = user_service.create_user("nguoi_moi", "mat-khau")
    assert ok is False
    assert "Không lưu được" in message


def test_system_keys_are_not_personal_profiles():
    system_keys = [
        "salary_profiles",
        "salary_monthly_summary",
        "salary_output",
        "skill_tree_admin",
        "smtp_config",
        "notifications",
        "form_templates",
        "catalog_display_names",
        "uploaded_catalog_files",
        "other_rules",
    ]
    with patch.object(storage, "list_all_keys", return_value=["VuDuong", *system_keys]):
        assert storage.get_all_existing_profiles() == ["VuDuong"]
