# ui/user_admin_ui.py
import json
import streamlit as st
from config import UserContext, SYSTEM_TOOLS, DON_VI_PHONG_DANH_SACH, DON_VI_CONG_TAC_VIEN, DON_VI_CONG_TAC_TONG
from user_service import (
    load_auth_config, admin_create_user, admin_update_user,
    admin_reset_password, admin_delete_user, validate_username,
)
from storage import get_all_existing_profiles, load_json_from_db, save_json_to_db, load_user_profile, save_user_profile
from security import hash_password, detect_name_from_data
from profile_service import sync_publications_index, merge_and_save
from docx_utils import extract_profile_document, smart_truncate, ScannedPdfError
from ai_client import call_model_json, has_gemini_api_key, generate_gemini_text_real
from ui.upload_common import _parse_json_from_ai


def _extract_name_from_extracted(extracted: dict) -> str | None:
    """Lấy họ tên từ dữ liệu trích xuất (ưu tiên ho_va_ten, fallback full_name/ho_ten)."""
    if not isinstance(extracted, dict):
        return None
    return (
        extracted.get("ho_va_ten")
        or extracted.get("full_name")
        or extracted.get("ho_ten")
    )


def _normalize_name(s: str | None) -> str:
    if not s:
        return ""
    return str(s).strip().lower()


def _default_public_fields_for_new_profile(data: dict) -> list[str]:
    """Hồ sơ mới chỉ công khai họ tên, mọi trường khác mặc định riêng tư."""
    return ["ho_va_ten"] if data.get("ho_va_ten") else []


