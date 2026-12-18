# tests/test_salary_notice.py
from unittest.mock import patch

from tabs.salary import utils as salary_utils
from tabs.salary.notice import _build_personalized_notice


def test_notice_type_supports_vietnamese_and_ascii_labels():
    for loai, expected in (
        ("Biên chế", "Biên chế"),
        ("Bien che", "Biên chế"),
        ("Hợp đồng", "Hợp đồng"),
        ("Hop dong", "Hợp đồng"),
        ("Khác", "Khác"),
    ):
        body = salary_utils._build_notice_body("Nguyen Van A", "11", "2026", loai, {})
        assert f"Loai hinh lao dong: {expected}" in body


def test_missing_smtp_is_not_a_successful_send():
    with (
        patch.object(salary_utils, "_load_smtp_config", return_value={}),
        patch.object(
            salary_utils.smtplib,
            "SMTP",
            side_effect=AssertionError("Không được kết nối SMTP"),
        ),
    ):
        assert salary_utils._send_salary_email(
            "test@example.invalid", "Tieu de", "Noi dung"
        ) is False


def test_smtp_config_does_not_read_app_data():
    class EmptySecrets:
        def get(self, key, default=None):
            return default

    with (
        patch.object(
            salary_utils,
            "load_json_from_db",
            side_effect=AssertionError("Không được đọc smtp_config từ app_data"),
        ),
        patch.object(salary_utils.st, "secrets", EmptySecrets()),
    ):
        cfg = salary_utils._load_smtp_config()
        assert cfg["smtp_server"] == ""
        assert cfg["smtp_user"] == ""
        assert cfg["smtp_password"] == ""
        assert cfg["smtp_port"] == 587


def test_group_recipients_get_their_own_salary_content():
    rec_a = {
        "ho_va_ten": "Nguyen Van A",
        "lich_su_bien_dong_luong": [{
            "nam": 2026,
            "thang": 11,
            "tong_cong": "111111",
        }],
    }
    rec_b = {
        "ho_va_ten": "Tran Thi B",
        "lich_su_bien_dong_luong": [{
            "nam": 2026,
            "thang": 10,
            "tong_cong": "222222",
        }],
    }
    subject_a, body_a = _build_personalized_notice("A", rec_a, "Biên chế")
    subject_b, body_b = _build_personalized_notice("B", rec_b, "Biên chế")

    assert "Nguyen Van A" in subject_a
    assert "111111" in body_a
    assert "222222" not in body_a
    assert "Tran Thi B" in subject_b
    assert "222222" in body_b
    assert "111111" not in body_b
    assert "Nguyen Van A" not in body_b
