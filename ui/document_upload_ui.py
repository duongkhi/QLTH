# ui/document_upload_ui.py
# Trang upload tài liệu: phân biệt CV / bài báo, trích xuất, tra Crossref, chuẩn hóa Gemini, đồng bộ publications_index

import streamlit as st
from document_upload import (
    extract_text_from_uploaded_file,
    process_uploaded_document,
    sync_normalized_publication_to_index,
)


def render_document_upload(ctx):
    """Trang upload tài liệu: CV hoặc bài báo khoa học.

    Quy trình:
    1. Phân loại tài liệu (CV / bài báo)
    2. Nếu CV: trích xuất danh sách bài báo từ CV
    3. Đối với mỗi bài báo: tra Crossref để lấy metadata
    4. Những bài không lấy được Crossref: giữ nguyên dữ liệu gốc
    5. Dùng Gemini tạo dữ liệu chuẩn
    6. Hiển thị kết quả để user sửa
    7. Đồng bộ vào publications_index
    """
    st.title("📤 Tải lên tài liệu")

    st.markdown("""
    ### Hướng dẫn
    - Tải lên file PDF, DOCX hoặc TXT
    - Hệ thống sẽ tự động phân loại: **Hồ sơ cá nhân (CV)** hoặc **Bài báo khoa học**
    - Nếu là CV: hệ thống sẽ trích xuất danh sách bài báo từ CV
    - Đối với mỗi bài báo: hệ thống sẽ tra Crossref để lấy metadata chi tiết
    - Những bài không lấy được Crossref: giữ nguyên dữ liệu gốc
    - Sau đó dùng Gemini tạo dữ liệu chuẩn, hiển thị để bạn chỉnh sửa
    - Cuối cùng đồng bộ vào hệ thống chỉ mục công báo
    """)

    uploaded_file = st.file_uploader(
        "Chọn file tài liệu",
        type=["pdf", "docx", "txt"],
        help="Hỗ trợ PDF, DOCX, TXT",
    )

    if uploaded_file is None:
        return

    # Trích xuất text từ file
    with st.spinner("Đang đọc nội dung file..."):
        text = extract_text_from_uploaded_file(uploaded_file)

    if text.startswith("["):
        st.error(text)
        return

    st.success(f"Đã đọc file: {uploaded_file.name} ({len(text)} ký tự)")

    # Hiển thị preview
    with st.expander("Xem trước nội dung (2000 ký tự đầu)"):
        st.text(text[:2000])

    # Nút xử lý
    if st.button("🚀 Xử lý và đồng bộ", type="primary"):
        result = process_uploaded_document(
            text=text,
            filename=uploaded_file.name,
            profile_key=ctx.own_profile if hasattr(ctx, "own_profile") else None,
        )

        # Hiển thị kết quả
        st.subheader("📋 Kết quả xử lý")

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Loại tài liệu", result.get("document_type", "?"))
        with col2:
            st.metric("Tổng số bài", result.get("total_publications", 0))
        with col3:
            st.metric("Thành công", result.get("successful", 0))
        with col4:
            st.metric("Thất bại", result.get("failed", 0))

        # Hiển thị chi tiết từng bài để user sửa trước khi đồng bộ
        if result.get("details"):
            st.subheader("✏️ Chỉnh sửa trước khi đồng bộ")

            for i, detail in enumerate(result.get("details", [])):
                with st.expander(
                    f"{detail.get('title', 'Không tên')} "
                    f"- {'✅ Đã đồng bộ' if detail.get('synced') else '❌ Chưa đồng bộ'}"
                ):
                    st.write(f"**Trạng thái:** {detail.get('status', '')}")

                    if detail.get("crossref"):
                        st.write(f"**Crossref:** {'✅ Có' if detail['crossref'] else '❌ Không'}")
                        if detail["crossref"]:
                            st.write(f"  - DOI: {detail['crossref'].get('doi', '')}")
                            st.write(f"  - Tạp chí: {detail['crossref'].get('source_title', '')}")

                    if detail.get("gemini"):
                        st.write("**Dữ liệu chuẩn hóa (có thể sửa):**")
                        gemini_data = detail["gemini"]

                        # Hiển thị form chỉnh sửa
                        edited_title = st.text_input(
                            "Tên công trình",
                            value=gemini_data.get("ten_cong_trinh", ""),
                            key=f"title_{i}",
                        )
                        edited_tac_gia = st.text_input(
                            "Tác giả",
                            value=gemini_data.get("tac_gia", ""),
                            key=f"tac_gia_{i}",
                        )
                        edited_noi_cong_bo = st.text_input(
                            "Nơi công bố",
                            value=gemini_data.get("noi_cong_bo", ""),
                            key=f"noi_cong_bo_{i}",
                        )
                        edited_nam = st.text_input(
                            "Năm công bố",
                            value=str(gemini_data.get("nam_cong_bo", "")),
                            key=f"nam_{i}",
                        )
                        edited_loai = st.text_input(
                            "Loại công trình",
                            value=gemini_data.get("loai_cong_trinh", ""),
                            key=f"loai_{i}",
                        )
                        edited_phan_loai = st.text_input(
                            "Phân loại",
                            value=gemini_data.get("phan_loai", ""),
                            key=f"phan_loai_{i}",
                        )
                        edited_doi = st.text_input(
                            "DOI",
                            value=gemini_data.get("doi", ""),
                            key=f"doi_{i}",
                        )
                        edited_issn = st.text_input(
                            "ISSN",
                            value=gemini_data.get("issn", ""),
                            key=f"issn_{i}",
                        )

                        col_a, col_b = st.columns(2)
                        with col_a:
                            tac_gia_chinh = st.checkbox(
                                "Tác giả đầu",
                                value=bool(gemini_data.get("tac_gia_chinh", False)),
                                key=f"tac_gia_chinh_{i}",
                            )
                        with col_b:
                            tac_gia_lien_he = st.checkbox(
                                "Tác giả liên hệ",
                                value=bool(gemini_data.get("tac_gia_lien_he", False)),
                                key=f"tac_gia_lien_he_{i}",
                            )
                        dong_tac_gia = st.checkbox(
                            "Đồng tác giả",
                            value=bool(gemini_data.get("dong_tac_gia", True)),
                            key=f"dong_tac_gia_{i}",
                        )

                        if st.button(
                            "💾 Cập nhật bài này",
                            key=f"update_{i}",
                            type="primary",
                        ):
                            # Cập nhật dữ liệu đã chỉnh sửa
                            normalized = {
                                "ten_cong_trinh": edited_title,
                                "tac_gia": edited_tac_gia,
                                "noi_cong_bo": edited_noi_cong_bo,
                                "nam_cong_bo": edited_nam,
                                "loai_cong_trinh": edited_loai,
                                "phan_loai": edited_phan_loai,
                                "doi": edited_doi,
                                "issn": edited_issn,
                                "tac_gia_chinh": tac_gia_chinh,
                                "tac_gia_lien_he": tac_gia_lien_he,
                                "dong_tac_gia": dong_tac_gia,
                            }
                            # Đồng bộ lại
                            ok = sync_normalized_publication_to_index(
                                normalized,
                                ctx.own_profile if hasattr(ctx, "own_profile") else None,
                            )
                            if ok:
                                st.success("✅ Đã cập nhật vào hệ thống!")
                                st.rerun()
                            else:
                                st.error("❌ Không thể đồng bộ.")

                    st.markdown("---")

            if result.get("successful", 0) > 0:
                st.success(f"✅ Đã đồng bộ thành công {result['successful']} bài báo vào hệ thống!")
            if result.get("failed", 0) > 0:
                st.warning(f"⚠️ {result['failed']} bài báo không thể đồng bộ.")
