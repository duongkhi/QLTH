# ui/profile_list.py
# Bảng thống kê danh sách cán bộ Viện Vật lý từ dữ liệu lương (salary_profiles).
# Hiển thị: Họ và tên; Đơn vị công tác (phòng); Email; Số điện thoại; Địa chỉ Office.
# Có tìm kiếm, sắp xếp theo cột, phân trang 10/trang.
# Nếu cán bộ có hồ sơ công khai thì bấm vào tên để chuyển sang trang public profile.
from __future__ import annotations

import unicodedata

import streamlit as st

from storage import (
    load_user_profile,
    get_all_existing_profiles,
)
from user_service import get_salary_profiles
from supabase_adapter import load_many
from config import UserContext

PAGE_SIZE = 10


def _norm(s: str) -> str:
    """Chuẩn hóa chuỗi để tìm kiếm/sắp xếp (bỏ dấu, lower, xóa khoảng trắng)."""
    if not s:
        return ""
    s = unicodedata.normalize("NFD", str(s))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.strip().lower().replace(" ", "")


def _build_profile_name_map() -> dict:
    """
    Quét tất cả hồ sơ công khai trên Supabase, tra về dict:
    {ten_ho_va_ten_chuan_hoa: profile_key}
    Dùng để map tên trong salary_profiles -> profile key (để bấm vào xem profile).
    """
    keys = get_all_existing_profiles()
    if not keys:
        return {}
    datas = load_many(list(keys))  # {key: data} loads all profiles in one query
    result = {}
    for pk, data in datas.items():
        if not isinstance(data, dict):
            continue
        ten = (
            data.get("ho_va_ten")
            or data.get("ho_ten")
            or data.get("full_name")
            or ""
        )
        if ten:
            result[_norm(ten)] = pk
    return result


def _get_active_salary_rows() -> list[dict]:
    """
    Lấy danh sách cán bộ có bảng lương (active) từ key 'salary_profiles'.
    Coi là active nếu có ít nhất 1 bản ghi trong lich_su_bien_dong_luong.
    """
    profiles = get_salary_profiles() or {}
    rows = []
    for key, rec in profiles.items():
        if not isinstance(rec, dict):
            continue
        lich_su = rec.get("lich_su_bien_dong_luong", [])
        if not lich_su:
            continue
        rows.append(
            {
                "salary_key": key,
                "ho_va_ten": rec.get("ho_va_ten", "") or key,
                "don_vi_phong": rec.get("don_vi_cong_tac_phong")
                or rec.get("don_vi_cong_tac", ""),
                "email": rec.get("email", ""),
            }
        )
    return rows


def _enrich_rows(rows: list[dict], profile_map: dict) -> None:
    """Bổ sung profile_key, so_dien_thoai, dia_chi_office vào mỗi row (in-place)."""
    for row in rows:
        pk = profile_map.get(_norm(row["ho_va_ten"]))
        row["profile_key"] = pk
        row["so_dien_thoai"] = ""
        row["dia_chi_office"] = ""
        if pk:
            prof = load_user_profile(pk) or {}
            row["so_dien_thoai"] = prof.get("so_dien_thoai", "")
            # Chi lay dia chi noi lam viec, KHONG lay dia chi thuong tru
            row["dia_chi_office"] = (
                prof.get("dia_chi_cong_tac", "")
                or prof.get("dia_chi_lam_viec", "")
                or prof.get("dia_chi_van_phong", "")
                or prof.get("dia_chi_cong_tac_con", "")
                or prof.get("dia_chi", "")
            )


