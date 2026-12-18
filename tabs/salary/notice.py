# tabs/salary/notice.py
# Tab Thông báo lương & gửi email (trong trang Quản trị Lương)
import streamlit as st

from tabs.salary.utils import (
    _load_salary_data, _get_latest_change, _build_notice_body,
    _send_salary_email, _fmt_he_so, _fmt_tien,
)


def _guess_loai(latest: dict) -> str:
    """Gợi ý loại thông báo từ dữ liệu biến động gần nhất."""
    loai = str(latest.get("loai", "")).strip()
    if loai in ("Biên chế", "Hợp đồng", "Khác"):
        return loai
    # Heuristics: nếu có hệ số vượt khung / độc hại theo vị trí -> Biên chế
    if latest.get("he_so_vuot_khung") or latest.get("he_so_doc_hai_theo_vi_tri") or latest.get("doc_hai_theo_luong"):
        return "Biên chế"
    # Nếu có phụ cấp CTP / phụ cấp lương -> Hợp đồng
    if latest.get("tien_phu_cap_ctp") or latest.get("tien_phu_cap_luong"):
        return "Hợp đồng"
    return "Khác"


def _build_personalized_notice(uid: str, rec: dict, loai: str) -> tuple[str, str]:
    """Tạo tiêu đề/nội dung chỉ từ dữ liệu của đúng một người nhận."""
    latest = _get_latest_change(rec)
    ho_ten = rec.get("ho_va_ten", uid)
    thang = str(latest.get("thang", ""))
    nam = str(latest.get("nam", ""))
    period = f"{thang}/{nam}" if thang or nam else "—"
    subject = f"[Lương tháng {period}] Thông báo lương của {ho_ten}"
    body = _build_notice_body(ho_ten, thang, nam, loai, latest)
    return subject, body


