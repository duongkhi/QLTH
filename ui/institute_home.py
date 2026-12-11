"""Trang giới thiệu Viện Vật lý/VAST và danh mục công trình công khai."""

import re
import unicodedata

import streamlit as st

from config import UserContext
from storage import get_all_existing_profiles
from supabase_adapter import load_many


IOP_SOURCE_URL = "https://iop.vast.vn/gioithieu.php?l=0"
VAST_INTRO_URL = "https://vast.gov.vn/web/guest/gioi-thieu1"
VAST_FUNCTIONS_URL = "https://vast.gov.vn/web/guest/chuc-nang-nhiem-vu"

PUBLICATION_FIELDS = (
    "bai_bao_cong_bo",
    "bai_bao_chuan_scopus",
    "cong_bo",
    "bai_bao",
    "danh_sach_bai_bao",
    "cong_trinh",
)

RESEARCH_GROUPS = (
    (
        "Vật lý cơ bản",
        "Vật lý hạt cơ bản và vũ trụ học; vật lý toán và năng lượng cao; "
        "vật lý các môi trường đậm đặc và vật liệu tiên tiến.",
    ),
    (
        "Tính toán và lượng tử",
        "Vật lý tính toán, mô phỏng và mô hình hóa; thông tin lượng tử "
        "và tính toán lượng tử.",
    ),
    (
        "Hạt nhân và quang tử",
        "Vật lý và kỹ thuật hạt nhân; vật lý và công nghệ quang tử và laser.",
    ),
    (
        "Điện tử và thiết bị khoa học",
        "Vật lý điện tử học lượng tử; điện tử và siêu vi điện tử; "
        "vật lý linh kiện và thiết bị khoa học.",
    ),
    (
        "Viễn thám, thiên văn và môi trường",
        "Vật lý và công nghệ viễn thám, thiên văn; vật lý và công nghệ môi trường.",
    ),
    (
        "Kỹ thuật và tự động hóa",
        "Nghiên cứu vật lý kỹ thuật và tự động hóa trong vật lý; ứng dụng, "
        "chuyển giao kết quả nghiên cứu và dịch vụ khoa học công nghệ.",
    ),
)


def _clean(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _fold(value) -> str:
    normalized = unicodedata.normalize("NFKD", _clean(value))
    folded = "".join(char for char in normalized if not unicodedata.combining(char))
    return folded.replace("đ", "d").replace("Đ", "D").casefold()


def _extract_year(value) -> str:
    match = re.search(r"(?:19|20)\d{2}", _clean(value))
    return match.group(0) if match else ""


def _year_number(publication: dict) -> int:
    try:
        return int(publication.get("year", 0) or 0)
    except (TypeError, ValueError):
        return 0


def _first_value(item: dict, *fields) -> str:
    for field in fields:
        value = _clean(item.get(field))
        if value:
            return value
    return ""


def _profile_name(profile_key: str, profile_data: dict) -> str:
    return _first_value(
        profile_data, "ho_va_ten", "ho_ten", "full_name", "name"
    ) or profile_key


def _select_publications(profile_data: dict) -> list:
    for field in PUBLICATION_FIELDS:
        publications = profile_data.get(field)
        if isinstance(publications, list) and publications:
            return publications
    return []


def _doi_url(value: str) -> str:
    doi = _clean(value)
    if not doi:
        return ""
    doi = re.sub(
        r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)",
        "",
        doi,
        flags=re.IGNORECASE,
    )
    return f"https://doi.org/{doi}" if doi else ""