def render_profile_list(ctx: UserContext):
    """Render trang thống kê danh sách cán bộ viện Vật lý."""
    st.markdown(
        '<div class="ui-card">'
        '<div class="ui-section-title">👤 Danh sách cán bộ Viện Vật lý</div>'
        '<div class="ui-muted">Dữ liệu lấy từ danh sách lương (salary_profiles). Chỉ hiển thị cán bộ đang có bảng lương active.</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    # --- Session state: tìm kiếm, sắp xếp, phân trang ---
    if "pb_search" not in st.session_state:
        st.session_state.pb_search = ""
    if "pb_sort" not in st.session_state:
        st.session_state.pb_sort = "ho_va_ten"
    if "pb_sort_desc" not in st.session_state:
        st.session_state.pb_sort_desc = False
    if "pb_page" not in st.session_state:
        st.session_state.pb_page = 1

    # --- Nạp dữ liệu ---
    profile_map = _build_profile_name_map()
    rows = _get_active_salary_rows()
    _enrich_rows(rows, profile_map)

    # --- Tìm kiếm nhanh ---
    search_q = st.text_input(
        "🔍 Tìm kiếm nhanh (họ tên, đơn vị, email, số điện thoại...)",
        value=st.session_state.pb_search,
        key="pb_search_input",
    )
    if search_q != st.session_state.pb_search:
        st.session_state.pb_search = search_q
        st.session_state.pb_page = 1

    q_norm = _norm(st.session_state.pb_search)
    if q_norm:
        filtered = []
        for r in rows:
            haystack = " ".join(
                [
                    r.get("ho_va_ten", ""),
                    r.get("don_vi_phong", ""),
                    r.get("email", ""),
                    r.get("so_dien_thoai", ""),
                    r.get("dia_chi_office", ""),
                ]
            )
            if q_norm in _norm(haystack):
                filtered.append(r)
        rows = filtered

    # --- Sắp xếp theo cột ---
    sort_key = st.session_state.pb_sort
    reverse = st.session_state.pb_sort_desc

    def _sort_val(r: dict) -> str:
        return _norm(r.get(sort_key, ""))

    try:
        rows.sort(key=_sort_val, reverse=reverse)
    except Exception:
        pass

    # --- Phân trang ---
    total = len(rows)
    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    if st.session_state.pb_page < 1:
        st.session_state.pb_page = 1
    if st.session_state.pb_page > total_pages:
        st.session_state.pb_page = total_pages

    start = (st.session_state.pb_page - 1) * PAGE_SIZE
    end = start + PAGE_SIZE
    page_rows = rows[start:end]

    # --- Header bảng + nút sắp xếp ---
    cols = st.columns([0.5, 2.2, 2.0, 2.2, 1.6, 2.6, 0.6])
    headers = [
        "STT",
        "Họ và tên",
        "Đơn vị (phòng)",
        "Email",
        "Số điện thoại",
        "Địa chỉ Office",
        "",
    ]
    sort_map = {
        "Họ và tên": "ho_va_ten",
        "Đơn vị (phòng)": "don_vi_phong",
        "Email": "email",
        "Số điện thoại": "so_dien_thoai",
        "Địa chỉ Office": "dia_chi_office",
    }
    for col, h in zip(cols, headers):
        with col:
            if h == "STT":
                st.markdown("**STT**")
            elif h == "":
                st.markdown("")
            else:
                active = st.session_state.pb_sort == sort_map.get(h, "")
                icon = " 🔽" if active and not st.session_state.pb_sort_desc else ""
                icon = " 🔼" if active and st.session_state.pb_sort_desc else icon
                if st.button(h + icon, key=f"sort_{h}", width="stretch"):
                    new_sort = sort_map.get(h, "ho_va_ten")
                    if st.session_state.pb_sort == new_sort:
                        st.session_state.pb_sort_desc = not st.session_state.pb_sort_desc
                    else:
                        st.session_state.pb_sort = new_sort
                        st.session_state.pb_sort_desc = False
                    st.session_state.pb_page = 1
                    st.rerun()

    st.markdown(
        "<hr style='margin:6px 0; border:none; border-top:1px solid var(--color-border);'>",
        unsafe_allow_html=True,
    )

    # --- Dòng dữ liệu ---
    for idx, r in enumerate(page_rows, start=start + 1):
        cols = st.columns([0.5, 2.2, 2.0, 2.2, 1.6, 2.6, 0.6])
        ten = r.get("ho_va_ten", "") or r.get("salary_key", "")
        dv = r.get("don_vi_phong", "") or "—"
        email = r.get("email", "") or "—"
        sdt = r.get("so_dien_thoai", "") or "—"
        office = r.get("dia_chi_office", "") or "—"

        with cols[0]:
            st.markdown(f"{idx}")
        with cols[1]:
            if r.get("profile_key"):
                if st.button(ten, key=f"profile_{r['salary_key']}_{idx}", width="stretch"):
                    st.session_state.view_mode = "public_profile"
                    st.session_state.viewing_profile = r["profile_key"]
                    st.rerun()
            else:
                st.markdown(ten)
        with cols[2]:
            st.markdown(dv)
        with cols[3]:
            st.markdown(email)
        with cols[4]:
            st.markdown(sdt)
        with cols[5]:
            st.markdown(office)
        with cols[6]:
            st.markdown("")

        st.markdown(
            "<hr style='margin:4px 0; border:none; border-top:1px solid var(--color-border);'>",
            unsafe_allow_html=True,
        )

    # --- Điều khiển phân trang ---
    st.markdown("<div style='margin-top:12px;'></div>", unsafe_allow_html=True)
    pc1, pc2, pc3 = st.columns([2, 3, 2])
    with pc1:
        if st.session_state.pb_page > 1:
            if st.button("⬅️ Trang trước", key="pb_prev", width="stretch"):
                st.session_state.pb_page -= 1
                st.rerun()
    with pc2:
        st.markdown(
            f"<div class='ui-pagination'><div class='page-info'>"
            f"Trang <strong>{st.session_state.pb_page}</strong> / <strong>{total_pages}</strong> · "
            f"Tổng <strong>{total}</strong> cán bộ"
            f"</div></div>",
            unsafe_allow_html=True,
        )
    with pc3:
        if st.session_state.pb_page < total_pages:
            if st.button("Trang sau ➡️", key="pb_next", width="stretch"):
                st.session_state.pb_page += 1
                st.rerun()