def _render_upload_section(
    ctx: UserContext,
    target_username: str,
    target_fullname: str | None,
    key_prefix: str,
    stage_key: str,
) -> dict | None:
    """
    Render khung upload file CV/PDF/DOCX, trích xuất thông tin và kiểm tra fullname.
    Trả về dict dữ liệu trích xuất nếu đã xác nhậnOK, hoặc None nếu chưa sẵn sàng lưu.
    """
    import streamlit as st

    extracted = None

    # Stage None: hiển thị nút upload
    if st.session_state.get(stage_key) is None:
        upf = st.file_uploader(
            "📎 Tải lên file CV / Lý lịch (.docx, .pdf)",
            type=["docx", "pdf"],
            key=f"{key_prefix}_uploader",
        )
        if upf:
            st.session_state[f"{key_prefix}_bytes"] = upf.getvalue()
            st.session_state[f"{key_prefix}_name"] = upf.name
            st.session_state[stage_key] = "processing"
            st.rerun()
        return None

    # Stage processing: đọc file + gọi AI trích xuất
    if st.session_state.get(stage_key) == "processing":
        if not has_gemini_api_key():
            st.error("⚠️ Chưa cấu hình GEMINI_API_KEY. Không thể trích xuất từ file.")
            st.session_state[stage_key] = None
            return None

        prog = st.progress(10, text="📄 Đang đọc file...")
        try:
            raw_bytes = st.session_state.get(f"{key_prefix}_bytes")
            filename = st.session_state.get(f"{key_prefix}_name", "profile.docx")
            raw = smart_truncate(extract_profile_document(raw_bytes, filename))
            prog.progress(30, text="🤖 AI đang trích xuất thông tin...")

            prompt = (
                "Trích xuất TOÀN BỘ thông tin cá nhân và khoa học từ văn bản sau thành JSON "
                "(key viết thường, gạch dưới, tiếng Việt không dấu). Trường nào không có trong văn bản thì để null hoặc bỏ qua (KHÔNG ghi chữ 'không').\\n"
                "Bắt buộc có:\\n"
                "- 'ho_va_ten', 'hoc_ham', 'hoc_vi', 'chuc_vu', 'don_vi_cong_tac', 'ngay_sinh' (DD/MM/YYYY) nếu có.\\n"
                "- 'huong_nghien_cuu': đoạn mô tả hướng nghiên cứu chính nếu có.\\n"
                "- 'cong_bo': danh sách mảng các công trình/bài báo khoa học "
                "(mỗi phần tử là dict {\\\"ten_bai_bao\\\", \\\"tac_gia\\\", \\\"tap_chi\\\", \\\"nam\\\"}).\\n"
                "- 'de_tai': danh sách mảng các đề tài nghiên cứu "
                "(mỗi phần tử là dict {\\\"ten_de_tai\\\", \\\"ma_so\\\", \\\"vai_tro\\\", \\\"thoi_gian\\\", \\\"trang_thai\\\"}).\\n\\n"
                f'Văn bản:\\n\\"\\"\\"{raw}\\"\\"\\"'
            )
            jt, model_name = generate_gemini_text_real(prompt)
            if not jt:
                st.error("❌ Không trích xuất được thông tin từ file qua Gemini.")
                st.session_state[stage_key] = None
                return None
            extracted = _parse_json_from_ai(jt)
            prog.progress(100, text="✅ Hoàn tất trích xuất")

            st.session_state[f"{key_prefix}_extracted"] = extracted
            st.session_state[stage_key] = "review"
            st.rerun()

        except ScannedPdfError:
            prog.empty()
            st.warning(
                "⚠️ **File PDF này là bản scan ảnh (không có lớp văn bản).**\\n\\n"
                "👉 Vui lòng dùng [iLovePDF OCR PDF](https://www.ilovepdf.com/ocr-pdf) "
                "(chọn ngôn ngữ **Vietnamese**) để tạo lớp văn bản trước khi upload lại."
            )
            if st.button("🔄 Chọn file khác", key=f"{key_prefix}_retry"):
                st.session_state[stage_key] = None
                st.rerun()
            return None
        except Exception as e:
            prog.empty()
            st.error(f"Lỗi đọc file: {e}")
            st.session_state[stage_key] = None
            return None

    # Stage review: hiển thị dữ liệu trích xuất, kiểm tra fullname, nút xác nhận
    if st.session_state.get(stage_key) == "review":
        extracted = st.session_state.get(f"{key_prefix}_extracted") or {}
        filename = st.session_state.get(f"{key_prefix}_name", "file")

        st.success(f"✅ Trích xuất được **{len(extracted)} trường** từ '{filename}'.")

        with st.expander("👁️ Xem dữ liệu trích xuất từ file", expanded=True):
            st.json(extracted)

        # Kiểm tra fullname
        extracted_name = _extract_name_from_extracted(extracted)
        target_name_norm = _normalize_name(target_fullname)
        extracted_name_norm = _normalize_name(extracted_name)
        name_mismatch = bool(target_name_norm and extracted_name_norm and target_name_norm != extracted_name_norm)

        if name_mismatch:
            st.error(
                f"⚠️ **Họ tên trong tài liệu ({extracted_name or 'không rõ'}) khác với tên người dùng ({target_fullname or 'chưa có'}).**\\n"
                "Nếu bạn vẫn muốn bổ sung thông tin từ tài liệu này vào hồ sơ, vui lòng xác nhận dưới đây."
            )
            confirm = st.button(
                "✅ Xác nhận bổ sung dù họ tên khác",
                key=f"{key_prefix}_confirm",
                type="secondary",
            )
            if not confirm:
                st.info("Dữ liệu từ file **chưa được lưu** vào hồ sơ cho đến khi bạn xác nhận.")
                return None
            # Đã confirm -> tiếp tục lưu bên dưới

        # Nút áp dụng dữ liệu vào hồ sơ
        c_apply, c_cancel = st.columns(2)
        with c_apply:
            if st.button("💾 Áp dụng vào hồ sơ", key=f"{key_prefix}_apply", type="primary"):
                st.session_state[stage_key] = None
                st.session_state.pop(f"{key_prefix}_bytes", None)
                st.session_state.pop(f"{key_prefix}_name", None)
                st.session_state.pop(f"{key_prefix}_extracted", None)
                return extracted
        with c_cancel:
            if st.button("❌ Hủy", key=f"{key_prefix}_cancel", type="secondary", width='stretch'):
                st.session_state[stage_key] = None
                st.session_state.pop(f"{key_prefix}_bytes", None)
                st.session_state.pop(f"{key_prefix}_name", None)
                st.session_state.pop(f"{key_prefix}_extracted", None)
                st.rerun()

        return None

    return None


