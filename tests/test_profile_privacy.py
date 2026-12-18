# tests/test_profile_privacy.py
"""Kiểm thử bộ lọc công khai, sản phẩm khoa học và điều kiện dùng AI."""

import inspect

import pytest

from chat_agent import _filter_public_only
import ui.profile_ui as profile_ui
from ui.profile_ui import (
    _dedupe_publications,
    _has_research_source_data,
    _is_public_field,
    _is_public_section,
)


def test_configured_empty_public_fields_hides_private_values():
    data = {
        "_public_fields": [],
        "email": "rieng-tu@example.invalid",
        "de_tai": [{"ten_de_tai": "Khong cong khai"}],
    }
    assert not _is_public_field(data, "email")
    assert not _is_public_field(data, "de_tai")
    assert _filter_public_only(data) == {}


def test_public_sections_follow_configuration_and_aliases():
    data = {"_public_fields": ["cong_bo"]}
    assert _is_public_section(data, "bai_bao_cong_bo", "cong_bo")
    assert not _is_public_field(data, "van_bang_shtt")


def test_default_public_fields_keep_backward_compatibility():
    assert _is_public_field({}, "de_tai")
    assert _is_public_field({}, "cong_bo")
    assert not _is_public_field({}, "van_bang_shtt")


def test_dedupe_publications_by_title_and_year():
    first = {"ten_cong_trinh": "Bai A", "nam_cong_bo": "2025", "doi": "1"}
    duplicate = {"ten_cong_trinh": "  Bai   A ", "nam_cong_bo": "2025", "doi": "2"}
    other_year = {"ten_cong_trinh": "Bai A", "nam_cong_bo": "2026"}
    result = _dedupe_publications([first, duplicate, other_year])
    assert result == [first, other_year]


@pytest.mark.parametrize(
    "source",
    [
        {"de_tai": [{"ten_de_tai": "De tai A"}]},
        {"bai_bao_cong_bo": [{"ten_cong_trinh": "Bai A"}]},
        {"van_bang_shtt": [{"ten_van_bang": "Sang che A"}]},
        {"san_pham_khoa_hoc": [{"ten_sach": "Sach A"}]},
    ],
)
def test_research_ai_enabled_for_each_source_group(source):
    assert _has_research_source_data(source)


def test_research_ai_disabled_for_empty_or_meaningless_sources():
    assert not _has_research_source_data({})
    assert not _has_research_source_data({
        "de_tai": [],
        "bai_bao_cong_bo": [{"ten_cong_trinh": ""}],
        "van_bang_shtt": [{"ten_van_bang": "Không"}],
        "san_pham_khoa_hoc": [{}, None],
    })


def test_research_generator_refuses_empty_sources_without_calling_ai(monkeypatch):
    monkeypatch.setattr(
        profile_ui, "call_model_json",
        lambda *args, **kwargs: pytest.fail("Không được gọi AI khi thiếu dữ liệu nguồn"),
    )
    assert profile_ui._generate_ai_research_summary("user1", {}) == ""


def test_research_generator_includes_shtt_source(monkeypatch):
    captured = {}
    monkeypatch.setattr(profile_ui, "get_client", lambda: {"api_key": "test"})
    monkeypatch.setattr(profile_ui, "save_user_profile", lambda key, data: True)

    def fake_ai(prompt, *args, **kwargs):
        captured["prompt"] = prompt
        return '{"huong_nghien_cuu":"Tom tat tu SHTT"}'

    monkeypatch.setattr(profile_ui, "call_model_json", fake_ai)
    data = {"van_bang_shtt": [{"ten_van_bang": "Sáng chế độc đáo", "nam": 2026}]}
    result = profile_ui._generate_ai_research_summary("user1", data)
    assert result == "Tom tat tu SHTT"
    assert "Sáng chế độc đáo" in captured["prompt"]
    assert data["huong_nghien_cuu"] == result


def test_ai_button_is_only_in_personal_editor_with_source_condition():
    public_source = inspect.getsource(profile_ui.render_public_profile)
    editor_source = inspect.getsource(profile_ui._render_tab_personal_info)
    assert "btn_ai_res_" not in public_source
    assert "_generate_ai_research_summary" not in public_source
    assert "btn_edit_ai_research_" in editor_source
    assert "disabled=not has_research_sources" in editor_source