def aggregate_publications(profile_rows: dict) -> list[dict]:
    """Tổng hợp công trình hiện có, không đọc hoặc trả về trường cá nhân khác."""
    aggregated: dict[str, dict] = {}
    for profile_key, raw_data in profile_rows.items():
        if not isinstance(raw_data, dict):
            continue
        profile_name = _profile_name(profile_key, raw_data)
        for raw_publication in _select_publications(raw_data):
            if not isinstance(raw_publication, dict):
                continue
            title = _first_value(
                raw_publication,
                "ten_cong_trinh",
                "title",
                "ten_bai_bao",
                "ten",
            )
            if not title:
                continue

            doi = _first_value(raw_publication, "doi", "DOI")
            year = _extract_year(
                _first_value(raw_publication, "nam_cong_bo", "year", "nam")
            )
            normalized_doi = _fold(
                re.sub(
                    r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)",
                    "",
                    doi,
                    flags=re.IGNORECASE,
                )
            )
            dedup_key = (
                f"doi:{normalized_doi}"
                if normalized_doi
                else f"title:{_fold(title)}|year:{year}"
            )
            publication = {
                "title": title,
                "authors": _first_value(
                    raw_publication, "authors", "tac_gia", "author", "author_name"
                ),
                "source_title": _first_value(
                    raw_publication,
                    "noi_cong_bo",
                    "source_title",
                    "tap_chi",
                    "journal_name",
                ),
                "year": year,
                "doi": doi,
                "doi_url": _doi_url(doi),
                "issn": _first_value(raw_publication, "issn", "ISSN"),
                "category": _first_value(
                    raw_publication, "phan_loai", "quartile", "index_type"
                ),
                "document_type": _first_value(
                    raw_publication, "loai_cong_trinh", "document_type"
                ),
                "profiles": [],
            }

            if dedup_key not in aggregated:
                aggregated[dedup_key] = publication
            else:
                existing = aggregated[dedup_key]
                for field in (
                    "authors",
                    "source_title",
                    "doi",
                    "doi_url",
                    "issn",
                    "category",
                    "document_type",
                ):
                    if not existing.get(field) and publication.get(field):
                        existing[field] = publication[field]

            profiles = aggregated[dedup_key]["profiles"]
            if all(profile["key"] != profile_key for profile in profiles):
                profiles.append({"key": profile_key, "name": profile_name})

    return list(aggregated.values())


@st.cache_data(ttl=60, show_spinner=False)
def _load_publications() -> list[dict]:
    """Hai truy vấn đọc: danh sách khóa và dữ liệu hồ sơ được gom nhóm."""
    profile_keys = get_all_existing_profiles()
    if not profile_keys:
        return []
    profile_rows = load_many(profile_keys)
    return aggregate_publications(profile_rows)


def filter_publications(
    publications: list[dict],
    query: str = "",
    year: str = "Tất cả",
    author: str = "Tất cả",
    sort_mode: str = "Mới nhất trước",
) -> list[dict]:
    folded_query = _fold(query)
    result = []
    for publication in publications:
        if year != "Tất cả" and publication.get("year") != year:
            continue
        if author != "Tất cả" and all(
            profile["key"] != author for profile in publication.get("profiles", [])
        ):
            continue
        if folded_query:
            profiles_text = " ".join(
                profile["name"] for profile in publication.get("profiles", [])
            )
            searchable = " ".join(
                _clean(publication.get(field))
                for field in ("title", "authors", "source_title", "doi", "issn")
            ) + " " + profiles_text
            if folded_query not in _fold(searchable):
                continue
        result.append(publication)

    if sort_mode == "Tên A–Z":
        result.sort(key=lambda item: _fold(item.get("title")))
    elif sort_mode == "Cũ nhất trước":
        result.sort(
            key=lambda item: (
                _year_number(item) if _year_number(item) else 9999,
                _fold(item.get("title")),
            )
        )
    else:
        result.sort(
            key=lambda item: (-_year_number(item), _fold(item.get("title")))
        )
    return result


def _reset_publication_page():
    st.session_state["institute_pub_page"] = 1


