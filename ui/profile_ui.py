# ui/profile_ui.py
from __future__ import annotations
import base64
import copy
import io
import json
import re
import time
from datetime import datetime
import streamlit as st
from docx import Document

from config import UserContext, MAX_CHARS
from storage import (
    load_user_profile, save_user_profile, write_system_log,
    get_all_existing_profiles, load_name_mapping, load_json_from_db,
    save_json_to_db,
)
from security import detect_name_from_data, detect_dob_from_data
from profile_service import merge_and_save
from user_service import load_auth_config
from docx_utils import (
    extract_profile_document, ScannedPdfError, smart_truncate,
    render_docx_preview, truncate_profile_for_prompt, fix_tcvn3_text,
    extract_text_from_pdf_bytes, extract_text_from_docx,
)
from ai_client import (
    call_model_json,
    get_client,
    has_gemini_api_key,
    generate_gemini_text_real,
    generate_gemini_with_file_real,
)
from ui.upload_common import render_upload_and_analyze, _parse_json_from_ai
from journal_service import normalize_publication_list, load_journal_catalog
from form_templates import (
    list_form_templates, get_form_template, get_template_docx_bytes,
)

DEFAULT_PUBLIC_FIELDS = {
    "ho_va_ten", "ho_ten", "full_name", "hoc_ham", "hoc_vi",
    "chuc_vu", "don_vi_cong_tac_con", "don_vi", "don_vi_cong_tac", "email", "linh_vuc",
    "huong_nghien_cuu", "de_tai", "cong_bo", "bai_bao", "san_pham_khoa_hoc", "giai_thuong",
}

HEADER_AND_SECTION_KEYS = {
    "ho_va_ten", "ho_ten", "full_name",
    "hoc_ham", "hoc_vi", "hoc_ham_hoc_vi",
    "chuc_vu", "don_vi_cong_tac_con", "don_vi", "don_vi_cong_tac",
    "huong_nghien_cuu", "linh_vuc_nghien_cuu",
    "de_tai", "cong_bo", "bai_bao", "cong_trinh", "san_pham_khoa_hoc",
}

HIDDEN_SYSTEM_KEYS = {"_public_fields", "_updated_at", "_avatar_b64"}

# Các giá trị rỗng hoặc mang nghĩa phủ định không cần hiển thị lên CV
EMPTY_PLACEHOLDERS = {
    "", "không", "khong", "không có", "khong co", "chưa có", "chua co",
    "none", "null", "nan", "n/a", "na", "-", "--", "—", "0",
}


FIELD_LABELS_VI = {
    "ngay_sinh": "Ngày sinh",
    "gioi_tinh": "Giới tính",
    "que_quan": "Quê quán",
    "noi_sinh": "Nơi sinh",
    "dia_chi": "Địa chỉ liên hệ",
    "email": "Email",
    "dien_thoai": "Điện thoại",
    "so_dien_thoai": "Số điện thoại",
    "linh_vuc": "Lĩnh vực chuyên môn",
    "ngach_vien_chuc": "Ngạch viên chức",
    "chuc_danh": "Chức danh",
    "ngoai_ngu": "Ngoại ngữ",
    "hoc_ham": "Học hàm",
    "hoc_vi": "Học vị",
    "nam_phong_hoc_ham": "Năm phong học hàm",
    "nam_dat_hoc_vi": "Năm đạt học vị",
    "chuyen_nganh": "Chuyên ngành",
    "co_quan_cong_tac": "Cơ quan công tác",
    "giai_thuong": "Giải thưởng khoa học",
    "khen_thuong": "Khen thưởng",
    "can_nang": "Cân nặng",
    "chieu_cao": "Chiều cao",
    "cong_viec_chinh_duoc_giao": "Công việc chính được giao",
}


def _is_meaningful_value(val) -> bool:
    """Kiểm tra giá trị có thực sự có nội dung hay chỉ là rỗng / 'không'."""
    if val is None:
        return False
    if isinstance(val, (list, dict)):
        return len(val) > 0
    s = str(val).strip()
    return s.lower() not in EMPTY_PLACEHOLDERS


def _clean_text(val) -> str:
    """Trả về chuỗi sạch nếu có giá trị thực, ngược lại trả về chuỗi rỗng."""
    return str(val).strip() if _is_meaningful_value(val) else ""


def _is_public_field(data: dict, field: str) -> bool:
    """Một trường chỉ được công khai khi cấu hình của hồ sơ cho phép."""
    configured = data.get("_public_fields")
    if isinstance(configured, list):
        return field in configured
    return field in DEFAULT_PUBLIC_FIELDS


def _is_public_section(data: dict, *fields: str) -> bool:
    """Kiểm tra một nhóm trường tương đương có được công khai hay không."""
    return any(_is_public_field(data, field) for field in fields)


def _dedupe_publications(items: list) -> list:
    """Khử trùng theo tên công trình và năm, giữ bản ghi xuất hiện trước."""
    result = []
    seen = set()
    for item in items:
        if isinstance(item, dict):
            row = _publication_to_row(1, item)
            title = row.get("Tên công trình", "")
            year = row.get("Năm", "")
        else:
            title, year = str(item), ""
        key = (re.sub(r"\s+", " ", str(title)).strip().casefold(), str(year).strip())
        if not key[0] or key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _format_label(key: str) -> str:
    return FIELD_LABELS_VI.get(key, key.replace("_", " ").capitalize())


# =====================================================================
# HÀM GẮN LINK TỰ ĐỘNG CHO TÊN CÁ NHÂN TRONG TOÀN HỆ THỐNG
# =====================================================================
def get_public_profile_links_map() -> dict[str, str]:
    mapping = load_name_mapping()
    name_to_key = {}
    for pk in get_all_existing_profiles():
        data = load_user_profile(pk)
        if not isinstance(data, dict) or not data:
            continue
        if "history" in data and len(data) == 1:
            continue
        valid_fields = [
            k for k, v in data.items()
            if not k.startswith("_") and _is_meaningful_value(v)
        ]
        if not valid_fields:
            continue
        disp = (
            _clean_text(data.get("ho_va_ten"))
            or _clean_text(data.get("ho_ten"))
            or _clean_text(data.get("full_name"))
            or _clean_text(mapping.get(pk, {}).get("display_name"))
        )
        if disp and len(disp) >= 3:
            name_to_key[disp] = pk
    return name_to_key


def linkify_profile_names(text: str, exclude_key: str | None = None) -> str:
    if not text:
        return text
    # Bỏ qua email (chứa '@') để không bị hiểu nhầm là tên hồ sơ và thêm '@' dư
    if "@" in str(text):
        return text
    name_map = get_public_profile_links_map()
    if not name_map:
        return text
    sorted_names = sorted(name_map.keys(), key=len, reverse=True)
    result = str(text)
    for name in sorted_names:
        pk = name_map[name]
        if exclude_key and pk == exclude_key:
            continue
        pat = re.compile(rf"(?<!\\)\b({re.escape(name)})\b(?!\]\()", re.IGNORECASE)
        result = pat.sub(
            rf'<a class="profile-link" href="?profile={pk}" target="_self">\1</a>',
            result,
        )
    return result


# =====================================================================
# HELPER LỌC NĂM, RENDER AVATAR & TỔNG HỢP AI
# =====================================================================
def _extract_year(item) -> int | None:
    text = json.dumps(item, ensure_ascii=False) if isinstance(item, dict) else str(item)
    years = [int(y) for y in re.findall(r"\b(19\d{2}|20\d{2})\b", text)]
    return max(years) if years else None


def _render_avatar_html(data: dict, full_name: str) -> str:
    b64 = data.get("_avatar_b64")
    if b64:
        return (
            f'<img src="data:image/png;base64,{b64}" '
            f'class="avatar" />'
        )
    parts = [p for p in str(full_name).strip().split() if p]
    if len(parts) >= 2:
        initials = (parts[0][0] + parts[-1][0]).upper()
    elif parts:
        initials = parts[0][:2].upper()
    else:
        initials = "CV"
    return (
        f'<div class="avatar-initials">{initials}</div>'
    )


RESEARCH_SOURCE_KEYS = (
    "de_tai",
    "bai_bao_cong_bo",
    "bai_bao_chuan_scopus",
    "cong_bo",
    "bai_bao",
    "cong_trinh",
    "van_bang_shtt",
    "san_pham_khoa_hoc",
    "sach_giao_trinh",
)


def _has_research_source_data(data: dict) -> bool:
    """Chỉ cho phép AI khi có ít nhất một sản phẩm nghiên cứu có nội dung."""
    def _item_has_content(item) -> bool:
        if isinstance(item, dict):
            return any(_is_meaningful_value(value) for value in item.values())
        return _is_meaningful_value(item)

    for key in RESEARCH_SOURCE_KEYS:
        value = data.get(key)
        if isinstance(value, list):
            if any(_item_has_content(item) for item in value):
                return True
        elif _item_has_content(value):
            return True
    return False


def _generate_ai_research_summary(profile_key: str, data: dict) -> str:
    if not _has_research_source_data(data):
        return ""
    if not get_client() and not has_gemini_api_key():
        return ""
    current_year = datetime.now().year
    cutoff_10y = current_year - 10

    raw_items = []
    for k in RESEARCH_SOURCE_KEYS:
        val = data.get(k)
        if isinstance(val, list):
            for it in val:
                yr = _extract_year(it)
                if yr is None or yr >= cutoff_10y:
                    raw_items.append(it)
        elif _is_meaningful_value(val):
            yr = _extract_year(val)
            if yr is None or yr >= cutoff_10y:
                raw_items.append(val)

    context_payload = {
        "chuyen_nganh": _clean_text(data.get("chuyen_nganh")) or _clean_text(data.get("linh_vuc")),
        "don_vi": _clean_text(data.get("don_vi_cong_tac_con")) or _clean_text(data.get("don_vi_cong_tac")) or _clean_text(data.get("don_vi")),
        "ket_qua_10_nam": raw_items[:40],
    }
    prompt = (
        f"Bạn là chuyên gia phân tích lý lịch khoa học. Hãy viết một đoạn tổng hợp ngắn gọn "
        f"(khoảng 4-6 câu, văn phong học thuật chuẩn mực bằng tiếng Việt) về **Hướng nghiên cứu chính** "
        f"của nhà khoa học dựa trên dữ liệu đề tài và công bố 10 năm gần nhất ({cutoff_10y} - {current_year}) dưới đây.\n"
        f"Nếu dữ liệu công bố ít, hãy tổng hợp dựa trên chuyên ngành và đơn vị công tác. Không bịa tên bài báo cụ thể.\n"
        f'Trả về JSON: {{"huong_nghien_cuu": "..."}}\n\n'
        f"Dữ liệu:\n{json.dumps(context_payload, ensure_ascii=False)}"
    )
    prog = st.progress(20, text="🤖 AI đang phân tích kết quả nghiên cứu 10 năm gần nhất...")
    try:
        out = call_model_json(prompt, prog, 25, 95, label="🤖 Tổng hợp hướng nghiên cứu")
        prog.empty()
        parsed = json.loads(out)
        summary = _clean_text(parsed.get("huong_nghien_cuu"))
        if summary:
            data["huong_nghien_cuu"] = summary
            # Việc tạo tóm tắt không tự thay đổi lựa chọn Public của hồ sơ.
            if not save_user_profile(profile_key, data):
                st.error("Không lưu được tóm tắt hướng nghiên cứu vào hồ sơ.")
                return ""
        return summary
    except Exception as e:
        prog.empty()
        st.error(f"Không thể tổng hợp bằng AI: {e}")
        return ""


