# Tab Nạp lương từ Excel (trong trang Quản trị Lương)
import streamlit as st


def render_import_excel(ctx):
    """Nhập liệu lương từ file Excel vào hệ thống.
    
    Lưu ý: Chức năng nạp Excel đã được tích hợp vào tab "📊 Tổng hợp".
    Tab này giữ lại để tương thích hoặc tách biệt sau này.
    """
    st.markdown("### 📤 Nhập liệu lương từ Excel")
    st.caption("File Excel có cấu trúc giống bảng tháng 11 (cột: Họ và tên, Email, Hệ số lương, Tổng cộng, ...).")

    st.info("📋 Tính năng nạp Excel đã được tích hợp trong tab '📊 Tổng hợp'. Bạn có thể dùng trực tiếp ở tab đó.")
