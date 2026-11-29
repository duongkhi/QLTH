"""Unit tests cho hàm cốt lõi (không cần Supabase)."""

import sys
import os

# Đảm bảo imports từ thư mục gốc
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from security import (
    _norm,
    _strip_diacritics,
    _name_matches_query,
    normalize_author_role,
    identity_matches,
    hash_password,
    verify_password,
)
from profile_service import _classify_publication, _normalize_one_publication
from finance_service import _parse_currency, _format_date, _normalize_person_name


# ============================================================
# security.py
# ============================================================
def test_norm():
    assert _norm("  Nguyễn Văn A  ") == "nguyễn văn a"
    assert _norm("") == ""
    assert _norm(None) == ""
    # Bỏ dấu là vai trò của _strip_diacritics, không phải _norm
    assert _strip_diacritics("Nguyễn Văn A") == "Nguyen Van A"


def test_strip_diacritics():
    assert _strip_diacritics("Đỗ Văn B") == "Do Van B"
    assert _strip_diacritics("Phạm Hồng Minh") == "Pham Hong Minh"
    assert _strip_diacritics("") == ""


def test_name_matches_query():
    assert _name_matches_query("Nguyen Van A", "Nguyen Van A") is True
    assert _name_matches_query("Nguyen Van A", "Nguyen") is True
    assert _name_matches_query("Nguyen Van A", "Tran") is False


def test_normalize_author_role():
    r = normalize_author_role("Tác giả đầu")
    assert r["tac_gia_chinh"] is True
    assert r["tac_gia_lien_he"] is False
    assert r["vai_tro_viet_nam"] == "Tác giả chính"

    r = normalize_author_role("corresponding author")
    assert r["tac_gia_lien_he"] is True
    assert r["vai_tro_viet_nam"] == "Tác giả liên hệ"

    r = normalize_author_role("Đồng tác giả")
    assert r["dong_tac_gia"] is True
    assert r["vai_tro_viet_nam"] == "Đồng tác giả"

    r = normalize_author_role("")
    assert r["dong_tac_gia"] is True


def test_password_hash_verify():
    pw = "matkhau123"
    h = hash_password(pw)
    assert verify_password(pw, h) is True
    assert verify_password("sai123", h) is False
    assert verify_password(pw, "not-a-hash") is False


def test_identity_matches():
    a = {"ho_va_ten": "Nguyen Van A", "ngay_sinh": "01/01/2000"}
    b = {"ho_va_ten": "Nguyen Van A", "ngay_sinh": "01/01/2000"}
    assert identity_matches(a, b) == "strong"

    # Cùng tên, khác ngày sinh -> 'no' (dob khớp rõ ràng nhưng khác năm)
    c = {"ho_va_ten": "Nguyen Van A", "ngay_sinh": "01/01/2001"}
    assert identity_matches(a, c) == "no"

    # Cùng tên, thiếu ngày sinh -> 'weak'
    d = {"ho_va_ten": "Nguyen Van A"}
    assert identity_matches(a, d) == "weak"

    e = {"ho_va_ten": "Tran Van B", "ngay_sinh": "02/02/2000"}
    assert identity_matches(a, e) == "no"


# ============================================================
# profile_service.py
# ============================================================
def test_classify_publication_scopus_q1():
    assert _classify_publication("Scopus Q1", "", "") == "Scopus Q1"
    assert _classify_publication("ISI/SCI-EE", "Journal Y, Q2", "") == "ISI/SCI-EE Q2"
    assert _classify_publication("SCI", "Journal Z, Q3", "") == "SCI Q3"
    assert _classify_publication("Hội nghị quốc tế", "", "") == "Hội nghị quốc tế"
    assert _classify_publication("Tạp chí trong nước", "", "") == "Tạp chí trong nước"
    assert _classify_publication("Khác", "", "") == "Khác"


def test_normalize_one_publication_minimal():
    entry = {"ten_cong_trinh": "Bài báo test", "nam_cong_bo": "2024"}
    result = _normalize_one_publication(entry)
    assert result is not None
    assert result["ten_cong_trinh"] == "Bài báo test"
    assert result["nam_cong_bo"] == "2024"
    assert result["dong_tac_gia"] is True
    assert result["phan_loai"] == "Khác"


def test_normalize_one_publication_empty_title():
    entry = {"nam_cong_bo": "2024"}
    assert _normalize_one_publication(entry) is None


# ============================================================
# finance_service.py
# ============================================================
def test_parse_currency():
    assert _parse_currency("1.000.000") == 1000000
    assert _parse_currency("1000000") == 1000000
    assert _parse_currency("") == 0
    assert _parse_currency(None) == 0
    assert _parse_currency("nan") == 0


def test_format_date():
    assert _format_date("2026-11-28") == "28/11/2026"
    assert _format_date("28/11/2026") == "28/11/2026"
    assert _format_date("") == ""
    assert _format_date(None) == ""


def test_normalize_person_name():
    assert _normalize_person_name("TS. Nguyễn Văn A, Viện B") == "nguyenvana"
    assert _normalize_person_name("PGS.TS. Trần Thị B") == "tranthib"
    assert _normalize_person_name("") == ""