# =====================================================================
# HELPER: RENDER BẢNG CÔNG BỐ KHOA HỌC
# =====================================================================
def _publication_to_row(idx: int, item) -> dict:
    """Chuẩn hóa 1 công bố thành dict hàng bảng (dùng cho st.dataframe)."""
    if not isinstance(item, dict):
        return {
            "STT": idx,
            "Tên công trình": str(item),
            "Nơi công bố": "",
            "Năm": "",
            "Loại công bố": "",
            "Phân loại": "",
            "Vai trò": "",
            "DOI": "",
            "ISSN": "",
        }

    vai_tro = _clean_text(item.get("vai_tro"))
    if not vai_tro:
        if item.get("tac_gia_dau"):
            vai_tro = "Tác giả đầu"
        elif item.get("tac_gia_lien_he"):
            vai_tro = "Tác giả liên hệ"
        elif item.get("dong_tac_gia"):
            vai_tro = "Đồng tác giả"
        elif item.get("tac_gia_chinh"):
            vai_tro = "Tác giả chính"
        elif item.get("tac_gia"):
            vai_tro = _clean_text(item.get("tac_gia"))

    return {
        "STT": idx,
        "Tên công trình": (
            _clean_text(item.get("ten_cong_trinh"))
            or _clean_text(item.get("ten_bai_bao"))
            or _clean_text(item.get("ten_van_bang"))
            or _clean_text(item.get("ten_sach"))
            or _clean_text(item.get("ten"))
            or _clean_text(item.get("title"))
            or ""
        ),
        "Nơi công bố": (
            _clean_text(item.get("noi_cong_bo"))
            or _clean_text(item.get("tap_chi"))
            or _clean_text(item.get("source_title"))
            or _clean_text(item.get("nha_xuat_ban"))
            or ""
        ),
        "Năm": str(
            _clean_text(item.get("nam_cong_bo"))
            or _clean_text(item.get("nam"))
            or _clean_text(item.get("year"))
            or _clean_text(item.get("nam_xuat_ban"))
            or (_clean_text(item.get("ngay_quyet_dinh"))[:4] if item.get("ngay_quyet_dinh") else "")
            or ""
        ),
        "Loại công bố": (
            _clean_text(item.get("loai_cong_trinh"))
            or _clean_text(item.get("document_type"))
            or _clean_text(item.get("loai_van_bang"))
            or _clean_text(item.get("loai_sach"))
            or ""
        ),
        "Phân loại": _clean_text(item.get("phan_loai")) or "",
        "Vai trò": vai_tro,
        "DOI": _clean_text(item.get("doi")) or "",
        "ISSN": _clean_text(item.get("issn")) or "",
    }


def _render_publication_table(pubs, exclude_key: str | None = None):
    """Render danh sách công bố dưới dạng bảng Streamlit."""
    rows = [_publication_to_row(i + 1, p) for i, p in enumerate(pubs)]
    if not rows:
        return
    st.dataframe(
        rows,
        width='stretch',
        hide_index=True,
        column_config={
            "STT": st.column_config.NumberColumn("STT", width="small"),
            "Tên công trình": st.column_config.TextColumn(
                "Tên công trình", width="large"
            ),
            "Nơi công bố": st.column_config.TextColumn(
                "Nơi công bố", width="medium"
            ),
            "Năm": st.column_config.TextColumn("Năm", width="small"),
            "Loại công bố": st.column_config.TextColumn(
                "Loại công bố", width="medium"
            ),
            "Phân loại": st.column_config.TextColumn("Phân loại", width="medium"),
            "Vai trò": st.column_config.TextColumn("Vai trò", width="medium"),
            "DOI": st.column_config.TextColumn("DOI", width="medium"),
            "ISSN": st.column_config.TextColumn("ISSN", width="medium"),
        },
    )


# =====================================================================
# HELPER: PHÂN TRANG BẢNG SẢN PHẨM (tối đa 10 sản phẩm/trang, không thanh cuộn)
# =====================================================================
PAGE_SIZE = 10


