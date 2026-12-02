# Tab Tạo bảng lương tháng (trong trang Quản trị Lương)
import streamlit as st

from tabs.salary.utils import load_auth_config, save_auth_config
from skill_manager import run_skill, ensure_tao_bang_luong_thang_m20_skill, can_use_skill as _can_use_skill, add_allowed_user as _add_allowed_user
from datetime import datetime


def render_editor(ctx):
    """Hiển thị tab Tạo bảng lương tháng mới (Mẫu số 20)."""
    st.markdown("### 📅 Tạo bảng lương tháng mới (Mẫu số 20)")
    st.caption("Sao chép bảng tháng gần nhất, đổi tên và cập nhật từ database. Chỉ Admin/Manager/Kế toán được dùng.")

    st.info("💡 Tính năng chọn thư mục chỉ hoạt động khi chạy local trên máy tính. Trên Streamlit Cloud, vui lòng dùng tính năng tải lên file hoặc các chức năng khác trên trang này.")

    # Kiểm tra quyền
    user_role = getattr(ctx, "role", None) or st.session_state.get("role", "")
    can_create = user_role in ("admin", "manager", "ke_toan")

    if not can_create:
        st.warning("⚠️ Bạn không có quyền tạo bảng lương tháng.")
        return

    st.markdown("---")

    # Kiểm tra và cài đặt skill
    skill_name = "tao_bang_luong_thang_m20"
    has_skill = _can_use_skill(skill_name, ctx.username)

    if not has_skill:
        if st.button("⬇️ Tải/Cài đặt skill tạo bảng lương tháng", key="btn_install_skill", type="primary", width='stretch'):
            _add_allowed_user(skill_name, ctx.username)
            st.success(f"✅ Đã cài đặt skill '{skill_name}' cho bạn.")
            st.rerun()
    else:
        st.info(f"✅ Skill '{skill_name}' đã có sẵn cho bạn.")

    st.markdown("---")

    # Nut tao bang luong thang
    m_cols = st.columns([1, 1, 2])
    with m_cols[0]:
        m_thang = st.selectbox("Tháng", options=list(range(1, 13)), index=datetime.now().month - 1, key="m20_create_thang")
    with m_cols[1]:
        m_nam = st.selectbox("Năm", options=[datetime.now().year, datetime.now().year + 1], index=0, key="m20_create_nam")
    with m_cols[2]:
        st.write("")
        st.write("")

    if st.button("📋 Tạo bảng lương tháng", key="btn_tao_bang_luong", type="primary", width='stretch'):
        if not st.session_state.get("luong_folder_path"):
            st.error("❌ Vui lòng chọn thư mục quản lý bảng lương trước.")
        elif not has_skill:
            st.error("❌ Vui lòng cài đặt skill trước khi tạo bảng lương.")
        else:
            with st.spinner("⏳ Đang tạo bảng lương tháng..."):
                result = run_skill(
                    skill_name=skill_name,
                    args={
                        "thang": int(m_thang),
                        "nam": int(m_nam),
                        "folder_path": st.session_state["luong_folder_path"],
                    },
                    username=ctx.username,
                    allowed_profiles=ctx.allowed_profiles,
                )
            if "error" in result:
                if result.get("file_exists"):
                    st.warning(f"⚠️ {result['error']}")
                    if st.button("✅ Đồng ý ghi đè file", key="btn_ghi_de", type="primary"):
                        result2 = run_skill(
                            skill_name=skill_name,
                            args={
                                "thang": int(m_thang),
                                "nam": int(m_nam),
                                "folder_path": st.session_state["luong_folder_path"],
                                "overwrite": True,
                            },
                            username=ctx.username,
                            allowed_profiles=ctx.allowed_profiles,
                        )
                        if "error" in result2:
                            st.error(f"❌ {result2['error']}")
                        else:
                            st.success(f"✅ {result2['message']}")
                            st.info(f"File mới: {result2.get('dst_file', '')}")
                            st.info(f"Sửa: {result2.get('sua', 0)} | Giữ nguyên: {result2.get('bo', 0)}")
                            if result2.get("khong_tim_thay"):
                                st.warning(f"⚠️ Không tìm thấy: {', '.join(result2['khong_tim_thay'])}")
                else:
                    st.error(f"❌ {result['error']}")
            else:
                st.success(f"✅ {result['message']}")
                st.info(f"File nguồn: {result.get('src_file', '')}")
                st.info(f"File mới: {result.get('dst_file', '')}")
                st.info(f"Sửa: {result.get('sua', 0)} | Giữ nguyên: {result.get('bo', 0)}")
                if result.get("khong_tim_thay"):
                    st.warning(f"⚠️ Không tìm thấy: {', '.join(result['khong_tim_thay'])}")
