# tests/test_chat_permissions.py
"""Kiểm thử phân quyền dữ liệu trong chat, toàn bộ dịch vụ đều được giả lập."""

import json
from unittest.mock import patch

import chat_agent


def _ctx(role="user", tools=None, own_profile=None, username=""):
    return {
        "role": role,
        "own_profile": own_profile,
        "viewing_profile": None,
        "allowed_profiles": [own_profile] if own_profile else [],
        "can_finance": role in ("admin", "manager")
        or bool(set(tools or []).intersection({"workspace", "finance"})),
        "username": username,
        "user_record": {
            "role": role,
            "own_profile": own_profile,
            "allowed_tools": tools or [],
        },
    }


def test_guest_cannot_search_private_profile_field():
    with patch.object(chat_agent, "filter_profiles_in_db") as filter_mock:
        result, status = chat_agent._handle_retrieve(
            "search_profiles",
            {"field": "so_dien_thoai", "operator": "eq", "value": "0123"},
            _ctx(),
            ["VuDuong"],
        )
    assert status == "error"
    assert "chỉ được tìm hồ sơ theo họ tên" in result["error"]
    filter_mock.assert_not_called()


def test_guest_can_search_public_name_only():
    rows = [{"key": "VuDuong", "data": {"ho_va_ten": "Vu Duong"}}]
    with patch.object(chat_agent, "filter_profiles_in_db", return_value=rows):
        result, status = chat_agent._handle_retrieve(
            "search_profiles",
            {"field": "ho_va_ten", "operator": "eq", "value": "Vu Duong"},
            _ctx(),
            ["VuDuong"],
        )
    assert status == "search"
    assert result == [{
        "profile_key": "VuDuong",
        "ho_va_ten": "Vu Duong",
        "matched_value": "Vu Duong",
    }]


def test_unrelated_tool_does_not_enable_finance_detail():
    captured = {}

    def fake_generate(prompt, system=None):
        if "Phân loại ý định" in prompt:
            return "retrieve"
        return json.dumps({
            "action": "query_finance_data",
            "args": {"operator": "all", "action": "list"},
        })

    def capture_result(user_q, action, result, ctx_info, db_prompt, hist_text=""):
        captured["result"] = result
        captured["can_finance"] = ctx_info["can_finance"]
        return "Da kiem tra"

    with (
        patch.object(chat_agent, "get_ai_settings", return_value={"chat_system_prompt": ""}),
        patch.object(chat_agent, "get_all_existing_profiles", return_value=["VuDuong"]),
        patch.object(chat_agent, "_generate_with_retry", side_effect=fake_generate),
        patch.object(chat_agent, "load_finance_data", return_value=({}, {}, [])),
        patch.object(
            chat_agent,
            "query_finance_data_tool",
            return_value=[{"id": "P1", "name": "De tai", "pi": "A", "budget": 999}],
        ),
        patch.object(chat_agent, "_synthesize_retrieve_answer", side_effect=capture_result),
    ):
        chat_agent.chat_with_ai(
            "Xem tai chinh",
            ["VuDuong"],
            "VuDuong",
            {"role": "user", "own_profile": "VuDuong", "allowed_tools": ["journal_admin"]},
        )

    assert captured["can_finance"] is False
    assert "budget" not in str(captured["result"])


def test_knowledge_requires_specific_permission():
    with patch.object(chat_agent, "search_knowledge_base") as search_mock:
        result, status = chat_agent._handle_retrieve(
            "search_knowledge",
            {"query": "quy che"},
            _ctx(tools=["journal_admin"]),
            [],
        )
    assert status == "error"
    assert "không có quyền" in result["error"]
    search_mock.assert_not_called()


def test_pending_update_belongs_to_different_user_is_rejected():
    pending = {
        "username": "tai_khoan_truoc",
        "matched_key": "HoSoTruoc",
        "extracted": {"email": "khong-duoc-ghi@example.invalid"},
    }
    fake_state = {"_pending_profile_update": pending}
    with (
        patch.object(chat_agent.st, "session_state", fake_state),
        patch.object(chat_agent, "get_ai_settings", return_value={"chat_system_prompt": ""}),
        patch.object(chat_agent, "get_all_existing_profiles", return_value=["HoSoTruoc"]),
        patch.object(chat_agent, "merge_and_save") as merge_mock,
    ):
        _, _, _, status = chat_agent.chat_with_ai(
            "có",
            ["NguoiHienTai"],
            "NguoiHienTai",
            {"role": "user", "own_profile": "NguoiHienTai", "allowed_tools": []},
        )
    assert status == "no_permission"
    merge_mock.assert_not_called()
    assert "_pending_profile_update" not in fake_state


def test_admin_password_is_redacted_from_future_ai_history():
    captured = {}
    history = [{"role": "user", "content": "thêm user abc pass mat-khau-rat-bi-mat"}]

    def capture_chat(user_q, db_prompt, hist_text=""):
        captured["history"] = hist_text
        return "Xin chao"

    with (
        patch.object(chat_agent, "get_ai_settings", return_value={"chat_system_prompt": ""}),
        patch.object(chat_agent, "get_all_existing_profiles", return_value=[]),
        patch.object(chat_agent, "_generate_with_retry", return_value="chat"),
        patch.object(chat_agent, "_handle_chat", side_effect=capture_chat),
    ):
        chat_agent.chat_with_ai(
            "xin chào",
            [],
            "admin",
            {"role": "admin", "own_profile": None, "allowed_tools": []},
            chat_history=history,
        )
    assert "mat-khau-rat-bi-mat" not in captured["history"]
    assert "đã được ẩn" in captured["history"]
