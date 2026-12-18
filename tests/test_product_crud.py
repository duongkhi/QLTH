# tests/test_product_crud.py
import copy
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest
import pytest

import ui.profile_ui as profile_ui


def _profile_data():
    return {
        "de_tai": [{"ten_de_tai": "De tai A", "ma_so": "DT1", "ghi_chu_phu": "giu"}],
        "bai_bao_cong_bo": [
            {"ten_cong_trinh": "Bai cu", "nam_cong_bo": "2020", "truong_phu": "giu"},
            {"ten_cong_trinh": "Bai moi", "nam_cong_bo": "2026", "vai_tro": "Đồng tác giả"},
        ],
        "van_bang_shtt": [{"ten_van_bang": "Sang che A", "tac_gia_chinh": "A"}],
        "san_pham_khoa_hoc": [{"ten_sach": "Sach A", "tac_gia": "A"}],
    }


def _ctx():
    return SimpleNamespace(own_profile="user1", username="user1", role="user")


def test_filtered_edit_uses_original_index_and_preserves_fields():
    data = _profile_data()
    refs = profile_ui._get_product_refs(data, "bai_bao")
    filtered = profile_ui._filter_product_refs(refs, "1 năm gần nhất", 2026)
    assert len(filtered) == 1
    assert filtered[0]["index"] == 1

    updated = profile_ui._update_product_in_data(
        data, filtered[0], {"ten_cong_trinh": "Bai da sua"}
    )
    assert updated["bai_bao_cong_bo"][0]["ten_cong_trinh"] == "Bai cu"
    assert updated["bai_bao_cong_bo"][1]["ten_cong_trinh"] == "Bai da sua"
    assert updated["bai_bao_cong_bo"][1]["nam_cong_bo"] == "2026"
    assert data["bai_bao_cong_bo"][1]["ten_cong_trinh"] == "Bai moi"


def test_update_preserves_unexposed_custom_fields_and_delete_isolated():
    data = _profile_data()
    ref = profile_ui._get_product_refs(data, "de_tai")[0]
    updated = profile_ui._update_product_in_data(data, ref, {"ten_de_tai": "De tai moi"})
    assert updated["de_tai"][0]["ghi_chu_phu"] == "giu"
    deleted = profile_ui._delete_product_in_data(updated, ref)
    assert deleted["de_tai"] == []
    assert len(deleted["bai_bao_cong_bo"]) == 2
    assert data["de_tai"][0]["ten_de_tai"] == "De tai A"


@pytest.mark.parametrize("product_type", ["de_tai", "bai_bao", "van_bang_shtt", "sach"])
def test_update_and_delete_work_for_every_product_group(product_type):
    data = _profile_data()
    ref = profile_ui._get_product_refs(data, product_type)[0]
    first_field = profile_ui.PRODUCT_FIELDS[product_type][0][0]
    updated = profile_ui._update_product_in_data(
        data, ref, {first_field: "Noi dung da sua"}
    )
    source_key = ref["source_key"]
    assert updated[source_key][ref["index"]][first_field] == "Noi dung da sua"

    deleted = profile_ui._delete_product_in_data(updated, ref)
    expected_length = len(data[source_key]) - 1
    assert len(deleted[source_key]) == expected_length
    assert len(data[source_key]) == expected_length + 1


def _make_app(database, save_result=True):
    saved = []

    def render(database, saved, save_result):
        import copy
        from types import SimpleNamespace
        import ui.profile_ui as profile_ui

        profile_ui.load_user_profile = lambda key: copy.deepcopy(database["data"])

        def fake_save(key, data):
            if save_result:
                database["data"] = copy.deepcopy(data)
                saved.append(copy.deepcopy(data))
            return save_result

        profile_ui.save_user_profile = fake_save
        profile_ui.write_system_log = lambda *args, **kwargs: None
        ctx = SimpleNamespace(own_profile="user1", username="user1", role="user")
        profile_ui._render_tab_products(ctx)

    return AppTest.from_function(
        render,
        kwargs={"database": database, "saved": saved, "save_result": save_result},
    ), saved


def _click_label(at, label):
    matches = [button for button in at.button if button.label == label]
    assert len(matches) == 1, f"Expected one button {label}, got {len(matches)}"
    matches[0].click().run()


def test_streamlit_buttons_edit_and_save_product():
    database = {"data": _profile_data()}
    at, saved = _make_app(database)
    at.run()
    assert not at.exception
    edit_buttons = [button for button in at.button if button.label == "✏️ Sửa"]
    delete_buttons = [button for button in at.button if button.label == "🗑️ Xóa"]
    assert len(edit_buttons) == 5
    assert len(delete_buttons) == 5

    at.button(key="edit_bai_bao_bai_bao_cong_bo_1").click().run()
    at.text_input(
        key="product_edit_bai_bao_bai_bao_cong_bo_1_ten_cong_trinh"
    ).set_value("Bai da sua tren web")
    at.text_input(
        key="product_edit_bai_bao_bai_bao_cong_bo_1_vai_tro"
    ).set_value("Tác giả đầu")
    _click_label(at, "💾 Lưu thay đổi")

    assert saved
    article = database["data"]["bai_bao_cong_bo"][1]
    assert article["ten_cong_trinh"] == "Bai da sua tren web"
    assert article["tac_gia_dau"] is True
    assert article["dong_tac_gia"] is False
    assert not at.exception


def test_streamlit_delete_confirmation_and_cancel():
    database = {"data": _profile_data()}
    at, saved = _make_app(database)
    at.run()
    at.button(key="delete_van_bang_shtt_van_bang_shtt_0").click().run()
    _click_label(at, "Hủy")
    assert len(database["data"]["van_bang_shtt"]) == 1
    assert not saved

    at.button(key="delete_van_bang_shtt_van_bang_shtt_0").click().run()
    _click_label(at, "🗑️ Xác nhận xóa")
    assert database["data"]["van_bang_shtt"] == []
    assert len(database["data"]["bai_bao_cong_bo"]) == 2
    assert len(saved) == 1
    assert not at.exception


def test_streamlit_save_failure_keeps_dialog_and_reports_error():
    database = {"data": _profile_data()}
    at, saved = _make_app(database, save_result=False)
    at.run()
    at.button(key="edit_sach_san_pham_khoa_hoc_0").click().run()
    _click_label(at, "💾 Lưu thay đổi")
    assert at.error
    assert "Không lưu được" in at.error[0].value
    assert database["data"]["san_pham_khoa_hoc"][0]["ten_sach"] == "Sach A"
    assert at.session_state["product_editing_ref"]["source_key"] == "san_pham_khoa_hoc"
    assert not saved


def test_streamlit_legacy_publication_fields_and_role_are_prefilled():
    database = {"data": {
        "cong_bo": [{
            "title": "Bai viet cu",
            "year": "2020",
            "tap_chi": "Tap chi cu",
            "tac_gia_dau": True,
        }],
    }}
    at, _ = _make_app(database)
    at.run()
    at.button(key="edit_bai_bao_cong_bo_0").click().run()
    assert at.text_input(
        key="product_edit_bai_bao_cong_bo_0_ten_cong_trinh"
    ).value == "Bai viet cu"
    assert at.text_input(
        key="product_edit_bai_bao_cong_bo_0_nam_cong_bo"
    ).value == "2020"
    assert at.text_input(
        key="product_edit_bai_bao_cong_bo_0_noi_cong_bo"
    ).value == "Tap chi cu"
    assert at.text_input(
        key="product_edit_bai_bao_cong_bo_0_vai_tro"
    ).value == "Tác giả đầu"
    assert not at.exception
