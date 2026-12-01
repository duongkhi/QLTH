# Trang Quản trị Lương (Admin, Manager, Kế toán)
import streamlit as st
from config import UserContext
from tabs.salary import render_overview, render_editor, render_notice, render_import_excel


def render_salary(ctx: UserContext):
    """Trang quản trị lương."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.title("💰 Quản trị Lương")
    st.caption("Chi Admin và Kế toán lương được truy cập.")

    tabs = st.tabs(["📊 Tổng hợp", "📅 Tạo bảng lương tháng", "📋 Thông báo lương"])

    with tabs[0]:
        render_overview(ctx)

    with tabs[1]:
        render_editor(ctx)

    with tabs[2]:
        render_notice(ctx)

    st.markdown('</div>', unsafe_allow_html=True)
