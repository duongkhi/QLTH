# Trang Quản lý Tri thức (Admin, Manager)
import streamlit as st
from config import UserContext
from ui.knowledge_ui import render_knowledge_ui


def render_knowledge(ctx: UserContext):
    """Trang quản lý tri thức / văn bản nội bộ."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.title("📚 Quản lý Tri thức Hệ thống")
    st.caption("Upload tài liệu PDF để AI trích xuất quy định lưu vào Database.")
    render_knowledge_ui(ctx)
    st.markdown('</div>', unsafe_allow_html=True)