def _render_skill_distribution(ctx: UserContext, uname: str, urec: dict):
    """
    Phân bố skill cho một user: liệt kê skill theo nhóm, toggle enable/disable.
    Nếu enable, skill sẽ hiện ở sidebar của user đó.

    Logic nút Chọn hết / Bỏ chọn hết:
    - Mỗi nhóm có trạng thái nút riêng (select_all_state) lưu trong session_state.
    - Chỉ khi bấm nút Chọn hết/Bỏ chọn hết mới đổi trạng thái tất cả checkbox trong nhóm.
    - Khi tick checkbox đơn lẻ: KHÔNG thay đổi trạng thái/nút Chọn hết/Bỏ chọn hết.
    - Khi bấm Lưu: kiểm tra trạng thái thực tế để đồng bộ nhãn nút cho lần sau.
    """
    from skill_manager import (
        get_user_skill_tree, get_skill_tree_config, load_skills_registry,
        add_skill_to_user_tree, remove_skill_from_user_tree,
        add_allowed_user, remove_allowed_user,
    )
    from config import SKILL_GROUPS
    from skills.groups.accounting import SKILL_LIST as ACCT_SKILLS
    from skills.groups.salary import SKILL_LIST as SAL_SKILLS
    from skills.groups.insurance import SKILL_LIST as INS_SKILLS
    from skills.groups.document import SKILL_LIST as DOC_SKILLS

    group_map = {
        "accounting": ACCT_SKILLS,
        "salary": SAL_SKILLS,
        "insurance": INS_SKILLS,
        "document": DOC_SKILLS,
    }

    # Skill đã enable của user (từ skill tree trên Supabase)
    user_tree = get_user_skill_tree(uname)
    enabled_names = set()
    for g in user_tree:
        for s in g.get("skills", []):
            enabled_names.add(s["name"])

    # Khởi tạo desired state trong session_state (dựa trên Supabase)
    desired_key = f"skill_desired_{uname}"
    if desired_key not in st.session_state:
        st.session_state[desired_key] = {
            sn: (sn in enabled_names)
            for gkey, skills in group_map.items()
            for s in skills
            for sn in [s["name"]]
        }

    desired = st.session_state[desired_key]

    st.markdown("---")
    with st.expander(f"🎯 Phân bố skill cho {uname}", expanded=True):
        st.caption("Bật/tắt skill cho phép user này dùng. Skill được enable sẽ hiện ở sidebar của user.")

        any_changed = False
        for gkey, ginfo in SKILL_GROUPS.items():
            skills = group_map.get(gkey, [])
            if not skills:
                continue
            with st.expander(f"📦 {ginfo['label']}", expanded=False):
                st.markdown("")
                for s in skills:
                    sn = s["name"]
                    label = s.get("label", sn)
                    cur_val = desired.get(sn, False)
                    new_val = st.checkbox(label, value=cur_val, key=f"skill_cb_{uname}_{sn}")
                    if new_val != cur_val:
                        desired[sn] = new_val
                        any_changed = True

        st.markdown("")
        c_save, c_info = st.columns([1, 3])
        with c_save:
            if st.button("💾 Lưu phân bố skill", key=f"save_skills_{uname}", type="primary", width='stretch'):
                failures = []
                tree_config = get_skill_tree_config(uname)
                tree_names = {
                    sn for names in tree_config.values() for sn in names
                }
                registry = load_skills_registry()
                for sn, want_on in desired.items():
                    target_group = None
                    for gkey2, skills in group_map.items():
                        if any(s["name"] == sn for s in skills):
                            target_group = gkey2
                            break
                    try:
                        allowed = registry.get(sn, {}).get("allowed_users", [])
                        if want_on:
                            if sn not in tree_names and not add_skill_to_user_tree(
                                uname, sn, folder=target_group or "Khác"
                            ):
                                failures.append(f"{sn}: không thêm được vào cây Skill")
                            if uname not in allowed and not add_allowed_user(sn, uname):
                                failures.append(f"{sn}: không cấp được quyền chạy")
                        else:
                            if sn in tree_names and not remove_skill_from_user_tree(uname, sn):
                                failures.append(f"{sn}: không xóa được khỏi cây Skill")
                            if uname in allowed and not remove_allowed_user(sn, uname):
                                failures.append(f"{sn}: không thu hồi được quyền chạy")
                    except Exception as exc:
                        failures.append(f"{sn}: {exc}")

                # Đọc lại sau khi lưu để giao diện phản ánh dữ liệu thực tế.
                user_tree = get_user_skill_tree(uname)
                enabled_names = {
                    s["name"]
                    for g in user_tree
                    for s in g.get("skills", [])
                }
                st.session_state[desired_key] = {
                    sn: (sn in enabled_names)
                    for gkey2, skills in group_map.items()
                    for s in skills
                    for sn in [s["name"]]
                }
                if failures:
                    st.error("Một số quyền chưa được lưu: " + " | ".join(failures))
                    return
                st.success("✅ Đã lưu phân bố skill và quyền chạy.")
                st.rerun()
        with c_info:
            st.caption("Có thay đổi sẽ hiện nút Lưu ngay bên trái." if any_changed else "Chưa có thay đổi nào.")


