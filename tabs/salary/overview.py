# Tab Tổng hợp lương tháng (trong trang Quản trị Lương)
import streamlit as st
import pandas as pd
import io
from openpyxl import load_workbook

from tabs.salary.utils import (
    _load_salary_data, _save_salary_data, _get_latest_change, _find_users_by_name,
    _render_salary_upload_section, load_user_profile, load_auth_config, save_auth_config,
    save_user_profile, DON_VI_CONG_TAC_VIEN, DON_VI_CONG_TAC_TONG, DON_VI_PHONG_DANH_SACH,
    _fmt_he_so, _fmt_tien,
    datetime,
)
from storage import load_json_from_db

import re as _re

from config import UserContext


# Helper dùng chung cho cả hai luồng Excel. Các hàm này phải ở phạm vi
# module vì được gọi bởi các hàm render bên dưới.
def _sheet_duoc_chon_new(ten_sheet: str) -> bool:
    t = (ten_sheet or "").strip().lower()
    if not t:
        return False
    return (
        "luong bc-kb" in t
        or "khac" in t
        or "vlqt" in t
        or "thuong xuyen" in t
        or "thường xuyên" in t
    )


def _lay_ngay_thang_tu_dong_ky_new(ws):
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None:
                continue
            match = _re.search(
                r"ngày\s*(\d{1,2})\s*tháng\s*(\d{1,2})\s*năm\s*(\d{4})",
                str(cell.value),
                _re.IGNORECASE,
            )
            if match:
                try:
                    return int(match.group(2)), int(match.group(3))
                except (TypeError, ValueError):
                    continue
    return None, None


def _co_gia_tri_new(value) -> bool:
    if value is None:
        return False
    text = str(value).strip()
    return bool(text and text != "-" and text.lower() != "nan" and not text.startswith("="))


def _chuoi_gia_tri_new(value) -> str:
    return str(value).strip() if _co_gia_tri_new(value) else ""


def _tim_key_boi_ten_email_new(data: dict, ten: str, email: str):
    if not ten and not email:
        return None
    match_by_name = []
    for key, rec in data.items():
        ho_ten = str(rec.get("ho_va_ten", "")).strip()
        if ten and ho_ten.casefold() == ten.strip().casefold():
            match_by_name.append((key, rec))
    if len(match_by_name) == 1:
        return match_by_name[0][0]
    if len(match_by_name) > 1 and email:
        for key, rec in match_by_name:
            if str(rec.get("email", "")).strip().casefold() == email.strip().casefold():
                return key
    if not match_by_name and email:
        for key, rec in data.items():
            if str(rec.get("email", "")).strip().casefold() == email.strip().casefold():
                return key
    return None


TRUONG_THUONG_MOI = [
    ("he_so_luong", "Hệ số lương"),
    ("tien_luong", "Tiền lương"),
    ("phu_cap", "Phụ cấp"),
    ("pc_ld", "Hệ số phụ cấp LD"),
    ("he_so_doc_hai", "Hệ số độc hại"),
]
TRUONG_DAC_BIET_MOI = [
    ("truy_linh", "Truy lĩnh"),
    ("truy_thu", "Truy thu"),
]


def _tim_cot_excel_new(ten_cot: str, cot_map: dict):
    """Trả về (tên cột thật, chỉ số cột) theo cùng quy tắc đọc dữ liệu."""
    target = (ten_cot or "").strip().lower()
    for header, column_index in cot_map.items():
        if target in header or header in target:
            return header, column_index
    return ten_cot, None


def _merge_salary_item_changes(original: dict, edited: dict) -> dict:
    """Giữ toàn bộ trường cũ, chỉ thay các trường có trong form chỉnh sửa."""
    result = dict(original)
    for key in (
        "nam", "thang", "ngay_hieu_luc", "quyet_dinh_so", "bac_luong",
        "he_so_luong", "luong_co_ban", "pc_ld", "tien_luong", "phu_cap",
        "tong_cong", "ghi_chu", "ly_do_bien_dong",
    ):
        if key in edited:
            result[key] = str(edited.get(key, "") or "")
    return result


def _apply_excel_changes(file_bytes: bytes, thay_doi: list):
    """Ghi thay đổi theo đúng (sheet, dòng, cột) đã lưu khi phân tích."""
    from openpyxl.styles import Font

    workbook = load_workbook(io.BytesIO(file_bytes))
    red_font = Font(color="FF0000", bold=True)
    applied = 0
    missed = 0
    for item in thay_doi:
        for change in item.get("changes", []):
            sheet_name = change.get("sheet_name")
            row_idx = change.get("row_idx")
            col_idx = change.get("excel_col_idx")
            if not sheet_name or not row_idx or not col_idx or sheet_name not in workbook.sheetnames:
                missed += 1
                continue
            cell = workbook[sheet_name].cell(row=int(row_idx), column=int(col_idx))
            cell.value = change.get("gia_tri_moi", "")
            cell.font = red_font
            applied += 1
    return workbook, applied, missed


