# Tab Tổng hợp lương tháng (trong trang Quản trị Lương)
import streamlit as st
import pandas as pd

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
    # NẠP BẢNG LƯƠNG THÁNG TỪ EXCEL
    # =========================================================
    st.markdown("### 📥 Nạp bảng lương tháng từ Excel")
    st.caption("File Excel có cấu trúc giống bảng tháng 11 (cột: Họ và tên, Email, Hệ số lương, Tổng cộng, ...). Mỗi dòng sẽ được kiểm tra trước khi ghi, chỉ thêm biến động khi thông tin thực sự thay đổi so với tháng gần nhất.")

    up_cols = st.columns([2, 1, 1])
    with up_cols[0]:
        up_file = st.file_uploader("Chọn file Excel (.xlsx, .xls)", type=["xlsx", "xls"], key="salary_month_upload")
    with up_cols[1]:
        up_thang = st.number_input("Tháng", min_value=1, max_value=12, value=10, key="salary_month_thang")
    with up_cols[2]:
        up_nam = st.number_input("Năm", min_value=2020, max_value=2030, value=2026, key="salary_month_nam")

    if up_file:
        try:
            df_up = pd.read_excel(up_file)
            st.info(f"Đã đọc file: {len(df_up)} dòng.")
        except Exception as e:
            st.error(f"❌ Không đọc được file Excel: {e}")
            df_up = None

        if df_up is not None and st.button("💾 Nạp dữ liệu vào bảng lương", key="btn_nap_luong_thang", type="primary", width='stretch'):
            load_json_from_db.clear()
            data = _load_salary_data()
            if not isinstance(data, dict):
                data = {}

            tao_moi = 0
            cap_nhat = 0
            bo_qua_giong = 0
            khong_tim_thay = []

            for _, row in df_up.iterrows():
                ten = str(row.get("Họ và tên", "")).strip()
                email = str(row.get("Email", "")).strip()
                he_so = str(row.get("Hệ số lương", "")).strip()
                tong_cong = str(row.get("Tổng cộng", "")).strip()

                if not ten and not email:
                    continue

                found_key = None
                match_by_name = []
                for k, v in data.items():
                    hv = str(v.get("ho_va_ten", "")).strip()
                    em = str(v.get("email", "")).strip()
                    if ten and hv.lower() == ten.lower():
                        match_by_name.append((k, v))

                if len(match_by_name) == 1:
                    found_key = match_by_name[0][0]
                elif len(match_by_name) > 1:
                    if email:
                        for k, v in match_by_name:
                            em = str(v.get("email", "")).strip()
                            if em == email:
                                found_key = k
                                break
                    if not found_key:
                        khong_tim_thay.append(f"{ten} (trùng tên, cần email)")
                        continue
                elif len(match_by_name) == 0:
                    if email:
                        for k, v in data.items():
                            em = str(v.get("email", "")).strip()
                            if em == email:
                                found_key = k
                                break
                    if not found_key:
                        khong_tim_thay.append(ten or email)
                        continue

                entry = data[found_key]
                lich_su = entry.get("lich_su_bien_dong_luong", [])
                if not isinstance(lich_su, list):
                    lich_su = []

                thang_moi = int(up_thang)
                nam_moi = int(up_nam)
                key_moi = f"{nam_moi:04d}-{thang_moi:02d}"

                truoc = None
                sau = None
                for o in lich_su:
                    try:
                        o_nam = int(o.get("nam", 0))
                        o_thang = int(o.get("thang", 0))
                        o_key = f"{o_nam:04d}-{o_thang:02d}"
                    except Exception:
                        continue
                    if o_key < key_moi:
                        if truoc is None or o_key > f"{int(truoc.get('nam',0)):04d}-{int(truoc.get('thang',0)):02d}":
                            truoc = o
                    elif o_key > key_moi:
                        if sau is None or o_key < f"{int(sau.get('nam',0)):04d}-{int(sau.get('thang',0)):02d}":
                            sau = o

                try:
                    he_so_moi = float(he_so) if he_so else 0
                except Exception:
                    he_so_moi = 0
                try:
                    tong_cong_moi = float(tong_cong) if tong_cong else 0
                except Exception:
                    tong_cong_moi = 0

                can_ghi = True
                ly_do_bien_dong = f"Cập nhật lương tháng {thang_moi}/{nam_moi}"
                if sau is not None:
                    he_so_sau = sau.get("he_so_luong", "")
                    tong_cong_sau = sau.get("tong_cong", "")
                    try:
                        he_so_sau_n = float(he_so_sau) if he_so_sau not in (None, "") else 0
                    except Exception:
                        he_so_sau_n = 0
                    try:
                        tong_cong_sau_n = float(tong_cong_sau) if tong_cong_sau not in (None, "") else 0
                    except Exception:
                        tong_cong_sau_n = 0

                    if he_so_moi == he_so_sau_n and tong_cong_moi == tong_cong_sau_n:
                        can_ghi = False
                        bo_qua_giong += 1
                    else:
                        parts = []
                        if he_so_moi != he_so_sau_n:
                            parts.append(f"Hệ số lương {he_so_sau_n} → {he_so_moi}")
                        if tong_cong_moi != tong_cong_sau_n:
                            parts.append(f"Tổng công {tong_cong_sau_n:,.0f} → {tong_cong_moi:,.0f} đ")
                        if parts:
                            ly_do_bien_dong = "; ".join(parts)
                elif truoc is not None:
                    he_so_truoc = truoc.get("he_so_luong", "")
                    tong_cong_truoc = truoc.get("tong_cong", "")
                    try:
                        he_so_truoc_n = float(he_so_truoc) if he_so_truoc not in (None, "") else 0
                    except Exception:
                        he_so_truoc_n = 0
                    try:
                        tong_cong_truoc_n = float(tong_cong_truoc) if tong_cong_truoc not in (None, "") else 0
                    except Exception:
                        tong_cong_truoc_n = 0

                    if he_so_moi == he_so_truoc_n and tong_cong_moi == tong_cong_truoc_n:
                        can_ghi = False
                        bo_qua_giong += 1

                if not can_ghi:
                    continue

                da_co = False
                for i, o in enumerate(lich_su):
                    try:
                        o_nam = int(o.get("nam", 0))
                        o_thang = int(o.get("thang", 0))
                    except Exception:
                        continue
                    if o_nam == nam_moi and o_thang == thang_moi:
                        lich_su[i] = {
                            "nam": str(nam_moi),
                            "thang": str(thang_moi),
                            "ngay_hieu_luc": f"01/{thang_moi:02d}/{nam_moi}",
                            "quyet_dinh_so": "",
                            "bac_luong": "",
                            "he_so_luong": str(he_so_moi),
                            "luong_co_ban": "",
                            "pc_ld": "",
                            "tien_luong": "",
                            "phu_cap": "",
                            "tong_cong": str(tong_cong_moi),
                            "ghi_chu": f"Nạp từ Excel tháng {thang_moi}/{nam_moi}",
                            "ly_do_bien_dong": ly_do_bien_dong,
                        }
                        da_co = True
                        break

                if not da_co:
                    lich_su.append({
                        "nam": str(nam_moi),
                        "thang": str(thang_moi),
                        "ngay_hieu_luc": f"01/{thang_moi:02d}/{nam_moi}",
                        "quyet_dinh_so": "",
                        "bac_luong": "",
                        "he_so_luong": str(he_so_moi),
                        "luong_co_ban": "",
                        "pc_ld": "",
                        "tien_luong": "",
                        "phu_cap": "",
                        "tong_cong": str(tong_cong_moi),
                        "ghi_chu": f"Nạp từ Excel tháng {thang_moi}/{nam_moi}",
                        "ly_do_bien_dong": ly_do_bien_dong,
                    })

                entry["lich_su_bien_dong_luong"] = lich_su
                entry["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

                dv = str(row.get("Đơn vị", "")).strip()
                if dv:
                    entry["don_vi_cong_tac_phong"] = dv

                if da_co:
                    cap_nhat += 1
                else:
                    tao_moi += 1

            if _save_salary_data(data):
                load_json_from_db.clear()
                msg = f"✅ Hoàn tất nạp bảng lương tháng {thang_moi}/{nam_moi}: tạo mới {tao_moi}, cập nhật {cap_nhat}, bỏ qua (giống tháng sau) {bo_qua_giong}."
                st.success(msg)
                if khong_tim_thay:
                    st.warning(f"⚠️ Không tìm thấy hồ sơ lương cho: {', '.join(khong_tim_thay[:10])}{'...' if len(khong_tim_thay) > 10 else ''}")
                st.rerun()
            else:
                st.error("❌ Không lưu được dữ liệu vào Supabase.")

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
                reverse=True,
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
            if extracted_new:
                for k, v in extracted_new.items():
                    if k in ("mat_khau_moi",):
                        continue
                    if v not in (None, "", [], {}) and not new_fields.get(k):
                        new_fields[k] = str(v)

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
                        st.rerun()
                    else:
                        st.error("❌ Không lưu được dữ liệu.")
    elif search_q and not view_uid and not multi_match:
        st.warning(f"⚠️ Không tìm thấy cán bộ có họ tên: {search_q}")
    elif not search_q:
        st.info("💡 Nhập họ tên cán bộ vào ô tìm kiếm ở trên để bắt đầu quản lý lương.")
