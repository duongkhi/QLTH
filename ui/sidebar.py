# ui/sidebar.py
# Sidebar bên trái: tài khoản, công cụ quản trị, chat box, dark mode toggle.
# Có nút thu gọn / mở sidebar. Chiếm khoảng 30% chiều rộng màn hình.
import streamlit as st
from config import UserContext, PAGE_PERMISSIONS, DEFAULT_PAGE_BY_ROLE
from ui.local_session import clear_local_session
from storage import load_user_profile, write_system_log
from ui.chat_ui import render_chat_section
from security import verify_password
from user_service import load_auth_config, compute_allowed_profiles
from name_mapping import sync_name_mapping


def _render_avatar(username: str | None, role: str, profile_key: str | None = None):
    """Hiển thị avatar (ảnh nếu có, ngược lại initials) + username + role."""
    avatar_b64 = None
    display_name = username or "Khách"

    if profile_key:
        try:
            prof = load_user_profile(profile_key) or {}
            avatar_b64 = prof.get("_avatar_b64")
            disp = (
                prof.get("ho_va_ten")
                or prof.get("ho_ten")
                or prof.get("full_name")
                or username
            )
            if disp:
                display_name = disp
        except Exception:
            pass

    if avatar_b64:
        st.markdown(
            f"<div style='text-align:center; margin-bottom:8px;'>"
            f"<img src='data:image/png;base64,{avatar_b64}' "
            f"class='avatar' /></div>",
            unsafe_allow_html=True,
        )
    else:
        parts = [p for p in str(display_name).strip().split() if p]
        if len(parts) >= 2:
            initials = (parts[0][0] + parts[-1][0]).upper()
        elif parts:
            initials = parts[0][:2].upper()
        else:
            initials = "CV"
        st.markdown(
            f"<div style='text-align:center; margin-bottom:8px;'>"
            f"<div class='avatar-initials'>{initials}</div></div>",
            unsafe_allow_html=True,
        )

    st.markdown(
        f"<div class='sb-account-name'>{display_name}</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<div class='sb-account-role'>{role.upper()}</div>",
        unsafe_allow_html=True,
    )


def _render_account_card(ctx: UserContext):
    """Render khung tài khoản (avatar + tên + vai trò) dạng card."""
    is_logged_in = st.session_state.get("logged_in", False)

    st.markdown('<div class="sb-account-card">', unsafe_allow_html=True)

    if not is_logged_in:
        _render_avatar(None, "guest", None)
    else:
        profile_key = ctx.own_profile or None
        _render_avatar(st.session_state.get("username", ""), ctx.role, profile_key)

    st.markdown("</div>", unsafe_allow_html=True)


def _render_auth_actions() -> None:
    """Hiển thị form đăng nhập trực tiếp trong sidebar (3 hàng: user, pass, nút sign in)."""
    st.markdown('<div style="height:4px;"></div>', unsafe_allow_html=True)
    with st.form("sidebar_login_form", clear_on_submit=False):
        u = st.text_input("Tên đăng nhập", key="sidebar_login_u", placeholder="Tên đăng nhập")
        p = st.text_input("Mật khẩu", type="password", key="sidebar_login_p", placeholder="Mật khẩu")
        submitted = st.form_submit_button("🔐 Đăng nhập", type="primary", width='stretch')
        if submitted:
            try:
                auth_config = load_auth_config()
            except Exception:
                auth_config = {"users": {}}
                st.error("⚠️ Không kết nối được cơ sở dữ liệu. Vui lòng kiểm tra mạng và thử lại.")
                return
            rec = auth_config.get("users", {}).get(u)
            if rec and verify_password(p, rec.get("password_hash", "")):
                st.session_state.update({
                    "logged_in": True, "username": u,
                    "last_username": u, "chat_history": [],
                    "auth_mode": "login", "active_module": "admin",
                    "_pending_profile_update": None,
                })
                clear_local_session()
                sync_name_mapping(compute_allowed_profiles(rec))
                write_system_log(u, "Đăng nhập", "OK")
                st.rerun()
            else:
                st.session_state.last_username = u
                write_system_log(u or "Ẩn danh", "Login failed", "Thất bại")
                st.error("Sai tài khoản hoặc mật khẩu!")
    st.markdown('<div style="height:4px;"></div>', unsafe_allow_html=True)
    st.caption("Chưa có tài khoản? Liên hệ Admin để đăng ký.")


