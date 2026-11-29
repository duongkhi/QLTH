# Trang Gửi thông báo (đã hoàn thiện): lưu thông báo vào Supabase,
# hiển thị danh sách thông báo đã gửi, cho phép admin/manager gửi toàn bộ, nhóm hoặc cá nhân.
import streamlit as st
from datetime import datetime
from config import UserContext
from supabase_adapter import load_json_from_db, save_json_to_db

NOTIFICATIONS_KEY = "notifications"


def _load_notifications() -> list[dict]:
    data = load_json_from_db(NOTIFICATIONS_KEY) or {}
    return data.get("items", []) if isinstance(data, dict) else []


def _save_notifications(items: list[dict]) -> bool:
    return save_json_to_db(
        NOTIFICATIONS_KEY, {"items": items, "updated_at": datetime.now().isoformat()}
    )


def render_notification_page(ctx: UserContext):
    """Gửi thông báo đến người dùng trong hệ thống."""
    is_logged_in = st.session_state.get("logged_in", False)
    role = ctx.role if is_logged_in else "guest"

    if not is_logged_in or role not in ("admin", "manager"):
        st.error("🚫 Chỉ Quản trị viên / Quản lý mới có quyền gửi thông báo.")
        return

    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.title("📢 Gửi thông báo")
    st.caption("Gửi thông báo đến toàn bộ, nhóm hoặc cá nhân trong hệ thống.")

    target = st.selectbox(
        "Chọn đối tượng nhận:",
        ["Toàn bộ nhân viên", "Theo nhóm", "Cá nhân"],
        key="notif_target_select",
    )

    group_name = ""
    person_name = ""
    if target == "Theo nhóm":
        group_name = st.text_input("Nhập tên nhóm:", key="notif_group_input")
    elif target == "Cá nhân":
        person_name = st.text_input(
            "Nhập tên đăng nhập người nhận:", key="notif_person_input"
        )

    message = st.text_area("Nội dung thông báo:", height=180, key="notif_message_input")

    col_send, col_clear = st.columns([1, 1])
    with col_send:
        send_clicked = st.button("📨 Gửi thông báo", type="primary", width='stretch')
    with col_clear:
        clear_clicked = st.button("🗑️ Xóa lịch sử", type="secondary", width='stretch')

    if clear_clicked:
        if _save_notifications([]):
            st.success("✅ Đã xóa toàn bộ lịch sử thông báo.")
        else:
            st.error("❌ Không xóa được lịch sử thông báo.")
        st.rerun()

    if send_clicked:
        if not message.strip():
            st.error("Vui lòng nhập nội dung thông báo.")
        else:
            now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
            item = {
                "id": f"N{int(datetime.now().timestamp())}",
                "time": now,
                "sender": ctx.username,
                "sender_role": role,
                "target_type": target,
                "target_group": group_name if target == "Theo nhóm" else "",
                "target_person": person_name if target == "Cá nhân" else "",
                "message": message.strip(),
                "read_by": [],
            }
            items = _load_notifications()
            items.insert(0, item)
            if _save_notifications(items):
                st.success("✅ Đã gửi thông báo thành công.")
            else:
                st.error("❌ Không gửi được thông báo. Vui lòng thử lại.")
            st.rerun()

    st.markdown("---")
    st.subheader("📜 Lịch sử thông báo đã gửi")
    items = _load_notifications()
    if not items:
        st.info("Chưa có thông báo nào được gửi.")
    else:
        for it in items[:20]:
            with st.container(border=True):
                c1, c2 = st.columns([6, 1])
                with c1:
                    st.markdown(
                        f"**{it['time']}** · @{it['sender']} ({it['sender_role']}) · "
                        f"🎯 {it['target_type']}"
                        + (f" - {it['target_group']}" if it["target_group"] else "")
                        + (f" - @{it['target_person']}" if it["target_person"] else "")
                    )
                    st.markdown(it["message"])
                with c2:
                    st.caption(f"#{it['id']}")
        if len(items) > 20:
            st.caption(f"Hiển thị 20 trong tổng số {len(items)} thông báo.")

    st.markdown('</div>', unsafe_allow_html=True)
