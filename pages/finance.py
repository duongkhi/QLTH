# Trang Tài chính (Admin, Manager)
import streamlit as st
from config import UserContext
from ui.finance_module import render_finance_module


def render_finance(ctx: UserContext):
    """Trang quản lý tài chính."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.title("💰 Quản lý Tài chính")
    st.caption("Tổng hợp giải ngân · Quản lý đề tài · Sổ chứng từ · Trợ lý AI.")
    render_finance_module(ctx)
    st.markdown('</div>', unsafe_allow_html=True)