def _render_logged_in_actions(ctx: UserContext):
    """Hiển thị các hành động sau khi đăng nhập (Setting, Đăng xuất)."""
    if st.button("⚙️ Setting Hồ Sơ", key="btn_sidebar_setting", width='stretch'):
        st.session_state.view_mode = "settings"
        st.rerun()

    st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)

    if st.button("🚪 Đăng xuất", key="btn_sidebar_logout", width='stretch'):
        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state["_prev_logged_user"] = ""
        st.session_state.view_mode = "institute_home"
        st.session_state.show_login_panel = False
        # Xóa dữ liệu nhạy cảm để tài khoản sau không dùng lại được.
        for _key in (
            "chat_history", "finance_chat", "_pending_profile_update",
            "upload_stage", "upload_extracted", "upload_detected_name",
            "upload_detected_dob", "salary_last_search", "salary_email_preview",
            "_run_skill_name", "_run_skill_description",
        ):
            st.session_state.pop(_key, None)
        st.session_state.chat_history = []
        st.session_state.finance_chat = []
        clear_local_session()
        st.rerun()


def _render_explore_navigation():
    """Điều hướng công khai dùng chung cho Guest và người đã đăng nhập."""
    current_mode = st.session_state.get("view_mode", "institute_home")
    col1, col2 = st.columns(2)
    with col1:
        if st.button(
            "🏛️ Trang chủ Viện",
            key="nav_institute_home",
            type="primary" if current_mode == "institute_home" else "secondary",
            use_container_width=True,
        ):
            st.session_state.view_mode = "institute_home"
            st.rerun()
    with col2:
        if st.button(
            "👤 Danh sách cán bộ",
            key="nav_public_profile",
            type="primary" if current_mode == "profile_list" else "secondary",
            use_container_width=True,
        ):
            st.session_state.view_mode = "profile_list"
            st.session_state.viewing_profile = ""
            st.rerun()


def _render_admin_tools(ctx: UserContext):
    """Hiển thị nhóm công cụ quản trị (admin/manager) gọn gàng trong expander, lưới 2 cột."""
    admin_buttons = [
        ("🏛️ Quản lý thông tin Viện", "institute_admin"),
        ("📤 Tải lên tài liệu", "document_upload"),
        ("💰 Quản trị kế toán", "workspace"),
        ("💰 Quản trị lương", "salary"),
        ("📦 Sản phẩm khoa học", "journal_admin"),
        ("🗄️ Quản lý dữ liệu", "data_management"),
    ]

    # Nút Quản trị người dùng chỉ hiển thị cho Admin
    if ctx.role == "admin":
        admin_buttons.insert(0, ("🛡️ Quản trị người dùng", "user_admin"))

    allowed_tools = ctx.allowed_tools or []
    MODE_TO_TOOL = {
        "institute_admin": "institute_admin",
        "document_upload": "document_upload",
        "workspace": "workspace",
        "salary": "salary",
        "journal_admin": "journal_admin",
        "data_management": "data_management",
        "user_admin": "user_admin",
    }
    with st.expander("🛠️ Quản trị & Nghiệp vụ", expanded=False):
        btn_cols = st.columns(2)
        for idx, (label, mode) in enumerate(admin_buttons):
            # Nút Sản phẩm khoa học (journal_admin) luôn hiển thị cho tất cả người dùng đã đăng nhập
            if mode == "journal_admin":
                pass  # Luôn hiển thị
            # Admin luôn thấy tất cả nút quản trị; các role khác lọc theo allowed_tools
            elif ctx.role != "admin":
                tool = MODE_TO_TOOL.get(mode)
                if tool and tool not in allowed_tools:
                    continue
            col = btn_cols[idx % 2]
            with col:
                if st.button(label, key=f"nav_{mode}", use_container_width=True):
                    st.session_state.view_mode = mode
                    st.session_state.pop("_run_skill_name", None)
                    st.session_state.pop("_run_skill_description", None)
                    st.rerun()