def render_user_admin_page(ctx: UserContext):
    """Quản trị người dùng & phân quyền. Chỉ Admin được truy cập."""
    if not st.session_state.get("logged_in", False):
        st.error("🚫 Bạn chưa đăng nhập. Vui lòng đăng nhập để tiếp tục.")
        return
    if ctx.role != "admin":
        st.error("🚫 Chỉ quản trị viên (Admin) mới có quyền truy cập trang Quản trị Người Dùng.")
        return
    if not ctx.username:
        st.error("🚫 Không xác định được tài khoản đang đăng nhập.")
        return

    st.title("🛡️ Quản Trị Người Dùng & Phân Quyền")
    st.caption("Admin mặc định có toàn bộ công cụ; Manager và User được tùy chỉnh thêm/bớt từng công cụ")

    st.markdown(
        """
        <style>
        div[data-testid="stButton"] button[kind="primary"][disabled] {
            background-color: #2563eb !important; border-color: #2563eb !important;
            color: #ffffff !important; opacity: 1 !important;
        }
        div[data-testid="stButton"] button[kind="secondary"] {
            background-color: #f3f4f6 !important; border-color: #d1d5db !important;
            color: #374151 !important; opacity: 1 !important;
        }
        div[data-testid="stButton"] button[kind="secondary"]:hover {
            background-color: #e5e7eb !important; border-color: #9ca3af !important;
        }
        div[data-testid="stSelectbox"] > div[data-baseweb="select"] { max-width: 340px !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    auth_data = load_auth_config()
    users = auth_data.get("users", {})
    all_profiles = sorted(k for k in users.keys() if k != "salary_profiles")
    catalog_display_names = load_json_from_db("catalog_display_names") or {}
    if not isinstance(catalog_display_names, dict):
        catalog_display_names = {}

    def _prof_label(profile_key: str) -> str:
        return catalog_display_names.get(profile_key, profile_key)

    # --- Tạo user mới ---
    with st.expander("➕ Tạo tài khoản mới", expanded=False):
        # Thông tin cơ bản
        c1, c2 = st.columns(2)
        new_u = c1.text_input("Tên đăng nhập *", key="new_user_u")
        new_pw = c2.text_input("Mật khẩu *", type="password", key="new_user_pw")
        c3, c4 = st.columns(2)
        new_fullname = c3.text_input("Họ và tên", key="new_user_fullname")
        new_donvi = c4.selectbox("Đơn vị công tác (phòng)", options=DON_VI_PHONG_DANH_SACH, key="new_user_donvi")
        new_email = st.text_input("Email", key="new_user_email")

        new_r = st.selectbox("Vai trò:", ["user", "manager", "admin"], key="new_user_role")

        # Cấp quyền công qua các nút toggle (giống sửa quyền)
        st.markdown("**Cấp quyền công cụ:**")
        is_admin_role = (new_r == "admin")
        default_tools = list(SYSTEM_TOOLS.keys()) if is_admin_role else []
        temp_new_key = "temp_new_user_tools"
        if temp_new_key not in st.session_state:
            st.session_state[temp_new_key] = list(default_tools)
        tool_items = list(SYSTEM_TOOLS.items())
        n_col = 3
        rows = (len(tool_items) + n_col - 1) // n_col
        for r_idx in range(rows):
            cols = st.columns(n_col)
            for c_idx in range(n_col):
                idx = r_idx * n_col + c_idx
                if idx >= len(tool_items):
                    break
                tool_key, tool_label = tool_items[idx]
                with cols[c_idx]:
                    is_selected = tool_key in st.session_state[temp_new_key]
                    btn_type = "primary" if is_selected else "secondary"
                    if st.button(tool_label, key=f"new_tool_toggle_{tool_key}",
                                 type=btn_type, width='stretch', help=f"Bật/tắt {tool_label}"):
                        if is_selected:
                            st.session_state[temp_new_key].remove(tool_key)
                        else:
                            st.session_state[temp_new_key].append(tool_key)
                        st.rerun()
        if is_admin_role:
            st.caption("🛡️ Admin có toàn bộ công cụ.")

        st.markdown("---")

        # Liên kết hồ sơ cá nhân (đặt xuống dưới)
        prof_opts_new = ["Tạo mới"] + all_profiles
        selected_prof_new = st.selectbox(
            "Liên kết hồ sơ cá nhân:",
            options=prof_opts_new,
            index=0,
            key="new_user_select_prof",
            format_func=lambda k: "Tạo mới" if k == "Tạo mới" else _prof_label(k),
        )

        # --- Upload file CV / Lý lịch ---
        uploaded_extracted = _render_upload_section(
            ctx=ctx,
            target_username=new_u,
            target_fullname=new_fullname,
            key_prefix="new_user_upload",
            stage_key="new_user_upload_stage",
        )

        st.markdown("---")

        # Nút Lưu & Hủy cùng hàng dưới cùng
        missing_fields = []
        if not new_u:
            missing_fields.append("Tên đăng nhập")
        if not new_pw:
            missing_fields.append("Mật khẩu")
        if len(new_pw) > 0 and len(new_pw) < 4:
            missing_fields.append("Mật khẩu ≥ 4 ký tự")
        if missing_fields:
            st.markdown(
                '<div style="color:#dc2626 !important;font-weight:bold;font-size:0.9rem !important;margin-top:4px;">'
                '⚠️ Cần điền đầy đủ: ' + ", ".join(missing_fields) + "</div>",
                unsafe_allow_html=True,
            )
        btn_disabled = bool(missing_fields)

        save_cols = st.columns([1, 1])
        with save_cols[0]:
            if st.button("💾 Lưu", key="btn_new_user_save", type="primary",
                         disabled=btn_disabled, width='stretch'):
                ok, msg = validate_username(new_u)
                if not ok:
                    st.error(msg)
                elif len(new_pw) < 4:
                    st.error("Mật khẩu phải ≥ 4 ký tự.")
                else:
                    prof_val = None if selected_prof_new == "Tạo mới" else selected_prof_new
                    tools_val = list(SYSTEM_TOOLS.keys()) if is_admin_role else st.session_state[temp_new_key]
                    ok2, msg2 = admin_create_user(
                        new_u, new_pw, new_r, prof_val, tools_val,
                    )
                    if ok2:
                        # Áp dụng dữ liệu từ file upload (nếu có)
                        if uploaded_extracted:
                            if prof_val:
                                prof_data = load_user_profile(prof_val) or {}
                                for k, v in uploaded_extracted.items():
                                    if k in ("mat_khau_moi",):
                                        continue
                                    if v not in (None, "", [], {}):
                                        prof_data[k] = v
                                # Ghi họ tên từ upload nếu chưa có
                                if not new_fullname and uploaded_extracted.get("ho_va_ten"):
                                    prof_data["ho_va_ten"] = uploaded_extracted["ho_va_ten"]
                                pub = set(prof_data.get("_public_fields", []))
                                prof_data["_public_fields"] = list(pub)
                                if not save_user_profile(prof_val, prof_data):
                                    st.error(f"Tài khoản đã tạo nhưng không lưu được hồ sơ '{prof_val}'.")
                                    return
                            else:
                                # Nếu chưa có profile, tạo profile mới từ dữ liệu upload
                                new_prof_data = {k: v for k, v in uploaded_extracted.items() if k not in ("mat_khau_moi",)}
                                if new_fullname:
                                    new_prof_data["ho_va_ten"] = new_fullname
                                if new_donvi:
                                    new_prof_data["don_vi_cong_tac_phong"] = new_donvi
                                if new_email:
                                    new_prof_data["email"] = new_email
                                # Chỉ họ tên là thông tin nhận diện tối thiểu;
                                # các trường khác phải được bật Public chủ động.
                                new_prof_data["_public_fields"] = (
                                    _default_public_fields_for_new_profile(new_prof_data)
                                )
                                if not save_user_profile(new_u, new_prof_data):
                                    st.error(f"Tài khoản đã tạo nhưng không lưu được hồ sơ '{new_u}'.")
                                    return
                                prof_val = new_u

                        # Cập nhật thông tin cá nhân từ form nhập tay (nếu có own_profile)
                        if prof_val:
                            prof_data = load_user_profile(prof_val) or {}
                            if new_fullname:
                                prof_data["ho_va_ten"] = new_fullname
                            if new_donvi:
                                prof_data["don_vi_cong_tac_phong"] = new_donvi
                            if new_email:
                                prof_data["email"] = new_email
                            pub = set(prof_data.get("_public_fields", []))
                            prof_data["_public_fields"] = list(pub)
                            if not save_user_profile(prof_val, prof_data):
                                st.error(f"Tài khoản đã tạo nhưng không lưu được hồ sơ '{prof_val}'.")
                                return
                        st.success(msg2)
                        # Xóa trạng thái tạm và đóng form tạo mới
                        st.session_state.pop(temp_new_key, None)
                        st.session_state.pop("new_user_upload_stage", None)
                        st.session_state.pop("new_user_upload_bytes", None)
                        st.session_state.pop("new_user_upload_name", None)
                        st.session_state.pop("new_user_upload_extracted", None)
                        st.rerun()
                    else:
                        st.error(msg2)
        with save_cols[1]:
            if st.button("❌ Hủy", key="btn_new_user_cancel", type="secondary", width='stretch'):
                st.session_state.pop(temp_new_key, None)
                st.rerun()
    st.markdown("---")
    c_stat, c_search = st.columns([3, 2])
    with c_stat:
        st.subheader(f"📋 Danh sách tài khoản ({len(users)})")
    with c_search:
        search_q = st.text_input(
            "🔍 Tìm tên người dùng",
            value=st.session_state.get("user_admin_search", ""),
            placeholder="Nhập tên hoặc username...", key="user_admin_search_input",
            label_visibility="collapsed",
        )
    st.session_state["user_admin_search"] = search_q
    search_lower = (search_q or "").strip().lower()
    filtered_users = {}
    if search_lower:
        for uname, urec in users.items():
            if urec.get("role") == "admin":
                continue
            prof_data = load_user_profile(urec.get("own_profile") or uname) or {}
            disp = prof_data.get("ho_va_ten") or prof_data.get("ho_ten") or prof_data.get("full_name") or uname
            if search_lower in uname.lower() or search_lower in disp.lower():
                filtered_users[uname] = urec
    else:
        filtered_users = {k: v for k, v in users.items() if v.get("role") != "admin"}
    display_users = {}
    if not filtered_users:
        st.info("Không tìm thấy tài khoản nào khớp với từ khóa tìm kiếm.")
    else:
        if not search_lower:
            # Mặc định chỉ hiển thị 1 user đầu tiên, còn lại tìm qua ô tìm kiếm
            first_uname = next(iter(filtered_users))
            first_prof = load_user_profile(filtered_users[first_uname].get("own_profile") or first_uname) or {}
            first_disp = first_prof.get("ho_va_ten") or first_prof.get("ho_ten") or first_prof.get("full_name") or first_uname
            display_users = {first_uname: filtered_users[first_uname]}
            st.caption(f"Mặc định hiển thị: {first_disp} (@{first_uname}) — dùng ô tìm kiếm ở trên để xem tài khoản khác.")
        else:
            display_users = filtered_users
            st.caption(f"Tìm thấy {len(filtered_users)} tài khoản")

    for uname, urec in display_users.items():
        profile_key = urec.get("own_profile") or uname
        prof_data = load_user_profile(profile_key) or {}
        avatar_b64 = prof_data.get("_avatar_b64")
        display_name = prof_data.get("ho_va_ten") or prof_data.get("ho_ten") or prof_data.get("full_name") or uname
        user_role = urec.get("role", "user")
        cur_tools = [t for t in urec.get("allowed_tools", []) if t in SYSTEM_TOOLS]
        cur_own_profile = urec.get("own_profile") or ""

        role_icon_map = {"admin": "🛡️", "manager": "💼", "user": "👤"}
        role_color_map = {"admin": "#1f2937", "manager": "#1d4ed8", "user": "#8b5cf6"}
        default_icon = role_icon_map.get(user_role, "👤")
        default_color = role_color_map.get(user_role, "#8b5cf6")

        # --- Thông tin rút gọn (luôn hiển thị) ---
        st.markdown('<div class="card">', unsafe_allow_html=True)
        c_av, c_info = st.columns([0.9, 4.2], vertical_alignment="center")
        with c_av:
            if avatar_b64:
                st.markdown(f'<img src="data:image/png;base64,{avatar_b64}" style="width:72px !important;height:72px !important;border-radius:50% !important;object-fit:cover;" />', unsafe_allow_html=True)
            else:
                st.markdown(f'<div style="width:72px !important;height:72px !important;border-radius:50% !important;background:#f3f4f6;display:flex;align-items:center;justify-content:center;font-size:34px !important;color:{default_color} !important;">{default_icon}</div>', unsafe_allow_html=True)
        with c_info:
            st.markdown(f"**{display_name}**")
            st.caption(f"@{uname} · {user_role.upper()}")
            if cur_tools:
                tool_labels = [SYSTEM_TOOLS[t] for t in cur_tools]
                st.markdown("**Quyền:** " + " · ".join(tool_labels))
            else:
                st.caption("Quyền: (chưa có công cụ nào)")

        st.markdown("---")

        # ========================================================
        # 3 TAB CẠNH NHAU: SỬA QUYỀN | CHỈNH SỬA THÔNG TIN | PHÂN BỐ SKILL
        # ========================================================
        tab_info, tab_rights, tab_skill = st.tabs([
            "📝 Chỉnh sửa thông tin",
            "🔧 Quyền xem trang",
            "🎯 Phân bố skill",
        ])

        # ---------- TAB 2: QUYỀN XEM TRANG ----------
        with tab_rights:
            st.caption("Chọn trang mà người dùng này được phép xem. Chỉ Admin được xem trang Quản lý người dùng.")
            temp_key = f"temp_tools_{uname}"
            if temp_key not in st.session_state:
                st.session_state[temp_key] = list(cur_tools)

            # 4 trang được quản lý quyền xem
            page_items = [
                ("user_admin", "Quản lý người dùng", "Chỉ Admin được xem trang này."),
                ("workspace", "Quản lý kế toán", ""),
                ("salary", "Quản lý lương", ""),
                ("journal_admin", "Quản lý sản phẩm khoa học", ""),
            ]
            for page_key, page_label, page_note in page_items:
                # Chỉ Admin được chọn trang Quản lý người dùng
                if page_key == "user_admin" and user_role != "admin":
                    continue
                is_selected = page_key in st.session_state[temp_key]
                btn_type = "primary" if is_selected else "secondary"
                label = f"{page_label}" + (f" — {page_note}" if page_note else "")
                if st.button(label, key=f"page_toggle_{uname}_{page_key}", type=btn_type, width='stretch', help=f"Bật/tắt quyền xem {page_label}"):
                    if is_selected:
                        st.session_state[temp_key].remove(page_key)
                    else:
                        st.session_state[temp_key].append(page_key)
                    st.rerun()

            st.markdown("---")
            save_cols = st.columns([1, 1])
            with save_cols[0]:
                if st.button("💾 Lưu quyền xem trang", key=f"save_rights_{uname}", type="primary", width='stretch'):
                    ok, msg = admin_update_user(
                        uname, user_role, cur_own_profile,
                        st.session_state[temp_key],
                    )
                    if ok:
                        st.session_state.pop(temp_key, None)
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
            with save_cols[1]:
                if st.button("🗑️ Xóa tài khoản", key=f"del_rights_{uname}", type="secondary", width='stretch'):
                    ok, msg = admin_delete_user(uname, ctx.username)
                    if ok:
                        st.session_state.pop(temp_key, None)
                        st.rerun()
                    else:
                        st.error(msg)

        # ---------- TAB 2: CHỈNH SỬA THÔNG TIN ----------
        with tab_info:
            edit_cols = st.columns(2)
            edit_values = {}

            cur_fullname = prof_data.get("ho_va_ten", "") or ""
            cur_chucvu = prof_data.get("chuc_vu", "") or ""
            cur_donvi_phong = prof_data.get("don_vi_cong_tac_phong", "") or prof_data.get("don_vi_cong_tac", "") or ""
            cur_email = prof_data.get("email", "") or ""
            cur_sdt = prof_data.get("so_dien_thoai", "") or ""
            cur_hoc_ham = prof_data.get("hoc_ham", "") or ""
            cur_hoc_vi = prof_data.get("hoc_vi", "") or ""
            cur_ngay_sinh = prof_data.get("ngay_sinh", "") or ""

            edit_values["ho_va_ten"] = edit_cols[0].text_input("Họ và tên", value=cur_fullname, key=f"edit_{uname}_ho_va_ten")
            edit_values["chuc_vu"] = edit_cols[1].text_input("Chức vụ", value=cur_chucvu, key=f"edit_{uname}_chuc_vu")
            edit_values["role"] = edit_cols[0].selectbox(
                "Vai trò (role)",
                options=["admin", "manager", "ke_toan", "user", "guest"],
                index=(["admin", "manager", "ke_toan", "user", "guest"].index(user_role) if user_role in ["admin", "manager", "ke_toan", "user", "guest"] else 4),
                key=f"edit_{uname}_role",
                help="Quyền xem trang được quy định theo vai trò này (xem config PAGE_PERMISSIONS).",
            )
            edit_values["don_vi_cong_tac_phong"] = edit_cols[0].selectbox(
                "Đơn vị công tác (phòng)",
                options=DON_VI_PHONG_DANH_SACH,
                index=(DON_VI_PHONG_DANH_SACH.index(cur_donvi_phong) if cur_donvi_phong in DON_VI_PHONG_DANH_SACH else 0),
                key=f"edit_{uname}_don_vi_cong_tac_phong",
            )
            edit_values["email"] = edit_cols[0].text_input("Email", value=cur_email, key=f"edit_{uname}_email")
            edit_values["so_dien_thoai"] = edit_cols[1].text_input("Số điện thoại", value=cur_sdt, key=f"edit_{uname}_sdt")
            edit_values["hoc_ham"] = edit_cols[0].text_input("Học hàm", value=cur_hoc_ham, key=f"edit_{uname}_hoc_ham")
            edit_values["hoc_vi"] = edit_cols[1].text_input("Học vị", value=cur_hoc_vi, key=f"edit_{uname}_hoc_vi")
            edit_values["ngay_sinh"] = edit_cols[0].text_input("Ngày sinh", value=cur_ngay_sinh, key=f"edit_{uname}_ngay_sinh")
            edit_values["mat_khau_moi"] = edit_cols[1].text_input("Mật khẩu mới", type="password", value="", key=f"edit_{uname}_mat_khau")

            # --- Upload file CV / Lý lịch ---
            upload_extracted_edit = _render_upload_section(
                ctx=ctx,
                target_username=uname,
                target_fullname=cur_fullname,
                key_prefix=f"edit_upload_{uname}",
                stage_key=f"edit_upload_stage_{uname}",
            )

            # Liên kết hồ sơ cá nhân
            prof_opts_edit = ["(Không gán)"] + all_profiles
            default_index = 0 if not cur_own_profile or cur_own_profile not in prof_opts_edit else prof_opts_edit.index(cur_own_profile)
            selected_prof_edit = edit_cols[0].selectbox(
                "Liên kết hồ sơ cá nhân:",
                options=prof_opts_edit,
                index=default_index,
                key=f"edit_prof_select_{uname}",
                format_func=lambda k: "(Không gán)" if k == "(Không gán)" else _prof_label(k),
            )
            new_prof = selected_prof_edit if selected_prof_edit != "(Không gán)" else ""

            st.markdown("---")
            save_cols = st.columns([1, 1])
            with save_cols[0]:
                if st.button("💾 Lưu", key=f"save_info_{uname}", type="primary", width='stretch'):
                    # Áp dụng dữ liệu từ file upload (nếu có)
                    if upload_extracted_edit:
                        for k, v in upload_extracted_edit.items():
                            if k in ("mat_khau_moi",):
                                continue
                            if v not in (None, "", [], {}):
                                edit_values[k] = v
                        if not edit_values.get("ho_va_ten") and upload_extracted_edit.get("ho_va_ten"):
                            edit_values["ho_va_ten"] = upload_extracted_edit["ho_va_ten"]

                    # Cập nhật role & profile & tools trong auth_config
                    new_role = edit_values.get("role", user_role)
                    new_prof_to_save = None if new_prof == "(Không gán)" else new_prof
                    tools_to_save = list(SYSTEM_TOOLS.keys()) if new_role == "admin" else cur_tools
                    ok, msg = admin_update_user(
                        uname, new_role, new_prof_to_save, tools_to_save,
                    )
                    if ok:
                        # Ghi vào đúng hồ sơ vừa được chọn liên kết, không
                        # mặc định ghi vào hồ sơ cũ.
                        target_profile_key = new_prof_to_save or profile_key
                        profile_to_save = load_user_profile(target_profile_key) or {}
                        prof_updates = {}
                        for field, val in edit_values.items():
                            if field == "mat_khau_moi":
                                if val:
                                    pw_ok, pw_msg = admin_reset_password(uname, val)
                                    if not pw_ok:
                                        st.error(pw_msg)
                                        return
                            elif field != "role" and val:
                                prof_updates[field] = val.strip()
                        if prof_updates:
                            for field, val in prof_updates.items():
                                profile_to_save[field] = val
                            # Trường mới giữ nguyên trạng thái Public hiện có;
                            # không tự công khai toàn bộ nội dung CV.
                            if not save_user_profile(target_profile_key, profile_to_save):
                                st.error(
                                    f"Quyền đã được lưu nhưng không cập nhật được hồ sơ "
                                    f"'{target_profile_key}'. Vui lòng thử lại."
                                )
                                return
                        st.success(msg)
                        st.session_state.pop(f"edit_upload_stage_{uname}", None)
                        st.session_state.pop(f"edit_upload_{uname}_bytes", None)
                        st.session_state.pop(f"edit_upload_{uname}_name", None)
                        st.session_state.pop(f"edit_upload_{uname}_extracted", None)
                        st.rerun()
                    else:
                        st.error(msg)
            with save_cols[1]:
                if st.button("🗑️ Xóa tài khoản", key=f"del_info_{uname}", type="secondary", width='stretch'):
                    ok, msg = admin_delete_user(uname, ctx.username)
                    if ok:
                        st.rerun()
                    else:
                        st.error(msg)

        # ---------- TAB 3: PHÂN BỐ SKILL ----------
        with tab_skill:
            _render_skill_distribution(ctx, uname, urec)

        st.markdown('</div>', unsafe_allow_html=True)
