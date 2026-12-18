# tests/test_user_admin_utils.py
from ui.user_admin_ui import (
    _default_public_fields_for_new_profile,
    _extract_name_from_extracted,
    _normalize_name,
)


def test_new_profile_only_exposes_name_by_default():
    data = {
        "ho_va_ten": "Nguyen Van A",
        "email": "rieng-tu@example.invalid",
        "ngay_sinh": "01/01/2000",
        "quan_he_gia_dinh": [{"ten": "Bi mat"}],
    }
    assert _default_public_fields_for_new_profile(data) == ["ho_va_ten"]
    assert _default_public_fields_for_new_profile({"email": "a@example.invalid"}) == []


def test_extract_and_normalize_name():
    assert _extract_name_from_extracted({"ho_va_ten": "Nguyen Van A"}) == "Nguyen Van A"
    assert _extract_name_from_extracted({"full_name": "Nguyen Van B"}) == "Nguyen Van B"
    assert _normalize_name("  Nguyen Van A ") == "nguyen van a"
