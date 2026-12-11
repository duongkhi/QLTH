# Trang Quản lý sản phẩm khoa học (Admin)
# Lưu trên Supabase bảng app_data dưới các key tương ứng.

import streamlit as st
import pandas as pd
import json
import re

from journal_service import (
    load_journal_catalog,
    save_journal_catalog,
    list_journals,
    upsert_journal_catalog,
    delete_journal,
    read_uploaded_file,
    reclassify_existing_catalog,
    INDEX_TYPES,
    QUARTILES,
    DOCUMENT_TYPES,
)
from storage import write_system_log
from supabase_adapter import list_all_keys, load_json_from_db, save_json_to_db
from ai_client import (
    generate_gemini_text_real,
    generate_gemini_with_file_real,
    has_gemini_api_key,
)
from docx_utils import extract_profile_document, extract_text_from_pdf_bytes, fix_tcvn3_text, extract_text_from_docx, ScannedPdfError
from security import _strip_diacritics
import pymupdf
import io
import json as _json
from ui.upload_common import _parse_json_from_ai


def _extract_text_from_image_bytes(image_bytes: bytes, filename: str) -> str:
    """OCR ảnh bằng Gemini multimodal; trả chuỗi rỗng nếu không đọc được."""
    extension = filename.lower().rsplit(".", 1)[-1] if "." in filename else "png"
    mime_type = "image/jpeg" if extension in ("jpg", "jpeg") else "image/png"
    prompt = (
        "Đọc toàn bộ chữ tiếng Việt trong ảnh minh chứng. "
        "Chỉ trả về văn bản đã đọc, giữ bố cục dòng, không giải thích."
    )
    text, _ = generate_gemini_with_file_real(prompt, image_bytes, mime_type)
    return text or ""


