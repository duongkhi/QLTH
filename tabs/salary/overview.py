# Tab Tổng hợp lương tháng (trong trang Quản trị Lương)
import streamlit as st
import pandas as pd
import io
from openpyxl import load_workbook

from tabs.salary.utils import (
    _load_salary_data, _save_salary_data, _get_latest_change, _find_users_by_name,
    _render_salary_upload_section, load_user_profile, load_auth_config, save_auth_config,
    save_user_profile, DON_VI_CONG_TAC_VIEN, DON_VI_CONG_TAC_TONG, DON_VI_PHONG_DANH_SACH,
    datetime,
)
from storage import load_json_from_db


def render_overview(ctx):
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
                "Hệ số lương": str(latest.get("he_so_luong", "") or "—"),
                "Hệ số độc hại theo vị trí": str(latest.get("he_so_doc_hai_theo_vi_tri", "") or "—"),
                "Hệ số phụ cấp LD": str(latest.get("pc_ld", "") or "—"),
                "Lý do thay đổi": str(latest.get("ly_do_bien_dong", "") or ""),
                "Lương thực nhận": tong_cong_num,
            })

        df = pd.DataFrame(rows)
        st.caption(f"Tổng số: {len(df)} cán bộ có hồ sơ lương. Nhấn vào tiêu đề cột để sắp xếp (A→Z hoặc thấp→cao).")
        st.dataframe(
            df,
            width='stretch',
            height=420,
            hide_index=True,
            column_config={
                "Lương thực nhận": st.column_config.NumberColumn("Lương thực nhận", format="%,.0f đ"),
            },
        )
    else:
        st.info("Chưa có hồ sơ lương nào trong hệ thống.")

    st.markdown("---")

    # =========================================================
    # TẠO HỒ SƠ LƯƠNG MỚI
    # =========================================================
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
            view_uid = None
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
                key=lambda b: (int(b.get("nam") or 0), int(b.get("thang") or 0)),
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
                    "Bậc lương": item.get("bac_luong", ""),
                    "Hệ số lương": item.get("he_so_luong", ""),
                    "Lương cơ bản": item.get("luong_co_ban", ""),
                    "Hệ số phụ cấp LD": item.get("pc_ld", ""),
                    "Tiền lương": item.get("tien_luong", ""),
                    "Phụ cấp": item.get("phu_cap", ""),
                    "Tổng công": item.get("tong_cong", ""),
                    "Ghi chú": item.get("ghi_chu", ""),
                    "Lý do biến động": item.get("ly_do_bien_dong", ""),
                }
                non_empty = {k: v for k, v in fields.items() if str(v or "").strip() != ""}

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
                            moi = {
                                "nam": str(tmp.get("nam", "") or ""),
                                "thang": str(tmp.get("thang", "") or ""),
                                "ngay_hieu_luc": str(tmp.get("ngay_hieu_luc", "") or ""),
                                "quyet_dinh_so": str(tmp.get("quyet_dinh_so", "") or ""),
                                "bac_luong": str(tmp.get("bac_luong", "") or ""),
                                "he_so_luong": str(tmp.get("he_so_luong", "") or ""),
                                "luong_co_ban": str(tmp.get("luong_co_ban", "") or ""),
                                "pc_ld": str(tmp.get("pc_ld", "") or ""),
                                "tien_luong": str(tmp.get("tien_luong", "") or ""),
                                "phu_cap": str(tmp.get("phu_cap", "") or ""),
                                "tong_cong": str(tmp.get("tong_cong", "") or ""),
                                "ghi_chu": str(tmp.get("ghi_chu", "") or ""),
                                "ly_do_bien_dong": str(tmp.get("ly_do_bien_dong", "") or ""),
                            }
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

        with st.form(key=f"salary_th_new_form_{view_uid}", clear_on_submit=False):
            n_cols = st.columns(2)
            new_fields = {}
            field_defs = [
                ("nam", "Năm", n_cols[0]),
                ("thang", "Tháng", n_cols[1]),
                ("ngay_hieu_luc", "Ngày hiệu lực (dd/mm/yyyy)", n_cols[0]),
                ("quyet_dinh_so", "Số quyết định", n_cols[1]),
                ("bac_luong", "Bậc lương", n_cols[0]),
                ("he_so_luong", "Hệ số lương", n_cols[1]),
                ("luong_co_ban", "Lương cơ bản", n_cols[0]),
                ("pc_ld", "Hệ số phụ cấp LD", n_cols[1]),
                ("tien_luong", "Tiền lương", n_cols[0]),
                ("phu_cap", "Phụ cấp", n_cols[1]),
                ("tong_cong", "Tổng công", n_cols[0]),
                ("ghi_chu", "Ghi chú", n_cols[1]),
                ("ly_do_bien_dong", "Lý do biến động (bắt buộc)", n_cols[0]),
            ]
            for k, label, col in field_defs:
                with col:
                    new_fields[k] = st.text_input(label, key=f"salary_th_new_field_{view_uid}_{k}")

            st.markdown("**📎 Minh chứng (tùy chọn):**")
            extracted_new = _render_salary_upload_section(
                ctx=ctx,
                target_uid=view_uid,
                key_prefix=f"salary_th_new_upload_{view_uid}",
                stage_key=f"salary_th_new_upload_stage_{view_uid}",
            )

            # Nếu Gemini vừa trích xuất xong -> luu tam de hien thi xac nhận trước khi dien form
            pending_key = f"salary_th_new_pending_{view_uid}"
            if extracted_new and pending_key not in st.session_state:
                st.session_state[pending_key] = extracted_new

            if st.session_state.get(pending_key):
                extracted_preview = st.session_state[pending_key]
                st.info("📄 Gemini đã trích xuất nội dung từ minh chứng. Vui lòng kiểm tra trước khi áp dụng vào biểu mẫu.")
                with st.expander("🔍 Xem dữ liệu trích xuất từ minh chứng", expanded=True):
                    st.json(extracted_preview)
                c_app, c_skip = st.columns(2)
                with c_app:
                    if st.button("✅ Áp dụng vào biểu mẫu", key=f"salary_th_new_apply_{view_uid}", type="primary", width='stretch'):
                        st.session_state[f"salary_th_new_applied_{view_uid}"] = extracted_preview
                        st.session_state.pop(pending_key, None)
                        st.rerun()
                with c_skip:
                    if st.button("❌ Bỏ qua", key=f"salary_th_new_skip_{view_uid}", type="secondary", width='stretch'):
                        st.session_state.pop(pending_key, None)
                        st.rerun()

            # Dien gia tri da ap dung vao form (neu co). Chi hien thi o nao co gia tri tu Gemini.
            applied = st.session_state.get(f"salary_th_new_applied_{view_uid}", {}) or {}
            visible_fields = []
            if applied:
                # Chi hien thi cac o co gia tri duoc trich xuat
                for k, label, col in field_defs:
                    if k in applied and str(applied.get(k, "") or "").strip() != "":
                        visible_fields.append((k, label, col))
                with st.expander("🔧 Nhập thêm trường khác (nếu cần)", expanded=False):
                    for k, label, col in field_defs:
                        if k not in applied or str(applied.get(k, "") or "").strip() == "":
                            with col:
                                new_fields[k] = st.text_input(label, key=f"salary_th_new_field_{view_uid}_{k}")
            else:
                # Chua ap dung gi -> hien toan bo form de nhap tay
                visible_fields = list(field_defs)

            for k, label, col in visible_fields:
                with col:
                    default_val = applied.get(k, "") if k in applied else ""
                    new_fields[k] = st.text_input(label, value=str(default_val or ""), key=f"salary_th_new_field_{view_uid}_{k}")

            submitted_new = st.form_submit_button("💾 Lưu biến động mới", type="primary", width='stretch')
            if submitted_new:
                if not new_fields.get("ly_do_bien_dong"):
                    st.error("❌ Vui lòng nhập lý do biến động.")
                else:
                    moi = {k: str(v or "") for k, v in new_fields.items()}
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
                        key=lambda b: (int(b.get("nam") or 0), int(b.get("thang") or 0)),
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
                        st.session_state.pop(pending_key, None)
                        st.session_state.pop(f"salary_th_new_applied_{view_uid}", None)
                        st.rerun()
                    else:
                        st.error("❌ Không lưu được dữ liệu.")
    elif search_q and not view_uid and not multi_match:
        st.warning(f"⚠️ Không tìm thấy cán bộ có họ tên: {search_q}")
    elif not search_q:
        st.info("💡 Nhập họ tên cán bộ vào ô tìm kiếm ở trên để bắt đầu quản lý lương.")

    # =========================================================
    # CÁC HÀM HỖ TRỢ ĐỌC EXCEL (dùng cho cả tạo bảng mới và nạp Excel)
    # =========================================================
    def _sheet_duoc_chon_new(ten_sheet: str) -> bool:
        """Chỉ chọn sheet có tên chứa: luong bc-kb, khac, vlqt, thuong xuyen."""
        t = (ten_sheet or "").strip().lower()
        if not t:
            return False
        return ("luong bc-kb" in t) or ("khac" in t) or ("vlqt" in t) or ("thuong xuyen" in t) or ("thường xuyên" in t)

    def _lay_ngay_thang_tu_dong_ky_new(ws) -> tuple:
        """Trích xuất ngày tháng từ dòng ký ở dưới sheet."""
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
        ("truy_lĩnh", "Truy lĩnh"),
        ("truy_thu", "Truy thu"),
    ]

    def _map_ten_sheet_sang_ten_cot_new(ten_sheet: str):
        t = (ten_sheet or "").strip().lower()
        mapping = {}
        if "luong bc-kb" in t:
            mapping = {"hệ số lương": "he_so_luong", "tiền lương": "tien_luong", "phụ cấp": "phu_cap", "hệ số phụ cấp ld": "pc_ld", "hệ số độc hại": "he_so_doc_hai", "truy lĩnh": "truy_lĩnh", "truy thu": "truy_thu"}
        elif "khac" in t:
            mapping = {"hệ số": "he_so_luong", "tiền lương": "tien_luong", "phụ cấp": "phu_cap", "hệ số phụ cấp ld": "pc_ld", "hệ số độc hại": "he_so_doc_hai", "truy lĩnh": "truy_lĩnh", "truy thu": "truy_thu"}
        elif "vlqt" in t:
            mapping = {"hệ số": "he_so_luong", "tiền lương": "tien_luong", "phụ cấp": "phu_cap", "hệ số phụ cấp ld": "pc_ld", "hệ số độc hại": "he_so_doc_hai", "truy lĩnh": "truy_lĩnh", "truy thu": "truy_thu"}
        elif "thuong xuyen" in t or "thường xuyên" in t:
            mapping = {"hệ số lương": "he_so_luong", "tiền lương": "tien_luong", "phụ cấp": "phu_cap", "hệ số phụ cấp ld": "pc_ld", "hệ số độc hại": "he_so_doc_hai", "truy lĩnh": "truy_lĩnh", "truy thu": "truy_thu"}
        return mapping

    # =========================================================
    # TẠO BẢNG LƯƠNG THÁNG MỚI (TỪ THÁNG TRƯỚC)
    # =========================================================
    st.markdown("### 📅 Tạo bảng lương tháng mới (từ tháng trước)")
    st.caption("Tải file bảng lương tháng trước, hệ thống sẽ so sánh với dữ liệu lương đang lưu trên Supabase và tạo bảng tháng mới. Những ô có thay đổi sẽ được in đậm màu đỏ khi tải về.")

    up_cols2 = st.columns([2, 1, 1])
    with up_cols2[0]:
        up_file_new = st.file_uploader("Tải file bảng lương tháng trước (.xlsx, .xls)", type=["xlsx", "xls"], key="salary_new_upload_prev")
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
                lich_su_sorted = sorted(lich_su, key=lambda b: (int(b.get("nam") or 0), int(b.get("thang") or 0)))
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

                # Tìm ngày tháng từ dòng ký dưới sheet
                ng_thang, ng_nam = _lay_ngay_thang_tu_dong_ky_new(ws)
                if ng_thang and ng_nam:
                    thang_dung = ng_thang
                    nam_dung = ng_nam
                else:
                    thang_dung = int(new_thang)
                    nam_dung = int(new_nam)

                cot_map = _map_ten_sheet_sang_ten_cot_new(s)

                # Tìm hàng header (chứa 'Họ và tên')
                header_row = None
                for idx in range(1, min(8, ws.max_row + 1)):
                    row_vals = []
                    for cell in ws[idx]:
                        row_vals.append(str(cell.value).strip().lower() if cell.value else "")
                    if any("họ và tên" in c or "họ tên" in c for c in row_vals):
                        header_row = idx
                        break

                # Ánh xạ tên cột -> chỉ số cột (1-based)
                col_index = {}
                if header_row is not None:
                    for j, cell in enumerate(ws[header_row], start=1):
                        if cell.value:
                            cc = str(cell.value).strip().lower()
                            col_index[cc] = j

                def lay_gia_tri_new(ten_cot: str, r: int) -> str:
                    target = ten_cot.strip().lower()
                    for cc, j in col_index.items():
                        if target in cc or cc in target:
                            try:
                                cell = ws.cell(row=r, column=j)
                                return _chuoi_gia_tri_new(cell.value)
                            except Exception:
                                return ""
                    return ""

                # Duyệt các dòng dữ liệu (bỏ qua header)
                start_row = (header_row + 1) if header_row is not None else 1
                for r in range(start_row, ws.max_row + 1):
                    ten = lay_gia_tri_new("họ và tên", r) or lay_gia_tri_new("họ tên", r)
                    email = lay_gia_tri_new("email", r)

                    if not ten and not email:
                        continue

                    # Nếu gặp hàng Tổng cộng -> dừng duyệt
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

                    # Đọc tất cả trường cần so sánh
                    gia_tri_moi = {}
                    for truong, ten_cot in TRUONG_THUONG_MOI + TRUONG_DAC_BIET_MOI:
                        val = lay_gia_tri_new(ten_cot, r)
                        if val:
                            gia_tri_moi[truong] = val

                    row_changes = []
                    for db_name in TRUONG_THUONG_MOI + TRUONG_DAC_BIET_MOI:
                        field_name = db_name[0]
                        val_excel = gia_tri_moi.get(field_name, "")
                        val_db = str(entry.get(field_name, "") or "").strip()
                        if str(val_excel).strip() != val_db:
                            # Tìm tên cột Excel tương ứng
                            excel_col_name = ""
                            for ec, dn in cot_map.items():
                                if dn == field_name:
                                    excel_col_name = ec
                                    break
                            row_changes.append({
                                "truong": field_name,
                                "ten_cot": excel_col_name or field_name,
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
                import openpyxl
                from openpyxl.styles import Font
                from io import BytesIO

                file_bytes = st.session_state.get("salary_new_file_bytes")
                file_name = st.session_state.get("salary_new_file_name", "bang_luong.xlsx")

                wb = openpyxl.load_workbook(io.BytesIO(file_bytes))
                red_font = Font(color="FF0000", bold=True)

                ws = None
                for sheet_name in wb.sheetnames:
                    s = wb[sheet_name]
                    for r in range(1, min(20, s.max_row) + 1):
                        for c in range(1, min(10, s.max_column) + 1):
                            cell = s.cell(row=r, column=c)
                            if cell.value and "Họ và tên" in str(cell.value):
                                ws = s
                                break
                        if ws:
                            break
                    if ws:
                        break

                if ws:
                    header_row = None
                    for r in range(1, min(20, ws.max_row) + 1):
                        for c in range(1, min(10, ws.max_column) + 1):
                            cell = ws.cell(row=r, column=c)
                            if cell.value and "Họ và tên" in str(cell.value):
                                header_row = r
                                break
                        if header_row:
                            break

                    if header_row:
                        col_index = {}
                        for c in range(1, ws.max_column + 1):
                            val = ws.cell(row=header_row, column=c).value
                            if val:
                                col_index[str(val).strip().lower()] = c

                        for t in thay_doi_new:
                            ten = t["hoten"]
                            email = t["email"]
                            target_row = None
                            for r in range(header_row + 1, ws.max_row + 1):
                                if "họ và tên" not in col_index:
                                    continue
                                cell_ten = ws.cell(row=r, column=col_index["họ và tên"])
                                val_ten = str(cell_ten.value or "").strip()
                                if val_ten.lower() == ten.lower():
                                    if email and "email" in col_index:
                                        cell_email = ws.cell(row=r, column=col_index["email"])
                                        if str(cell_email.value or "").strip().lower() == email.lower():
                                            target_row = r
                                            break
                                    else:
                                        target_row = r
                                        break

                            if target_row:
                                for ch in t["changes"]:
                                    excel_col = ch["ten_cot"]
                                    col_idx = col_index.get(excel_col.strip().lower())
                                    if col_idx:
                                        cell = ws.cell(row=target_row, column=col_idx)
                                        cell.value = ch["gia_tri_moi"]
                                        cell.font = red_font

                bio = BytesIO()
                wb.save(bio)
                bio.seek(0)

                st.download_button(
                    label="⬇️ Tải file Excel bảng lương tháng mới",
                    data=bio.getvalue(),
                    file_name=f"bang_luong_{new_thang:02d}_{new_nam}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml",
                    key="btn_new_download",
                )

    st.markdown("---")

    # =========================================================
    # NẠP BẢNG LƯƠNG THÁNG TỪ EXCEL (đặt cuối vì ít dùng)
    # =========================================================
    st.markdown("---")
    st.markdown("### 📥 Nạp bảng lương tháng từ Excel")
    st.caption("Chỉ nạp các sheet: 'luong BC-KB', 'Khac', 'VLQT', 'Thường xuyên'. Bỏ qua M20, truy lĩnh, truy thu. Chỉ so sánh các cell có giá trị thực (không so cột công thức như Tổng cộng). Ngày tháng lấy từ dòng ký dưới sheet. Tổng hợp thay đổi trước khi lưu.")

    up_cols = st.columns([2, 1, 1])
    with up_cols[0]:
        up_file = st.file_uploader("Chọn file Excel (.xlsx, .xls)", type=["xlsx", "xls"], key="salary_month_upload")
    with up_cols[1]:
        up_thang = st.selectbox("Tháng", options=list(range(1, 13)), index=datetime.now().month - 1, key="salary_month_thang")
    with up_cols[2]:
        up_nam = st.selectbox("Năm", options=[datetime.now().year, datetime.now().year + 1], index=0, key="salary_month_nam")

    # Session state giữ kết quả kiểm tra trước khi lưu
    if "salary_nap_thay_doi" not in st.session_state:
        st.session_state["salary_nap_thay_doi"] = []
    if "salary_nap_khong_tim_thay" not in st.session_state:
        st.session_state["salary_nap_khong_tim_thay"] = []

    def _sheet_duoc_chon(ten_sheet: str) -> bool:
        """Chỉ chọn sheet có tên chứa: luong bc-kb, khac, vlqt, thuong xuyen."""
        t = (ten_sheet or "").strip().lower()
        if not t:
            return False
        if ("luong bc-kb" in t) or ("khac" in t) or ("vlqt" in t) or ("thuong xuyen" in t) or ("thường xuyên" in t):
            return True
        return False

    def _lay_ngay_thang_tu_dong_ky(ws) -> tuple:
        """
        Trích xuất ngày tháng từ dòng ký ở dưới sheet (ví dụ: 'Hà Nội, ngày 15 tháng 01 năm 2026').
        Trả về (thang, nam) hoặc (None, None) nếu không tìm được.
        """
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

    def _tim_key_boi_ten_email(data: dict, ten: str, email: str):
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

    def _bien_dong_gan_nhat(lich_su, key_moi: str):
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

    def _co_gia_tri(v) -> bool:
        """Kiểm tra cell có giá trị thực (không rỗng, không '-', không công thức)."""
        if v is None:
            return False
        s = str(v).strip()
        if s == "" or s == "-" or s.lower() == "nan":
            return False
        if s.startswith("="):
            return False
        return True

    def _chuoi_gia_tri(v) -> str:
        """Chuẩn hóa giá trị cell: trống/- -> '', công thức -> '', giá trị thực -> chuỗi."""
        if not _co_gia_tri(v):
            return ""
        return str(v).strip()

    def _chuoi_so(v) -> float | None:
        """Chuyen gia tri ve float neu la so hop le (de '3' va '3.0' duoc coi nhu bang), tra ve None neu khong phai so."""
        if v is None:
            return None
        s = str(v).strip()
        if s == "" or s == "-" or s.lower() == "nan":
            return None
        try:
            return float(s)
        except Exception:
            return None

    # Các trường thường so sánh và lưu (không phải công thức)
    TRUONG_THUONG = [
        ("he_so_luong", "Hệ số lương"),
        ("tien_luong", "Tiền lương"),
        ("phu_cap", "Phụ cấp"),
        ("pc_ld", "Hệ số phụ cấp LD"),
        ("he_so_doc_hai", "Hệ số độc hại"),
    ]
    # Các trường đặc biệt: nếu mới có giá trị thì coi là biến động; nếu mới rỗng thì không so
    TRUONG_DAC_BIET = [
        ("truy_lĩnh", "Truy lĩnh"),
        ("truy_thu", "Truy thu"),
    ]

    def _map_ten_sheet_sang_ten_cot(ten_sheet: str):
        """Trả về dict {ten_cot_trong_excel: ten_truong_trong_lich_su} tùy theo loại sheet."""
        t = (ten_sheet or "").strip().lower()
        mapping = {}
        if "luong bc-kb" in t:
            mapping = {
                "hệ số lương": "he_so_luong",
                "tiền lương": "tien_luong",
                "phụ cấp": "phu_cap",
                "hệ số phụ cấp ld": "pc_ld",
                "hệ số độc hại": "he_so_doc_hai",
                "truy lĩnh": "truy_lĩnh",
                "truy thu": "truy_thu",
            }
        elif "khac" in t:
            mapping = {
                "hệ số": "he_so_luong",
                "tiền lương": "tien_luong",
                "phụ cấp": "phu_cap",
                "hệ số phụ cấp ld": "pc_ld",
                "hệ số độc hại": "he_so_doc_hai",
                "truy lĩnh": "truy_lĩnh",
                "truy thu": "truy_thu",
            }
        elif "vlqt" in t:
            mapping = {
                "hệ số": "he_so_luong",
                "tiền lương": "tien_luong",
                "phụ cấp": "phu_cap",
                "hệ số phụ cấp ld": "pc_ld",
                "hệ số độc hại": "he_so_doc_hai",
                "truy lĩnh": "truy_lĩnh",
                "truy thu": "truy_thu",
            }
        elif "thuong xuyen" in t or "thường xuyên" in t:
            mapping = {
                "hệ số lương": "he_so_luong",
                "tiền lương": "tien_luong",
                "phụ cấp": "phu_cap",
                "hệ số phụ cấp ld": "pc_ld",
                "hệ số độc hại": "he_so_doc_hai",
                "truy lĩnh": "truy_lĩnh",
                "truy thu": "truy_thu",
            }
        return mapping

    if up_file:
        try:
            wb = load_workbook(io.BytesIO(up_file.getvalue()), data_only=False)
            sheet_names = [s for s in wb.sheetnames if _sheet_duoc_chon(s)]
            st.info(f"File có {len(wb.sheetnames)} sheet, trong đó {len(sheet_names)} sheet được chọn để nạp (luong BC-KB / Khac / VLQT / Thường xuyên).")
        except Exception as e:
            st.error(f"❌ Không đọc được file Excel: {e}")
            wb = None
            sheet_names = []

        if wb and sheet_names and st.button("🔍 Kiểm tra trước khi nạp", key="btn_kiem_tra_nap_luong", type="primary", width='stretch'):
            load_json_from_db.clear()
            data = _load_salary_data()
            if not isinstance(data, dict):
                data = {}

            thang_form = int(up_thang)
            nam_form = int(up_nam)

            thay_doi = []
            khong_tim_thay = []
            tong_dong = 0
            for s in sheet_names:
                try:
                    tong_dong += len(wb[s].iter_rows(min_row=1))
                except Exception:
                    continue

            prog = st.progress(0, text="Đang kiểm tra dữ liệu...")
            dem = 0

            for s in sheet_names:
                try:
                    ws = wb[s]
                except Exception:
                    continue

                # Tìm ngày tháng từ dòng ký dưới sheet
                ng_thang, ng_nam = _lay_ngay_thang_tu_dong_ky_new(ws)
                if ng_thang and ng_nam:
                    thang_dung = ng_thang
                    nam_dung = ng_nam
                else:
                    thang_dung = thang_form
                    nam_dung = nam_form

                key_moi = f"{nam_dung:04d}-{thang_dung:02d}"
                cot_map = _map_ten_sheet_sang_ten_cot_new(s)

                # Tìm hàng header (chứa 'Họ và tên')
                header_row = None
                for idx in range(1, min(8, ws.max_row + 1)):
                    row_vals = []
                    for cell in ws[idx]:
                        row_vals.append(str(cell.value).strip().lower() if cell.value else "")
                    if any("họ và tên" in c or "họ tên" in c for c in row_vals):
                        header_row = idx
                        break

                # Ánh xạ tên cột -> chỉ số cột (1-based)
                col_index = {}
                if header_row is not None:
                    for j, cell in enumerate(ws[header_row], start=1):
                        if cell.value:
                            cc = str(cell.value).strip().lower()
                            col_index[cc] = j

                def lay_gia_tri(ten_cot: str, r: int) -> str:
                    target = ten_cot.strip().lower()
                    for cc, j in col_index.items():
                        if target in cc or cc in target:
                            try:
                                cell = ws.cell(row=r, column=j)
                                return _chuoi_gia_tri_new(cell.value)
                            except Exception:
                                return ""
                    return ""

                # Duyệt các dòng dữ liệu (bỏ qua header)
                start_row = (header_row + 1) if header_row is not None else 1
                for r in range(start_row, ws.max_row + 1):
                    dem += 1
                    prog.progress(min(dem / max(tong_dong, 1), 1.0), text=f"Đang kiểm tra sheet '{s}'... ({dem}/{tong_dong})")

                    ten = lay_gia_tri("họ và tên", r) or lay_gia_tri("họ tên", r)
                    email = lay_gia_tri("email", r)

                    if not ten and not email:
                        continue

                    # Nếu gặp hàng Tổng cộng -> dừng duyệt (các hàng dưới là ký, không phải lương nhân viên)
                    if "TỔNG CỘNG" in ten.upper():
                        break

                    found_key = _tim_key_boi_ten_email_new(data, ten, email)
                    if not found_key:
                        khong_tim_thay.append(f"{ten or email} (sheet {s})")
                        continue

                    entry = data[found_key]
                    lich_su = entry.get("lich_su_bien_dong_luong", [])
                    if not isinstance(lich_su, list):
                        lich_su = []

                    truoc = _bien_dong_gan_nhat(lich_su, key_moi)

                    # Đọc tất cả trường cần so sánh
                    gia_tri_moi = {}
                    for truong, ten_cot in TRUONG_THUONG_MOI + TRUONG_DAC_BIET_MOI:
                        val = lay_gia_tri(ten_cot, r)
                        if val:
                            gia_tri_moi[truong] = val

                    # Ghi chú từ cột X (index 24) chỉ khi sheet Luong BC-KB
                    ghi_chu_x = ""
                    if "luong bc-kb" in s.strip().lower():
                        try:
                            cell_x = ws.cell(row=r, column=24)
                            ghi_chu_x = _chuoi_gia_tri(cell_x.value)
                        except Exception:
                            ghi_chu_x = ""

                    if not ten and not email:
                        continue

                    # Xác định hành động: so sánh với biến động gần nhất
                    hanh_dong = ""
                    ly_do = ""
                    parts = []

                    if truoc is None:
                        hanh_dong = "Thêm mới"
                        ly_do = f"Thêm lương tháng {thang_dung}/{nam_dung}"
                    else:
                        # So sánh các trường thường (chuẩn hoá số: '3' và '3.0' coi như bằng)
                        for truong, _ in TRUONG_THUONG:
                            moi_val = gia_tri_moi.get(truong, "")
                            cu_val = _chuoi_gia_tri(truoc.get(truong, ""))
                            moi_so = _chuoi_so(moi_val)
                            cu_so = _chuoi_so(cu_val)
                            if moi_so is not None and cu_so is not None:
                                if moi_so != cu_so:
                                    parts.append(f"{truong.replace('_', ' ').title()} {cu_val} → {moi_val}")
                            elif moi_val != cu_val:
                                parts.append(f"{truong.replace('_', ' ').title()} {cu_val} → {moi_val}")

                        # So sánh các trường đặc biệt (chỉ so nếu mới có giá trị)
                        for truong, _ in TRUONG_DAC_BIET:
                            moi_val = gia_tri_moi.get(truong, "")
                            if not moi_val:
                                continue  # mới rỗng -> không so
                            cu_val = _chuoi_gia_tri(truoc.get(truong, ""))
                            moi_so = _chuoi_so(moi_val)
                            cu_so = _chuoi_so(cu_val)
                            if moi_so is not None and cu_so is not None:
                                if moi_so != cu_so:
                                    parts.append(f"{truong.replace('_', ' ').title()} {cu_val} → {moi_val}")
                            elif moi_val != cu_val:
                                parts.append(f"{truong.replace('_', ' ').title()} {cu_val} → {moi_val}")

                        if not parts:
                            hanh_dong = "Bỏ qua (giống)"
                            ly_do = f"Giống biến động {int(truoc.get('thang', 0))}/{int(truoc.get('nam', 0))}"
                        else:
                            hanh_dong = "Cập nhật"
                            ly_do = "; ".join(parts) if parts else f"Cập nhật lương tháng {thang_dung}/{nam_dung}"

                    thay_doi.append({
                        "sheet": s,
                        "hoten": ten,
                        "email": email,
                        "key": found_key,
                        "donvi": "",
                        "hanh_dong": hanh_dong,
                        "ly_do": ly_do,
                        "thang_moi": thang_dung,
                        "nam_moi": nam_dung,
                        "gia_tri_moi": gia_tri_moi,
                        "gia_tri_cu": {truong: _chuoi_gia_tri(truoc.get(truong, "")) for truong, _ in TRUONG_THUONG + TRUONG_DAC_BIET} if truoc else {},
                        "ghi_chu_x": ghi_chu_x,
                    })

            prog.empty()
            st.session_state["salary_nap_thay_doi"] = thay_doi
            st.session_state["salary_nap_khong_tim_thay"] = khong_tim_thay

        # Hiển thị tổng hợp thay đổi (từ session state, có thể là lần vừa kiểm tra hoặc lần trước)
        thay_doi = st.session_state.get("salary_nap_thay_doi", [])
        khong_tim_thay = st.session_state.get("salary_nap_khong_tim_thay", [])

        if thay_doi or khong_tim_thay:
            st.markdown("#### 📋 Tổng hợp thay đổi trước khi lưu")
            tao_moi = sum(1 for t in thay_doi if t["hanh_dong"] == "Thêm mới")
            cap_nhat = sum(1 for t in thay_doi if t["hanh_dong"] == "Cập nhật")
            bo_qua = sum(1 for t in thay_doi if t["hanh_dong"] == "Bỏ qua (giống)")

            c1, c2, c3 = st.columns(3)
            c1.metric("Thêm mới", tao_moi)
            c2.metric("Cập nhật", cap_nhat)
            c3.metric("Bỏ qua (giống)", bo_qua)

            if thay_doi:
                rows_tong_hop = []
                for i, t in enumerate(thay_doi):
                    if t["hanh_dong"] == "Bỏ qua (giống)":
                        continue  # chỉ hiển thị dòng có biến động thực sự
                    rows_tong_hop.append({
                        "STT": i + 1,
                        "Họ tên": t["hoten"],
                        "Email": t["email"],
                        "Hành động": t["hanh_dong"],
                        "Lý do": t["ly_do"],
                    })
                df_hop_le = pd.DataFrame(rows_tong_hop)
                st.dataframe(df_hop_le, width='stretch', hide_index=True)

            if khong_tim_thay:
                st.warning(f"⚠️ Không tìm thấy hồ sơ lương cho: {', '.join(khong_tim_thay[:10])}{'...' if len(khong_tim_thay) > 10 else ''}")

            co_thay_doi_can_luu = (tao_moi + cap_nhat) > 0
            if co_thay_doi_can_luu:
                if st.button("✅ Xác nhận lưu vào hệ thống", key="btn_xac_nhan_luu_nap", type="primary", width='stretch'):
                    data = _load_salary_data()
                    if not isinstance(data, dict):
                        data = {}
                    luu_tao = 0
                    luu_cap = 0
                    for t in thay_doi:
                        if t["hanh_dong"] == "Bỏ qua (giống)":
                            continue
                        found_key = t["key"]
                        entry = data.get(found_key)
                        if not isinstance(entry, dict):
                            continue
                        lich_su = entry.get("lich_su_bien_dong_luong", [])
                        if not isinstance(lich_su, list):
                            lich_su = []

                        thang_moi = t["thang_moi"]
                        nam_moi = t["nam_moi"]
                        gia_tri_moi = t.get("gia_tri_moi", {})
                        ghi_chu_x = t.get("ghi_chu_x", "")

                        da_co = False
                        for i, o in enumerate(lich_su):
                            try:
                                if int(o.get("nam", 0)) == nam_moi and int(o.get("thang", 0)) == thang_moi:
                                    moi_item = {
                                        "nam": str(nam_moi),
                                        "thang": str(thang_moi),
                                        "ngay_hieu_luc": f"01/{thang_moi:02d}/{nam_moi}",
                                        "quyet_dinh_so": "",
                                        "bac_luong": "",
                                        "he_so_luong": gia_tri_moi.get("he_so_luong", ""),
                                        "luong_co_ban": "",
                                        "pc_ld": gia_tri_moi.get("pc_ld", ""),
                                        "tien_luong": gia_tri_moi.get("tien_luong", ""),
                                        "phu_cap": gia_tri_moi.get("phu_cap", ""),
                                        "he_so_doc_hai": gia_tri_moi.get("he_so_doc_hai", ""),
                                        "truy_lĩnh": gia_tri_moi.get("truy_lĩnh", ""),
                                        "truy_thu": gia_tri_moi.get("truy_thu", ""),
                                        "tong_cong": "",  # cột công thức, không lưu
                                        "ghi_chu": f"Nạp từ Excel tháng {thang_moi}/{nam_moi}" + (f" | {ghi_chu_x}" if ghi_chu_x else ""),
                                        "ly_do_bien_dong": t["ly_do"],
                                    }
                                    lich_su[i] = moi_item
                                    da_co = True
                                    break
                            except Exception:
                                continue

                        if not da_co:
                            moi_item = {
                                "nam": str(nam_moi),
                                "thang": str(thang_moi),
                                "ngay_hieu_luc": f"01/{thang_moi:02d}/{nam_moi}",
                                "quyet_dinh_so": "",
                                "bac_luong": "",
                                "he_so_luong": gia_tri_moi.get("he_so_luong", ""),
                                "luong_co_ban": "",
                                "pc_ld": gia_tri_moi.get("pc_ld", ""),
                                "tien_luong": gia_tri_moi.get("tien_luong", ""),
                                "phu_cap": gia_tri_moi.get("phu_cap", ""),
                                "he_so_doc_hai": gia_tri_moi.get("he_so_doc_hai", ""),
                                "truy_lĩnh": gia_tri_moi.get("truy_lĩnh", ""),
                                "truy_thu": gia_tri_moi.get("truy_thu", ""),
                                "tong_cong": "",  # cột công thức, không lưu
                                "ghi_chu": f"Nạp từ Excel tháng {thang_moi}/{nam_moi}" + (f" | {ghi_chu_x}" if ghi_chu_x else ""),
                                "ly_do_bien_dong": t["ly_do"],
                            }
                            lich_su.append(moi_item)

                        entry["lich_su_bien_dong_luong"] = lich_su
                        entry["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

                        if da_co:
                            luu_cap += 1
                        else:
                            luu_tao += 1

                    if _save_salary_data(data):
                        load_json_from_db.clear()
                        st.session_state["salary_nap_thay_doi"] = []
                        st.session_state["salary_nap_khong_tim_thay"] = []
                        st.success(f"✅ Hoàn tất nạp bảng lương tháng {thang_moi}/{nam_moi}: tạo mới {luu_tao}, cập nhật {luu_cap}.")
                        st.rerun()
                    else:
                        st.error("❌ Không lưu được dữ liệu vào Supabase.")
        else:
            st.info("Không có thay đổi nào cần lưu (tất cả đều bỏ qua vì giống biến động gần nhất).")