def render_overview(ctx: UserContext):
    """Hiển thị tab Tổng hợp lương tháng."""
    st.markdown("### 📊 Tổng hợp lương tháng")
    st.caption("Danh sách tất cả cán bộ có hồ sơ lương. Bạn có thể sắp xếp bằng cách nhấn vào tiêu đề cột.")

    data = _load_salary_data()
    if not isinstance(data, dict):
        data = {}
    users_with_salary = {}
    for uid, rec in data.items():
        if not isinstance(rec, dict):
            continue
        users_with_salary[uid] = rec

    latest_map = {}
    for uid, rec in users_with_salary.items():
        latest_map[uid] = _get_latest_change(rec)

    # =========================================================
    # BẢNG TỔNG HỢP (giữ nguyên)
    # =========================================================
    users_with_salary_all = {}
    for uid, rec in data.items():
        if not isinstance(rec, dict):
            continue
        users_with_salary_all[uid] = rec

    if users_with_salary_all:
        latest_map_all = {}
        for uid, rec in users_with_salary_all.items():
            latest_map_all[uid] = _get_latest_change(rec)

        rows = []
        for uid, rec in users_with_salary_all.items():
            latest = latest_map_all.get(uid, {})
            tong_cong = latest.get("tong_cong", "")
            try:
                tong_cong_num = float(tong_cong) if tong_cong not in (None, "") else 0
            except Exception:
                tong_cong_num = 0
            rows.append({
                "Họ tên": rec.get("ho_va_ten", uid),
                "Đơn vị": rec.get("don_vi_cong_tac_phong") or "—",
                "Bậc lương": str(latest.get("bac_luong", "") or "—"),
                "Hệ số lương": _fmt_he_so(latest.get("he_so_luong", "")),
                "Hệ số độc hại theo vị trí": _fmt_he_so(latest.get("he_so_doc_hai_theo_vi_tri", "")),
                "Hệ số phụ cấp LD": _fmt_he_so(latest.get("pc_ld", "")),
                "Lý do thay đổi": str(latest.get("ly_do_bien_dong", "") or ""),
                "Lương thực nhận": _fmt_tien(tong_cong_num),
            })

        df = pd.DataFrame(rows)
        st.caption(f"Tổng số: {len(df)} cán bộ có hồ sơ lương. Nhấn vào tiêu đề cột để sắp xếp (A→Z hoặc thấp→cao).")
        st.dataframe(
            df,
            width='stretch',
            height=420,
            hide_index=True,
        )
    else:
        st.info("Chưa có hồ sơ lương nào trong hệ thống.")

    st.markdown("---")

    # =========================================================
    # TẠO HỒ SƠ LƯƠNG MỚI
    # =========================================================
    st.markdown("### ➕ Tạo hồ sơ lương mới")
    st.caption("Bắt buộc chọn username (từ danh sách user), điền fullname và email. Biến động để rỗng.")

    load_json_from_db.clear()
    cfg = load_auth_config() or {}
    all_users = list(cfg.get("users", {}).keys())

    create_cols = st.columns([2, 2, 2])
    with create_cols[0]:
        new_sal_username = st.selectbox(
            "Username (từ danh sách user):",
            options=all_users,
            key="new_sal_username",
        )
    with create_cols[1]:
        new_sal_fullname = st.text_input("Họ và tên (fullname):", key="new_sal_fullname")
    with create_cols[2]:
        new_sal_email = st.text_input("Email:", key="new_sal_email")

    if st.button("💾 Tạo hồ sơ lương", key="btn_create_salary_new", type="primary", width='stretch'):
        if not new_sal_username:
            st.error("❌ Chọn username.")
        elif new_sal_username in data:
            st.error(f"❌ Hồ sơ lương '{new_sal_username}' đã tồn tại.")
        elif not new_sal_fullname:
            st.error("❌ Nhập họ và tên.")
        else:
            new_entry = {
                "ho_va_ten": new_sal_fullname.strip(),
                "don_vi_cong_tac_phong": "",
                "don_vi_cong_tac_vien": "",
                "don_vi_cong_tac_tong": "",
                "email": new_sal_email.strip(),
                "cap_nhat_luc": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                "lich_su_bien_dong_luong": [],
            }
            data[new_sal_username] = new_entry
            if _save_salary_data(data):
                load_json_from_db.clear()
                if new_sal_username in cfg["users"]:
                    cfg["users"][new_sal_username]["salary_profile_id"] = new_sal_username
                    save_auth_config(cfg)
                st.success(f"✅ Đã tạo hồ sơ lương mới cho {new_sal_username}.")
                st.rerun()
            else:
                st.error("❌ Không tạo được hồ sơ lương.")

    # =========================================================
    # TÌM KIẾM CHI TIẾT CÁN BỘ
    # =========================================================
    st.markdown("---")
    st.markdown("### 🔍 Tra cứu & Quản lý chi tiết cán bộ")
    st.caption("Nhập họ tên cán bộ để xem chi tiết các lần biến động lương.")

    if "salary_th_search" not in st.session_state:
        st.session_state["salary_th_search"] = ""
    if "salary_th_search_input" not in st.session_state:
        st.session_state["salary_th_search_input"] = ""

    def _on_th_search_change():
        st.session_state["salary_th_search"] = st.session_state.get("salary_th_search_input", "")
        st.session_state["salary_th_view_uid"] = None
        st.session_state["salary_th_edit_uid"] = None
        st.session_state["salary_th_multi"] = None

    search_q = st.text_input(
        "🔍 Nhập họ tên cán bộ",
        placeholder="Nhập họ và tên cán bộ cần tra cứu...",
        key="salary_th_search_input",
        on_change=_on_th_search_change,
        label_visibility="collapsed",
    )

    search_lower = (st.session_state.get("salary_th_search", "") or "").strip().lower()

    view_uid = st.session_state.get("salary_th_view_uid")
    edit_uid = st.session_state.get("salary_th_edit_uid")
    multi_match = st.session_state.get("salary_th_multi")

    if search_q:
        matched = _find_users_by_name(search_q, users_with_salary)
        if not matched:
            st.warning(f"⚠️ Không tìm thấy cán bộ nào phù hợp với '{search_q}'")
        else:
            st.info(f"🔍 Tìm thấy **{len(matched)}** kết quả phù hợp với '{search_q}'")
            for uid, rec in matched:
                ten = rec.get("ho_va_ten", uid)
                dv = rec.get("don_vi_cong_tac_phong") or rec.get("don_vi_cong_tac") or "—"
                c1, c2 = st.columns([4, 1])
                with c1:
                    st.markdown(f"**{ten}** (@{uid}) — {dv}")
                with c2:
                    if st.button("Xem chi tiết", key=f"view_salary_{uid}", width='stretch'):
                        st.session_state["salary_th_view_uid"] = uid
                        st.session_state["salary_th_edit_uid"] = None
                        st.session_state["salary_th_multi"] = None
                        view_uid = uid

    # ---------- HIỂN THỊ CHI TIẾT CÁN BỘ ĐÃ TÌM ----------
    if view_uid and view_uid in users_with_salary:
        rec = users_with_salary[view_uid]
        ho_ten = rec.get("ho_va_ten", view_uid)
        lich_su = rec.get("lich_su_bien_dong_luong", [])
        if not isinstance(lich_su, list):
            lich_su = []

        st.markdown("---")
        st.markdown(f"### 👤 {ho_ten} (@{view_uid})")
        info_cols = st.columns(4)
        with info_cols[0]:
            st.markdown(f"**Đơn vị:** {rec.get('don_vi_cong_tac_phong') or '—'}")
        with info_cols[1]:
            st.markdown(f"**Email:** {rec.get('email') or '—'}")
        with info_cols[2]:
            st.markdown(f"**Cập nhật lần cuối:** {rec.get('cap_nhat_luc') or '—'}")
        with info_cols[3]:
            st.markdown(f"**Số lần biến động:** {len(lich_su)}")

        if st.button(
            "🗑️ Xóa toàn bộ hồ sơ lương của người này",
            key=f"btn_del_all_salary_{view_uid}",
            type="secondary",
            width='stretch',
        ):
            st.session_state["confirm_delete_salary_uid"] = view_uid
            st.session_state["confirm_delete_salary_name"] = ho_ten
            st.rerun()

        if st.session_state.get("confirm_delete_salary_uid") == view_uid:
            c_del1, c_del2 = st.columns([1, 1])
            with c_del1:
                if st.button("✅ Xác nhận xóa", key=f"btn_confirm_del_salary_{view_uid}", type="primary", width='stretch'):
                    del_uid = st.session_state["confirm_delete_salary_uid"]
                    if del_uid in data:
                        data.pop(del_uid, None)
                        if _save_salary_data(data):
                            load_json_from_db.clear()
                            st.session_state.pop("confirm_delete_salary_uid", None)
                            st.session_state.pop("confirm_delete_salary_name", None)
                            st.session_state.pop("salary_th_view_uid", None)
                            st.session_state.pop("salary_th_edit_uid", None)
                            st.success(f"✅ Đã xóa toàn bộ hồ sơ lương của {del_uid}.")
                            st.rerun()
                        else:
                            st.error("❌ Không xóa được dữ liệu.")
                    else:
                        st.error("❌ Không tìm thấy người này trong dữ liệu.")
            with c_del2:
                if st.button("❌ Hủy", key=f"btn_cancel_del_salary_{view_uid}", type="secondary", width='stretch'):
                    st.session_state.pop("confirm_delete_salary_uid", None)
                    st.session_state.pop("confirm_delete_salary_name", None)
                    st.rerun()

        # ---------- SỬA CHI TIẾT HỒ SƠ LƯƠNG ----------
        user_role = getattr(ctx, "role", None) or st.session_state.get("role", "")
        can_edit_salary_profile = user_role in ("admin", "ke_toan")

        if can_edit_salary_profile:
            cfg2 = load_auth_config() or {}
            all_users2 = list(cfg2.get("users", {}).keys())

            with st.expander(f"✏️ Sửa chi tiết hồ sơ lương của {ho_ten} (@{view_uid})", expanded=False):
                st.caption("Chọn username, hệ thống sẽ tự động lấy fullname và đơn vị công tác (phòng) từ hồ sơ cá nhân trên Supabase để đồng bộ vào salary. Viện và Tổng là hằng số chung cho toàn hệ thống.")

                e_cols = st.columns(2)
                with e_cols[0]:
                    default_idx = all_users2.index(view_uid) if view_uid in all_users2 else 0
                    new_username = st.selectbox(
                        "Username:",
                        options=all_users2,
                        index=default_idx,
                        key=f"edit_sal_username_{view_uid}",
                    )
                with e_cols[1]:
                    prof_preview = load_user_profile(new_username) or {}
                    preview_fullname = prof_preview.get("ho_va_ten", "") or ""
                    preview_dv_phong = prof_preview.get("don_vi_cong_tac_phong", "") or prof_preview.get("don_vi_cong_tac", "") or ""
                    st.text_input("Họ và tên (từ profile):", value=preview_fullname, key=f"edit_sal_fullname_preview_{view_uid}", disabled=True)
                    st.text_input("Đơn vị công tác phòng (từ profile):", value=preview_dv_phong, key=f"edit_sal_dv_preview_{view_uid}", disabled=True)

                cur_email = rec.get("email", "")
                cur_dv_phong = rec.get("don_vi_cong_tac_phong", "") or ""

                new_email = st.text_input("Email:", value=cur_email, key=f"edit_sal_email_{view_uid}")
                new_dv_phong = st.selectbox(
                    "Đơn vị công tác (phòng):",
                    options=DON_VI_PHONG_DANH_SACH,
                    index=(DON_VI_PHONG_DANH_SACH.index(cur_dv_phong) if cur_dv_phong in DON_VI_PHONG_DANH_SACH else 0),
                    key=f"edit_sal_dv_phong_{view_uid}",
                )

                if st.button("💾 Lưu chi tiết", key=f"btn_save_sal_detail_{view_uid}", type="primary", width='stretch'):
                    if new_username != view_uid and new_username in data:
                        st.error(f"❌ Username '{new_username}' đã có hồ sơ lương.")
                        st.stop()

                    prof = load_user_profile(new_username) or {}
                    synced_fullname = prof.get("ho_va_ten", "") or ""
                    synced_dv_phong = prof.get("don_vi_cong_tac_phong", "") or prof.get("don_vi_cong_tac", "") or ""

                    if new_dv_phong:
                        synced_dv_phong = new_dv_phong

                    if view_uid in data:
                        entry = data.pop(view_uid)
                        entry["ho_va_ten"] = synced_fullname
                        entry["don_vi_cong_tac_phong"] = synced_dv_phong.strip()
                        entry["don_vi_cong_tac_vien"] = DON_VI_CONG_TAC_VIEN
                        entry["don_vi_cong_tac_tong"] = DON_VI_CONG_TAC_TONG
                        entry["email"] = new_email.strip()
                        entry["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                        data[new_username] = entry
                        if _save_salary_data(data):
                            load_json_from_db.clear()
                        else:
                            st.error("❌ Không lưu được hồ sơ lương.")
                            st.stop()
                    else:
                        st.error("❌ Không tìm thấy hồ sơ này.")
                        st.stop()

                    for uname, urec in cfg2.get("users", {}).items():
                        if urec.get("salary_profile_id") == view_uid:
                            urec["salary_profile_id"] = new_username
                    save_auth_config(cfg2)

                    if new_username in cfg2["users"]:
                        prof_update = load_user_profile(new_username) or {}
                        prof_update["ho_va_ten"] = synced_fullname
                        prof_update["don_vi_cong_tac_phong"] = synced_dv_phong.strip()
                        save_user_profile(new_username, prof_update)

                    st.success(f"✅ Đã cập nhật chi tiết hồ sơ lương: {new_username}.")
                    st.session_state["salary_th_view_uid"] = new_username
                    st.rerun()

        # ---------- DANH SÁCH CÁC LẦN BIẾN ĐỘNG ----------
        st.markdown("#### 📜 Lịch sử biến động lương")
        editing = False
        if not lich_su:
            st.info("Chưa có lần biến động lương nào.")
        else:
            lich_su_sorted = sorted(
                lich_su,
                key=lambda b: (int(b.get("nam", 0) or 0), int(b.get("thang", 0) or 0)),
                reverse=False,
            )
            for idx, item in enumerate(lich_su_sorted):
                if not isinstance(item, dict):
                    continue
                fields = {
                    "Năm": item.get("nam", ""),
                    "Tháng": item.get("thang", ""),
                    "Ngày hiệu lực": item.get("ngay_hieu_luc", ""),
                    "Số quyết định": item.get("quyet_dinh_so", ""),
                    "Bậc lương": str(item.get("bac_luong", "") or ""),
                    "Hệ số lương": _fmt_he_so(item.get("he_so_luong", "")),
                    "Lương cơ bản": _fmt_tien(item.get("luong_co_ban", "")),
                    "Hệ số phụ cấp LD": _fmt_he_so(item.get("pc_ld", "")),
                    "Tiền lương": _fmt_tien(item.get("tien_luong", "")),
                    "Phụ cấp": _fmt_tien(item.get("phu_cap", "")),
                    "Tổng công": _fmt_tien(item.get("tong_cong", "")),
                    "Ghi chú": item.get("ghi_chu", ""),
                    "Lý do biến động": item.get("ly_do_bien_dong", ""),
                }
                non_empty = {
                    k: v for k, v in fields.items()
                    if str(v or "").strip() not in ("", "—", "0 đ")
                }

                with st.expander(
                    f"🔹 Lần #{idx + 1} - {item.get('nam', '')}/{item.get('thang', '')} - "
                    f"{item.get('ly_do_bien_dong') or 'Biến động lương'}",
                    expanded=False,
                ):
                    items_list = list(non_empty.items())
                    half = (len(items_list) + 1) // 2
                    col_a, col_b = st.columns(2)
                    with col_a:
                        for k, v in items_list[:half]:
                            st.markdown(f"**{k}:** {v}")
                    with col_b:
                        for k, v in items_list[half:]:
                            st.markdown(f"**{k}:** {v}")

                    st.markdown("---")
                    s_cols = st.columns([1, 1, 1])
                    tmp_key = f"salary_th_item_edit_{view_uid}_{idx}"
                    if tmp_key not in st.session_state:
                        st.session_state[tmp_key] = dict(item)

                    with s_cols[0]:
                        if st.button("💾 Lưu", key=f"salary_th_save_item_{view_uid}_{idx}", type="primary", width='stretch'):
                            tmp = st.session_state[tmp_key]
                            moi = _merge_salary_item_changes(item, tmp)
                            replaced = False
                            for i_orig, orig in enumerate(rec["lich_su_bien_dong_luong"]):
                                if (str(orig.get("nam", "")) == str(item.get("nam", "")) and
                                    str(orig.get("thang", "")) == str(item.get("thang", "")) and
                                    str(orig.get("ly_do_bien_dong", "")) == str(item.get("ly_do_bien_dong", ""))):
                                    rec["lich_su_bien_dong_luong"][i_orig] = moi
                                    replaced = True
                                    break
                            if not replaced:
                                rec["lich_su_bien_dong_luong"].append(moi)
                            rec["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                            data[view_uid] = rec
                            if _save_salary_data(data):
                                st.success("✅ Đã lưu biến động lương.")
                                st.session_state.pop(tmp_key, None)
                                st.session_state.pop(f"{tmp_key}_editing", None)
                                st.rerun()
                            else:
                                st.error("❌ Không lưu được dữ liệu.")
                    with s_cols[1]:
                        if st.button("🗑️ Xóa", key=f"salary_th_del_item_{view_uid}_{idx}", type="secondary", width='stretch'):
                            new_list = [
                                o for o in rec["lich_su_bien_dong_luong"]
                                if not (
                                    str(o.get("nam", "")) == str(item.get("nam", "")) and
                                    str(o.get("thang", "")) == str(item.get("thang", "")) and
                                    str(o.get("ly_do_bien_dong", "")) == str(item.get("ly_do_bien_dong", ""))
                                )
                            ]
                            rec["lich_su_bien_dong_luong"] = new_list
                            rec["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                            data[view_uid] = rec
                            if _save_salary_data(data):
                                st.success("✅ Đã xóa biến động lương.")
                                st.session_state.pop(tmp_key, None)
                                st.rerun()
                            else:
                                st.error("❌ Không xóa được dữ liệu.")
                    with s_cols[2]:
                        if st.button("✏️ Sửa", key=f"salary_th_edit_item_{view_uid}_{idx}", width='stretch'):
                            st.session_state[tmp_key] = dict(item)
                            st.session_state[f"{tmp_key}_editing"] = True
                            st.rerun()

                    editing = st.session_state.get(f"{tmp_key}_editing", False)
                    tmp = st.session_state.get(tmp_key, dict(item))
                    if editing:
                        st.markdown("**Chỉnh sửa các trường (để trống nếu không cần):**")
                        e_cols = st.columns(2)
                        edit_keys = [
                            ("nam", "Năm"), ("thang", "Tháng"), ("ngay_hieu_luc", "Ngày hiệu lực"),
                            ("quyet_dinh_so", "Số quyết định"), ("bac_luong", "Bậc lương"),
                            ("he_so_luong", "Hệ số lương"), ("luong_co_ban", "Lương cơ bản"),
                            ("pc_ld", "Hệ số phụ cấp LD"), ("tien_luong", "Tiền lương"),
                            ("phu_cap", "Phụ cấp"), ("tong_cong", "Tổng công"),
                            ("ghi_chu", "Ghi chú"), ("ly_do_bien_dong", "Lý do biến động"),
                        ]
                        for k, label in edit_keys:
                            with e_cols[edit_keys.index((k, label)) % 2]:
                                tmp[k] = st.text_input(
                                    label,
                                    value=str(tmp.get(k, "") or ""),
                                    key=f"salary_th_item_field_{view_uid}_{idx}_{k}",
                                )

            if editing:
                h_cols = st.columns([1, 1])
                with h_cols[0]:
                    if st.button("❌ Hủy sửa", key=f"salary_th_cancel_edit_{view_uid}_{idx}", type="secondary", width='stretch'):
                        st.session_state.pop(tmp_key, None)
                        st.session_state.pop(f"{tmp_key}_editing", None)
                        st.rerun()

        # ---------- TẠO MỚI BIẾN ĐỘNG ----------
        st.markdown("---")
        st.markdown("#### ➕ Tạo biến động lương mới")
        new_key = f"salary_th_new_{view_uid}"
        if new_key not in st.session_state:
            st.session_state[new_key] = {}

        st.markdown("**📎 Minh chứng (tùy chọn):**")
        extracted_new = _render_salary_upload_section(
            ctx=ctx,
            target_uid=view_uid,
            key_prefix=f"salary_th_new_upload_{view_uid}",
            stage_key=f"salary_th_new_upload_stage_{view_uid}",
        )

        # ---------- FORM NHẬP TAY TẠO BIẾN ĐỘNG MỚI ----------
        st.markdown("**📝 Nhập thủ công (hoặc chỉnh sửa sau khi phân tích):**")
        pending_key = f"salary_th_new_pending_{view_uid}"

        # Lấy giá trị từ lần biến động trước (để điền vào các trường trống)
        lich_su_prev = rec.get("lich_su_bien_dong_luong", [])
        prev_values = {}
        if lich_su_prev:
            latest = None
            for item in lich_su_prev:
                try:
                    item_key = (int(item.get("nam", 0) or 0), int(item.get("thang", 0) or 0))
                except Exception:
                    continue
                if latest is None or item_key > latest[0]:
                    latest = (item_key, item)
            if latest:
                prev_values = latest[1]

        # Trường chuẩn hóa cần nhập
        field_defs = [
            ("nam", "Năm", "nam"),
            ("thang", "Tháng", "thang"),
            ("ngay_hieu_luc", "Ngày hiệu lực (dd/mm/yyyy)", "ngay_hieu_luc"),
            ("quyet_dinh_so", "Số quyết định", "quyet_dinh_so"),
            ("bac_luong", "Bậc lương", "bac_luong"),
            ("he_so_luong", "Hệ số lương", "he_so_luong"),
            ("luong_co_ban", "Lương cơ bản", "luong_co_ban"),
            ("pc_ld", "Hệ số phụ cấp LD", "pc_ld"),
            ("tien_luong", "Tiền lương", "tien_luong"),
            ("phu_cap", "Phụ cấp", "phu_cap"),
            ("tong_cong", "Tổng công", "tong_cong"),
            ("ghi_chu", "Ghi chú", "ghi_chu"),
            ("ly_do_bien_dong", "Lý do biến động (bắt buộc)", "ly_do_bien_dong"),
            ("he_so_doc_hai", "Hệ số độc hại theo lương", "he_so_doc_hai"),
            ("he_so_doc_hai_tien", "Hệ số độc hại bằng tiền", "he_so_doc_hai_tien"),
            ("truy_linh", "Tự lĩnh", "truy_linh"),
            ("ghi_chu_truy_linh", "Ghi chú tự lĩnh", "ghi_chu_truy_linh"),
        ]

        # Lấy giá trị từ extracted_new (Gemini) nếu có, ngược lại từ prev_values
        def _get_default(field_name):
            if extracted_new and extracted_new.get(field_name, ""):
                return str(extracted_new.get(field_name, "") or "")
            if prev_values.get(field_name, ""):
                return str(prev_values.get(field_name, "") or "")
            return ""

        # Hiển thị form nhập tay
        input_values = {}
        col1, col2 = st.columns(2)
        for i, (field_name, label, _) in enumerate(field_defs):
            col = col1 if i % 2 == 0 else col2
            with col:
                input_values[field_name] = st.text_input(
                    label,
                    value=_get_default(field_name),
                    key=f"salary_th_new_input_{view_uid}_{field_name}",
                )

        if st.button("💾 Tạo biến động mới", key=f"salary_th_new_create_{view_uid}", type="primary", width="stretch"):
            if not input_values.get("ly_do_bien_dong"):
                st.error("❌ Vui lòng nhập lý do biến động.")
            else:
                moi = {k: str(v or "") for k, v in input_values.items()}
                moi["da_truy_linh"] = True

                # Tách nam/thang từ ngay_hieu_luc nếu có
                ngay_hl = moi.get("ngay_hieu_luc", "") or ""
                try:
                    parts = [p for p in ngay_hl.replace("/", "-").split("-") if p.isdigit()]
                    if len(parts) >= 3:
                        moi["thang"] = int(parts[1])
                        moi["nam"] = int(parts[2])
                    elif len(parts) == 2:
                        moi["thang"] = int(parts[0])
                        moi["nam"] = int(parts[1])
                    else:
                        raise ValueError
                except Exception:
                    try:
                        moi["nam"] = int(moi.get("nam") or 0) or datetime.now().year
                    except Exception:
                        moi["nam"] = datetime.now().year
                    try:
                        moi["thang"] = int(moi.get("thang") or 0) or datetime.now().month
                    except Exception:
                        moi["thang"] = datetime.now().month

                rec["lich_su_bien_dong_luong"].append(moi)
                rec["lich_su_bien_dong_luong"] = sorted(
                    rec["lich_su_bien_dong_luong"],
                    key=lambda b: (int(b.get("nam", 0) or 0), int(b.get("thang", 0) or 0)),
                )
                rec["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                data[view_uid] = rec
                if _save_salary_data(data):
                    st.success("✅ Đã tạo biến động lương mới.")
                    st.session_state[new_key] = {}
                    st.session_state.pop(f"salary_th_new_upload_stage_{view_uid}", None)
                    st.session_state.pop(f"salary_th_new_upload_{view_uid}_bytes", None)
                    st.session_state.pop(f"salary_th_new_upload_{view_uid}_name", None)
                    st.session_state.pop(f"salary_th_new_upload_{view_uid}_extracted", None)
                    st.rerun()
                else:
                    st.error("❌ Không lưu được dữ liệu.")



    # Gọi các hàm hiển thị bảng lương tháng mới và nạp từ Excel
    _render_create_new_table(ctx, data)
    _render_nap_bang_luong_thang(ctx, data)

    def _sheet_duoc_chon_new(ten_sheet: str) -> bool:
        """Chỉ chọn sheet có tên chứa: luong bc-kb, khac, vlqt, thuong xuyen."""
        t = (ten_sheet or "").strip().lower()
        if not t:
            return False
        return ("luong bc-kb" in t) or ("khac" in t) or ("vlqt" in t) or ("thuong xuyen" in t) or ("thường xuyên" in t)

    def _lay_ngay_thang_tu_dong_ky_new(ws):
        """Tìm ngày tháng từ dòng ký ở dưới sheet."""
        import re as _re
        for row in ws.iter_rows():
            for cell in row:
                if cell.value is None:
                    continue
                s = str(cell.value)
                m = _re.search(r"ngày\s*(\d{1,2})\s*tháng\s*(\d{1,2})\s*năm\s*(\d{4})", s, _re.IGNORECASE)
                if m:
                    try:
                        return int(m.group(2)), int(m.group(3))
                    except Exception:
                        continue
        return None, None

    def _tim_key_boi_ten_email_new(data: dict, ten: str, email: str):
        """Trả về key tìm được hoặc None. Tìm theo tên, trùng tên thì so email."""
        if not ten and not email:
            return None
        match_by_name = []
        for k, v in data.items():
            hv = str(v.get("ho_va_ten", "")).strip()
            em = str(v.get("email", "")).strip()
            if ten and hv.lower() == ten.lower():
                match_by_name.append((k, v))
        if len(match_by_name) == 1:
            return match_by_name[0][0]
        if len(match_by_name) > 1 and email:
            for k, v in match_by_name:
                if str(v.get("email", "")).strip() == email:
                    return k
        if len(match_by_name) == 0 and email:
            for k, v in data.items():
                if str(v.get("email", "")).strip() == email:
                    return k
        return None

    def _bien_dong_gan_nhat_new(lich_su, key_moi: str):
        """Lấy biến động gần nhất <= key_moi (YYYY-MM). Trả về dict hoặc None."""
        truoc = None
        for o in lich_su:
            try:
                o_key = f"{int(o.get('nam', 0)):04d}-{int(o.get('thang', 0)):02d}"
            except Exception:
                continue
            if o_key <= key_moi:
                if truoc is None or o_key > f"{int(truoc.get('nam', 0)):04d}-{int(truoc.get('thang', 0)):02d}":
                    truoc = o
        return truoc

    def _co_gia_tri_new(v) -> bool:
        if v is None:
            return False
        s = str(v).strip()
        if s == "" or s == "-" or s.lower() == "nan":
            return False
        if s.startswith("="):
            return False
        return True

    def _chuoi_gia_tri_new(v) -> str:
        if not _co_gia_tri_new(v):
            return ""
        return str(v).strip()

    def _chuoi_so_new(v) -> float | None:
        if v is None:
            return None
        s = str(v).strip()
        if s == "" or s == "-" or s.lower() == "nan":
            return None
        try:
            return float(s)
        except Exception:
            return None

    TRUONG_THUONG_MOI = [
        ("he_so_luong", "Hệ số lương"),
        ("tien_luong", "Tiền lương"),
        ("phu_cap", "Phụ cấp"),
        ("pc_ld", "Hệ số phụ cấp LD"),
        ("he_so_doc_hai", "Hệ số độc hại"),
    ]
    TRUONG_DAC_BIET_MOI = [
        ("truy_linh", "Truy lĩnh"),
        ("truy_thu", "Truy thu"),
    ]

    def _map_ten_sheet_sang_ten_cot_new(ten_sheet: str):
        t = (ten_sheet or "").strip().lower()
        mapping = {}
        if "luong bc-kb" in t:
            mapping = {"hệ số lương": "he_so_luong", "tiền lương": "tien_luong", "phụ cấp": "phu_cap", "hệ số phụ cấp ld": "pc_ld", "hệ số độc hại": "he_so_doc_hai", "truy lĩnh": "truy_linh", "truy thu": "truy_thu"}
        elif "khac" in t:
            mapping = {"hệ số": "he_so_luong", "tiền lương": "tien_luong", "phụ cấp": "phu_cap", "hệ số phụ cấp ld": "pc_ld", "hệ số độc hại": "he_so_doc_hai", "truy lĩnh": "truy_linh", "truy thu": "truy_thu"}
        elif "vlqt" in t:
            mapping = {"hệ số": "he_so_luong", "tiền lương": "tien_luong", "phụ cấp": "phu_cap", "hệ số phụ cấp ld": "pc_ld", "hệ số độc hại": "he_so_doc_hai", "truy lĩnh": "truy_linh", "truy thu": "truy_thu"}
        elif "thuong xuyen" in t or "thường xuyên" in t:
            mapping = {"hệ số lương": "he_so_luong", "tiền lương": "tien_luong", "phụ cấp": "phu_cap", "hệ số phụ cấp ld": "pc_ld", "hệ số độc hại": "he_so_doc_hai", "truy lĩnh": "truy_linh", "truy thu": "truy_thu"}
        return mapping

# =========================================================
# TẠO BẢNG LƯƠNG THÁNG MỚI (TỪ THÁNG TRƯỚC)
# =========================================================
def _render_create_new_table(ctx: UserContext, data: dict):
    st.markdown("### 📅 Tạo bảng lương tháng mới (từ tháng trước)")
    st.caption("Tải file bảng lương tháng trước, hệ thống sẽ so sánh với dữ liệu lương đang lưu trên Supabase và tạo bảng tháng mới.")

    up_cols2 = st.columns([2, 1, 1])
    with up_cols2[0]:
        up_file_new = st.file_uploader("Tải file bảng lương tháng trước (.xlsx)", type=["xlsx"], key="salary_new_upload_prev")
    with up_cols2[1]:
        new_thang = st.selectbox("Tháng mới", options=list(range(1, 13)), index=datetime.now().month - 1, key="salary_new_thang")
    with up_cols2[2]:
        new_nam = st.selectbox("Năm mới", options=[datetime.now().year, datetime.now().year + 1], index=0, key="salary_new_nam")

    if up_file_new is not None:
        try:
            wb_new = load_workbook(io.BytesIO(up_file_new.getvalue()), data_only=False)
            sheet_names_new = [s for s in wb_new.sheetnames if _sheet_duoc_chon_new(s)]
            st.info(f"File có {len(wb_new.sheetnames)} sheet, trong đó {len(sheet_names_new)} sheet được chọn để so sánh (luong BC-KB / Khac / VLQT / Thường xuyên).")
        except Exception as e:
            st.error(f"❌ Không đọc được file Excel: {e}")
            wb_new = None
            sheet_names_new = []

        if wb_new and sheet_names_new and st.button("🔍 So sánh & tạo bảng mới", key="btn_new_so_sanh", type="primary", width='stretch'):
            load_json_from_db.clear()
            data = _load_salary_data()
            if not isinstance(data, dict):
                data = {}

            target_key = (int(new_nam), int(new_thang))
            latest_map = {}
            for key, rec in data.items():
                if not isinstance(rec, dict):
                    continue
                lich_su = rec.get("lich_su_bien_dong_luong", [])
                if not isinstance(lich_su, list) or not lich_su:
                    continue
                lich_su_sorted = sorted(lich_su, key=lambda b: (int(b.get("nam", 0) or 0), int(b.get("thang", 0) or 0)))
                latest = None
                for item in lich_su_sorted:
                    try:
                        item_key = (int(item.get("nam", 0) or 0), int(item.get("thang", 0) or 0))
                    except Exception:
                        continue
                    if item_key < target_key:
                        latest = item
                    else:
                        break
                if latest is not None:
                    latest_map[key] = {
                        "ho_va_ten": rec.get("ho_va_ten", key),
                        "email": rec.get("email", ""),
                        "he_so_luong": latest.get("he_so_luong", ""),
                        "tien_luong": latest.get("tien_luong", ""),
                        "phu_cap": latest.get("phu_cap", ""),
                        "pc_ld": latest.get("pc_ld", ""),
                        "tong_cong": latest.get("tong_cong", ""),
                        "luong_co_ban": latest.get("luong_co_ban", ""),
                        "bac_luong": latest.get("bac_luong", ""),
                        "ngay_hieu_luc": latest.get("ngay_hieu_luc", ""),
                        "quyet_dinh_so": latest.get("quyet_dinh_so", ""),
                    }

            thay_doi_new = []
            khong_tim_thay_new = []

            for s in sheet_names_new:
                try:
                    ws = wb_new[s]
                except Exception:
                    continue

                ng_thang, ng_nam = _lay_ngay_thang_tu_dong_ky_new(ws)
                if ng_thang and ng_nam:
                    thang_dung = ng_thang
                    nam_dung = ng_nam
                else:
                    thang_dung = int(new_thang)
                    nam_dung = int(new_nam)
                st.session_state["salary_new_thang"] = thang_dung
                st.session_state["salary_new_nam"] = nam_dung

                cot_map = {}
                header_row = None
                for idx in range(1, min(8, ws.max_row + 1)):
                    row_vals = []
                    for cell in ws[idx]:
                        row_vals.append(str(cell.value).strip().lower() if cell.value else "")
                    if any("họ và tên" in c or "họ tên" in c for c in row_vals):
                        header_row = idx
                        break

                if header_row is not None:
                    for j, cell in enumerate(ws[header_row], start=1):
                        if cell.value:
                            cc = str(cell.value).strip().lower()
                            cot_map[cc] = j

                def lay_gia_tri_new(ten_cot: str, r: int) -> str:
                    target = ten_cot.strip().lower()
                    for cc, j in cot_map.items():
                        if target in cc or cc in target:
                            try:
                                cell = ws.cell(row=r, column=j)
                                return _chuoi_gia_tri_new(cell.value)
                            except Exception:
                                return ""
                    return ""

                start_row = (header_row + 1) if header_row is not None else 1
                for r in range(start_row, ws.max_row + 1):
                    ten = lay_gia_tri_new("họ và tên", r) or lay_gia_tri_new("họ tên", r)
                    email = lay_gia_tri_new("email", r)

                    if not ten and not email:
                        continue

                    if "TỔNG CỘNG" in ten.upper():
                        break

                    found_key = _tim_key_boi_ten_email_new(data, ten, email)
                    if not found_key:
                        khong_tim_thay_new.append(f"{ten or email} (sheet {s})")
                        continue

                    entry = latest_map.get(found_key)
                    if entry is None:
                        khong_tim_thay_new.append(f"{ten} (chưa có biến động lương)")
                        continue

                    gia_tri_moi = {}
                    for truong, ten_cot in TRUONG_THUONG_MOI + TRUONG_DAC_BIET_MOI:
                        val = lay_gia_tri_new(ten_cot, r)
                        if val:
                            gia_tri_moi[truong] = val

                    row_changes = []
                    for db_name in TRUONG_THUONG_MOI + TRUONG_DAC_BIET_MOI:
                        field_name, field_label = db_name
                        val_excel = gia_tri_moi.get(field_name, "")
                        val_db = str(entry.get(field_name, "") or "").strip()
                        if str(val_excel).strip() != val_db:
                            excel_header, excel_col_idx = _tim_cot_excel_new(field_label, cot_map)
                            row_changes.append({
                                "truong": field_name,
                                "ten_cot": excel_header or field_label,
                                "excel_col_idx": excel_col_idx,
                                "row_idx": r,
                                "sheet_name": s,
                                "gia_tri_cu": str(val_excel).strip(),
                                "gia_tri_moi": val_db,
                            })

                    if row_changes:
                        thay_doi_new.append({
                            "key": found_key,
                            "hoten": ten,
                            "email": email,
                            "changes": row_changes,
                        })

            st.session_state["salary_new_thay_doi"] = thay_doi_new
            st.session_state["salary_new_khong_tim_thay"] = khong_tim_thay_new
            st.session_state["salary_new_file_bytes"] = up_file_new.getvalue()
            st.session_state["salary_new_file_name"] = up_file_new.name

    thay_doi_new = st.session_state.get("salary_new_thay_doi", [])
    khong_tim_thay_new = st.session_state.get("salary_new_khong_tim_thay", [])

    if thay_doi_new or khong_tim_thay_new:
        st.markdown("#### 📋 Tổng hợp thay đổi (chỉ hiển thị dòng có thay đổi)")
        c1, c2 = st.columns(2)
        c1.metric("Có thay đổi", len(thay_doi_new))
        c2.metric("Không tìm thấy", len(khong_tim_thay_new))

        if thay_doi_new:
            rows_new = []
            for i, t in enumerate(thay_doi_new):
                for ch in t["changes"]:
                    rows_new.append({
                        "STT": i + 1,
                        "Họ tên": t["hoten"],
                        "Email": t["email"],
                        "Trường": ch["ten_cot"],
                        "Giá trị cũ": ch["gia_tri_cu"],
                        "Giá trị mới": ch["gia_tri_moi"],
                    })
            df_new = pd.DataFrame(rows_new)
            st.dataframe(df_new, width='stretch', hide_index=True)

        if khong_tim_thay_new:
            st.warning(f"⚠️ Không tìm thấy hồ sơ lương cho: {', '.join(khong_tim_thay_new[:10])}{'...' if len(khong_tim_thay_new) > 10 else ''}")

        if thay_doi_new:
            if st.button("⬇️ Tải file Excel mới (ô thay đổi màu đỏ)", key="btn_new_tai_file", type="primary", width='stretch'):
                from io import BytesIO

                file_bytes = st.session_state.get("salary_new_file_bytes")
                file_name = st.session_state.get("salary_new_file_name", "bang_luong.xlsx")
                if not file_bytes:
                    st.error("Không tìm thấy nội dung file Excel gốc để tạo bản mới.")
                    return
                wb, applied_count, missed_count = _apply_excel_changes(
                    file_bytes, thay_doi_new
                )
                if missed_count:
                    st.warning(f"⚠️ Có {missed_count} thay đổi không xác định được ô Excel nên chưa được ghi.")

                bio = BytesIO()
                wb.save(bio)
                bio.seek(0)

                st.download_button(
                    label="⬇️ Tải file Excel bảng lương tháng mới",
                    data=bio.getvalue(),
                    file_name=f"bang_luong_{int(st.session_state.get('salary_new_thang', new_thang)):02d}_{st.session_state.get('salary_new_nam', new_nam)}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml",
                    key="btn_new_download",
                )

# =========================================================
# NẠP BẢNG LƯƠNG THÁNG TỪ EXCEL (đặt cuối vì ít dùng)
# =========================================================
def _render_nap_bang_luong_thang(ctx: UserContext, data: dict):
    st.markdown("---")
    st.markdown("### 📥 Nạp bảng lương tháng từ Excel")
    st.caption("Chỉ nạp các sheet: 'luong BC-KB', 'Khac', 'VLQT', 'Thường xuyên'. Bỏ qua M20, truy lĩnh, truy thu. Chỉ so sánh các cell có giá trị thực (không so cột công thức như Tổng cộng). Ngày tháng lấy từ dòng ký dưới sheet. Tổng hợp thay đổi trước khi lưu.")

    up_cols = st.columns([2, 1, 1])
    with up_cols[0]:
        up_file = st.file_uploader("Chọn file Excel (.xlsx)", type=["xlsx"], key="salary_month_upload")
    with up_cols[1]:
        up_thang = st.selectbox("Tháng", options=list(range(1, 13)), index=datetime.now().month - 1, key="salary_month_thang")
    with up_cols[2]:
        up_nam = st.selectbox("Năm", options=[datetime.now().year, datetime.now().year + 1], index=0, key="salary_month_nam")

    if up_file is not None:
        try:
            wb = load_workbook(io.BytesIO(up_file.getvalue()), data_only=False)
            sheet_names = [s for s in wb.sheetnames if _sheet_duoc_chon_new(s)]
            st.info(f"File có {len(wb.sheetnames)} sheet, trong đó {len(sheet_names)} sheet được chọn.")
        except Exception as e:
            st.error(f"❌ Không đọc được file Excel: {e}")
            wb = None
            sheet_names = []

        if wb and sheet_names and st.button("🔍 So sánh & nạp bảng lương", key="btn_nap_so_sanh", type="primary", width='stretch'):
            load_json_from_db.clear()
            data = _load_salary_data()
            if not isinstance(data, dict):
                data = {}

            target_key = (int(up_nam), int(up_thang))
            latest_map = {}
            for key, rec in data.items():
                if not isinstance(rec, dict):
                    continue
                lich_su = rec.get("lich_su_bien_dong_luong", [])
                if not isinstance(lich_su, list) or not lich_su:
                    continue
                lich_su_sorted = sorted(lich_su, key=lambda b: (int(b.get("nam", 0) or 0), int(b.get("thang", 0) or 0)))
                latest = None
                for item in lich_su_sorted:
                    try:
                        item_key = (int(item.get("nam", 0) or 0), int(item.get("thang", 0) or 0))
                    except Exception:
                        continue
                    if item_key < target_key:
                        latest = item
                    else:
                        break
                if latest is not None:
                    latest_map[key] = {
                        "ho_va_ten": rec.get("ho_va_ten", key),
                        "email": rec.get("email", ""),
                        "he_so_luong": latest.get("he_so_luong", ""),
                        "tien_luong": latest.get("tien_luong", ""),
                        "phu_cap": latest.get("phu_cap", ""),
                        "pc_ld": latest.get("pc_ld", ""),
                        "tong_cong": latest.get("tong_cong", ""),
                        "luong_co_ban": latest.get("luong_co_ban", ""),
                        "bac_luong": latest.get("bac_luong", ""),
                        "ngay_hieu_luc": latest.get("ngay_hieu_luc", ""),
                        "quyet_dinh_so": latest.get("quyet_dinh_so", ""),
                    }

            thay_doi = []
            khong_tim_thay = []

            for s in sheet_names:
                try:
                    ws = wb[s]
                except Exception:
                    continue

                ng_thang, ng_nam = _lay_ngay_thang_tu_dong_ky_new(ws)
                if ng_thang and ng_nam:
                    thang_dung = ng_thang
                    nam_dung = ng_nam
                else:
                    thang_dung = int(up_thang)
                    nam_dung = int(up_nam)
                st.session_state["salary_nap_thang"] = thang_dung
                st.session_state["salary_nap_nam"] = nam_dung

                cot_map = {}
                header_row = None
                for idx in range(1, min(8, ws.max_row + 1)):
                    row_vals = []
                    for cell in ws[idx]:
                        row_vals.append(str(cell.value).strip().lower() if cell.value else "")
                    if any("họ và tên" in c or "họ tên" in c for c in row_vals):
                        header_row = idx
                        break

                if header_row is not None:
                    for j, cell in enumerate(ws[header_row], start=1):
                        if cell.value:
                            cc = str(cell.value).strip().lower()
                            cot_map[cc] = j

                def lay_gia_tri(ten_cot: str, r: int) -> str:
                    target = ten_cot.strip().lower()
                    for cc, j in cot_map.items():
                        if target in cc or cc in target:
                            try:
                                cell = ws.cell(row=r, column=j)
                                return _chuoi_gia_tri_new(cell.value)
                            except Exception:
                                return ""
                    return ""

                start_row = (header_row + 1) if header_row is not None else 1
                for r in range(start_row, ws.max_row + 1):
                    ten = lay_gia_tri("họ và tên", r) or lay_gia_tri("họ tên", r)
                    email = lay_gia_tri("email", r)

                    if not ten and not email:
                        continue

                    if "TỔNG CỘNG" in ten.upper():
                        break

                    found_key = _tim_key_boi_ten_email_new(data, ten, email)
                    if not found_key:
                        khong_tim_thay.append(f"{ten or email} (sheet {s})")
                        continue

                    entry = latest_map.get(found_key)
                    if entry is None:
                        khong_tim_thay.append(f"{ten} (chưa có biến động lương)")
                        continue

                    gia_tri_moi = {}
                    for truong, ten_cot in TRUONG_THUONG_MOI + TRUONG_DAC_BIET_MOI:
                        val = lay_gia_tri(ten_cot, r)
                        if val:
                            gia_tri_moi[truong] = val

                    row_changes = []
                    for db_name in TRUONG_THUONG_MOI + TRUONG_DAC_BIET_MOI:
                        field_name, field_label = db_name
                        val_excel = gia_tri_moi.get(field_name, "")
                        val_db = str(entry.get(field_name, "") or "").strip()
                        if str(val_excel).strip() != val_db:
                            excel_header, excel_col_idx = _tim_cot_excel_new(field_label, cot_map)
                            row_changes.append({
                                "truong": field_name,
                                "ten_cot": excel_header or field_label,
                                "excel_col_idx": excel_col_idx,
                                "row_idx": r,
                                "sheet_name": s,
                                "gia_tri_cu": str(val_excel).strip(),
                                "gia_tri_moi": val_db,
                            })

                    if row_changes:
                        thay_doi.append({
                            "key": found_key,
                            "hoten": ten,
                            "email": email,
                            "changes": row_changes,
                        })

            st.session_state["salary_nap_thay_doi"] = thay_doi
            st.session_state["salary_nap_khong_tim_thay"] = khong_tim_thay
            st.session_state["salary_nap_file_bytes"] = up_file.getvalue()
            st.session_state["salary_nap_file_name"] = up_file.name

    thay_doi = st.session_state.get("salary_nap_thay_doi", [])
    khong_tim_thay = st.session_state.get("salary_nap_khong_tim_thay", [])

    if thay_doi or khong_tim_thay:
        st.markdown("#### 📋 Tổng hợp thay đổi (nạp bảng lương tháng)")
        c1, c2 = st.columns(2)
        c1.metric("Có thay đổi", len(thay_doi))
        c2.metric("Không tìm thấy", len(khong_tim_thay))

        if thay_doi:
            rows_new = []
            for i, t in enumerate(thay_doi):
                for ch in t["changes"]:
                    rows_new.append({
                        "STT": i + 1,
                        "Họ tên": t["hoten"],
                        "Email": t["email"],
                        "Trường": ch["ten_cot"],
                        "Giá trị cũ": ch["gia_tri_cu"],
                        "Giá trị mới": ch["gia_tri_moi"],
                    })
            df_new = pd.DataFrame(rows_new)
            st.dataframe(df_new, width='stretch', hide_index=True)

        if khong_tim_thay:
            st.warning(f"⚠️ Không tìm thấy hồ sơ lương cho: {', '.join(khong_tim_thay[:10])}{'...' if len(khong_tim_thay) > 10 else ''}")

        if thay_doi:
            if st.button("💾 Lưu thay đổi vào Supabase", key="btn_nap_luu", type="primary", width='stretch'):
                luu_tao = 0
                luu_cap = 0
                for t in thay_doi:
                    key = t["key"]
                    rec = data.get(key)
                    if not rec:
                        continue
                    for ch in t["changes"]:
                        field_name = ch["truong"]
                        val = ch["gia_tri_moi"]
                        if "lich_su_bien_dong_luong" not in rec:
                            rec["lich_su_bien_dong_luong"] = []

                        # Tìm biến động của tháng/năm tương ứng
                        found = None
                        for item in rec["lich_su_bien_dong_luong"]:
                            if str(item.get("nam", "")) == str(st.session_state.get("salary_nap_nam", "")) and                                str(item.get("thang", "")) == str(st.session_state.get("salary_nap_thang", "")):
                                found = item
                                break

                        if found:
                            found[field_name] = val
                            luu_cap += 1
                        else:
                            moi = {
                                "nam": str(st.session_state.get("salary_nap_nam", "")),
                                "thang": str(st.session_state.get("salary_nap_thang", "")),
                                field_name: val,
                                "da_truy_linh": True,
                                "ly_do_bien_dong": "Nạp từ Excel",
                            }
                            rec["lich_su_bien_dong_luong"].append(moi)
                            luu_tao += 1

                        rec["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                        data[key] = rec

                if _save_salary_data(data):
                    st.success(f"✅ Hoàn tất nạp bảng lương tháng {up_thang}/{up_nam}: tạo mới {luu_tao}, cập nhật {luu_cap}.")
                    st.session_state["salary_nap_thay_doi"] = []
                    st.session_state["salary_nap_khong_tim_thay"] = []
                    st.rerun()
                else:
                    st.error("❌ Không lưu được dữ liệu vào Supabase.")
        else:
            st.info("Không có thay đổi nào cần lưu (tất cả đều bỏ qua vì giống biến động gần nhất).")
