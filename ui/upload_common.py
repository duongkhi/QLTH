# ui/upload_common.py
# =====================================================================
# HÀM CHUNG: UPLOAD FILE + PHÂN TÍCH GEMINI (tự động phân loại tài liệu)
# =====================================================================
# Tệp này gộp logic upload/file_uploader bị phân tán ở nhiều nơi:
#   - ui/profile_ui.py: _render_personal_uploader, _analyze_publication_upload
#   - tabs/salary/utils.py: _render_salary_upload_section
#   - ui/user_admin_ui.py: _render_upload_section
#
# Mục đích: một chỗ sửa lỗi/cập nhật prompt thì áp dụng cho mọi nơi.
# =====================================================================

import json
import re
import streamlit as st

from docx_utils import (
    extract_text_from_docx,
    extract_text_from_pdf_bytes,
    ScannedPdfError,
    fix_tcvn3_text,
)
from ai_client import (
    get_client,
    generate_gemini_text_real,
    generate_gemini_with_file_real,
    call_model_json,
)
from journal_service import normalize_publication_list, load_journal_catalog

# ---------------------------------------------------------------------
# Danh sách loại tài liệu hệ thống hỗ trợ tự động nhận diện
# ---------------------------------------------------------------------
DOCUMENT_CATEGORIES = [
    "CV / Lý lịch cá nhân",
    "Quyết định lương / Biến động lương",
    "Bài báo khoa học",
    "Văn bằng sở hữu trí tuệ (SHTT)",
    "Sách / Giáo trình",
    "Khác",
]

# Prompt mặc định dùng khi hỏi Gemini phân loại loại tài liệu
DEFAULT_DETECT_PROMPT = (
    "Hãy phân loại loại tài liệu đính kèm vào một trong các nhóm sau:\n"
    "{categories}\n\n"
    "Trả về CHỈ duy nhất tên nhóm phù hợp nhất, không giải thích thêm, "
    "không bọc markdown.\n\n"
    "Nội dung tài liệu (đoạn trích):\n\"\"\"\n{sample_text}\n\"\"\""
)

# Ánh xặt phần mở rộng -> mime type cho Gemini multimodal
MIME_MAP = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
}


def _clean_json_text(text: str) -> str:
    """Loại bỏ bao bọc markdown ```json ... ``` quanh chuỗi JSON."""
    if not text:
        return text
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:]
    if text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return text.strip()


