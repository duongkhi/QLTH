# Trang Quản trị Người dùng (chỉ Admin)
# Delegates đến hàm đầy đủ trong ui/user_admin_ui.py
import streamlit as st
from config import UserContext
from ui.user_admin_ui import render_user_admin_page


def render_user_admin(ctx: UserContext):
    """Trang quản trị người dùng & phân quyền."""
    render_user_admin_page(ctx)
