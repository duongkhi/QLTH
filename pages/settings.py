# Trang Cài đặt hệ thống (Admin, Manager, User)
import streamlit as st
from config import UserContext
from ui.profile_ui import render_settings_page


def render_settings(ctx: UserContext):
    """Trang cài đặt hệ thống / cá nhân."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.title("⚙️ Cài đặt")
    st.caption(f"Tài khoản: **{ctx.username}** · Vai trò: **{ctx.role.upper()}**")
    render_settings_page(ctx)
    st.markdown('</div>', unsafe_allow_html=True)