def _parse_json_from_ai(text: str) -> dict:
    """Làm sạch và parse chuỗi JSON trả về từ AI.

    AI đôi khi trả về JSON kèm markdown code block (```json ... ```) hoặc có
    văn bản giải thích xung quanh. Hàm này trích xuất phần JSON hợp lệ đầu tiên.
    """
    if not text or not isinstance(text, str):
        raise ValueError("AI không trả về nội dung JSON. Vui lòng thử lại sau.")

    s = text.strip()

    # Loại bỏ markdown code block ```json ... ``` hoặc ``` ... ```
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*```$", "", s)

    # Tìm cặp ngoặc nhọn đầu tiên {...}
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1 and end > start:
        s = s[start : end + 1]

    return json.loads(s)


def _mime_type_of(filename: str) -> str | None:
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    return MIME_MAP.get(ext)


def render_upload_and_analyze(
    key_prefix: str,
    stage_key: str,
    accept_types: list[str],
    label_upload: str,
    label_analyze: str,
    extract_text_func=None,          # (bytes, filename) -> str (DOCX/PDF text-based)
    build_prompt_func=None,          # (text, loai_tai_lieu) -> prompt string
    is_multimodal: bool = False,     # True: PDF/ảnh gửi trực tiếp file nhị phân
    auto_detect: bool = False,       # Tự động phân loại loại tài liệu trước khi trích xuất
    detect_categories: list[str] | None = None,
    detect_prompt: str | None = None,
    max_text_chars: int = 12000,
) -> dict | None:
    """
    Hàm chung xử lý toàn bộ chu kỳ: chọn file -> (tự động phân loại) -> phân tích Gemini -> review.

    Trả về:
        - None: chưa có dữ liệu trích xuất sẵn sàng lưu
        - dict: dữ liệu đã trích xuất (khi stage == "review")

    Các stage lưu trong session_state[stage_key]:
        None       - chưa có file
        "uploaded" - đã chọn file, chưa phân tích
        "review"   - đã phân tích xong, có dữ liệu trong session_state[f"{key_prefix}_extracted"]
    """
    # ---------- Stage None: hiển thị nút chọn file ----------
    if st.session_state.get(stage_key) is None:
        upf = st.file_uploader(
            label_upload,
            type=accept_types,
            key=f"{key_prefix}_uploader",
        )
        if upf:
            st.session_state[f"{key_prefix}_bytes"] = upf.getvalue()
            st.session_state[f"{key_prefix}_name"] = upf.name
            # Xóa loại cũ nếu có
            st.session_state.pop(f"{key_prefix}_loai_tai_lieu", None)
            st.session_state[stage_key] = "uploaded"
            st.rerun()
        return None

    # ---------- Stage uploaded: hiển thị tên file + nút phân tích ----------
    if st.session_state.get(stage_key) == "uploaded":
        filename = st.session_state.get(f"{key_prefix}_name", "file")
        st.info(f"📄 Đã chọn file: **{filename}**")

        # Xác định loại tài liệu
        loai_tai_lieu = st.session_state.get(f"{key_prefix}_loai_tai_lieu")

        if auto_detect and detect_categories and loai_tai_lieu is None:
            # Gọi Gemini phân loại loại tài liệu
            with st.spinner("🔍 AI đang phân loại loại tài liệu..."):
                sample_text = ""
                if extract_text_func and st.session_state.get(f"{key_prefix}_bytes"):
                    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
                    if ext in ("docx", "pdf"):
                        try:
                            raw = extract_text_func(
                                st.session_state[f"{key_prefix}_bytes"], filename
                            )
                            sample_text = fix_tcvn3_text(raw)[:2000]
                        except Exception:
                            sample_text = ""

                prompt_detect = (detect_prompt or DEFAULT_DETECT_PROMPT).format(
                    categories="\n".join(f"- {c}" for c in detect_categories),
                    sample_text=sample_text,
                )

                raw_bytes = st.session_state[f"{key_prefix}_bytes"]
                jt = None
                if is_multimodal and ext in ("pdf", "png", "jpg", "jpeg"):
                    mime_type = _mime_type_of(filename)
                    if mime_type:
                        jt, _ = generate_gemini_with_file_real(
                            prompt_detect, raw_bytes, mime_type
                        )
                else:
                    jt, _ = generate_gemini_text_real(prompt_detect)

                if jt:
                    loai_tai_lieu = jt.strip().strip('"').strip("'")
                    # Chuẩn hóa khớp với danh mục cho sẵn
                    for cat in detect_categories:
                        if cat.lower() in loai_tai_lieu.lower():
                            loai_tai_lieu = cat
                            break

            if loai_tai_lieu and loai_tai_lieu in detect_categories:
                st.session_state[f"{key_prefix}_loai_tai_lieu"] = loai_tai_lieu
                st.rerun()
            else:
                # Không xác định được -> hỏi người dùng chọn
                st.warning("⚠️ Không tự động xác định được loại tài liệu. Vui lòng chọn:")
                loai_tai_lieu = st.selectbox(
                    "Loại tài liệu",
                    options=detect_categories,
                    key=f"{key_prefix}_loai_select",
                )
                if loai_tai_lieu:
                    st.session_state[f"{key_prefix}_loai_tai_lieu"] = loai_tai_lieu
                    st.rerun()
                return None

        if loai_tai_lieu:
            st.info(f"📋 Loại tài liệu: **{loai_tai_lieu}**")
            if st.button(
                label_analyze,
                key=f"{key_prefix}_analyze",
                type="primary",
                width='stretch',
            ):
                _do_analyze(
                    key_prefix=key_prefix,
                    stage_key=stage_key,
                    loai_tai_lieu=loai_tai_lieu,
                    extract_text_func=extract_text_func,
                    build_prompt_func=build_prompt_func,
                    is_multimodal=is_multimodal,
                    max_text_chars=max_text_chars,
                )
        return None

    # ---------- Stage review: có dữ liệu trích xuất ----------
    if st.session_state.get(stage_key) == "review":
        return st.session_state.get(f"{key_prefix}_extracted") or {}

    return None


def _do_analyze(
    key_prefix: str,
    stage_key: str,
    loai_tai_lieu: str,
    extract_text_func=None,
    build_prompt_func=None,
    is_multimodal: bool = False,
    max_text_chars: int = 12000,
):
    """Thực hiện gọi AI trích xuất chi tiết (nội bộ, gọi từ render_upload_and_analyze)."""
    raw_bytes = st.session_state.get(f"{key_prefix}_bytes")
    filename = st.session_state.get(f"{key_prefix}_name", "file")
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    prog = st.progress(10, text="📄 Đang đọc file...")

    try:
        prog.progress(40, text="🤖 AI đang trích xuất thông tin...")

        jt = None

        # --- Đuôi DOCX: trích xuất văn bản cục bộ rồi gửi văn bản lên AI ---
        if ext == "docx" and extract_text_func:
            try:
                raw = extract_text_func(raw_bytes, filename)
            except Exception as e:
                st.error(f"❌ Lỗi đọc file DOCX: {e}")
                st.session_state[stage_key] = None
                return
            if not raw or len(raw.strip()) < 10:
                st.error("❌ File DOCX không có nội dung văn bản hoặc nội dung quá ít.")
                st.session_state[stage_key] = None
                return

            prompt = (
                build_prompt_func(raw, loai_tai_lieu)
                if build_prompt_func
                else raw
            )
            jt, _ = generate_gemini_text_real(prompt)

        # --- PDF / Ảnh: gửi trực tiếp file nhị phân lên Gemini multimodal ---
        elif is_multimodal and ext in ("pdf", "png", "jpg", "jpeg"):
            mime_type = _mime_type_of(filename)
            if not mime_type:
                st.error("❌ Định dạng file không hỗ trợ.")
                st.session_state[stage_key] = None
                return

            prompt = (
                build_prompt_func(None, loai_tai_lieu)
                if build_prompt_func
                else ""
            )
            jt, _ = generate_gemini_with_file_real(prompt, raw_bytes, mime_type)

        # --- PDF văn bản (không multimodal): trích xuất văn bản rồi gửi văn bản ---
        elif extract_text_func and ext == "pdf":
            try:
                raw = extract_text_func(raw_bytes, filename)
                raw = fix_tcvn3_text(raw)[:max_text_chars]
            except ScannedPdfError:
                prog.empty()
                st.warning(
                    "⚠️ **File PDF này là bản scan ảnh (không có lớp văn bản).**\n\n"
                    "👉 Vui lòng dùng [iLovePDF OCR PDF](https://www.ilovepdf.com/ocr-pdf) "
                    "(chọn ngôn ngữ **Vietnamese**) để tạo lớp văn bản trước khi upload lại."
                )
                if st.button("🔄 Chọn file khác", key=f"{key_prefix}_retry_scan"):
                    st.session_state[stage_key] = None
                    st.rerun()
                return
            except Exception as e:
                st.error(f"❌ Lỗi đọc file PDF: {e}")
                st.session_state[stage_key] = None
                return

            prompt = (
                build_prompt_func(raw, loai_tai_lieu)
                if build_prompt_func
                else raw
            )
            jt, _ = generate_gemini_text_real(prompt)

        else:
            st.error("❌ Định dạng file không được hỗ trợ bởi hàm xử lý này.")
            st.session_state[stage_key] = None
            return

        prog.progress(100, text="✅ Hoàn tất phân tích")

        if not jt:
            st.error("❌ Không trích xuất được thông tin từ file.")
            st.session_state[stage_key] = None
            return

        cleaned = _clean_json_text(jt)
        try:
            extracted = json.loads(cleaned)
        except Exception:
            extracted = {}

        if not isinstance(extracted, dict):
            extracted = {}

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

        # Lưu kết quả vào session state
        st.session_state[f"{key_prefix}_extracted"] = extracted
        st.session_state[f"{key_prefix}_loai_tai_lieu"] = loai_tai_lieu
        st.session_state[stage_key] = "review"

        st.rerun()

    except Exception as e:
        prog.empty()
        st.error(f"❌ Lỗi phân tích: {e}")
        st.session_state[stage_key] = None