def _render_introduction():
    st.title("Viện Vật lý")
    st.subheader("Viện Hàn lâm Khoa học và Công nghệ Việt Nam")
    st.caption("Institute of Physics · Vietnam Academy of Science and Technology")
    st.write(
        "Trang giới thiệu chung và danh mục công trình khoa học được tổng hợp "
        "từ hồ sơ cán bộ trong hệ thống."
    )

    st.markdown("### Giới thiệu chung")
    vast_col, iop_col = st.columns(2, gap="large")
    with vast_col:
        with st.container(border=True):
            st.markdown("#### Viện Hàn lâm KH&CN Việt Nam")
            st.caption("Vietnam Academy of Science and Technology — VAST")
            st.write(
                "Từ ngày 01/04/2026, VAST là đơn vị sự nghiệp công lập của Ban "
                "Chấp hành Trung ương Đảng, đặt dưới sự lãnh đạo, chỉ đạo trực "
                "tiếp và thường xuyên của Bộ Chính trị, Ban Bí thư."
            )
            st.write(
                "Chức năng nổi bật gồm nghiên cứu cơ bản về khoa học tự nhiên; "
                "phát triển và tiếp nhận công nghệ; tư vấn, tham mưu chính sách; "
                "đào tạo nhân lực trình độ cao và hợp tác quốc tế."
            )
            st.link_button(
                "Giới thiệu chung VAST",
                VAST_INTRO_URL,
                width="stretch",
            )
            st.link_button(
                "Chức năng, nhiệm vụ VAST",
                VAST_FUNCTIONS_URL,
                width="stretch",
            )

    with iop_col:
        with st.container(border=True):
            st.markdown("#### Viện Vật lý")
            st.caption("Institute of Physics — IOP")
            st.write(
                "Viện Vật lý thực hiện nghiên cứu cơ bản, phát triển công nghệ "
                "và đào tạo nguồn nhân lực có trình độ cao trong lĩnh vực vật lý "
                "và các lĩnh vực khoa học công nghệ liên quan."
            )
            st.write(
                "Các nhiệm vụ gồm nghiên cứu; ứng dụng và chuyển giao kết quả; "
                "dịch vụ khoa học công nghệ; đào tạo và hợp tác quốc tế."
            )
            st.link_button(
                "Nguồn: Viện Vật lý",
                IOP_SOURCE_URL,
                width="stretch",
            )

    st.markdown("### Các nhóm nghiên cứu của Viện Vật lý")
    for row_start in range(0, len(RESEARCH_GROUPS), 3):
        columns = st.columns(3, gap="medium")
        for column, (title, description) in zip(
            columns, RESEARCH_GROUPS[row_start:row_start + 3]
        ):
            with column:
                with st.container(border=True):
                    st.markdown(f"**{title}**")
                    st.caption(description)

    st.markdown("### Thông tin liên hệ công khai")
    iop_contact, vast_contact = st.columns(2, gap="large")
    with iop_contact:
        with st.container(border=True):
            st.markdown("**Viện Vật lý**")
            st.write("Địa chỉ: Số 10 Đào Tấn, Giảng Võ, Hà Nội")
            st.write("Điện thoại: (+84 24) 38347953")
            st.write("Email: office@iop.vast.vn")
            st.write("Giờ làm việc: 08h30–17h00, từ thứ Hai đến thứ Sáu")
    with vast_contact:
        with st.container(border=True):
            st.markdown("**Viện Hàn lâm KH&CN Việt Nam**")
            st.write(
                "Địa chỉ: Số 18, đường Hoàng Quốc Việt, phường Nghĩa Đô, "
                "Thành phố Hà Nội"
            )
            st.link_button("Cổng thông tin VAST", "https://vast.gov.vn/")
    st.caption(
        "Thông tin giới thiệu được tóm tắt từ các nguồn chính thức được liên kết "
        "ở trên. Vui lòng xem trang nguồn để biết nội dung đầy đủ và cập nhật mới nhất."
    )


def _open_public_profile(profile_key: str):
    st.session_state["viewing_profile"] = profile_key
    st.session_state["view_mode"] = "public_profile"
    st.query_params["profile"] = profile_key


def _render_publication_item(publication: dict, display_index: int):
    with st.container(border=True):
        st.markdown(f"**{display_index}. {publication['title']}**")
        metadata = [
            publication.get("source_title"),
            publication.get("year"),
            publication.get("category"),
            publication.get("document_type"),
        ]
        metadata = [value for value in metadata if value]
        if metadata:
            st.caption(" · ".join(metadata))
        if publication.get("authors"):
            st.write(f"**Tác giả:** {publication['authors']}")

        profiles = publication.get("profiles", [])
        if profiles:
            st.caption("Cán bộ trong hệ thống:")
            for row_start in range(0, len(profiles), 3):
                columns = st.columns(min(3, len(profiles) - row_start))
                for column, profile in zip(
                    columns, profiles[row_start:row_start + 3]
                ):
                    with column:
                        if st.button(
                            f"👤 {profile['name']}",
                            key=f"institute_pub_author_{display_index}_{profile['key']}",
                            width="stretch",
                        ):
                            _open_public_profile(profile["key"])
                            st.rerun()
        if publication.get("doi_url"):
            st.link_button(
                "🌐 Mở DOI",
                publication["doi_url"],
                key=f"institute_pub_doi_{display_index}",
            )