def _render_theme_toggle():
    """Nút bật/tắt chế độ sáng/tối."""
    _dm = st.session_state.get("dark_mode", False)
    _icon = "🌙" if not _dm else "☀️"
    _label = "Bật chế độ tối" if not _dm else "Bật chế độ sáng"
    if st.button(f"{_icon} {_label}", key="btn_theme_toggle", width='stretch'):
        st.session_state.dark_mode = not _dm
        st.rerun()


def _render_collapse_toggle(is_collapsed: bool):
    """Nút thu gọn / mở sidebar (phiên bản Streamlit button)."""
    icon = "›" if is_collapsed else "‹"
    label = "Mở menu" if is_collapsed else "Thu gọn menu"
    if st.button(f"{icon} {label}", key="btn_sidebar_collapse", width='stretch'):
        st.session_state.sidebar_collapsed = not is_collapsed
        st.rerun()


def render_sidebar(ctx: UserContext):
    """Render nội dung sidebar."""
    is_logged_in = st.session_state.get("logged_in", False)
    is_collapsed = bool(st.session_state.get("sidebar_collapsed", False))

    # Wrapper sidebar (.sb-container) để áp class collapsed
    collapsed_class = " sb-collapsed" if is_collapsed else " sb-open"
    st.markdown(
        f'<div class="sb-container{collapsed_class}">',
        unsafe_allow_html=True,
    )

    # Khi sidebar bị thu gọn: chỉ để lại nút mở lại, ẩn toàn bộ nội dung khác
    if is_collapsed:
        st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
        _render_collapse_toggle(is_collapsed)
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        st.caption("Phiên bản: **v2.0.1** · Hệ Thống Hồ Sơ & AI Agent")
        st.markdown("</div>", unsafe_allow_html=True)
        return

    # =========================================================
    # 1. TÀI KHOẢN
    # =========================================================
    st.markdown('<div class="sb-section">', unsafe_allow_html=True)
    st.markdown('<div class="sb-section-title">👤 Tài khoản</div>', unsafe_allow_html=True)
    _render_account_card(ctx)

    if not is_logged_in:
        _render_auth_actions()
    else:
        _render_logged_in_actions(ctx)

    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('<hr class="sb-divider">', unsafe_allow_html=True)

    # =========================================================
    # 2. KHÁM PHÁ (công khai cho mọi vai trò)
    # =========================================================
    st.markdown('<div class="sb-section">', unsafe_allow_html=True)
    st.markdown('<div class="sb-section-title">🧭 Khám phá</div>', unsafe_allow_html=True)
    _render_explore_navigation()
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('<hr class="sb-divider">', unsafe_allow_html=True)

    # =========================================================
    # 3. CÔNG CỦ QUẢN TRỊ (hiển thị theo quyền của từng user)
    # =========================================================
    if is_logged_in:
        # Tất cả người dùng đã đăng nhập đều thấy nhóm công cụ quản trị
        # Các nút cụ thể sẽ được lọc trong _render_admin_tools theo allowed_tools
        st.markdown('<div class="sb-section">', unsafe_allow_html=True)
        _render_admin_tools(ctx)
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown('<hr class="sb-divider">', unsafe_allow_html=True)

    # =========================================================
    # 4. CHẾ ĐỘ HIỂN THỊ (dark/light)
    # =========================================================
    st.markdown('<div class="sb-section">', unsafe_allow_html=True)
    st.markdown('<div class="sb-section-title">🎨 Giao diện</div>', unsafe_allow_html=True)
    _render_theme_toggle()
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown('<hr class="sb-divider">', unsafe_allow_html=True)

    # =========================================================
    # 5. CHAT BOX
    # =========================================================
    st.markdown('<div class="sb-section">', unsafe_allow_html=True)
    with st.expander("💬 Trợ lý AI (Chat)", expanded=False):
        render_chat_section(ctx)
    st.markdown('</div>', unsafe_allow_html=True)

    # =========================================================
    # 6. Nút thu gọn / mở (Streamlit button)
    # =========================================================
    _render_collapse_toggle(is_collapsed)

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
    st.caption("Phiên bản: **v2.0.1** · Hệ Thống Hồ Sơ & AI Agent")

    st.markdown("</div>", unsafe_allow_html=True)
