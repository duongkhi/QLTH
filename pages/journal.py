# Trang Sản phẩm khoa học (Admin)
import streamlit as st
from config import UserContext
from ui.journal_admin_ui import render_journal_admin_page


def render_journal(ctx: UserContext):
    """Trang quản lý sản phẩm khoa học."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.title("🎓 Quản lý Sản phẩm khoa học")
    st.caption("Công bố, văn bằng, sách, giải thưởng.")
    render_journal_admin_page(ctx)
    st.markdown('</div>', unsafe_allow_html=True)