def _render_publications():
    st.divider()
    st.markdown("## Công trình khoa học")
    st.caption(
        "Danh mục được tổng hợp từ dữ liệu hồ sơ hiện có. Các công trình trùng "
        "DOI hoặc trùng tên và năm được gộp lại."
    )
    publications = _load_publications()
    if not publications:
        st.info("Chưa có công trình khoa học nào để hiển thị.")
        return

    profile_lookup = {
        profile["key"]: profile["name"]
        for publication in publications
        for profile in publication.get("profiles", [])
    }
    years = sorted(
        {publication["year"] for publication in publications if publication.get("year")},
        reverse=True,
    )
    latest_year = years[0] if years else "—"

    metric_col, author_metric_col, year_metric_col = st.columns(3)
    metric_col.metric("Công trình", len(publications))
    author_metric_col.metric("Cán bộ có công trình", len(profile_lookup))
    year_metric_col.metric("Năm mới nhất", latest_year)

    st.text_input(
        "Tìm công trình",
        placeholder="Tên công trình, tác giả, tạp chí, DOI hoặc ISSN",
        key="institute_pub_search",
        on_change=_reset_publication_page,
    )
    year_col, author_col, sort_col = st.columns(3)
    year_col.selectbox(
        "Năm công bố",
        ["Tất cả"] + years,
        key="institute_pub_year",
        on_change=_reset_publication_page,
    )
    author_col.selectbox(
        "Cán bộ",
        ["Tất cả"] + sorted(profile_lookup),
        format_func=lambda key: profile_lookup.get(key, key),
        key="institute_pub_author",
        on_change=_reset_publication_page,
    )
    sort_col.selectbox(
        "Sắp xếp",
        ["Mới nhất trước", "Cũ nhất trước", "Tên A–Z"],
        key="institute_pub_sort",
        on_change=_reset_publication_page,
    )

    filtered = filter_publications(
        publications,
        query=st.session_state.get("institute_pub_search", ""),
        year=st.session_state.get("institute_pub_year", "Tất cả"),
        author=st.session_state.get("institute_pub_author", "Tất cả"),
        sort_mode=st.session_state.get("institute_pub_sort", "Mới nhất trước"),
    )
    st.caption(f"Tìm thấy {len(filtered)} công trình phù hợp.")
    if not filtered:
        st.info("Không có công trình nào khớp điều kiện tìm kiếm.")
        return

    page_size = 10
    total_pages = max(1, (len(filtered) + page_size - 1) // page_size)
    current_page = int(st.session_state.get("institute_pub_page", 1) or 1)
    current_page = min(max(current_page, 1), total_pages)
    st.session_state["institute_pub_page"] = current_page
    start = (current_page - 1) * page_size
    page_items = filtered[start:start + page_size]

    for index, publication in enumerate(page_items, start=start + 1):
        _render_publication_item(publication, index)

    previous_col, page_col, next_col = st.columns([1, 2, 1])
    if previous_col.button(
        "← Trang trước",
        key="institute_pub_previous",
        disabled=current_page <= 1,
        width="stretch",
    ):
        st.session_state["institute_pub_page"] = current_page - 1
        st.rerun()
    page_col.markdown(
        f"<div style='text-align:center; padding-top:8px'>Trang "
        f"<strong>{current_page}/{total_pages}</strong></div>",
        unsafe_allow_html=True,
    )
    if next_col.button(
        "Trang sau →",
        key="institute_pub_next",
        disabled=current_page >= total_pages,
        width="stretch",
    ):
        st.session_state["institute_pub_page"] = current_page + 1
        st.rerun()


def render_institute_home(ctx: UserContext):
    """Trang công khai; ctx chỉ dùng cho đồng bộ route, không hiển thị dữ liệu riêng."""
    _render_introduction()
    _render_publications()