def render_notice(ctx):
    """Hiển thị tab Thông báo lương."""
    st.markdown("### 📋 Thông báo lương")
    st.caption("Tạo mẫu thông báo lương theo loại (Biên chế / Hợp đồng / Khác) và gửi email.")

    from tabs.salary.utils import _load_smtp_config
    smtp_cfg = _load_smtp_config()
    if smtp_cfg.get("smtp_server") and smtp_cfg.get("smtp_user") and smtp_cfg.get("smtp_password"):
        st.success(f"✅ SMTP đã được cấu hình qua Streamlit secrets: {smtp_cfg.get('smtp_server')}")
    else:
        st.info(
            "Chưa cấu hình SMTP trong Streamlit secrets. Hệ thống chỉ xem trước email và sẽ không báo là đã gửi. "
            "Cần khai báo SMTP_SERVER, SMTP_PORT, SMTP_USER, SMTP_PASSWORD và SMTP_FROM."
        )

    st.markdown("---")
    st.markdown("#### 🔍 Tìm kiếm người nhận")

    if "salary_notice_search" not in st.session_state:
        st.session_state["salary_notice_search"] = ""
    if "salary_notice_search_input" not in st.session_state:
        st.session_state["salary_notice_search_input"] = ""

    def _on_notice_search_change():
        st.session_state["salary_notice_search"] = st.session_state.get("salary_notice_search_input", "")
        st.session_state["salary_notice_selected_uid"] = ""

    search_notice = st.text_input(
        "Nhập username hoặc fullname",
        value=st.session_state.get("salary_notice_search", ""),
        placeholder="Nhập username hoặc họ tên...",
        key="salary_notice_search_input",
        on_change=_on_notice_search_change,
        label_visibility="collapsed",
    )
    search_notice_lower = (st.session_state.get("salary_notice_search", "") or "").strip().lower()
    matched_uid = None
    matched_rec = None

    data = _load_salary_data()
    if not isinstance(data, dict):
        data = {}

    if search_notice_lower:
        for uid, rec in data.items():
            if not isinstance(rec, dict):
                continue
            ho_ten = rec.get("ho_va_ten", uid)
            email = rec.get("email", "")
            if search_notice_lower in uid.lower() or search_notice_lower in ho_ten.lower() or search_notice_lower in email.lower():
                matched_uid = uid
                matched_rec = rec
                break

    if matched_uid and matched_rec:
        st.session_state["salary_notice_selected_uid"] = matched_uid
        ho_ten = matched_rec.get("ho_va_ten", matched_uid)
        email = matched_rec.get("email", "")
        latest = _get_latest_change(matched_rec)
        loai_goc = str(latest.get("loai", "")).strip()
        loai_suggest = _guess_loai(latest)
        thang = str(latest.get("thang", ""))
        nam = str(latest.get("nam", ""))
        don_vi = matched_rec.get("don_vi_cong_tac_phong") or matched_rec.get("don_vi_cong_tac") or "—"

        st.success(f"✅ Tìm thấy: **{ho_ten}** (@{matched_uid})")
        info_cols = st.columns(4)
        with info_cols[0]:
            st.markdown(f"**Email:** {email if email else '—'}")
        with info_cols[1]:
            st.markdown(f"**Đơn vị:** {don_vi}")
        with info_cols[2]:
            st.markdown(f"**Loại gợi ý:** {loai_suggest}" + (f" (dữ liệu: {loai_goc})" if loai_goc and loai_goc != loai_suggest else ""))
        with info_cols[3]:
            st.markdown(f"**Biến động gần nhất:** {thang}/{nam if thang or nam else '—'}")

        # Cảnh báo thiếu dữ liệu
        warn_msgs = []
        if not email:
            warn_msgs.append("Cán bộ này chưa có email trong hệ thống.")
        if not latest:
            warn_msgs.append("Cán bộ này chưa có biến động lương nào lưu trong hệ thống.")
        if warn_msgs:
            for w in warn_msgs:
                st.warning(f"⚠️ {w}")

        # Hiển thị biến động gần nhất
        with st.expander("📊 Xem biến động lương gần nhất", expanded=False):
            if latest:
                fields = {
                    "Tháng": latest.get("thang", ""),
                    "Năm": latest.get("nam", ""),
                    "Hệ số lương": _fmt_he_so(latest.get("he_so_luong", "")),
                    "Tiền lương": _fmt_tien(latest.get("tien_luong", "")),
                    "Phụ cấp": _fmt_tien(latest.get("phu_cap", "")),
                    "Hệ số phụ cấp LD": _fmt_he_so(latest.get("pc_ld", "")),
                    "Tổng công": _fmt_tien(latest.get("tong_cong", "")),
                    "Loại": latest.get("loai", ""),
                    "Ghi chú": latest.get("ghi_chu", ""),
                }
                non_empty = {
                    k: v for k, v in fields.items()
                    if str(v or "").strip() not in ("", "—", "0 đ")
                }
                if non_empty:
                    cols = st.columns(2)
                    items = list(non_empty.items())
                    half = (len(items) + 1) // 2
                    with cols[0]:
                        for k, v in items[:half]:
                            st.markdown(f"**{k}:** {v}")
                    with cols[1]:
                        for k, v in items[half:]:
                            st.markdown(f"**{k}:** {v}")
                else:
                    st.info("Biến động gần nhất không có chi tiết số liệu.")
            else:
                st.info("Không có dữ liệu biến động lương.")

        st.markdown("#### 📋 Chọn loại thông báo")
        loai_selected = st.radio(
            "Loại thông báo",
            options=["Biên chế", "Hợp đồng", "Khác"],
            index=["Biên chế", "Hợp đồng", "Khác"].index(
                st.session_state.get("notice_loai_selected", loai_suggest)
                if st.session_state.get("notice_loai_selected", loai_suggest)
                in ("Biên chế", "Hợp đồng", "Khác")
                else loai_suggest
            ),
            key="notice_loai_radio",
            horizontal=True,
        )
        st.session_state["notice_loai_selected"] = loai_selected

        latest_map = {uid: _get_latest_change(rec) for uid, rec in data.items() if isinstance(rec, dict)}

        notice_body = _build_notice_body(
            ho_ten,
            thang,
            nam,
            loai_selected,
            latest,
        )
        st.markdown("#### 📄 Xem trước nội dung email")
        st.text_area("Nội dung email", value=notice_body, height=300, key="notice_preview_body")
        st.markdown("#### 👥 Chọn người nhận")

        preset_options = []
        preset_data = {}
        if email:
            label_1 = f"👤 Người vừa tìm thấy: {ho_ten}"
            preset_options.append(label_1)
            preset_data[label_1] = [{"uid": matched_uid, "ho_ten": ho_ten, "email": email}]
        phong_set = sorted({r2.get("don_vi_cong_tac_phong", "") for r2 in data.values() if isinstance(r2, dict) and r2.get("don_vi_cong_tac_phong")})
        for p in phong_set:
            label_p = f"🏢 Phòng: {p}"
            preset_options.append(label_p)
            recv_list = []
            for u2, r2 in data.items():
                if isinstance(r2, dict) and r2.get("don_vi_cong_tac_phong") == p and r2.get("email"):
                    recv_list.append({"uid": u2, "ho_ten": r2.get("ho_va_ten", u2), "email": r2.get("email")})
            preset_data[label_p] = recv_list
        loai_map = {"Biên chế": "Biên chế", "Hợp đồng": "Hợp đồng"}
        for loai_val, label_loai in loai_map.items():
            label_l = f"🏷️ Loại: {label_loai}"
            preset_options.append(label_l)
            recv_list = []
            for u2, r2 in data.items():
                if isinstance(r2, dict) and _get_latest_change(r2).get("loai") == loai_val and r2.get("email"):
                    recv_list.append({"uid": u2, "ho_ten": r2.get("ho_va_ten", u2), "email": r2.get("email")})
            preset_data[label_l] = recv_list
        label_all = "📋 Tất cả cán bộ"
        preset_options.append(label_all)
        recv_all = []
        for u2, r2 in data.items():
            if isinstance(r2, dict) and r2.get("email"):
                recv_all.append({"uid": u2, "ho_ten": r2.get("ho_va_ten", u2), "email": r2.get("email")})
        preset_data[label_all] = recv_all

        selected_preset = st.selectbox("Chọn nhóm người nhận", options=preset_options, key="notice_preset_select")
        recv_list = preset_data.get(selected_preset, [])
        if recv_list:
            st.info(f"Đã chọn **{len(recv_list)}** người nhận có email.")
            st.caption(", ".join([f"{r['ho_ten']} ({r['email']})" for r in recv_list[:5]]) + ("..." if len(recv_list) > 5 else ""))
        else:
            st.warning("⚠️ Nhóm này chưa có người nhận nào có email.")

        subject_default = f"[Lương tháng {thang}/{nam if thang or nam else ''}] Thông báo lương của {ho_ten}"
        subject = st.text_input("Tiêu đề email", value=subject_default, key="notice_subject")
        body = st.text_area("Nội dung email (có thể chỉnh sửa)", value=notice_body, height=350, key="notice_body")
        use_custom_for_single = (
            len(recv_list) == 1 and recv_list[0].get("uid") == matched_uid
        )
        if not use_custom_for_single:
            st.info(
                "Khi gửi cho nhóm, hệ thống tự tạo lại tiêu đề và nội dung "
                "từ dữ liệu của từng cán bộ nhận để tránh gửi nhầm thông tin lương."
            )

        if st.button("📧 Gửi thông báo lương", type="primary", key="btn_send_notice", width='stretch'):
            if not recv_list:
                st.warning("⚠️ Không có cán bộ nhận nào trong nhóm đã chọn.")
            else:
                sent_count = 0
                fail_count = 0
                for r in recv_list:
                    if use_custom_for_single:
                        recipient_subject, recipient_body = subject, body
                    else:
                        recipient_rec = data.get(r.get("uid"), {})
                        if not isinstance(recipient_rec, dict):
                            fail_count += 1
                            continue
                        recipient_subject, recipient_body = _build_personalized_notice(
                            r["uid"], recipient_rec, loai_selected
                        )
                    ok = _send_salary_email(
                        r["email"], recipient_subject, recipient_body
                    )
                    if ok:
                        sent_count += 1
                    else:
                        fail_count += 1
                if sent_count > 0:
                    st.success(f"✅ Đã gửi thông báo lương cho {sent_count} cán bộ.")
                if fail_count > 0:
                    st.error(f"❌ Không gửi được cho {fail_count} cán bộ.")
    else:
        if search_notice_lower:
            st.warning("Không tìm thấy cán bộ nào khớp với từ khóa tìm kiếm.")
        else:
            st.info("Nhập username hoặc fullname vào ô tìm kiếm ở trên để tra cứu và tạo thông báo lương.")
