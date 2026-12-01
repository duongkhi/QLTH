# Trang Hồ sơ cá nhân (User xem chính mình, Admin/Manager xem mọi người)
import streamlit as st
from config import UserContext


def render_profile(ctx: UserContext):
    """Trang hồ sơ cá nhân."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.title("👤 Hồ sơ cá nhân")
    st.caption(f"Tài khoản: **{ctx.username}** · Vai trò: **{ctx.role.upper()}**")

    if ctx.own_profile:
        st.info(f"Hồ sơ gắn kết: **{ctx.own_profile}**")
        if st.button("👁️ Xem trang công khai", width='stretch'):
            st.session_state.viewing_profile = ctx.own_profile
            st.session_state.view_mode = "public_profile"
            st.rerun()
    else:
        st.warning("⚠️ Tài khoản của bạn chưa được gán hồ sơ cá nhân. Vui lòng liên hệ Admin.")

    st.markdown('</div>', unsafe_allow_html=True)
