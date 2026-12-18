# ui/institute_admin_ui.py
# Giao diện quản lý thông tin cơ quan (Viện Vật lý - IOP) cho Admin / Manager
# Dữ liệu được lưu trữ trực tiếp trên Supabase (key: "institute_info"), cho phép cập nhật đồng bộ từ mọi máy.

from __future__ import annotations
import streamlit as st
from config import UserContext
from storage import load_json_from_db, save_json_to_db, write_system_log
from institute_data import INSTITUTE_DATA


def render_institute_admin(ctx: UserContext):
    """Giao diện quản trị và chỉnh sửa thông tin giới thiệu Viện Vật lý."""
    st.markdown("## 🏛️ Quản lý thông tin cơ quan (Viện Vật lý)")
    st.caption("Chỉnh sửa thông tin giới thiệu chung, ban lãnh đạo, các phòng ban trực thuộc và bảng tin. Dữ liệu được lưu trực tiếp lên cơ sở dữ liệu hệ thống.")

    # Kiểm tra quyền
    if ctx.role not in ("admin", "manager"):
        st.error("Bạn không có quyền truy cập chức năng này.")
        return

    # Tải dữ liệu hiện tại từ Supabase hoặc dùng mặc định
    current_data = load_json_from_db("institute_info")
    if not isinstance(current_data, dict) or not current_data:
        current_data = INSTITUTE_DATA

    with st.form("form_institute_info"):
        st.subheader("1. Thông tin chung cơ quan")
        col1, col2 = st.columns(2)
        with col1:
            name_vie = st.text_input("Tên Viện (Tiếng Việt)", value=current_data.get("name", {}).get("vie", "Viện Vật lý"))
            parent_vie = st.text_input("Cơ quan chủ quản (Tiếng Việt)", value=current_data.get("parent", {}).get("vie", "Viện Hàn lâm Khoa học và Công nghệ Việt Nam"))
            motto_vie = st.text_area("Lời đề từ / Sứ mệnh (Tiếng Việt)", value=current_data.get("motto", {}).get("vie", ""))
        with col2:
            name_eng = st.text_input("Tên Viện (Tiếng Anh)", value=current_data.get("name", {}).get("eng", "Institute of Physics (IOP)"))
            parent_eng = st.text_input("Cơ quan chủ quản (Tiếng Anh)", value=current_data.get("parent", {}).get("eng", "Vietnam Academy of Science and Technology (VAST)"))
            motto_eng = st.text_area("Lời đề từ / Sứ mệnh (Tiếng Anh)", value=current_data.get("motto", {}).get("eng", ""))

        st.subheader("2. Thông tin liên hệ văn phòng")
        office = current_data.get("office", {})
        o_col1, o_col2 = st.columns(2)
        with o_col1:
            addr = st.text_input("Địa chỉ", value=office.get("address", "Số 10 Đào Tấn, Ba Đình, Hà Nội"))
            phone = st.text_input("Số điện thoại", value=office.get("phone", "(+84 24) 38347953"))
        with o_col2:
            email = st.text_input("Email văn phòng", value=office.get("email", "office@iop.vast.vn"))
            website = st.text_input("Website chính thức", value=office.get("website", "https://iop.vast.vn"))

        st.subheader("3. Thống kê tổng quan")
        stats = current_data.get("stats", {})
        s_col1, s_col2, s_col3, s_col4 = st.columns(4)
        with s_col1:
            total_staff = st.number_input("Tổng cán bộ", value=int(stats.get("total_staff", 145)))
        with s_col2:
            prof_assocs = st.number_input("GS / PGS", value=int(stats.get("professors_assocs", 38)))
        with s_col3:
            phds = st.number_input("Tiến sĩ (PhDs)", value=int(stats.get("phds", 95)))
        with s_col4:
            prev_pubs = st.number_input("Công bố năm trước", value=int(stats.get("prev_year_publications", 128)))

        submitted = st.form_submit_button("💾 Lưu thay đổi thông tin", type="primary")
        if submitted:
            updated_data = dict(current_data)
            updated_data["name"] = {"vie": name_vie, "eng": name_eng}
            updated_data["parent"] = {"vie": parent_vie, "eng": parent_eng}
            updated_data["motto"] = {"vie": motto_vie, "eng": motto_eng}
            updated_data["office"] = {"address": addr, "phone": phone, "email": email, "website": website}
            updated_data["stats"] = {
                "total_staff": total_staff,
                "professors_assocs": prof_assocs,
                "phds": phds,
                "masters": stats.get("masters", 12),
                "prev_year_publications": prev_pubs,
            }

            save_json_to_db("institute_info", updated_data)
            write_system_log(ctx.username, "Cập nhật thông tin cơ quan (institute_info)", "SUCCESS")
            st.success("✅ Đã cập nhật thành công thông tin cơ quan lên hệ thống Supabase!")
            st.rerun()