def _paginate_state(page_key: str, items: list, page_size: int = PAGE_SIZE):
    """Quản lý trạng thái phân trang trong session_state.
    Trả về (trang_hien_tai, tong_trang, items_trang_hien_tai)."""
    total = len(items)
    total_pages = max(1, (total + page_size - 1) // page_size)
    cur = st.session_state.get(page_key, 1)
    try:
        cur = int(cur)
    except Exception:
        cur = 1
    if cur < 1:
        cur = 1
    if cur > total_pages:
        cur = total_pages
    st.session_state[page_key] = cur
    start = (cur - 1) * page_size
    end = start + page_size
    return cur, total_pages, items[start:end]


def _render_pagination_controls(page_key: str, cur: int, total_pages: int):
    """Hiển thị nút Trang trước / Trang sau."""
    if total_pages <= 1:
        return
    c1, c2, c3 = st.columns([1.5, 2, 1.5])
    with c1:
        if st.button(
            "◀ Trang trước",
            key=f"{page_key}_prev",
            disabled=(cur <= 1),
            width='stretch',
        ):
            st.session_state[page_key] = cur - 1
            st.rerun()
    with c2:
        st.markdown(
            f"<div style='text-align:center; padding-top:6px;'><b>Trang {cur} / {total_pages}</b></div>",
            unsafe_allow_html=True,
        )
    with c3:
        if st.button(
            "Trang sau ▶",
            key=f"{page_key}_next",
            disabled=(cur >= total_pages),
            width='stretch',
        ):
            st.session_state[page_key] = cur + 1
            st.rerun()


def _render_projects_table_paginated(items, profile_key):
    page_key = f"{profile_key}_p3_de_tai"
    cur, total, page_items = _paginate_state(page_key, items)
    start_stt = (cur - 1) * PAGE_SIZE + 1
    rows = []
    for i, dt in enumerate(page_items, start=start_stt):
        if isinstance(dt, dict):
            rows.append({
                "STT": i,
                "Tên đề tài": _clean_text(dt.get("ten_de_tai")) or "Chưa đặt tên",
                "Mã số": _clean_text(dt.get("ma_so")) or "",
                "Vai trò": _clean_text(dt.get("vai_tro")) or "",
                "Thời gian": _clean_text(dt.get("thoi_gian")) or "",
                "Trạng thái": _clean_text(dt.get("trang_thai")) or "",
            })
        else:
            rows.append({
                "STT": i,
                "Tên đề tài": str(dt),
                "Mã số": "",
                "Vai trò": "",
                "Thời gian": "",
                "Trạng thái": "",
            })
    if not rows:
        return
    st.dataframe(
        rows,
        width='stretch',
        hide_index=True,
        column_config={
            "STT": st.column_config.NumberColumn("STT", width="small"),
            "Tên đề tài": st.column_config.TextColumn("Tên đề tài", width="large"),
            "Mã số": st.column_config.TextColumn("Mã số", width="small"),
            "Vai trò": st.column_config.TextColumn("Vai trò", width="medium"),
            "Thời gian": st.column_config.TextColumn("Thời gian", width="medium"),
            "Trạng thái": st.column_config.TextColumn("Trạng thái", width="medium"),
        },
    )
    _render_pagination_controls(page_key, cur, total)


def _render_publications_table_paginated(items, profile_key):
    page_key = f"{profile_key}_p3_cong_bo"
    cur, total, page_items = _paginate_state(page_key, items)
    start_stt = (cur - 1) * PAGE_SIZE + 1
    rows = [_publication_to_row(start_stt + i, p) for i, p in enumerate(page_items)]
    if not rows:
        return
    st.dataframe(
        rows,
        width='stretch',
        hide_index=True,
        column_config={
            "STT": st.column_config.NumberColumn("STT", width="small"),
            "Tên công trình": st.column_config.TextColumn(
                "Tên công trình", width="large"
            ),
            "Nơi công bố": st.column_config.TextColumn(
                "Nơi công bố", width="medium"
            ),
            "Năm": st.column_config.TextColumn("Năm", width="small"),
            "Loại công bố": st.column_config.TextColumn(
                "Loại công bố", width="medium"
            ),
            "Phân loại": st.column_config.TextColumn("Phân loại", width="medium"),
            "Vai trò": st.column_config.TextColumn("Vai trò", width="medium"),
            "DOI": st.column_config.TextColumn("DOI", width="medium"),
            "ISSN": st.column_config.TextColumn("ISSN", width="medium"),
        },
    )
    _render_pagination_controls(page_key, cur, total)


def _render_ip_table_paginated(items, profile_key):
    page_key = f"{profile_key}_p3_van_bang"
    cur, total, page_items = _paginate_state(page_key, items)
    start_stt = (cur - 1) * PAGE_SIZE + 1
    rows = []
    for i, it in enumerate(page_items, start=start_stt):
        if not isinstance(it, dict):
            continue
        rows.append({
            "STT": i,
            "Loại văn bằng": _clean_text(it.get("loai_van_bang")) or "",
            "Tên văn bằng": _clean_text(it.get("ten_van_bang")) or "",
            "Tác giả chính": _clean_text(it.get("tac_gia_chinh")) or "",
            "Số bằng": _clean_text(it.get("so_bang")) or "",
            "Ngày quyết định": _clean_text(it.get("ngay_quyet_dinh")) or "",
        })
    if not rows:
        return
    st.dataframe(
        rows,
        width='stretch',
        hide_index=True,
        column_config={
            "STT": st.column_config.NumberColumn("STT", width="small"),
            "Loại văn bằng": st.column_config.TextColumn("Loại văn bằng", width="medium"),
            "Tên văn bằng": st.column_config.TextColumn("Tên văn bằng", width="large"),
            "Tác giả chính": st.column_config.TextColumn("Tác giả chính", width="medium"),
            "Số bằng": st.column_config.TextColumn("Số bằng", width="small"),
            "Ngày quyết định": st.column_config.TextColumn("Ngày quyết định", width="medium"),
        },
    )
    _render_pagination_controls(page_key, cur, total)


def _render_books_table_paginated(items, profile_key):
    page_key = f"{profile_key}_p3_sach"
    cur, total, page_items = _paginate_state(page_key, items)
    start_stt = (cur - 1) * PAGE_SIZE + 1
    rows = []
    for i, it in enumerate(page_items, start=start_stt):
        if not isinstance(it, dict):
            continue
        rows.append({
            "STT": i,
            "Tên sách / Giáo trình": _clean_text(it.get("ten_sach")) or "",
            "Tác giả / Soạn thảo": _clean_text(it.get("tac_gia")) or "",
            "Nhà xuất bản": _clean_text(it.get("nha_xuat_ban")) or "",
            "Năm xuất bản": _clean_text(it.get("nam_xuat_ban")) or "",
            "ISBN": _clean_text(it.get("isbn")) or "",
            "Vai trò": _clean_text(it.get("vai_tro")) or "",
            "Loại": _clean_text(it.get("loai_sach")) or "",
        })
    if not rows:
        return
    st.dataframe(
        rows,
        width='stretch',
        hide_index=True,
        column_config={
            "STT": st.column_config.NumberColumn("STT", width="small"),
            "Tên sách / Giáo trình": st.column_config.TextColumn(
                "Tên sách / Giáo trình", width="large"
            ),
            "Tác giả / Soạn thảo": st.column_config.TextColumn(
                "Tác giả / Soạn thảo", width="medium"
            ),
            "Nhà xuất bản": st.column_config.TextColumn(
                "Nhà xuất bản", width="medium"
            ),
            "Năm xuất bản": st.column_config.TextColumn(
                "Năm xuất bản", width="small"
            ),
            "ISBN": st.column_config.TextColumn("ISBN", width="medium"),
            "Vai trò": st.column_config.TextColumn("Vai trò", width="medium"),
            "Loại": st.column_config.TextColumn("Loại", width="medium"),
        },
    )
    _render_pagination_controls(page_key, cur, total)


# =====================================================================
# 1. TRANG CÁ NHÂN PUBLIC (BỐ CỤC CHUẨN CV KHOA HỌC)
# =====================================================================
def render_public_profile(ctx: UserContext, target_profile_key: str):
    data = load_user_profile(target_profile_key)

    if not data:
        st.title(f"👤 {target_profile_key}")
        st.info("Hồ sơ này chưa cập nhật thông tin công khai.")
        return

    full_name = (
        _clean_text(data.get("ho_va_ten"))
        or _clean_text(data.get("ho_ten"))
        or _clean_text(data.get("full_name"))
        or target_profile_key
    )
    hoc_ham = _clean_text(data.get("hoc_ham")) if _is_public_field(data, "hoc_ham") else ""
    hoc_vi = _clean_text(data.get("hoc_vi")) if _is_public_field(data, "hoc_vi") else ""
    prefix_title = " ".join(x for x in [hoc_ham, hoc_vi] if x).strip()

    if prefix_title and not full_name.lower().startswith(prefix_title.lower()):
        sep = " " if prefix_title.endswith(".") else ". "
        display_heading = f"{prefix_title}{sep}{full_name}"
    else:
        display_heading = full_name

    chuc_vu = _clean_text(data.get("chuc_vu")) if _is_public_field(data, "chuc_vu") else ""
    don_vi = ""
    for _don_vi_key in ("don_vi_cong_tac_con", "don_vi_cong_tac", "don_vi"):
        if _is_public_field(data, _don_vi_key) and _clean_text(data.get(_don_vi_key)):
            don_vi = _clean_text(data.get(_don_vi_key))
            break

    # =========================================================
    # HEADER: AVATAR CỦA ĐÚNG HỒ SƠ ĐANG XEM + HỌ TÊN & CHỨC VỤ
    # =========================================================
    # Tra cứu username & vai trò tương ứng với profile key này (để hiển thị @username · ROLE)
    _profile_username = ""
    _profile_role = "user"
    try:
        from user_service import load_auth_config
        _auth_cfg = load_auth_config()
        for _uname, _rec in _auth_cfg.get("users", {}).items():
            if _rec.get("own_profile") == target_profile_key:
                _profile_username = _uname
                _profile_role = _rec.get("role", "user")
                break
    except Exception:
        pass

    identity_parts = [f"<h1 class='profile-heading'>{display_heading}</h1>"]
    if _profile_username:
        identity_parts.append(
            f"<div class='profile-sub'>@{_profile_username} · {_profile_role.upper()}</div>"
        )
    if chuc_vu:
        identity_parts.append(f"<div class='profile-chucvu'>{chuc_vu}</div>")
    if don_vi:
        identity_parts.append(f"<div class='profile-donvi'>🏛️ {don_vi}</div>")

    avatar_html = _render_avatar_html(data, full_name)
    st.markdown(
        f'<div class="profile-header">'
        f'<div class="profile-avatar">{avatar_html}</div>'
        f'<div class="profile-identity">{"".join(identity_parts)}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    st.markdown('<hr class="sb-divider">', unsafe_allow_html=True)

    general_items = {
        k: v for k, v in data.items()
        if k not in HIDDEN_SYSTEM_KEYS
        and k not in HEADER_AND_SECTION_KEYS
        and not isinstance(v, (list, dict))
        and _is_public_field(data, k)
        and _is_meaningful_value(v)
    }

    # =========================================================
    # MỤC I: THÔNG TIN CHUNG (LỌC BỎ RỖNG & CHỮ "KHÔNG")
    # =========================================================
    st.markdown('<div class="profile-section-title">I. Thông tin chung</div>', unsafe_allow_html=True)

    if general_items:
        # 2 cot tren PC, 1 cot tren mobile (CSS field-row responsive)
        for idx, (k, v) in enumerate(general_items.items()):
            label = _format_label(k)
            linked_val = linkify_profile_names(_clean_text(v), exclude_key=target_profile_key)
            st.markdown(
                f"<div class='field-row'><strong>{label}:</strong> {linked_val}</div>",
                unsafe_allow_html=True,
            )
    else:
        st.caption("Không có thông tin bổ sung được công khai.")

    st.markdown('<hr class="sb-divider">', unsafe_allow_html=True)

    # =========================================================
    # MỤC II: HƯỚNG NGHIÊN CỨU
    # =========================================================
    research_public = _is_public_section(data, "huong_nghien_cuu", "linh_vuc_nghien_cuu")
    research_dir = (
        _clean_text(data.get("huong_nghien_cuu")) or _clean_text(data.get("linh_vuc_nghien_cuu"))
    ) if research_public else ""

    st.markdown(
        '<div class="profile-section-title">II. Hướng nghiên cứu</div>',
        unsafe_allow_html=True,
    )
    if research_dir:
        st.markdown(
            f"<div class='profile-ai-box'>{research_dir}</div>",
            unsafe_allow_html=True,
        )
    elif not research_public:
        st.caption("Nội dung hướng nghiên cứu không được công khai.")
    else:
        st.info("Chưa có mô tả hướng nghiên cứu.")

    st.markdown('<hr class="sb-divider">', unsafe_allow_html=True)

    # =========================================================
    # MỤC III: NGHIÊN CỨU KHOA HỌC (các bảng riêng theo loại sản phẩm)
    # =========================================================
    current_year = datetime.now().year
    cutoff_5y = current_year - 4  # Đúng 5 năm dương lịch, gồm năm hiện tại.

    col_iii_title, col_iii_filter = st.columns([4.5, 2.2], vertical_alignment="center")
    with col_iii_title:
        st.markdown(f'<div class="profile-section-title">III. Nghiên cứu khoa học</div>', unsafe_allow_html=True)
    with col_iii_filter:
        show_all_years = st.checkbox(
            "Hiển thị tất cả các năm",
            value=True,
            key=f"chk_all_yrs_{target_profile_key}",
        )

    def _filter_by_year(items):
        out = []
        for it in items:
            if not _is_meaningful_value(it):
                continue
            yr = _extract_year(it)
            if show_all_years or yr is None or yr >= cutoff_5y:
                out.append(it)
        return out

    # ---------- Bảng 1: Đề tài & Dự án nghiên cứu ----------
    projects_public = _is_public_field(data, "de_tai")
    projects = data.get("de_tai", []) if projects_public else []
    filtered_projects = _filter_by_year(projects if isinstance(projects, list) else [])
    if filtered_projects:
        st.markdown("#### 📑 Đề tài & Dự án nghiên cứu")
        _render_projects_table_paginated(filtered_projects, target_profile_key)
    elif projects_public:
        st.info("Chưa có đề tài nghiên cứu nào được ghi nhận.")
    else:
        st.caption("Danh sách đề tài không được công khai.")

    # ---------- Bảng 2: Công bố khoa học (bài báo) ----------
    pub_sources = ("bai_bao_cong_bo", "cong_bo", "bai_bao", "cong_trinh")
    publications_public = _is_public_section(data, *pub_sources)
    pub_list = []
    if publications_public:
        for k in pub_sources:
            val = data.get(k)
            if isinstance(val, list):
                pub_list.extend(val)
    filtered_pubs = _filter_by_year(_dedupe_publications(pub_list))
    if filtered_pubs:
        st.markdown("#### 📄 Công bố khoa học (bài báo)")
        _render_publications_table_paginated(filtered_pubs, target_profile_key)
    elif publications_public:
        st.info("Chưa có công bố khoa học nào được ghi nhận.")
    else:
        st.caption("Danh sách công bố không được công khai.")

    # ---------- Bảng 3: Văn bằng Sở hữu trí tuệ ----------
    ip_public = _is_public_field(data, "van_bang_shtt")
    vbs = data.get("van_bang_shtt", []) if ip_public else []
    filtered_vbs = _filter_by_year(vbs if isinstance(vbs, list) else [])
    if filtered_vbs:
        st.markdown("#### 🏅 Văn bằng Sở hữu trí tuệ")
        _render_ip_table_paginated(filtered_vbs, target_profile_key)
    elif ip_public:
        st.info("Chưa có văn bằng Sở hữu trí tuệ nào được ghi nhận.")
    else:
        st.caption("Danh sách văn bằng SHTT không được công khai.")

    # ---------- Bảng 4: Sách, Giáo trình ----------
    books_public = _is_public_field(data, "san_pham_khoa_hoc")
    sach = data.get("san_pham_khoa_hoc", []) if books_public else []
    filtered_sach = _filter_by_year(sach if isinstance(sach, list) else [])
    if filtered_sach:
        st.markdown("#### 📚 Sách, Giáo trình")
        _render_books_table_paginated(filtered_sach, target_profile_key)
    elif books_public:
        st.info("Chưa có sách, giáo trình nào được ghi nhận.")
    else:
        st.caption("Danh sách sách, giáo trình không được công khai.")


# =====================================================================
# 2. GIAO DIỆN SETTING (3 TAB DÀNH CHO CÁ NHÂN ĐÃ SIGN IN)
# =====================================================================
def render_settings_page(ctx: UserContext):
    col_t, col_b = st.columns([4, 1.5])
    with col_t:
        st.title("👤 Thông tin cá nhân")
        st.caption(
            f"Tài khoản: **{ctx.username}** · Hồ sơ gắn kết: **{ctx.own_profile or 'Chưa gán'}**"
        )
    with col_b:
        st.write("")
        if ctx.own_profile and st.button("👁️ Xem trang Public", width='stretch'):
            st.session_state.viewing_profile = ctx.own_profile
            st.session_state.view_mode = "public_profile"
            st.rerun()

    if not ctx.own_profile:
        st.warning("⚠️ Tài khoản của bạn chưa được gán hồ sơ cá nhân. Vui lòng liên hệ Admin.")
        return

    tab_info, tab_products, tab_data = st.tabs([
        "👤 Thông tin chung",
        "📊 Sản phẩm khoa học",
        "📄 Xuất nhập dữ liệu, biểu mẫu",
    ])

    with tab_info:
        _render_tab_personal_info(ctx)
    with tab_products:
        _render_tab_products(ctx)
    with tab_data:
        _render_tab_data_forms(ctx)


def _render_tab_personal_info(ctx: UserContext):
    data = load_user_profile(ctx.own_profile) or {}

    st.subheader("1. Ảnh đại diện (Avatar)")
    c_av1, c_av2 = st.columns([1.2, 4], vertical_alignment="center")
    with c_av1:
        full_name = _clean_text(data.get("ho_va_ten")) or ctx.own_profile
        st.markdown(_render_avatar_html(data, full_name), unsafe_allow_html=True)
    with c_av2:
        av_file = st.file_uploader(
            "Tải lên ảnh chân dung (.png, .jpg, .jpeg)",
            type=["png", "jpg", "jpeg"],
            key="up_avatar",
        )
        if av_file and st.button("🖼️ Lưu ảnh đại diện", type="primary"):
            data["_avatar_b64"] = base64.b64encode(av_file.getvalue()).decode("utf-8")
            if save_user_profile(ctx.own_profile, data):
                st.success("✅ Đã cập nhật ảnh đại diện!")
            else:
                st.error("❌ Không lưu được ảnh đại diện. Vui lòng thử lại.")
            st.rerun()

    st.markdown("---")
    st.subheader("2. Nội dung nghiên cứu")
    data = load_user_profile(ctx.own_profile) or {}
    editor_key = f"edit_huong_nghien_cuu_{ctx.own_profile}"
    pending_key = f"pending_huong_nghien_cuu_{ctx.own_profile}"
    pending_summary = st.session_state.pop(pending_key, None)
    if pending_summary is not None:
        st.session_state[editor_key] = pending_summary

    research_col, research_action_col = st.columns([4.2, 1.4], vertical_alignment="top")
    with research_col:
        research_content = st.text_area(
            "Nội dung hướng nghiên cứu",
            value=_clean_text(data.get("huong_nghien_cuu"))
            or _clean_text(data.get("linh_vuc_nghien_cuu")),
            height=180,
            key=editor_key,
            placeholder="Nhập thủ công hoặc dùng AI tổng hợp từ sản phẩm nghiên cứu của bạn...",
        )
    with research_action_col:
        has_research_sources = _has_research_source_data(data)
        if st.button(
            "🤖 Tạo nội dung bằng AI",
            key=f"btn_edit_ai_research_{ctx.own_profile}",
            disabled=not has_research_sources,
            width="stretch",
            help="AI tổng hợp từ đề tài, bài báo, SHTT và sách trong hồ sơ của bạn.",
        ):
            new_summary = _generate_ai_research_summary(ctx.own_profile, data)
            if new_summary:
                st.session_state[pending_key] = new_summary
                st.rerun()
            st.error("Không tạo được nội dung. Vui lòng kiểm tra cấu hình AI hoặc thử lại.")
        if not has_research_sources:
            st.caption(
                "Cần ít nhất một đề tài, bài báo, văn bằng SHTT hoặc sách/giáo trình để dùng AI."
            )
        if st.button(
            "💾 Lưu nội dung",
            key=f"btn_save_research_{ctx.own_profile}",
            width="stretch",
        ):
            data["huong_nghien_cuu"] = research_content.strip()
            if save_user_profile(ctx.own_profile, data):
                write_system_log(ctx.username, f"Cập nhật hướng nghiên cứu {ctx.own_profile}", "OK")
                st.success("✅ Đã lưu nội dung nghiên cứu.")
            else:
                st.error("❌ Không lưu được nội dung nghiên cứu.")

    st.markdown("---")
    st.subheader("3. Chỉnh sửa chi tiết & Cấu hình hiển thị Public")
    data = load_user_profile(ctx.own_profile) or {}

    editable_keys = [
        k for k in data.keys()
        if k not in HIDDEN_SYSTEM_KEYS
        and k not in {"huong_nghien_cuu", "linh_vuc_nghien_cuu"}
        and not isinstance(data[k], (list, dict))
    ]
    current_public = set(data.get("_public_fields", list(DEFAULT_PUBLIC_FIELDS)))

    with st.form("form_edit_personal_info"):
        updated_values = {}
        new_public_list = []

        if editable_keys:
            h1, h2, h3 = st.columns([2, 4, 1.2])
            h1.markdown("**Trường dữ liệu**")
            h2.markdown("**Giá trị**")
            h3.markdown("**Public?**")

            for k in editable_keys:
                c1, c2, c3 = st.columns([2, 4, 1.2])
                c1.text_input(
                    "Key",
                    value=_format_label(k),
                    disabled=True,
                    label_visibility="collapsed",
                    key=f"lbl_{k}",
                )
                val = c2.text_input(
                    "Val",
                    value=str(data.get(k, "")),
                    label_visibility="collapsed",
                    key=f"val_{k}",
                )
                is_pub = c3.checkbox(
                    "Public",
                    value=(k in current_public),
                    label_visibility="collapsed",
                    key=f"pub_{k}",
                )
                updated_values[k] = val
                if is_pub:
                    new_public_list.append(k)

        st.markdown("**Các nhóm dữ liệu được công khai:**")
        _public_sections = (
            ("de_tai", "Đề tài & dự án"),
            ("cong_bo", "Công bố khoa học"),
            ("van_bang_shtt", "Văn bằng SHTT"),
            ("san_pham_khoa_hoc", "Sách & giáo trình"),
            ("huong_nghien_cuu", "Hướng nghiên cứu"),
        )
        for _section_key, _section_label in _public_sections:
            _section_public = _is_public_field(data, _section_key)
            if _section_key == "cong_bo":
                _section_public = _section_public or _is_public_field(data, "bai_bao_cong_bo")
            if st.checkbox(
                _section_label,
                value=_section_public,
                key=f"public_section_{_section_key}",
            ):
                new_public_list.append(_section_key)
                if _section_key == "cong_bo":
                    new_public_list.append("bai_bao_cong_bo")

        # --- Trường đơn vị con (trung tâm/phòng ban) dùng cho thống kê hệ thống ---
        st.markdown("**Đơn vị con (trung tâm/phòng ban) dùng thống kê hệ thống:**")
        dvc_options = [
            "Trung tâm Vật lý Hạt nhân",
            "Trung tâm Vật lý kỹ thuật",
            "Trung tâm Vật lý lý thuyết",
            "Trung tâm Vật lý tính toán",
            "Trung tâm Điện tử học lượng tử",
            "Phòng tự động hóa",
            "Trung tâm Vật lý ứng dụng và Thiết bị khoa học",
            "Phòng quản lý tổng hợp",
        ]
        cur_dvc = data.get("don_vi_cong_tac_con", "")
        dvc_c1, dvc_c2 = st.columns([4, 1.2])
        dvc_val = dvc_c1.selectbox(
            "Chọn đơn vị con",
            options=[""] + dvc_options,
            index=(dvc_options.index(cur_dvc) + 1) if cur_dvc in dvc_options else 0,
            key="edit_don_vi_cong_tac_con",
        )
        dvc_pub = dvc_c2.checkbox(
            "Public",
            value=("don_vi_cong_tac_con" in current_public),
            key="edit_don_vi_cong_tac_con_pub",
        )
        if dvc_val:
            updated_values["don_vi_cong_tac_con"] = dvc_val
            if dvc_pub:
                new_public_list.append("don_vi_cong_tac_con")

        st.markdown("**➕ Thêm trường mới (tuỳ chọn):**")
        nc1, nc2, nc3 = st.columns([2, 4, 1.2])
        new_k = nc1.text_input("Tên trường (VD: hoc_vi, huong_nghien_cuu)", key="new_field_k")
        new_v = nc2.text_input("Giá trị", key="new_field_v")
        new_pub = nc3.checkbox("Public", value=False, key="new_field_pub")

        if st.form_submit_button("💾 Lưu thay đổi", type="primary", width='stretch'):
            for k, v in updated_values.items():
                data[k] = v
            if new_k.strip():
                clean_k = re.sub(r"[^a-zA-Z0-9_]", "_", new_k.strip().lower())
                data[clean_k] = new_v.strip()
                if new_pub:
                    new_public_list.append(clean_k)

            data["_public_fields"] = list(set(new_public_list))
            if save_user_profile(ctx.own_profile, data):
                write_system_log(ctx.username, f"Cập nhật hồ sơ {ctx.own_profile}", "OK")
                st.success("✅ Đã lưu thông tin và quyền hiển thị Public!")
            else:
                st.error("❌ Không lưu được hồ sơ. Vui lòng thử lại.")
            time.sleep(0.5)
            st.rerun()


def _build_cv_extraction_prompt(raw: str, loai_tai_lieu: str) -> str:
    """Tạo prompt yêu Gemini trích xuất thông tin từ file CV/ly lich."""
    return (
        "Trích xuất TOÀN BỘ thông tin cá nhân và khoa học từ văn bản sau thành JSON THUẦN. "
        "(key viết thường, gạch dưới, tiếng Việt không dấu). Trường nào không có trong văn bản thì để null hoặc bỏ qua (KHÔNG ghi chữ 'không').\n"
        "Bắt buộc có:\n"
        "- 'ho_va_ten', 'hoc_ham', 'hoc_vi', 'chuc_vu', 'don_vi_cong_tac', 'ngay_sinh' (DD/MM/YYYY) nếu có.\n"
        "- 'huong_nghien_cuu': đoạn mô tả hướng nghiên cứu chính nếu có.\n"
        "- 'cong_bo': danh sách mảng các công trình/bài báo khoa học "
        '(mỗi phần tử là dict {"ten_bai_bao", "tac_gia", "tac_gia_dau", "tac_gia_lien_he", "dong_tac_gia", "tap_chi", "nam", "doi", "issn"}).\n'
        "- 'de_tai': danh sách mảng các đề tài nghiên cứu "
        '(mỗi phần tử là dict {"ten_de_tai", "ma_so", "vai_tro", "thoi_gian", "trang_thai"}).\n\n'
        f'Văn bản:\n"""{raw}"""'
    )


def _render_personal_uploader(ctx: UserContext):
    stage = st.session_state.get("upload_stage")

    if stage is None:
        upf = st.file_uploader(
            "Chọn file hồ sơ (.docx hoặc .pdf có lớp văn bản)",
            type=["docx", "pdf"],
            key="personal_uploader_file",
        )
        if upf:
            st.session_state["_upload_profile_bytes"] = upf.getvalue()
            st.session_state["_upload_profile_name"] = upf.name
            st.session_state.upload_stage = "processing"
            st.rerun()

    elif stage == "processing":
        if not has_gemini_api_key():
            st.error("⚠️ Chưa cấu hình GEMINI_API_KEY.")
            st.session_state.upload_stage = None
            return

        prog = st.progress(10, text="📄 Đang đọc file...")
        try:
            raw_bytes = st.session_state.get("_upload_profile_bytes")
            filename = st.session_state.get("_upload_profile_name", "profile.docx")
            raw = smart_truncate(extract_profile_document(raw_bytes, filename))
            prog.progress(25, text="🤖 AI đang trích xuất thông tin...")

            prompt = (
                "Trích xuất TOÀN BỘ thông tin cá nhân và khoa học từ văn bản sau thành JSON THUẦN. "
                "(key viết thường, gạch dưới, tiếng Việt không dấu). Trường nào không có trong văn bản thì để null hoặc bỏ qua (KHÔNG ghi chữ 'không').\n"
                "Bắt buộc có:\n"
                "- 'ho_va_ten', 'hoc_ham', 'hoc_vi', 'chuc_vu', 'don_vi_cong_tac', 'ngay_sinh' (DD/MM/YYYY) nếu có.\n"
                "- 'huong_nghien_cuu': đoạn mô tả hướng nghiên cứu chính nếu có.\n"
                "- 'cong_bo': danh sách mảng các công trình/bài báo khoa học "
                '(mỗi phần tử là dict {"ten_bai_bao", "tac_gia", "tac_gia_dau", "tac_gia_lien_he", "dong_tac_gia", "tap_chi", "nam", "doi", "issn"}).\n'
                "- 'de_tai': danh sách mảng các đề tài nghiên cứu "
                '(mỗi phần tử là dict {"ten_de_tai", "ma_so", "vai_tro", "thoi_gian", "trang_thai"}).\n\n'
                f'Văn bản:\n"""{raw}"""'
            )
            jt, model_name = generate_gemini_text_real(prompt)
            if not jt:
                st.error("❌ Không trích xuất được thông tin từ file qua Gemini.")
                st.session_state.upload_stage = None
                return
            extracted = _parse_json_from_ai(jt)

            # --- Chuẩn hóa & loại bỏ trùng lặp bài báo ngay sau khi AI trích xuất ---
            pub_keys = ("cong_bo", "bai_bao", "san_pham_khoa_hoc")
            pub_list = []
            for pk in pub_keys:
                val = extracted.get(pk)
                if isinstance(val, list):
                    pub_list.extend(val)
            if pub_list:
                catalog = load_journal_catalog()
                normed = normalize_publication_list(pub_list, catalog)
                target_key = None
                for pk in pub_keys:
                    if isinstance(extracted.get(pk), list):
                        target_key = pk
                        break
                if target_key is None:
                    target_key = "cong_bo"
                    extracted[target_key] = []
                extracted[target_key] = normed
                for pk in pub_keys:
                    if pk != target_key and isinstance(extracted.get(pk), list):
                        extracted[pk] = []

            prog.progress(100, text="✅ Hoàn tất")

            st.session_state.upload_extracted = extracted
            st.session_state.upload_detected_name = detect_name_from_data(extracted)
            st.session_state.upload_detected_dob = detect_dob_from_data(extracted)
            st.session_state.upload_stage = "review"
            st.rerun()

        except ScannedPdfError:
            prog.empty()
            st.warning(
                "⚠️ **File PDF này là bản scan ảnh (không có lớp văn bản - text layer).**\n\n"
                "👉 Vui lòng dùng **[iLovePDF OCR PDF](https://www.ilovepdf.com/ocr-pdf)** "
                "(chọn ngôn ngữ **Vietnamese**) để tạo lớp văn bản trước khi upload lại."
            )
            if st.button("🔄 Chọn file khác", key="btn_retry_scan_personal"):
                st.session_state.upload_stage = None
                st.rerun()
        except Exception as e:
            prog.empty()
            st.error(f"Lỗi đọc file: {e}")
            st.session_state.upload_stage = None

    elif stage == "review":
        extracted = st.session_state.upload_extracted or {}
        st.success(f"✅ Trích xuất được **{len(extracted)} trường** dữ liệu.")

        # --- Chuẩn hóa danh sách bài báo theo 12 trường Scopus trước khi lưu ---
        catalog = load_journal_catalog()
        pub_keys = ("cong_bo", "bai_bao", "san_pham_khoa_hoc")
        normalized_pubs = []
        for pk in pub_keys:
            val = extracted.get(pk)
            if isinstance(val, list):
                normalized_pubs.extend(val)
        if normalized_pubs:
            normed = normalize_publication_list(normalized_pubs, catalog)
            extracted["bai_bao_chuan_scopus"] = normed
            st.info(
                f"🔎 Đã chuẩn hóa **{len(normed)}** bài báo theo 12 trường Scopus "
                f"(đã đối chiếu kho danh mục & Crossref nếu thiếu thông tin)."
            )

        with st.expander("👁️ Xem dữ liệu trích xuất", expanded=True):
            st.json(extracted)

        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("🔄 Gộp vào hồ sơ", type="primary", width='stretch'):
                final, _ = merge_and_save(ctx.own_profile, extracted)
                if final is False or final is None:
                    st.error("❌ Không lưu được hồ sơ. Dữ liệu trích xuất vẫn được giữ.")
                    return
                st.session_state.upload_stage = None
                st.success("✅ Đã gộp vào hồ sơ!")
                time.sleep(0.5)
                st.rerun()
        with c2:
            if st.button("♻️ Ghi đè hồ sơ", width='stretch'):
                final, _ = merge_and_save(ctx.own_profile, extracted, overwrite=True)
                if final is False or final is None:
                    st.error("❌ Không lưu được hồ sơ. Dữ liệu trích xuất vẫn được giữ.")
                    return
                st.session_state.upload_stage = None
                st.success("✅ Đã ghi đè hồ sơ!")
                time.sleep(0.5)
                st.rerun()
        with c3:
            if st.button("❌ Hủy", width='stretch'):
                st.session_state.upload_stage = None
                st.rerun()


def _render_tab_scientific_cv(ctx: UserContext):
    st.subheader("🎓 Xuất & Điền Mẫu Lý Lịch Khoa Học")
    templates = list_form_templates()
    if not templates:
        st.info("Thư viện biểu mẫu chưa có mẫu nào.")
        return

    labels = {
        str(t.get("id", "")): f"{t.get('title', '')} ({len(t.get('fields', []))} trường)"
        for t in templates
        if isinstance(t, dict)
    }
    tpl_ids = [str(t.get("id", "")) for t in templates if isinstance(t, dict) and t.get("id")]
    sel_tid = st.selectbox(
        "Chọn mẫu Lý lịch khoa học / Biểu mẫu:",
        options=tpl_ids,
        format_func=lambda x: labels[x],
        key="cv_tpl_select",
    )

    if st.button("✍️ Điền tự động từ hồ sơ của tôi", type="primary", width='stretch'):
        meta = get_form_template(sel_tid)
        docx_bytes = get_template_docx_bytes(sel_tid)
        tdata = load_user_profile(ctx.own_profile)

        if not meta or not docx_bytes or not tdata:
            st.error("Thiếu dữ liệu mẫu hoặc hồ sơ cá nhân trống.")
            return

        prog = st.progress(15, text="🤖 AI đang điền thông tin...")
        try:
            fields = meta.get("fields", [])
            tdata_small = truncate_profile_for_prompt(tdata, MAX_CHARS // 2)
            prompt = (
                "Điền thông tin từ HỒ SƠ sau vào các TRƯỜNG của biểu mẫu.\n"
                f"HỒ SƠ: {json.dumps(tdata_small, ensure_ascii=False)}\n"
                f"CÁC TRƯỜNG: {json.dumps(fields, ensure_ascii=False)}\n"
                'Trả về JSON object { "Tên trường": "Giá trị" }, không bịa đặt.'
            )
            jt = call_model_json(prompt, prog, 20, 80, label="🤖 Đang map dữ liệu")
            filled_json = _parse_json_from_ai(jt)

            doc = Document(io.BytesIO(docx_bytes))
            filled_count = 0

            def _fill_p(p, label, value):
                txt = fix_tcvn3_text(p.text)
                if not txt.strip():
                    return False
                pat = re.compile(
                    rf"({re.escape(fix_tcvn3_text(label))}\s*[:：]\s*)(.*)$",
                    re.IGNORECASE,
                )
                m = pat.search(txt)
                if m:
                    new_t = txt[:m.start(2)] + str(value)
                    for r in p.runs:
                        r.text = ""
                    if p.runs:
                        p.runs[0].text = new_t
                    else:
                        p.add_run(new_t)
                    return True
                return False

            for p in doc.paragraphs:
                for k, v in filled_json.items():
                    if v and _fill_p(p, k, v):
                        filled_count += 1
            for tbl in doc.tables:
                for row in tbl.rows:
                    for cell in row.cells:
                        for p in cell.paragraphs:
                            for k, v in filled_json.items():
                                if v and _fill_p(p, k, v):
                                    filled_count += 1

            bio = io.BytesIO()
            doc.save(bio)
            out_bytes = bio.getvalue()
            prog.progress(100, text=f"✅ Đã điền {filled_count} trường")

            render_docx_preview(out_bytes, height=550)
            st.download_button(
                "📥 Tải về file (.docx)",
                data=out_bytes,
                file_name=f"LLKH_{ctx.own_profile}_{sel_tid}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                width='stretch',
            )
        except Exception as e:
            prog.empty()
            st.error(f"Lỗi xuất lý lịch: {e}")


PRODUCT_SOURCE_KEYS = {
    "de_tai": ("de_tai",),
    "bai_bao": ("bai_bao_cong_bo", "cong_bo", "bai_bao", "cong_trinh"),
    "van_bang_shtt": ("van_bang_shtt",),
    "sach": ("san_pham_khoa_hoc",),
}

PRODUCT_LABELS = {
    "de_tai": "Đề tài & Dự án nghiên cứu",
    "bai_bao": "Công bố khoa học (bài báo)",
    "van_bang_shtt": "Văn bằng Sở hữu trí tuệ",
    "sach": "Sách, Giáo trình",
}

PRODUCT_FIELDS = {
    "de_tai": (
        ("ten_de_tai", "Tên đề tài *"),
        ("ma_so", "Mã số"),
        ("vai_tro", "Vai trò"),
        ("thoi_gian", "Thời gian thực hiện"),
        ("trang_thai", "Trạng thái"),
    ),
    "bai_bao": (
        ("ten_cong_trinh", "Tên công trình / bài báo *"),
        ("nam_cong_bo", "Năm công bố"),
        ("noi_cong_bo", "Nơi công bố"),
        ("loai_cong_trinh", "Loại công trình"),
        ("phan_loai", "Phân loại chất lượng"),
        ("vai_tro", "Vai trò"),
        ("doi", "DOI"),
        ("issn", "ISSN"),
    ),
    "van_bang_shtt": (
        ("loai_van_bang", "Loại văn bằng"),
        ("ten_van_bang", "Tên văn bằng *"),
        ("tac_gia_chinh", "Tác giả chính *"),
        ("dong_tac_gia", "Đồng tác giả"),
        ("chu_bang", "Chủ bằng"),
        ("so_don", "Số đơn"),
        ("ngay_nop_don", "Ngày nộp đơn"),
        ("so_bang", "Số bằng"),
        ("so_quyet_dinh", "Số quyết định"),
        ("ngay_quyet_dinh", "Ngày quyết định"),
        ("ghi_chu", "Ghi chú"),
    ),
    "sach": (
        ("ten_sach", "Tên sách / Giáo trình *"),
        ("tac_gia", "Tác giả / Soạn thảo *"),
        ("nha_xuat_ban", "Nhà xuất bản"),
        ("nam_xuat_ban", "Năm xuất bản"),
        ("isbn", "ISBN"),
        ("vai_tro", "Vai trò"),
        ("loai_sach", "Loại"),
    ),
}


def _get_product_refs(data: dict, product_type: str) -> list[dict]:
    """Liệt kê sản phẩm kèm vị trí thật trong dữ liệu gốc."""
    refs = []
    for source_key in PRODUCT_SOURCE_KEYS[product_type]:
        items = data.get(source_key, [])
        if not isinstance(items, list):
            continue
        for index, item in enumerate(items):
            if _is_meaningful_value(item):
                refs.append({
                    "product_type": product_type,
                    "source_key": source_key,
                    "index": index,
                    "item": item,
                })
    return refs


def _get_product_item(data: dict, ref: dict):
    items = data.get(ref.get("source_key", ""), [])
    index = ref.get("index", -1)
    if isinstance(items, list) and isinstance(index, int) and 0 <= index < len(items):
        return items[index]
    return None


def _product_title(ref: dict) -> str:
    item = ref.get("item")
    product_type = ref["product_type"]
    if not isinstance(item, dict):
        return str(item or "Chưa đặt tên")
    keys = {
        "de_tai": ("ten_de_tai",),
        "bai_bao": ("ten_cong_trinh", "ten_bai_bao", "title", "ten"),
        "van_bang_shtt": ("ten_van_bang",),
        "sach": ("ten_sach",),
    }[product_type]
    for key in keys:
        value = _clean_text(item.get(key))
        if value:
            return value
    return "Chưa đặt tên"


def _product_caption(ref: dict) -> str:
    item = ref.get("item")
    if not isinstance(item, dict):
        return ""
    product_type = ref["product_type"]
    if product_type == "de_tai":
        parts = [item.get("ma_so"), item.get("vai_tro"), item.get("thoi_gian"), item.get("trang_thai")]
    elif product_type == "bai_bao":
        parts = [item.get("nam_cong_bo") or item.get("nam") or item.get("year"), item.get("noi_cong_bo") or item.get("tap_chi"), item.get("vai_tro")]
    elif product_type == "van_bang_shtt":
        parts = [item.get("loai_van_bang"), item.get("so_bang"), item.get("ngay_quyet_dinh")]
    else:
        parts = [item.get("tac_gia"), item.get("nha_xuat_ban"), item.get("nam_xuat_ban")]
    return " · ".join(str(part).strip() for part in parts if _is_meaningful_value(part))


def _filter_product_refs(refs: list[dict], year_mode: str, current_year: int) -> list[dict]:
    result = []
    for ref in refs:
        year = _extract_year(ref.get("item"))
        if year_mode == "Tất cả" or year is None:
            result.append(ref)
            continue
        try:
            count = int(year_mode.split()[0])
            if year >= current_year - count + 1:
                result.append(ref)
        except Exception:
            result.append(ref)
    return result


def _update_product_in_data(data: dict, ref: dict, values: dict) -> dict:
    updated_data = copy.deepcopy(data)
    source_key = ref["source_key"]
    index = ref["index"]
    original = updated_data[source_key][index]
    if isinstance(original, dict):
        updated_item = dict(original)
    else:
        title_field = PRODUCT_FIELDS[ref["product_type"]][0][0]
        updated_item = {title_field: str(original or "")}
    updated_item.update(values)
    updated_data[source_key][index] = updated_item
    return updated_data


def _delete_product_in_data(data: dict, ref: dict) -> dict:
    updated_data = copy.deepcopy(data)
    updated_data[ref["source_key"]].pop(ref["index"])
    return updated_data


def _persist_product_data(ctx: UserContext, updated_data: dict, action: str) -> bool:
    if not save_user_profile(ctx.own_profile, updated_data):
        return False
    write_system_log(ctx.username, action, "OK")
    st.session_state["product_flash"] = action
    return True


def _render_product_edit_fields(ref: dict, item) -> dict:
    values = {}
    columns = st.columns(2)
    aliases = {
        "ten_cong_trinh": ("ten_bai_bao", "title", "ten"),
        "nam_cong_bo": ("nam", "year"),
        "noi_cong_bo": ("tap_chi", "source_title"),
        "loai_cong_trinh": ("document_type",),
    }
    for field_index, (field, label) in enumerate(PRODUCT_FIELDS[ref["product_type"]]):
        current = ""
        if isinstance(item, dict):
            current = item.get(field, "")
            if not current:
                for alias in aliases.get(field, ()):
                    if item.get(alias):
                        current = item[alias]
                        break
            if field == "vai_tro" and ref["product_type"] == "bai_bao" and not current:
                current = item.get("author_role", "")
                if not current and item.get("tac_gia_dau"):
                    current = "Tác giả đầu"
                elif not current and item.get("tac_gia_lien_he"):
                    current = "Tác giả liên hệ"
                elif not current and item.get("dong_tac_gia"):
                    current = "Đồng tác giả"
        target = columns[field_index % 2]
        values[field] = target.text_input(
            label,
            value=str(current or ""),
            key=f"product_edit_{ref['product_type']}_{ref['source_key']}_{ref['index']}_{field}",
        )
    return values


@st.dialog("✏️ Sửa sản phẩm khoa học", width="large")
def _edit_product_dialog(ctx: UserContext, ref: dict, item):
    st.caption(PRODUCT_LABELS[ref["product_type"]])
    with st.form(f"form_product_edit_{ref['product_type']}_{ref['source_key']}_{ref['index']}"):
        values = _render_product_edit_fields(ref, item)
        save = st.form_submit_button("💾 Lưu thay đổi", type="primary")
        cancel = st.form_submit_button("Hủy", type="secondary")
    if cancel:
        st.session_state.pop("product_editing_ref", None)
        st.rerun()
    if not save:
        return

    required = {
        "de_tai": ("ten_de_tai",),
        "bai_bao": ("ten_cong_trinh",),
        "van_bang_shtt": ("ten_van_bang", "tac_gia_chinh"),
        "sach": ("ten_sach", "tac_gia"),
    }[ref["product_type"]]
    if any(not values.get(field, "").strip() for field in required):
        st.error("Vui lòng điền đầy đủ các trường bắt buộc có dấu *.")
        return
    if ref["product_type"] == "bai_bao":
        role = values.get("vai_tro", "").strip()
        values["tac_gia_dau"] = role == "Tác giả đầu"
        values["tac_gia_lien_he"] = role == "Tác giả liên hệ"
        values["dong_tac_gia"] = role == "Đồng tác giả"

    updated_data = _update_product_in_data(
        load_user_profile(ctx.own_profile) or {}, ref, values
    )
    if _persist_product_data(ctx, updated_data, f"Cập nhật {_product_title(ref)}"):
        st.session_state.pop("product_editing_ref", None)
        st.rerun()
    else:
        st.error("Không lưu được thay đổi. Vui lòng thử lại.")


@st.dialog("🗑️ Xác nhận xóa sản phẩm")
def _delete_product_dialog(ctx: UserContext, ref: dict):
    st.warning(f"Bạn có chắc muốn xóa **{_product_title(ref)}** khỏi hồ sơ không?")
    st.caption("Thao tác này chỉ xóa đúng sản phẩm đã chọn.")
    confirm_col, cancel_col = st.columns(2)
    if confirm_col.button("🗑️ Xác nhận xóa", type="secondary", width="stretch"):
        updated_data = _delete_product_in_data(load_user_profile(ctx.own_profile) or {}, ref)
        if _persist_product_data(ctx, updated_data, f"Xóa {_product_title(ref)}"):
            st.session_state.pop("product_deleting_ref", None)
            st.rerun()
        else:
            st.error("Không lưu được thao tác xóa. Vui lòng thử lại.")
    if cancel_col.button("Hủy", width="stretch"):
        st.session_state.pop("product_deleting_ref", None)
        st.rerun()


def _render_product_dialogs(ctx: UserContext, data: dict):
    editing = st.session_state.get("product_editing_ref")
    if editing:
        item = _get_product_item(data, editing)
        if item is None:
            st.session_state.pop("product_editing_ref", None)
        else:
            editing = dict(editing)
            editing["item"] = item
            _edit_product_dialog(ctx, editing, item)
    deleting = st.session_state.get("product_deleting_ref")
    if deleting:
        item = _get_product_item(data, deleting)
        if item is None:
            st.session_state.pop("product_deleting_ref", None)
        else:
            deleting = dict(deleting)
            deleting["item"] = item
            _delete_product_dialog(ctx, deleting)


def _render_product_manager(profile_key: str, product_type: str, refs: list[dict]):
    st.markdown(f"#### {PRODUCT_LABELS[product_type]}")
    if not refs:
        st.info("Chưa có sản phẩm nào phù hợp.")
        return
    page_key = f"{profile_key}_manage_{product_type}"
    current, total_pages, page_refs = _paginate_state(page_key, refs)
    start_number = (current - 1) * PAGE_SIZE + 1
    for display_index, ref in enumerate(page_refs, start=start_number):
        with st.container(border=True):
            info_col, edit_col, delete_col = st.columns(
                [5.2, 1, 1], vertical_alignment="center"
            )
            info_col.markdown(f"**{display_index}. {_product_title(ref)}**")
            caption = _product_caption(ref)
            if caption:
                info_col.caption(caption)
            identity = f"{ref['product_type']}_{ref['source_key']}_{ref['index']}"
            if edit_col.button("✏️ Sửa", key=f"edit_{identity}", width="stretch"):
                st.session_state["product_editing_ref"] = {
                    key: value for key, value in ref.items() if key != "item"
                }
                st.rerun()
            if delete_col.button("🗑️ Xóa", key=f"delete_{identity}", width="stretch"):
                st.session_state["product_deleting_ref"] = {
                    key: value for key, value in ref.items() if key != "item"
                }
                st.rerun()
    _render_pagination_controls(page_key, current, total_pages)


def _render_tab_products(ctx: UserContext):
    data = load_user_profile(ctx.own_profile) or {}

    # --- Thống kê tóm tắt ---
    st.markdown("### 📊 Thống kê sản phẩm khoa học")
    total_de_tai = len(data.get("de_tai", [])) if isinstance(data.get("de_tai"), list) else 0
    pubs = []
    for k in ("bai_bao_cong_bo", "cong_bo", "bai_bao", "cong_trinh"):
        v = data.get(k)
        if isinstance(v, list):
            pubs.extend(v)
    total_pub = len(pubs)
    total_shtt = len(data.get("van_bang_shtt", [])) if isinstance(data.get("van_bang_shtt"), list) else 0
    total_sach = len(data.get("san_pham_khoa_hoc", [])) if isinstance(data.get("san_pham_khoa_hoc"), list) else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Đề tài", total_de_tai)
    c2.metric("Công bố khoa học", total_pub)
    c3.metric("Văn bằng SHTT", total_shtt)
    c4.metric("Sách / Giáo trình", total_sach)

    st.markdown("---")

    current_year = datetime.now().year

    year_mode = st.selectbox(
        "Lọc theo năm",
        options=[
            "Tất cả",
            "1 năm gần nhất",
            "2 năm gần nhất",
            "3 năm gần nhất",
            "4 năm gần nhất",
            "5 năm gần nhất",
        ],
        index=0,
        key="tab_products_year_mode",
    )

    st.markdown("---")

    flash = st.session_state.pop("product_flash", None)
    if flash:
        st.success(f"✅ {flash}")

    for product_type in PRODUCT_SOURCE_KEYS:
        refs = _get_product_refs(data, product_type)
        filtered_refs = _filter_product_refs(refs, year_mode, current_year)
        _render_product_manager(ctx.own_profile, product_type, filtered_refs)

    _render_product_dialogs(ctx, data)

    st.markdown("---")

    # ========================================================
    # TẢI TÀI LIỆU (CV / MINH CHỨNG)
    # ========================================================
    with st.expander("📤 Tải tài liệu (CV / Minh chứng bài báo / Văn bằng SHTT / Sách)", expanded=False):
        from ui.document_upload_ui import render_document_upload
        render_document_upload(ctx)

    # ========================================================
    # THÊM CÔNG BỐ KHOA HỌC MỚI
    # ========================================================
    _render_add_publication_form(ctx, data)

    st.markdown("---")

    # ========================================================
    # MỤC CŨ: QUẢN LÝ ĐỀ TÀI (giữ nguyên)
    # ========================================================
    projects = data.get("de_tai", [])
    if not isinstance(projects, list):
        projects = []

    with st.expander("➕ Thêm đề tài mới", expanded=len(projects) == 0):
        with st.form("form_add_project"):
            ten_dt = st.text_input("Tên đề tài *")
            c1, c2 = st.columns(2)
            ma_so = c1.text_input("Mã số đề tài")
            vai_tro = c2.selectbox(
                "Vai trò",
                ["Chủ nhiệm đề tài", "Thư ký khoa học", "Thành viên chính", "Thành viên"],
            )
            c3, c4 = st.columns(2)
            thoi_gian = c3.text_input("Thời gian thực hiện (VD: 2025 - 2027)")
            trang_thai = c4.selectbox(
                "Trạng thái",
                ["Đang thực hiện", "Đã nghiệm thu", "Đề xuất mới"],
            )

            if st.form_submit_button("💾 Thêm đề tài", type="primary"):
                if not ten_dt.strip():
                    st.error("Vui lòng nhập tên đề tài.")
                else:
                    projects.append({
                        "ten_de_tai": ten_dt.strip(),
                        "ma_so": ma_so.strip(),
                        "vai_tro": vai_tro,
                        "thoi_gian": thoi_gian.strip(),
                        "trang_thai": trang_thai,
                    })
                    data["de_tai"] = projects
                    if save_user_profile(ctx.own_profile, data):
                        st.success("✅ Đã thêm đề tài!")
                    else:
                        st.error("❌ Không lưu được đề tài. Vui lòng thử lại.")
                    st.rerun()



# =====================================================================
# MỚI: FORM THÊM CÔNG BỐ KHOA HỌC (Bài báo / Văn bằng SHTT / Sách-Giao trình)
# =====================================================================
def _render_add_publication_form(ctx: UserContext, data: dict):
    """Form thêm công bố khoa học mới.

    Cho phép chọn loại sản phẩm (Bài báo khoa học / Văn bằng sở hữu trí tuệ /
    Sách & Giáo trình), nhập thủ công các trường tương ứng, hoặc upload minh
    chứng (.pdf/.docx) để Gemini trích xuất và điền tự động vào form.
    """
    st.markdown("### ➕ Thêm công bố khoa học mới")

    loai_options = [
        "Bài báo khoa học",
        "Văn bằng sở hữu trí tuệ",
        "Sách / Giáo trình",
    ]
    loai = st.selectbox(
        "Chọn loại sản phẩm",
        options=loai_options,
        key="pub_loai_san_pham",
    )

    # Khởi tạo các giá trị form trong session state (để Gemini có thể điền tự động)
    if "pub_form_values" not in st.session_state:
        st.session_state["pub_form_values"] = {}
    fv = st.session_state["pub_form_values"]

    st.markdown("---")

    # ---- Upload minh chứng để điền tự động bằng Gemini ----
    st.markdown("#### 📎 Hoặc: Tải lên minh chứng để điền tự động (Gemini AI)")
    st.caption(
        "Hỗ trợ file .pdf và .docx (có lớp văn bản). "
        "Nếu không upload, cứ nhập thủ công ở trên rồi nhấn Lưu."
    )

    stage_key = "pub_upload_stage"
    bytes_key = "pub_upload_bytes"
    name_key = "pub_upload_name"
    extracted_key = "pub_upload_extracted"

    if st.session_state.get(stage_key) is None:
        upf = st.file_uploader(
            "Tải lên file minh chứng (.docx, .pdf, .png, .jpg, .jpeg)",
            type=["docx", "pdf", "png", "jpg", "jpeg"],
            key="pub_uploader",
        )
        if upf:
            st.session_state[bytes_key] = upf.getvalue()
            st.session_state[name_key] = upf.name
            st.session_state[stage_key] = "uploaded"
            st.rerun()
    elif st.session_state.get(stage_key) == "uploaded":
        st.info(f"📄 Đã chọn file: **{st.session_state.get(name_key, 'minh_chung')}**")
        if st.button(
            "🔍 Phân tích minh chứng",
            key="pub_analyze_btn",
            type="primary",
            width='stretch',
        ):
            _analyze_publication_upload(loai)
    elif st.session_state.get(stage_key) == "review":
        extracted = st.session_state.get(extracted_key) or {}
        st.success(
            f"✅ Trích xuất được **{len(extracted)} trường** từ "
            f"'{st.session_state.get(name_key, 'file')}'. "
            "Các ô nhập ở trên đã được điền (nếu trùng tên trường)."
        )
        with st.expander("🔍 Xem kết quả trích xuất thô", expanded=False):
            st.code(
                json.dumps(extracted, ensure_ascii=False, indent=2),
                language="json",
            )
        if st.button(
            "🗑️ Bỏ qua kết quả trích xuất",
            key="pub_discard_btn",
            width='stretch',
        ):
            st.session_state[stage_key] = None
            st.session_state.pop(bytes_key, None)
            st.session_state.pop(name_key, None)
            st.session_state.pop(extracted_key, None)
            st.rerun()

    # ---- Form chỉnh sửa các trường sau khi trích xuất ----
    if st.session_state.get(stage_key) == "review":
        extracted = st.session_state.get(extracted_key) or {}
        _render_edit_fields(loai, fv, extracted)

    st.markdown("---")

    # ---- Nút lưu (chỉ hiển thị sau khi đã phân tích có dữ liệu) ----
    if st.session_state.get(stage_key) == "review":
        if st.button(
            "💾 Lưu công bố vào hồ sơ",
            key="pub_save_btn",
            type="primary",
            width='stretch',
        ):
            _save_publication(ctx, loai, fv, data)


def _build_publication_extraction_prompt(loai: str, raw: str) -> str:
    """Xây dựng prompt yêu Gemini trích xuất thông tin công bố từ văn bản minh chứng."""
    base = (
        "Trích xuất thông tin từ file minh chứng đính kèm dưới đây thành JSON thuần "
        "(không bọc markdown, không giải thích thêm).\n"
        "Nếu trường nào không có, để chuỗi rỗng \"\".\n\n"
        "Trả về đối tượng JSON có các key sau:\n"
    )
    if raw:
        base = (
            "Trích xuất thông tin từ văn bản minh chứng dưới đây thành JSON thuần "
            "(không bọc markdown, không giải thích thêm).\n"
            "Nếu trường nào không có, để chuỗi rỗng \"\".\n\n"
            f"Nội dung minh chứng:\n\"\"\"{raw[:12000]}\"\"\"\n\n"
            "Trả về đối tượng JSON có các key sau:\n"
        )
    if loai == "Bài báo khoa học":
        fields = (
            "- ten_cong_trinh: tên công trình / bài báo\n"
            "- nam_cong_bo: năm công bố\n"
            "- noi_cong_bo: nơi công bố (tạp chí, hội nghị)\n"
            "- loai_cong_trinh: loại công trình (Tạp chí quốc tế / Hội nghị quốc tế / Tạp chí trong nước / Khác)\n"
            "- phan_loai: phân loại chất lượng (Scopus Q1-Q4, ISI/SCI-EE, SCI, ...)\n"
            "- vai_tro: vai trò (Tác giả đầu / Tác giả liên hệ / Đồng tác giả)\n"
            "- doi: DOI\n"
            "- issn: ISSN\n"
        )
    elif loai == "Văn bằng sở hữu trí tuệ":
        fields = (
            "- loai_van_bang: loại văn bằng (Sáng chế, Giải pháp hữu ích, Kiểu dáng công nghiệp, ...)\n"
            "- ten_van_bang: tên văn bằng\n"
            "- tac_gia_chinh: tác giả chính\n"
            "- dong_tac_gia: đồng tác giả\n"
            "- chu_bang: chủ bằng\n"
            "- so_don: số đơn\n"
            "- ngay_nop_don: ngày nộp đơn (dd/mm/yyyy)\n"
            "- so_bang: số bằng\n"
            "- so_quyet_dinh: số quyết định\n"
            "- ngay_quyet_dinh: ngày quyết định (dd/mm/yyyy)\n"
            "- ghi_chu: ghi chú\n"
        )
    else:  # Sách / Giáo trình
        fields = (
            "- ten_sach: tên sách / giáo trình\n"
            "- tac_gia: tác giả / soạn thảo\n"
            "- nha_xuat_ban: nhà xuất bản\n"
            "- nam_xuat_ban: năm xuất bản\n"
            "- isbn: ISBN\n"
            "- vai_tro: vai trò (Chủ biên / Đồng biên soạn / Giám mục / Khác)\n"
            "- loai_sach: loại (Sách môn học / Giáo trình / Tài liệu tham khảo / Khác)\n"
        )
    return base + fields


def _apply_extracted_to_form(extracted: dict):
    """Gộp giá trị Gemini trích xuất vào các ô form hiện đang hiển thị."""
    fv = st.session_state.setdefault("pub_form_values", {})
    for k, v in extracted.items():
        if v not in (None, ""):
            fv[k] = str(v)


def _render_edit_fields(loai: str, fv: dict, extracted: dict):
    """Hiển thị các ô nhập để người dùng chỉnh sửa kết quả Gemini trước khi lưu."""
    st.markdown("#### ✏️ Chỉnh sửa thông tin trước khi lưu")
    if loai == "Bài báo khoa học":
        c1, c2 = st.columns(2)
        fv["ten_cong_trinh"] = c1.text_input(
            "Tên công trình / bài báo *",
            value=extracted.get("ten_cong_trinh", fv.get("ten_cong_trinh", "")),
            key="pub_in_ten_cong_trinh",
        )
        fv["nam_cong_bo"] = c2.text_input(
            "Năm công bố",
            value=extracted.get("nam_cong_bo", fv.get("nam_cong_bo", "")),
            key="pub_in_nam_cong_bo",
        )
        fv["noi_cong_bo"] = st.text_input(
            "Nơi công bố (tạp chí, hội nghị...)",
            value=extracted.get("noi_cong_bo", fv.get("noi_cong_bo", "")),
            key="pub_in_noi_cong_bo",
        )
        c3, c4 = st.columns(2)
        fv["loai_cong_trinh"] = c3.selectbox(
            "Loại công trình",
            ["Tạp chí quốc tế", "Hội nghị quốc tế", "Tạp chí trong nước", "Khác"],
            index=0,
            key="pub_in_loai_cong_trinh",
        )
        fv["phan_loai"] = c4.selectbox(
            "Phân loại chất lượng",
            [
                "Scopus Q1", "Scopus Q2", "Scopus Q3", "Scopus Q4",
                "ISI/SCI-EE Q1", "ISI/SCI-EE Q2", "SCI",
                "Hội nghị quốc tế", "Tạp chí trong nước", "Khác",
            ],
            index=0,
            key="pub_in_phan_loai",
        )
        c5, c6 = st.columns(2)
        fv["vai_tro"] = c5.selectbox(
            "Vai trò",
            ["Tác giả đầu", "Tác giả liên hệ", "Đồng tác giả"],
            index=2,
            key="pub_in_vai_tro",
        )
        fv["doi"] = c6.text_input(
            "DOI",
            value=extracted.get("doi", fv.get("doi", "")),
            key="pub_in_doi",
        )
        fv["issn"] = st.text_input(
            "ISSN",
            value=extracted.get("issn", fv.get("issn", "")),
            key="pub_in_issn",
        )

    elif loai == "Văn bằng sở hữu trí tuệ":
        c1, c2 = st.columns(2)
        fv["loai_van_bang"] = c1.text_input(
            "Loại văn bằng *",
            value=extracted.get("loai_van_bang", fv.get("loai_van_bang", "")),
            key="pub_in_loai_van_bang",
        )
        fv["ten_van_bang"] = c2.text_input(
            "Tên văn bằng *",
            value=extracted.get("ten_van_bang", fv.get("ten_van_bang", "")),
            key="pub_in_ten_van_bang",
        )
        c3, c4 = st.columns(2)
        fv["tac_gia_chinh"] = c3.text_input(
            "Tác giả chính *",
            value=extracted.get("tac_gia_chinh", fv.get("tac_gia_chinh", "")),
            key="pub_in_tac_gia_chinh",
        )
        fv["dong_tac_gia"] = c4.text_input(
            "Đồng tác giả (cách nhau bởi dấu phẩy)",
            value=extracted.get("dong_tac_gia", fv.get("dong_tac_gia", "")),
            key="pub_in_dong_tac_gia",
        )
        c5, c6 = st.columns(2)
        fv["chu_bang"] = c5.text_input(
            "Chủ bằng",
            value=extracted.get("chu_bang", fv.get("chu_bang", "")),
            key="pub_in_chu_bang",
        )
        fv["so_don"] = c6.text_input(
            "Số đơn",
            value=extracted.get("so_don", fv.get("so_don", "")),
            key="pub_in_so_don",
        )
        c7, c8 = st.columns(2)
        fv["ngay_nop_don"] = c7.text_input(
            "Ngày nộp đơn (dd/mm/yyyy)",
            value=extracted.get("ngay_nop_don", fv.get("ngay_nop_don", "")),
            key="pub_in_ngay_nop_don",
        )
        fv["so_bang"] = c8.text_input(
            "Số bằng",
            value=extracted.get("so_bang", fv.get("so_bang", "")),
            key="pub_in_so_bang",
        )
        c9, c10 = st.columns(2)
        fv["so_quyet_dinh"] = c9.text_input(
            "Số quyết định",
            value=extracted.get("so_quyet_dinh", fv.get("so_quyet_dinh", "")),
            key="pub_in_so_quyet_dinh",
        )
        fv["ngay_quyet_dinh"] = c10.text_input(
            "Ngày quyết định (dd/mm/yyyy)",
            value=extracted.get("ngay_quyet_dinh", fv.get("ngay_quyet_dinh", "")),
            key="pub_in_ngay_quyet_dinh",
        )
        fv["ghi_chu"] = st.text_input(
            "Ghi chú",
            value=extracted.get("ghi_chu", fv.get("ghi_chu", "")),
            key="pub_in_ghi_chu",
        )

    else:  # Sách / Giáo trình
        c1, c2 = st.columns(2)
        fv["ten_sach"] = c1.text_input(
            "Tên sách / giáo trình *",
            value=extracted.get("ten_sach", fv.get("ten_sach", "")),
            key="pub_in_ten_sach",
        )
        fv["tac_gia"] = c2.text_input(
            "Tác giả / Soạn thảo *",
            value=extracted.get("tac_gia", fv.get("tac_gia", "")),
            key="pub_in_tac_gia",
        )
        c3, c4 = st.columns(2)
        fv["nha_xuat_ban"] = c3.text_input(
            "Nhà xuất bản",
            value=extracted.get("nha_xuat_ban", fv.get("nha_xuat_ban", "")),
            key="pub_in_nha_xuat_ban",
        )
        fv["nam_xuat_ban"] = c4.text_input(
            "Năm xuất bản",
            value=extracted.get("nam_xuat_ban", fv.get("nam_xuat_ban", "")),
            key="pub_in_nam_xuat_ban",
        )
        c5, c6 = st.columns(2)
        fv["isbn"] = c5.text_input(
            "ISBN",
            value=extracted.get("isbn", fv.get("isbn", "")),
            key="pub_in_isbn",
        )
        fv["vai_tro"] = c6.selectbox(
            "Vai trò",
            ["Chủ biên", "Đồng biên soạn", "Giám mục", "Khác"],
            index=0,
            key="pub_in_vai_tro_sach",
        )
        fv["loai_sach"] = st.selectbox(
            "Loại",
            ["Sách môn học", "Giáo trình", "Tài liệu tham khảo", "Khác"],
            index=0,
            key="pub_in_loai_sach",
        )


def _analyze_publication_upload(loai: str):
    """Gửi file minh chứng (PDF/ảnh/DOCX) lên Gemini để trích xuất thông tin công bố.

    - PDF / PNG / JPG / JPEG: gửi trực tiếp file nhị phân lên Gemini multimodal.
    - DOCX: trích xuất văn bản cục bộ rồi gửi văn bản lên Gemini (vì DOCX là file nén).
    """
    raw_bytes = st.session_state.get("pub_upload_bytes")
    filename = st.session_state.get("pub_upload_name", "minh_chung")
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    try:
        # ---------- DOCX: trích xuất văn bản rồi gửi văn bản ----------
        if ext == "docx":
            try:
                raw = extract_text_from_docx(io.BytesIO(raw_bytes))
            except Exception as e:
                st.error(f"❌ Lỗi đọc file DOCX: {e}")
                st.session_state["pub_upload_stage"] = None
                return
            if not raw or len(raw.strip()) < 10:
                st.error("❌ File DOCX không có nội dung văn bản hoặc nội dung quá ít.")
                st.session_state["pub_upload_stage"] = None
                return
            prompt = _build_publication_extraction_prompt(loai, raw)
            prog = st.progress(30, text="🤖 AI đang phân tích minh chứng...")
            jt, model_name = generate_gemini_text_real(prompt)
            prog.empty()

        # ---------- PDF / ẢNH: gửi trực tiếp file nhị phân lên Gemini ----------
        elif ext in ("pdf", "png", "jpg", "jpeg"):
            mime_map = {
                "pdf": "application/pdf",
                "png": "image/png",
                "jpg": "image/jpeg",
                "jpeg": "image/jpeg",
            }
            mime_type = mime_map.get(ext)
            if not mime_type:
                st.error(
                    "❌ Định dạng file không hỗ trợ (chỉ hỗ trợ .pdf, .png, .jpg, .jpeg, .docx)."
                )
                st.session_state["pub_upload_stage"] = None
                return

            prompt = _build_publication_extraction_prompt(loai, None)
            prog = st.progress(30, text="🤖 AI đang phân tích minh chứng...")
            jt, model_name = generate_gemini_with_file_real(prompt, raw_bytes, mime_type)
            prog.empty()

        else:
            st.error(
                "❌ Định dạng file không hỗ trợ (chỉ hỗ trợ .pdf, .png, .jpg, .jpeg, .docx)."
            )
            st.session_state["pub_upload_stage"] = None
            return

        if not jt:
            st.error(
                "❌ Không trích xuất được thông tin từ file qua Gemini. "
                "Vui lòng nhập thủ công."
            )
            st.session_state["pub_upload_stage"] = None
            return

        cleaned = jt.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

        try:
            extracted = json.loads(cleaned)
        except Exception:
            extracted = {}

        # Điền tự động giá trị trích xuất vào các ô form tương ứng
        _apply_extracted_to_form(extracted)

        st.session_state["pub_upload_extracted"] = extracted
        st.session_state["pub_upload_stage"] = "review"
        st.rerun()
    except Exception as e:
        st.error(f"❌ Lỗi phân tích: {e}")
        st.session_state["pub_upload_stage"] = None


def _save_publication(ctx: UserContext, loai: str, fv: dict, data: dict):
    """Lưu công bố mới vào hồ sơ của người dùng."""
    from storage import write_system_log

    # Đồng bộ giá trị người dùng vừa nhập vào các ô nhập thủ công (widget
    # state) sang dict fv. Streamlit lưu giá trị widgets theo key, không tự
    # ghi ngược vào dict pub_form_values, nên nếu không sync thì các ô manual
    # nhập sẽ vẫn trống khi bấm Lưu.
    for _wkey, _wval in list(st.session_state.items()):
        if isinstance(_wkey, str) and _wkey.startswith("pub_in_"):
            fv[_wkey[len("pub_in_"):]] = _wval

    if loai == "Bài báo khoa học":
        if not fv.get("ten_cong_trinh", "").strip():
            st.error("❌ Vui lòng nhập tên công trình / bài báo.")
            return
        entry = {
            "ten_cong_trinh": fv.get("ten_cong_trinh", "").strip(),
            "nam_cong_bo": fv.get("nam_cong_bo", "").strip(),
            "noi_cong_bo": fv.get("noi_cong_bo", "").strip(),
            "loai_cong_trinh": fv.get("loai_cong_trinh", "").strip(),
            "phan_loai": fv.get("phan_loai", "").strip(),
            "vai_tro": fv.get("vai_tro", "").strip(),
            "tac_gia_dau": fv.get("vai_tro") == "Tác giả đầu",
            "tac_gia_lien_he": fv.get("vai_tro") == "Tác giả liên hệ",
            "dong_tac_gia": fv.get("vai_tro") == "Đồng tác giả",
            "doi": fv.get("doi", "").strip(),
            "issn": fv.get("issn", "").strip(),
        }
        pubs = data.get("bai_bao_cong_bo", [])
        if not isinstance(pubs, list):
            pubs = []
        # Loại bỏ trùng lặp theo tên công trình + năm công bố
        pubs = [
            p for p in pubs
            if not (
                str(p.get("ten_cong_trinh", "")).strip() == entry["ten_cong_trinh"]
                and str(p.get("nam_cong_bo", "")).strip() == entry["nam_cong_bo"]
            )
        ]
        pubs.append(entry)
        data["bai_bao_cong_bo"] = pubs
        action = f"Thêm bài báo '{entry['ten_cong_trinh']}' ({entry['nam_cong_bo']})"

    elif loai == "Văn bằng sở hữu trí tuệ":
        if not fv.get("ten_van_bang", "").strip() or not fv.get("tac_gia_chinh", "").strip():
            st.error("❌ Vui lòng nhập đầy đủ Tên văn bằng và Tác giả chính.")
            return
        entry = {
            "loai_van_bang": fv.get("loai_van_bang", "").strip(),
            "ten_van_bang": fv.get("ten_van_bang", "").strip(),
            "tac_gia_chinh": fv.get("tac_gia_chinh", "").strip(),
            "dong_tac_gia": fv.get("dong_tac_gia", "").strip(),
            "chu_bang": fv.get("chu_bang", "").strip(),
            "so_don": fv.get("so_don", "").strip(),
            "ngay_nop_don": fv.get("ngay_nop_don", "").strip(),
            "so_bang": fv.get("so_bang", "").strip(),
            "so_quyet_dinh": fv.get("so_quyet_dinh", "").strip(),
            "ngay_quyet_dinh": fv.get("ngay_quyet_dinh", "").strip(),
            "ghi_chu": fv.get("ghi_chu", "").strip(),
        }
        ds = data.get("van_bang_shtt", [])
        if not isinstance(ds, list):
            ds = []
        ds.append(entry)
        data["van_bang_shtt"] = ds
        action = f"Thêm văn bằng SHTT '{entry['ten_van_bang']}'"

    else:  # Sách / Giáo trình
        if not fv.get("ten_sach", "").strip() or not fv.get("tac_gia", "").strip():
            st.error("❌ Vui lòng nhập đầy đủ Tên sách và Tác giả / Soạn thảo.")
            return
        entry = {
            "ten_sach": fv.get("ten_sach", "").strip(),
            "tac_gia": fv.get("tac_gia", "").strip(),
            "nha_xuat_ban": fv.get("nha_xuat_ban", "").strip(),
            "nam_xuat_ban": fv.get("nam_xuat_ban", "").strip(),
            "isbn": fv.get("isbn", "").strip(),
            "vai_tro": fv.get("vai_tro", "").strip(),
            "loai_sach": fv.get("loai_sach", "").strip(),
        }
        sp = data.get("san_pham_khoa_hoc", [])
        if not isinstance(sp, list):
            sp = []
        sp.append(entry)
        data["san_pham_khoa_hoc"] = sp
        action = f"Thêm sách/giao trình '{entry['ten_sach']}'"

    if save_user_profile(ctx.own_profile, data):
        write_system_log(ctx.username, action, "OK")
        st.success("✅ Đã lưu công bố vào hồ sơ!")
        # Reset form sau khi lưu (xóa cả dict giá trị và trạng thái các widget)
        st.session_state["pub_form_values"] = {}
        for _wkey in list(st.session_state.keys()):
            if isinstance(_wkey, str) and _wkey.startswith("pub_in_"):
                st.session_state.pop(_wkey, None)
        st.session_state["pub_upload_stage"] = None
        st.session_state.pop("pub_upload_bytes", None)
        st.session_state.pop("pub_upload_name", None)
        st.session_state.pop("pub_upload_extracted", None)
        time.sleep(0.5)
        st.rerun()
    else:
        st.error("❌ Không lưu được công bố. Vui lòng thử lại.")


# =====================================================================
# TAB 3: XUẤT NHẬP DỮ LIỆU, BIỂU MẪU
# =====================================================================
def _render_tab_data_forms(ctx: UserContext):
    st.markdown("### 📎 Nạp tự động từ file CV / Lý lịch (.docx hoặc .pdf)")
    _render_personal_uploader(ctx)

    st.markdown("---")

    st.markdown("### 📄 Xuất & Điền Mẫu Lý Lịch Khoa Học")
    _render_tab_scientific_cv(ctx)

    st.markdown("---")

    st.markdown("### 📋 Quản lý biểu mẫu (Đảng / Hành chính / Khác)")
    _render_form_template_manager(ctx)


# =====================================================================
# QUẢN LÝ BIỂU MẪU (dùng cho Tab 3)
# =====================================================================
def _render_form_template_manager(ctx: UserContext):
    st.caption("Quản lý thư viện biểu mẫu: phân loại theo Đảng / Hành chính / Khác.")
    templates = list_form_templates()
    if not templates:
        st.info("Chưa có biểu mẫu nào trong thư viện.")
        return

    # Bảng liệt kê biểu mẫu
    rows = []
    for t in templates:
        if not isinstance(t, dict):
            continue
        rows.append({
            "STT": len(rows) + 1,
            "Tiêu biểu mẫu": _clean_text(t.get("title")) or "",
            "Phân loại": _clean_text(t.get("category")) or "Khác",
            "Số trường": len(t.get("fields", [])) if isinstance(t.get("fields"), list) else 0,
        })

    if rows:
        st.dataframe(
            rows,
            width='stretch',
            hide_index=True,
            column_config={
                "STT": st.column_config.NumberColumn("STT", width="small"),
                "Tiêu biểu mẫu": st.column_config.TextColumn("Tiêu biểu mẫu", width="large"),
                "Phân loại": st.column_config.TextColumn("Phân loại", width="medium"),
                "Số trường": st.column_config.NumberColumn("Số trường", width="small"),
            },
        )
    else:
        st.info("Chưa có biểu mẫu nào.")

    st.markdown("---")

    # Form thêm/sửa biểu mẫu
    st.markdown("### ➕ Thêm biểu mẫu mới")
    with st.form("form_add_template"):
        c1, c2 = st.columns(2)
        tpl_title = c1.text_input("Tiêu biểu mẫu *")
        tpl_cat = c2.selectbox(
            "Phân loại *",
            ["Đảng", "Hành chính", "Khác"],
            index=2,
        )
        tpl_fields = st.text_area(
            "Danh sách trường (mỗi dòng một trường)",
            placeholder="Họ và tên\nChức vụ\nĐơn vị công tác\nNgày sinh\n...",
            height=150,
        )
        if st.form_submit_button("💾 Lưu biểu mẫu", type="primary"):
            if not tpl_title.strip():
                st.error("Vui lòng nhập tiêu biểu mẫu.")
                return
            fields_list = [f.strip() for f in tpl_fields.splitlines() if f.strip()]
            new_tpl = {
                "id": f"tpl_{int(time.time())}",
                "title": tpl_title.strip(),
                "category": tpl_cat,
                "fields": fields_list,
            }
            all_tpls = load_json_from_db("form_templates") or []
            if not isinstance(all_tpls, list):
                all_tpls = []
            all_tpls.append(new_tpl)
            if save_json_to_db("form_templates", all_tpls):
                st.success("✅ Đã lưu biểu mẫu!")
                st.rerun()
            else:
                st.error("❌ Không lưu được biểu mẫu.")