def render_journal_admin_page(ctx) -> None:
    """Trang Quản lý sản phẩm khoa học (chỉ Admin)."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.title("🎓 Quản lý sản phẩm khoa học")
    st.caption(
        "Quản lý các sản phẩm khoa học: công bố, văn bằng, sách, giải thưởng. "
        "Dữ liệu lưu trên Supabase."
    )

    # Kiểm tra quyền quản lý (admin luôn có, manager cần có journal_admin trong allowed_tools)
    can_manage = ctx.role == "admin" or "journal_admin" in (ctx.allowed_tools or [])

    tab_pub, tab_degree, tab_book, tab_award = st.tabs([
        "📄 Công bố khoa học",
        "🎓 Văn bằng SHTT",
        "📚 Sách và giáo trình",
        "🏆 Các giải thưởng khác",
    ])

    with tab_pub:
        _render_publication_tab(ctx, can_manage)
    with tab_degree:
        _render_degree_tab(ctx)
    with tab_book:
        _render_book_tab(ctx)
    with tab_award:
        _render_award_tab(ctx)
    st.markdown('</div>', unsafe_allow_html=True)


def _render_publication_tab(ctx, can_manage) -> None:
    """Tab Công bố khoa học: thống kê bài báo + quản lý danh mục chất lượng."""
    # ========================================================
    # MỤC 1: THỐNG KÊ BÀI BÁO (có bảng, tìm kiếm thông minh)
    # ========================================================
    st.subheader("1. Thống kê bài báo khoa học")

    # Đọc bài báo từ bai_bao_cong_bo của tất cả hồ sơ
    from storage import get_all_existing_profiles, load_user_profile
    all_profiles = get_all_existing_profiles()

    # Gom nhóm bài báo theo (ten_cong_trinh, nam_cong_bo) để xử lý nhiều tác giả cùng bài
    pub_groups = {}  # key: (ten_cong_trinh, nam_cong_bo) -> list of (profile_key, prof_data, entry)
    for pk in all_profiles:
        prof = load_user_profile(pk) or {}
        if not isinstance(prof, dict):
            continue
        pubs = prof.get("bai_bao_cong_bo", [])
        if not isinstance(pubs, list):
            continue
        for p in pubs:
            if not isinstance(p, dict):
                continue
            ten_cong_trinh = str(p.get("ten_cong_trinh", "")).strip()
            if not ten_cong_trinh:
                continue
            nam_cong_bo = str(p.get("nam_cong_bo", "")).strip()
            group_key = (ten_cong_trinh, nam_cong_bo)
            if group_key not in pub_groups:
                pub_groups[group_key] = []
            pub_groups[group_key].append((pk, prof, p))

    # Xây dựng danh sách hiển thị: chọn 1 tác giả đại diện cho mỗi bài báo
    rows = []
    for (ten_cong_trinh, nam_cong_bo), entries in pub_groups.items():
        # Lấy thông tin tạp chí và phân loại từ entry đầu tiên
        first_entry = entries[0][2]
        noi_cong_bo = str(first_entry.get("noi_cong_bo", "")).strip()
        phan_loai = str(first_entry.get("phan_loai", "")).strip()

        # Chọn tác giả đại diện theo quy tắc:
        # 1. Có tên full name trên hệ thống (ho_va_ten)
        # 2. Ưu tiên tác giả liên hệ (tac_gia_lien_he = true)
        # 3. Rồi tác giả chính (tac_gia_dau = true)
        # 4. Nếu cả hai đều không phải → ưu tiên tên ABC
        candidates = []
        for pk, prof, p in entries:
            full_name = str(prof.get("ho_va_ten", "") or prof.get("ho_ten", "") or prof.get("full_name", "") or "").strip()
            if not full_name:
                continue  # bỏ qua nếu không có tên trên hệ thống
            is_lien_he = bool(p.get("tac_gia_lien_he", False))
            is_chinh = bool(p.get("tac_gia_dau", False))
            candidates.append({
                "full_name": full_name,
                "is_lien_he": is_lien_he,
                "is_chinh": is_chinh,
            })

        if candidates:
            # Sắp xếp: liên hệ trước, rồi chính, rồi tên ABC
            candidates.sort(key=lambda c: (
                0 if c["is_lien_he"] else (1 if c["is_chinh"] else 2),
                c["full_name"].lower(),
            ))
            tac_gia_hien_thi = candidates[0]["full_name"]
        else:
            tac_gia_hien_thi = ""

        rows.append({
            "Tên bài báo": ten_cong_trinh,
            "Tên tạp chí": noi_cong_bo,
            "Năm xuất bản": nam_cong_bo,
            "Tác giả": tac_gia_hien_thi,
            "Phân loại chất lượng": phan_loai,
        })

    if not rows:
        st.info("Chưa có bài báo nào trong hệ thống.")
    else:
        df = pd.DataFrame(rows)

        # Tìm kiếm thông minh trong tất cả các trường
        search_q = st.text_input(
            "🔍 Tìm kiếm bài báo (tên, tạp chí, tác giả, phân loại, năm...)",
            key="pub_search",
            placeholder="Nhập từ khóa tìm kiếm...",
        )
        if search_q:
            sq = _strip_diacritics(search_q.strip().lower())
            mask = (
                df["Tên bài báo"].astype(str).apply(lambda x: _strip_diacritics(x.lower())).str.contains(sq, na=False)
                | df["Tên tạp chí"].astype(str).apply(lambda x: _strip_diacritics(x.lower())).str.contains(sq, na=False)
                | df["Tác giả"].astype(str).apply(lambda x: _strip_diacritics(x.lower())).str.contains(sq, na=False)
                | df["Năm xuất bản"].astype(str).apply(lambda x: _strip_diacritics(x.lower())).str.contains(sq, na=False)
                | df["Phân loại chất lượng"].astype(str).apply(lambda x: _strip_diacritics(x.lower())).str.contains(sq, na=False)
            )
            df = df[mask]

        # Sắp xếp theo năm giảm dần
        df["_sort_year"] = pd.to_numeric(df["Năm xuất bản"], errors="coerce").fillna(0)
        df = df.sort_values("_sort_year", ascending=False).drop(columns=["_sort_year"])

        st.data_editor(
            df,
            width='stretch',
            hide_index=True,
            key="pub_stat_editor",
            column_config={
                "Tên bài báo": st.column_config.TextColumn("Tên bài báo"),
                "Tên tạp chí": st.column_config.TextColumn("Tên tạp chí"),
                "Năm xuất bản": st.column_config.TextColumn("Năm xuất bản"),
                "Tác giả": st.column_config.TextColumn("Tác giả"),
                "Phân loại chất lượng": st.column_config.TextColumn("Phân loại chất lượng"),
            },
        )

    st.markdown("---")

    # ========================================================
    # MỤC 2: DANH MỤC CHẤT LƯỢNG (không bảng, chỉ tìm kiếm tạp chí)
    # ========================================================
    if not can_manage:
        st.info("🔒 Bạn không có quyền xem danh mục chất lượng. Chỉ quản trị viên mới có quyền truy cập phần này.")
    else:
        st.subheader("2. Danh mục chất lượng")

        # Danh sách tên tài liệu đã tải lên (lưu trong Supabase)
        uploaded_files = load_json_from_db("uploaded_catalog_files") or []
        if not isinstance(uploaded_files, list):
            uploaded_files = []

        st.markdown("**Tên tài liệu đã tải lên:**")
        if uploaded_files:
            for fname in uploaded_files:
                st.caption(f"• {fname}")
        else:
            st.info("Chưa có tài liệu nào được tải lên.")

        st.markdown("---")

        # Lấy danh sách các key catalog từ Supabase
        all_keys = list_all_keys()
        catalog_keys = sorted([
            k for k in all_keys
            if k.startswith("journal_quality_catalog_")
        ])

        # Tìm kiếm tạp chí trên TẤT CẢ các danh mục
        st.markdown("### Tìm kiếm tạp chí trong tất cả danh mục chất lượng")
        search_journal = st.text_input(
            "🔍 Nhập tên tạp chí",
            key="cat_search_journal",
            placeholder="Ví dụ: Nature, IEEE, ...",
        )

        if search_journal and catalog_keys:
            sq = _strip_diacritics(search_journal.strip().lower())
            all_results = []
            for ck in catalog_keys:
                catalog = load_json_from_db(ck) or {}
                for key, entry in catalog.items():
                    name = _strip_diacritics(str(entry.get("journal_name", "")).lower())
                    source = _strip_diacritics(str(entry.get("source_title", "")).lower())
                    if sq in name or sq in source:
                        all_results.append({
                            "Nguồn danh mục": ck,
                            "Tên tạp chí": entry.get("journal_name", ""),
                            "ISSN": entry.get("issn", ""),
                            "ISBN": entry.get("isbn", ""),
                            "DOI": entry.get("doi", ""),
                            "Loại chỉ số": entry.get("index_type", ""),
                            "Chất lượng": entry.get("quartile", ""),
                            "Năm": entry.get("year", ""),
                        })

            if all_results:
                res_df = pd.DataFrame(all_results)
                st.data_editor(
                    res_df,
                    width='stretch',
                    hide_index=True,
                    key="cat_search_result_editor",
                    column_config={
                        "Nguồn danh mục": st.column_config.TextColumn("Nguồn danh mục"),
                        "Tên tạp chí": st.column_config.TextColumn("Tên tạp chí"),
                        "ISSN": st.column_config.TextColumn("ISSN"),
                        "ISBN": st.column_config.TextColumn("ISBN"),
                        "DOI": st.column_config.TextColumn("DOI"),
                        "Loại chỉ số": st.column_config.TextColumn("Loại chỉ số"),
                        "Chất lượng": st.column_config.TextColumn("Chất lượng"),
                        "Năm": st.column_config.TextColumn("Năm"),
                    },
                )
            else:
                st.warning("Không tìm thấy tạp chí nào khớp.")
        elif search_journal and not catalog_keys:
            st.info("Chưa có danh mục chất lượng nào trong hệ thống.")

        st.markdown("---")

        # Nút tải lên danh mục chất lượng (nằm trong phần 2)
        st.markdown("### Tải lên danh mục chất lượng mới")
        uploaded_cat = st.file_uploader(
            "Chọn file danh mục (.csv, .xlsx, .docx, .pdf)",
            type=["csv", "xlsx", "xls", "docx", "pdf"],
            key="catalog_uploader",
        )

        if uploaded_cat:
            # Ô tên danh mục (tự động từ tên file, cho phép sửa)
            default_name = uploaded_cat.name.rsplit(".", 1)[0] if "." in uploaded_cat.name else uploaded_cat.name
            cat_name = st.text_input(
                "Tên danh mục",
                value=default_name,
                key="catalog_name_input",
                placeholder="Nhập tên danh mục...",
            )
            cat_name = cat_name.strip() or default_name
            cat_slug = "".join(c if c.isalnum() or c == "_" else "_" for c in cat_name)

            try:
                # Xác định loại file và phân tích
                name_lower = uploaded_cat.name.lower()
                if name_lower.endswith((".csv", ".xlsx", ".xls")):
                    # Phân tích trực tiếp, không cần Gemini
                    df_cat = read_uploaded_file(uploaded_cat)
                    source_info = f"File {uploaded_cat.name}"
                elif name_lower.endswith((".pdf", ".docx")):
                    # Dùng Gemini để trích xuất JSON
                    raw_bytes = uploaded_cat.getvalue()
                    raw_text = extract_profile_document(raw_bytes, uploaded_cat.name)

                    if not raw_text or len(raw_text.strip()) < 10:
                        st.error("❌ File không có nội dung văn bản hoặc nội dung quá ít.")
                        return

                    prompt = (
                        "Trích xuất toàn bộ danh sách tạp chí/chất lượng từ file dưới dạng JSON mảng.\n"
                        "Mỗi phần tử là một dict có các key sau:\n"
                        "- journal_name: tên tạp chí\n"
                        "- issn: ISSN (nếu có)\n"
                        "- isbn: ISBN (nếu có)\n"
                        "- doi: DOI (nếu có)\n"
                        "- index_type: loại chỉ số (Scopus, ISI, SCIE, Trong nước...)\n"
                        "- quartile: chất lượng (Q1, Q2, Q3, Q4...)\n"
                        "- year: năm\n\n"
                        "Trả về CHỈ JSON thuần, không bao bọc markdown, không giải thích thêm.\n\n"
                        "NỘI DUNG FILE:\n" + raw_text[:12000]
                    )
                    gemini_text, gemini_model = generate_gemini_text_real(prompt)
                    if not gemini_text:
                        st.error(f"❌ Không trích xuất được dữ liệu từ file qua Gemini.")
                        return
                    cleaned = gemini_text.strip()
                    if cleaned.startswith("```json"):
                        cleaned = cleaned[7:]
                    if cleaned.startswith("```"):
                        cleaned = cleaned[3:]
                    if cleaned.endswith("```"):
                        cleaned = cleaned[:-3]
                    cleaned = cleaned.strip()
                    try:
                        parsed = _parse_json_from_ai(cleaned)
                    except Exception as e:
                        st.error(f"❌ Lỗi phân tích JSON từ Gemini: {e}")
                        return
                    if not isinstance(parsed, list):
                        st.error("❌ Gemini không trả về danh sách JSON.")
                        return
                    # Chuẩn hóa thành DataFrame
                    rows = []
                    for item in parsed:
                        if not isinstance(item, dict):
                            continue
                        rows.append({
                            "journal_name": str(item.get("journal_name", "")).strip(),
                            "issn": str(item.get("issn", "")).strip(),
                            "isbn": str(item.get("isbn", "")).strip(),
                            "doi": str(item.get("doi", "")).strip(),
                            "index_type": str(item.get("index_type", "")).strip(),
                            "quartile": str(item.get("quartile", "")).strip(),
                            "year": str(item.get("year", "")).strip(),
                        })
                    df_cat = pd.DataFrame(rows)
                    source_info = f"File {uploaded_cat.name} (trích xuất qua Gemini)"
                else:
                    st.error("❌ Định dạng file không hỗ trợ.")
                    return

                total_rows = len(df_cat)
                if total_rows == 0:
                    st.warning("⚠️ File không chứa dữ liệu nào.")
                    return

                st.success(f"✅ Đã đọc {total_rows} dòng từ file `{uploaded_cat.name}`.")

                # Chỉ hiển thị 10 dòng đầu
                preview_rows = min(total_rows, 10)
                st.caption(f"👀 Xem trước {preview_rows} dòng đầu (tổng {total_rows} dòng). Toàn bộ dữ liệu sẽ được lưu khi nhấn nút dưới đây.")
                edited_preview = st.data_editor(
                    df_cat.head(preview_rows),
                    num_rows="dynamic",
                    width='stretch',
                    key="catalog_preview_editor",
                )

            except Exception as e:
                st.error(f"❌ Lỗi đọc file: {e}")
                return

            if st.button("💾 Lưu danh mục chất lượng", type="primary", key="btn_save_catalog"):
                # Gộp phần đã sửa ở preview với các dòng còn lại, không bỏ chỉnh sửa của người dùng.
                remaining_rows = df_cat.iloc[preview_rows:]
                entries = pd.concat(
                    [edited_preview, remaining_rows], ignore_index=True
                ).to_dict("records")

                # Chuẩn hóa entries trước khi lưu
                clean_entries = []
                for e in entries:
                    clean_e = {
                        "journal_name": str(e.get("journal_name", "")).strip(),
                        "issn": str(e.get("issn", "")).strip(),
                        "isbn": str(e.get("isbn", "")).strip(),
                        "doi": str(e.get("doi", "")).strip(),
                        "index_type": str(e.get("index_type", "")).strip(),
                        "quartile": str(e.get("quartile", "")).strip(),
                        "year": str(e.get("year", "")).strip(),
                    }
                    clean_entries.append(clean_e)

                # Chia thành các batch 3000, lưu với key có tên file + index
                BATCH_SIZE = 3000
                batch_keys = []
                total_added = 0
                total_updated = 0

                # Tạo slug từ tên file (bỏ phần mở rộng, thay ký tự đặc biệt bằng _)
                base_name = uploaded_cat.name.rsplit(".", 1)[0] if "." in uploaded_cat.name else uploaded_cat.name
                file_slug = "".join(c if c.isalnum() or c == "_" else "_" for c in base_name)

                for i in range(0, len(clean_entries), BATCH_SIZE):
                    batch = clean_entries[i:i + BATCH_SIZE]
                    batch_idx = i // BATCH_SIZE + 1
                    batch_key = f"journal_quality_catalog_{file_slug}_{batch_idx:02d}"

                    # Đọc batch cũ nếu có để upsert
                    existing = load_json_from_db(batch_key) or {}
                    add_cnt = 0
                    upd_cnt = 0
                    for entry in batch:
                        # Tạo khóa duy nhất: DOI > ISSN > ISBN > tên
                        entry_doi = str(entry.get("doi", "")).strip()
                        entry_issn = str(entry.get("issn", "")).strip()
                        entry_isbn = str(entry.get("isbn", "")).strip()
                        entry_name = str(entry.get("journal_name", "")).strip()

                        match_key = None
                        if entry_doi:
                            match_key = f"doi:{entry_doi.lower()}"
                        elif entry_issn:
                            match_key = f"issn:{entry_issn.lower()}"
                        elif entry_isbn:
                            match_key = f"isbn:{entry_isbn.lower()}"
                        elif entry_name:
                            match_key = f"name:{entry_name.lower()}"

                        if match_key and match_key in existing:
                            existing[match_key].update(entry)
                            upd_cnt += 1
                        else:
                            if not match_key:
                                match_key = f"auto_{len(existing) + add_cnt + upd_cnt}"
                            existing[match_key] = entry
                            add_cnt += 1

                    ok = save_json_to_db(batch_key, existing)
                    if ok:
                        batch_keys.append(batch_key)
                        total_added += add_cnt
                        total_updated += upd_cnt
                    else:
                        st.error(f"❌ Không lưu được batch {batch_idx}.")
                        return

                # Lưu meta key
                meta_key = f"journal_quality_catalog_{file_slug}_index"
                save_json_to_db(meta_key, {
                    "batch_keys": sorted(batch_keys),
                    "total": len(clean_entries),
                    "source_file": uploaded_cat.name,
                    "source_info": source_info,
                })

                # Lưu tên file đã upload vào Supabase để hiển thị lại lần sau
                fname = uploaded_cat.name
                if fname not in uploaded_files:
                    uploaded_files.append(fname)
                    save_json_to_db("uploaded_catalog_files", uploaded_files)

                write_system_log(
                    ctx.username,
                    f"Upsert danh mục chất lượng từ file {uploaded_cat.name} (tên: {cat_name})",
                    f"+{total_added} mới, ~{total_updated} cập nhật, {len(batch_keys)} batch",
                )
                st.success(f"✅ Đã lưu: {total_added} mục mới, {total_updated} mục cập nhật. ({len(batch_keys)} batch)")
                st.session_state.pop("catalog_preview_editor", None)
                st.rerun()



def _render_degree_tab(ctx) -> None:
    """Trang Quản lý Văn bằng SHTT (Sáng chế / Giải pháp hữu ích / Kiểu dáng công nghiệp)."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### 🎓 Văn bằng SHTT (Sáng chế / Giải pháp hữu ích / Kiểu dáng công nghiệp)")
    st.caption("Quản lý văn bằng SHTT cá nhân. Dữ liệu lưu trên Supabase.")

    # ---------- 1. Kiểm tra quyền ----------
    can_manage = ctx.role == "admin" or "journal_admin" in (ctx.allowed_tools or [])
    if not can_manage:
        st.info("🔒 Bạn không có quyền thêm/sửa/xóa văn bằng SHTT. Chỉ được xem danh sách.")

    # ---------- 2. Lấy hồ sơ của user hiện tại ----------
    from storage import load_user_profile, save_user_profile

    username = ctx.username
    own_profile = ctx.own_profile or username
    data = load_user_profile(own_profile) or {}
    if not isinstance(data, dict):
        data = {}

    # Lấy danh sách văn bằng SHTT đã lưu
    danh_sach = data.get("van_bang_shtt", [])
    if not isinstance(danh_sach, list):
        danh_sach = []
    danh_sach_sorted = []

    # ---------- 3. Hiển thị danh sách văn bằng ----------
    st.markdown("#### 📋 Danh sách văn bằng")

    if not danh_sach:
        st.info("Chưa có văn bằng SHTT nào.")
    else:
        # Sắp xếp theo số quyết định giảm dần
        danh_sach_sorted = sorted(
            danh_sach,
            key=lambda x: str(x.get("so_quyet_dinh", "") or ""),
            reverse=True,
        )
        for idx, item in enumerate(danh_sach_sorted):
            with st.expander(
                f"📄 {item.get('ten_van_bang', 'Không tên')} - {item.get('so_quyet_dinh', '')}",
                expanded=False,
            ):
                c1, c2, c3 = st.columns(3)
                with c1:
                    st.markdown(f"**Loại:** {item.get('loai_van_bang', '—')}")
                    st.markdown(f"**Tác giả chính:** {item.get('tac_gia_chinh', '—')}")
                    st.markdown(f"**Số đơn:** {item.get('so_don', '—')}")
                    st.markdown(f"**Ngày nộp:** {item.get('ngay_nop_don', '—')}")
                with c2:
                    st.markdown(f"**Chủ bằng:** {item.get('chu_bang', '—')}")
                    st.markdown(f"**Số bằng:** {item.get('so_bang', '—')}")
                    st.markdown(f"**Số quyết định:** {item.get('so_quyet_dinh', '—')}")
                with c3:
                    st.markdown(f"**Ngày quyết định:** {item.get('ngay_quyet_dinh', '—')}")
                    st.markdown(f"**Đồng tác giả:** {item.get('dong_tac_gia', '—')}")
                    st.markdown(f"**Ghi chú:** {item.get('ghi_chu', '—')}")
                st.markdown("---")

    # ---------- 4. Nếu không có quyền, dừng ở đây ----------
    if not can_manage:
        st.markdown('</div>', unsafe_allow_html=True)
        return

    st.markdown("---")

    # ---------- 5. Form nhập thủ công (luôn hiển thị) ----------
    st.markdown("#### ➕ Thêm / Sửa văn bằng SHTT")

    # Kiểm tra xem có đang edit không
    edit_idx = st.session_state.get(f"{ctx.username}_edit_degree_idx", None)
    edit_data = {}
    if edit_idx is not None and 0 <= edit_idx < len(danh_sach_sorted):
        edit_data = danh_sach_sorted[edit_idx]

    # Lấy giá trị từ Gemini nếu có (stage == review)
    stage_key = f"salary_degree_upload_stage_{ctx.username}"
    key_prefix = f"salary_degree_upload_{ctx.username}"
    gemini_values = {}
    if st.session_state.get(stage_key) == "review":
        gemini_values = st.session_state.get(f"{key_prefix}_extracted") or {}
        filename = st.session_state.get(f"{key_prefix}_name", "file")
        st.success(f"✅ Trích xuất được **{len(gemini_values)} trường** từ '{filename}'. Đã điền vào form bên dưới.")

        # Hiển thị kết quả trích xuất thô để người dùng xem
        with st.expander("🔍 Xem kết quả trích xuất thô từ Gemini", expanded=False):
            st.code(_json.dumps(gemini_values, ensure_ascii=False, indent=2), language="json")

    # Helper để lấy giá trị ưu tiên: Gemini > edit_data > rỗng
    def _val(field):
        return str(gemini_values.get(field, "") or edit_data.get(field, "") or "")

    with st.form(key=f"form_degree_{ctx.username}", clear_on_submit=False):
        c1, c2 = st.columns(2)
        with c1:
            loai_van_bang = st.text_input(
                "Loại văn bằng *",
                value=_val("loai_van_bang"),
                key=f"deg_loai_{ctx.username}",
            )
            ten_van_bang = st.text_input(
                "Tên văn bằng *",
                value=_val("ten_van_bang"),
                key=f"deg_ten_{ctx.username}",
            )
            tac_gia_chinh = st.text_input(
                "Tác giả chính *",
                value=_val("tac_gia_chinh"),
                key=f"deg_tac_gia_chinh_{ctx.username}",
            )
            dong_tac_gia = st.text_input(
                "Đồng tác giả (cách nhau bởi dấu phẩy)",
                value=_val("dong_tac_gia"),
                key=f"deg_dong_tac_gia_{ctx.username}",
            )
            chu_bang = st.text_input(
                "Chủ bằng",
                value=_val("chu_bang"),
                key=f"deg_chu_bang_{ctx.username}",
            )
        with c2:
            so_don = st.text_input(
                "Số đơn",
                value=_val("so_don"),
                key=f"deg_so_don_{ctx.username}",
            )
            ngay_nop_don = st.text_input(
                "Ngày nộp đơn (dd/mm/yyyy)",
                value=_val("ngay_nop_don"),
                key=f"deg_ngay_nop_{ctx.username}",
            )
            so_bang = st.text_input(
                "Số bằng",
                value=_val("so_bang"),
                key=f"deg_so_bang_{ctx.username}",
            )
            so_quyet_dinh = st.text_input(
                "Số quyết định",
                value=_val("so_quyet_dinh"),
                key=f"deg_so_qd_{ctx.username}",
            )
            ngay_quyet_dinh = st.text_input(
                "Ngày quyết định (dd/mm/yyyy)",
                value=_val("ngay_quyet_dinh"),
                key=f"deg_ngay_qd_{ctx.username}",
            )
        ghi_chu = st.text_input(
            "Ghi chú",
            value=_val("ghi_chu"),
            key=f"deg_ghi_chu_{ctx.username}",
        )

        c_submit, c_cancel = st.columns(2)
        with c_submit:
            submit_btn = st.form_submit_button(
                "Luu van bang", type="primary", width="stretch"
            )
        with c_cancel:
            cancel_btn = st.form_submit_button("Huy", width="stretch")

    if cancel_btn:
        st.session_state[f"{ctx.username}_edit_degree_idx"] = None
        st.session_state.pop(f"{key_prefix}_bytes", None)
        st.session_state.pop(f"{key_prefix}_name", None)
        st.session_state.pop(f"{key_prefix}_extracted", None)
        st.session_state[stage_key] = None
        st.rerun()

    if submit_btn:
        if not ten_van_bang or not tac_gia_chinh:
            st.error("❌ Vui lòng điền đầy đủ Tên văn bằng và Tác giả chính.")
        else:
            moi = {
                "loai_van_bang": loai_van_bang,
                "ten_van_bang": ten_van_bang,
                "tac_gia_chinh": tac_gia_chinh,
                "dong_tac_gia": dong_tac_gia,
                "chu_bang": chu_bang,
                "so_don": so_don,
                "ngay_nop_don": ngay_nop_don,
                "so_bang": so_bang,
                "so_quyet_dinh": so_quyet_dinh,
                "ngay_quyet_dinh": ngay_quyet_dinh,
                "ghi_chu": ghi_chu,
            }
            # Cập nhật danh sách
            if edit_idx is not None:
                # Cập nhật mục cũ
                danh_sach_sorted[edit_idx] = moi
                # Ghi đè vào danh sách gốc (theo thứ tự ban đầu)
                for i, item in enumerate(danh_sach):
                    if (
                        item.get("ten_van_bang") == edit_data.get("ten_van_bang")
                        and item.get("so_quyet_dinh") == edit_data.get("so_quyet_dinh")
                    ):
                        danh_sach[i] = moi
                        break
            else:
                danh_sach.append(moi)

            data["van_bang_shtt"] = danh_sach
            if save_user_profile(own_profile, data):
                st.success("✅ Đã lưu văn bằng SHTT.")
                st.session_state[f"{ctx.username}_edit_degree_idx"] = None
                st.session_state.pop(f"{key_prefix}_bytes", None)
                st.session_state.pop(f"{key_prefix}_name", None)
                st.session_state.pop(f"{key_prefix}_extracted", None)
                st.session_state[stage_key] = None
                st.rerun()
            else:
                st.error("❌ Không lưu được văn bằng.")

    st.markdown("---")

    # ---------- 6. Upload file (tùy chọn, để điền tự động) ----------
    st.markdown("#### 📎 Hoặc: Tải lên minh chứng để điền tự động (.pdf, .png, .jpg, .jpeg, .docx)")
    st.caption("Nếu không muốn upload, cứ bỏ qua phần này và nhập thủ công ở form trên.")

    if st.session_state.get(stage_key) is None:
        upf = st.file_uploader(
            "Tải lên file văn bằng SHTT (.docx, .pdf, .png, .jpg, .jpeg)",
            type=["docx", "pdf", "png", "jpg", "jpeg"],
            key=f"{key_prefix}_uploader",
        )
        if upf:
            st.session_state[f"{key_prefix}_bytes"] = upf.getvalue()
            st.session_state[f"{key_prefix}_name"] = upf.name
            st.session_state[stage_key] = "uploaded"
            st.rerun()
    elif st.session_state.get(stage_key) == "uploaded":
        filename = st.session_state.get(f"{key_prefix}_name", "minh_chung")
        st.info(f"📄 Đã chọn file: **{filename}**")
        if st.button("🔍 Phân tích văn bằng", key=f"{key_prefix}_analyze", type="primary", width='stretch'):
            if not has_gemini_api_key():
                st.error("⚠️ Chưa cấu hình GEMINI_API_KEY. Không thể trích xuất từ file.")
                st.session_state[stage_key] = None
            else:
                prog = st.progress(10, text="📄 Đang đọc file...")
                try:
                    raw_bytes = st.session_state.get(f"{key_prefix}_bytes")
                    filename = st.session_state.get(f"{key_prefix}_name", "minh_chung.docx")
                    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

                    if ext == "pdf":
                        try:
                            from docx_utils import extract_text_from_pdf_bytes as _extract_pdf, fix_tcvn3_text as _fix_tcvn
                            raw = _extract_pdf(raw_bytes)
                            raw = _fix_tcvn(raw)[:4000]
                        except ScannedPdfError:
                            # PDF quét (scan) - trích xuất ảnh từ mỗi trang và OCR bằng Gemini
                            ocr_model = "Gemini (tự động chọn model)"
                            with st.status(
                                f"📄 Đang OCR bằng model {ocr_model}...",
                                expanded=True,
                            ) as ocr_status:
                                raw_pages = []
                                total_pages = 0
                                # Dem so trang truoc
                                import pymupdf
                                with pymupdf.open(stream=raw_bytes, filetype="pdf") as doc_count:
                                    total_pages = doc_count.page_count
                                with pymupdf.open(stream=raw_bytes, filetype="pdf") as doc:
                                    for page_idx, page in enumerate(doc):
                                        ocr_status.update(
                                            label=f"📄 Đang OCR trang {page_idx + 1}/{total_pages} bằng {ocr_model}...",
                                        )
                                        page_texts = []
                                        images = page.get_images(full=True)
                                        for img in images:
                                            xref = img[0]
                                            pix = pymupdf.Pixmap(doc, xref)
                                            if pix.n - pix.alpha > 3:
                                                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                                            img_bytes = pix.tobytes("png")
                                            page_text = _extract_text_from_image_bytes(
                                                img_bytes, f"trang_{page_idx + 1}.png"
                                            )
                                            if page_text.strip():
                                                page_texts.append(page_text)
                                        # Nếu trang này chưa có chữ thì render chính trang đó để OCR.
                                        if not page_texts:
                                            pix = page.get_pixmap(dpi=150)
                                            img_bytes = pix.tobytes("png")
                                            page_text = _extract_text_from_image_bytes(
                                                img_bytes, f"trang_{page_idx + 1}.png"
                                            )
                                            if page_text.strip():
                                                page_texts.append(page_text)
                                        raw_pages.extend(page_texts)
                                raw = "\n".join(raw_pages)
                                from docx_utils import fix_tcvn3_text as _fix_tcvn2
                                raw = _fix_tcvn2(raw)[:4000]
                                ocr_status.update(
                                    label=f"✅ Hoàn tất OCR {len(raw_pages)} trang bằng model {ocr_model}",
                                    state="complete",
                                    expanded=False,
                                )
                    elif ext in ("png", "jpg", "jpeg"):
                        raw = _extract_text_from_image_bytes(raw_bytes, filename)
                    else:
                        from docx_utils import extract_text_from_docx as _extract_docx
                        raw = _extract_docx(io.BytesIO(raw_bytes))
                        from docx_utils import fix_tcvn3_text as _fix_tcvn3
                        raw = _fix_tcvn3(raw)[:4000]

                    prog.progress(40, text="🤖 AI đang phân tích văn bằng...")

                    prompt = (
                        "Đây là thông tin văn bằng SHTT của một người. Hãy trích xuất các thông tin quan trọng để có thể bổ sung vào các trường sau (ghép danh sách các trường):\n"
                        "- loai_van_bang: loại văn bằng (Sáng chế / Giải pháp hữu ích / Kiểu dáng công nghiệp / Thiết kế bố trí mạch tích hợp bán dẫn / Giống cây trồng)\n"
                        "- ten_van_bang: tên văn bằng\n"
                        "- tac_gia_chinh: tác giả chính\n"
                        "- dong_tac_gia: đồng tác giả (cách nhau bởi dấu phẩy)\n"
                        "- chu_bang: chủ bằng\n"
                        "- so_don: số đơn\n"
                        "- ngay_nop_don: ngày nộp đơn (dd/mm/yyyy)\n"
                        "- so_bang: số bằng\n"
                        "- so_quyet_dinh: số quyết định\n"
                        "- ngay_quyet_dinh: ngày quyết định (dd/mm/yyyy)\n"
                        "- ghi_chu: ghi chú bổ sung\n"
                        "Trả về CHỈ duy nhất một đối tượng JSON thuần khiết, không được kèm markdown, không được bọc trong ```json ..., không giải thích thêm.\n"
                        "Nếu trường nào không có, để chuỗi rỗng "".\n\n"
                        "Nội dung minh chúng:\n" + f'"""{raw}"""' + "\n"
                    )
                    with st.status(
                        f"🤖 Đang phân tích văn bằng bằng Gemini (tự động chọn model)...",
                        expanded=True,
                    ) as status:
                        jt, gemini_model = generate_gemini_text_real(prompt)
                        if not jt:
                            status.update(
                                label="❌ Không trích xuất được thông tin từ file.",
                                state="error",
                                expanded=True,
                            )
                            st.error("❌ Không trích xuất được thông tin từ file.")
                            st.session_state[stage_key] = None
                        else:
                            status.update(
                                label=f"✅ Phân tích thành công bằng model {gemini_model}!",
                                state="complete",
                                expanded=False,
                            )
                            cleaned = jt.strip()
                            if cleaned.startswith("```json"):
                                cleaned = cleaned[7:]
                            if cleaned.startswith("```"):
                                cleaned = cleaned[3:]
                            if cleaned.endswith("```"):
                                cleaned = cleaned[:-3]
                            cleaned = cleaned.strip()
                            try:
                                extracted = _parse_json_from_ai(cleaned)
                            except Exception:
                                extracted = {}

                            st.session_state[f"{key_prefix}_extracted"] = extracted
                            st.session_state[stage_key] = "review"
                            st.rerun()
                except Exception as e:
                    prog.empty()
                    err_msg = str(e)
                    if "503" in err_msg or "UNAVAILABLE" in err_msg:
                        st.error("⚠️ Dịch vụ Gemini hiện đang quá tải. Vui lòng thử lại sau vài phút.")
                    elif "429" in err_msg:
                        st.error("⚠️ Đã vượt quá hạn mức yêu cầu Gemini. Vui lòng thử lại sau.")
                    elif "401" in err_msg or "403" in err_msg:
                        st.error("⚠️ Lỗi xác thực Gemini API key. Vui lòng kiểm tra cấu hình.")
                    else:
                        st.error(f"❌ Lỗi phân tích: {err_msg}")
                    st.session_state[stage_key] = None

    # ---------- 7. Xóa văn bằng ----------
    st.markdown("---")
    if danh_sach:
        st.markdown("#### 🗑️ Xóa văn bằng")
        xoa_idx = st.selectbox(
            "Chọn văn bằng cần xóa",
            options=range(len(danh_sach_sorted)),
            format_func=lambda i: f"{danh_sach_sorted[i].get('ten_van_bang', '')} - {danh_sach_sorted[i].get('so_quyet_dinh', '')}",
            key=f"deg_xoa_{ctx.username}",
        )
        if st.button("🗑️ Xác nhận xóa", key=f"deg_xoa_btn_{ctx.username}", type="secondary"):
            item_xoa = danh_sach_sorted[xoa_idx]
            # Xóa khỏi danh sách gốc
            danh_sach_moi = [
                item
                for item in danh_sach
                if not (
                    item.get("ten_van_bang") == item_xoa.get("ten_van_bang")
                    and item.get("so_quyet_dinh") == item_xoa.get("so_quyet_dinh")
                )
            ]
            data["van_bang_shtt"] = danh_sach_moi
            if save_user_profile(own_profile, data):
                st.success("✅ Đã xóa văn bằng.")
                st.rerun()
            else:
                st.error("❌ Không xóa được.")

    st.markdown('</div>', unsafe_allow_html=True)

def _render_book_tab(ctx) -> None:
    """Trang Sách và giáo trình (đang phát triển)."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### 📚 Sách và giáo trình")
    st.info("🚧 Chức năng quản lý Sách và giáo trình đang phát triển.")
    st.markdown('</div>', unsafe_allow_html=True)

def _render_award_tab(ctx) -> None:
    """Trang Các giải thưởng khác (đang phát triển)."""
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### 🏆 Các giải thưởng khác")
    st.info("🚧 Chức năng quản lý Các giải thưởng khác đang phát triển.")
    st.markdown('</div>', unsafe_allow_html=True)

