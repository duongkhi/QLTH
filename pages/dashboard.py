# Trang Dashboard (chỉ Admin / Manager)
import streamlit as st
from config import UserContext


def render_dashboard(ctx: UserContext):
    """Trang tổng quan quản trị."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.title("🛡️ Bảng điều khiển Quản trị")
    st.caption("Chào quản trị viên. Hãy chọn một tác vụ bên dưới để thực hiện.")

    tasks = [
        {
            "key": "user_admin",
            "icon": "👥",
            "title": "Quản trị người dùng",
            "desc": "Tạo tài khoản, phân quyền, đổi mật khẩu, xóa tài khoản.",
        },
        {
            "key": "salary",
            "icon": "💰",
            "title": "Quản trị lương",
            "desc": "Xem và quản lý hồ sơ lương, biến động lương, thông báo.",
        },
        {
            "key": "finance",
            "icon": "📊",
            "title": "Tài chính",
            "desc": "Quản lý đề tài, kinh phí, sổ chứng từ.",
        },
        {
            "key": "knowledge",
            "icon": "📚",
            "title": "Tri thức nội bộ",
            "desc": "Tra cứu quy chế, thông tư, định mức chi tiêu.",
        },
    ]

    st.markdown('<div class="responsive-grid">', unsafe_allow_html=True)
    for task in tasks:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.markdown(f"### {task['icon']} {task['title']}")
        st.caption(task["desc"])
        if st.button(
            f"Vào {task['title']}",
            key=f"goto_{task['key']}",
            width='stretch',
            type="primary",
        ):
            st.session_state.view_mode = task["key"]
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
