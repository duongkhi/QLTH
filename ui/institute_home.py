"""Trang giới thiệu Viện Vật lý/VAST và danh mục công trình công khai."""

import re
import os
import unicodedata

import streamlit as st

from config import UserContext
from storage import get_all_existing_profiles, load_json_from_db, write_system_log
from supabase_adapter import load_many
from institute_data import INSTITUTE_DATA
from security import verify_password
from user_service import load_auth_config, compute_allowed_profiles
from name_mapping import sync_name_mapping
from ui.local_session import clear_local_session


def _get_institute_data() -> dict:
    data = load_json_from_db("institute_info")
    if isinstance(data, dict) and data:
        return data
    return INSTITUTE_DATA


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


# ============================================================
# CSS giao diện trang chủ (inject 1 lan moi render)
# ============================================================
def _inject_home_css() -> None:
    st.markdown(
        """
        <style>
        /* Hero banner */
        .ui-hero {
            background: linear-gradient(135deg, #0f4c81 0%, #1e6f9e 100%);
            color: #ffffff;
            padding: 24px 28px;
            border-radius: 14px;
            margin-bottom: 24px;
            box-shadow: 0 4px 14px rgba(15,76,129,0.18);
        }
        .ui-hero h1 {
            margin: 0 0 6px 0;
            font-size: 28px;
            font-weight: 800;
            letter-spacing: 0.2px;
        }
        .ui-hero .sub {
            margin: 0 0 8px 0;
            font-size: 16px;
            opacity: 0.95;
        }
        .ui-hero .tagline {
            margin: 0;
            font-size: 13px;
            opacity: 0.85;
            font-style: italic;
        }

        /* Card thong tin chung / lien he */
        .ui-card {
            border: 1px solid #e3e8ee;
            border-radius: 12px;
            padding: 16px 18px;
            margin-bottom: 14px;
            background: #ffffff;
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
        }
        .ui-card h4, .ui-card h3 {
            margin: 0 0 8px 0;
            font-size: 17px;
            color: #0f4c81;
        }
        .ui-card .muted {
            color: #5b6b7c;
            font-size: 13px;
            margin: 2px 0;
        }
        .ui-card .desc {
            margin: 4px 0 0 0;
            color: #334155;
            line-height: 1.5;
        }

        /* Nhom nghien cuu */
        .ui-group-card {
            border: 1px solid #e8eef4;
            border-radius: 12px;
            padding: 14px 16px;
            height: 100%;
            background: #fbfdff;
        }
        .ui-group-card .group-title {
            font-size: 15px;
            font-weight: 700;
            color: #0f4c81;
            margin: 0 0 6px 0;
            line-height: 1.3;
        }
        .ui-group-card .group-desc {
            font-size: 12.5px;
            color: #4b5b6b;
            line-height: 1.45;
            margin: 0;
        }

        /* Cong trinh khoa hoc card */
        .ui-pub-card {
            border: 1px solid #e8edf3;
            border-left: 4px solid #9db6c9;
            border-radius: 10px;
            padding: 12px 16px;
            margin-bottom: 12px;
            background: #ffffff;
            box-shadow: 0 2px 6px rgba(0,0,0,0.03);
            display: flex;
            flex-direction: column;
            gap: 6px;
        }
        .ui-pub-card .ui-pub-header {
            display: flex;
            align-items: baseline;
            gap: 10px;
        }
        .ui-pub-card .ui-pub-stt {
            font-size: 13px;
            font-weight: 800;
            color: #9aa7b4;
            min-width: 24px;
            text-align: center;
        }
        .ui-pub-card .ui-pub-title {
            font-size: 15.5px;
            font-weight: 700;
            color: #112233;
            line-height: 1.35;
            margin: 0;
            flex: 1;
        }
        .ui-pub-card .ui-pub-meta {
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
            margin-top: 2px;
        }
        .ui-pub-card .ui-meta-chip {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-size: 12px;
            padding: 2px 8px;
            border-radius: 10px;
            color: #334155;
            background: #f1f5f9;
            border: 1px solid #e2e8f0;
            white-space: nowrap;
        }
        .ui-pub-card .ui-meta-chip .dot {
            width: 6px;
            height: 6px;
            border-radius: 50%;
        }
        /* Mau phan loai */
        .ui-chip-q1 .dot { background: #10b981; }
        .ui-chip-q2 .dot { background: #3b82f6; }
        .ui-chip-q3 .dot { background: #f59e0b; }
        .ui-chip-q4 .dot { background: #ef4444; }
        .ui-chip-conference .dot { background: #8b5cf6; }
        .ui-chip-domestic .dot { background: #64748b; }
        .ui-chip-other .dot { background: #94a3b8; }

        .ui-pub-card .ui-pub-footer {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            margin-top: 4px;
            flex-wrap: wrap;
        }
        .ui-pub-card .ui-pub-footer-left {
            display: flex;
            gap: 12px;
            flex-wrap: wrap;
            align-items: center;
        }
        .ui-pub-card .ui-pub-donvi {
            font-size: 12px;
            color: #0f4c81;
            font-weight: 600;
        }
        .ui-pub-card .ui-pub-tacgia {
            font-size: 12.5px;
            color: #475569;
        }
        .ui-pub-card .ui-pub-doi {
            font-size: 12px;
            color: #0f4c81;
            text-decoration: none;
            white-space: nowrap;
        }
        .ui-pub-card .ui-pub-doi:hover {
            text-decoration: underline;
        }

        /* Phan trang */
        .ui-pagination {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 10px;
            margin-top: 16px;
        }
        .ui-pagination .page-info {
            font-size: 14px;
            color: #475569;
        }
        </style>
        """,
        unsafe_allow_html=True,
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


def _category_css_class(category: str) -> str:
    """Tra ve class CSS cho chip phan loai."""
    c = (category or "").strip().lower()
    if "q1" in c or "scopus q1" in c:
        return "ui-chip-q1"
    if "q2" in c or "scopus q2" in c:
        return "ui-chip-q2"
    if "q3" in c or "scopus q3" in c:
        return "ui-chip-q3"
    if "q4" in c or "scopus q4" in c:
        return "ui-chip-q4"
    if "hội nghị" in c or "conference" in c:
        return "ui-chip-conference"
    if "tạp chí trong nước" in c or "domestic" in c:
        return "ui-chip-domestic"
    return "ui-chip-other"


def _category_label(category: str) -> str:
    """Hien thi ngan gon phan loai."""
    c = (category or "").strip()
    if not c:
        return "Khác"
    return c if len(c) <= 22 else c[:20] + "…"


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
def _load_publications() -> tuple:
    """Hai truy vấn đọc: danh sách khóa và dữ liệu hồ sơ được gom nhóm.
    Tra ve (publications, profile_info) co profile_info = {key: {name, don_vi}}.
    """
    profile_keys = get_all_existing_profiles()
    if not profile_keys:
        return [], {}
    profile_rows = load_many(profile_keys)
    publications = aggregate_publications(profile_rows)

    # Map thong tin can de sap xep theo don vi cong tac
    profile_info = {}
    for key, data in profile_rows.items():
        if not isinstance(data, dict):
            continue
        profile_info[key] = {
            "name": _profile_name(key, data),
            "don_vi": (
                data.get("don_vi_cong_tac_con")
                or data.get("don_vi_cong_tac")
                or data.get("don_vi")
                or ""
            ),
        }
    return publications, profile_info


def filter_publications(
    publications: list[dict],
    query: str = "",
    year: str = "Tất cả",
    author: str = "Tất cả",
    sort_mode: str = "Mới nhất trước",
    profile_info: dict | None = None,
) -> list[dict]:
    profile_info = profile_info or {}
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

    if sort_mode == "Tên công trình A–Z":
        result.sort(key=lambda item: _fold(item.get("title")))
    elif sort_mode == "Tên tác giả A–Z":
        result.sort(
            key=lambda item: _fold(
                item.get("authors")
                or " ".join(
                    p.get("name", "") for p in item.get("profiles", [])
                )
            )
        )
    elif sort_mode == "Đơn vị công tác A–Z":
        result.sort(
            key=lambda item: _fold(
                _first_don_vi(item.get("profiles", []), profile_info)
            )
        )
    elif sort_mode == "Cũ nhất trước":
        result.sort(
            key=lambda item: (
                _year_number(item) if _year_number(item) else 9999,
                _fold(item.get("title")),
            )
        )
    else:
        # Mới nhất trước (mặc định)
        result.sort(
            key=lambda item: (-_year_number(item), _fold(item.get("title")))
        )
    return result


def _first_don_vi(profiles: list, profile_info: dict) -> str:
    """Lay don vi cong tac cua can bo dau tien trong danh sach profiles."""
    for p in profiles:
        dv = profile_info.get(p.get("key", ""), {}).get("don_vi", "")
        if dv:
            return dv
    return ""


def _reset_publication_page():
    st.session_state["institute_pub_page"] = 1


def _render_introduction() -> None:
    st.markdown(
        """
        <div class="ui-hero">
          <h1>Viện Vật lý</h1>
          <div class="sub">Viện Hàn lâm Khoa học và Công nghệ Việt Nam</div>
          <div class="tagline">Institute of Physics · Vietnam Academy of Science and Technology</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        '<p style="color: #334155; font-size: 15px; margin-bottom: 20px;">Trang giới thiệu chung và danh mục công trình khoa học được tổng hợp từ hồ sơ cán bộ trong hệ thống.</p>',
        unsafe_allow_html=True,
    )

    # --- Gioi thieu chung (2 cot) ---
    st.markdown("### Giới thiệu chung")
    vast_col, iop_col = st.columns(2, gap="large")
    with vast_col:
        st.markdown(
            """
            <div class="ui-card">
              <h4 style="color: #0F4C81; margin: 0 0 6px 0; font-size: 17px; font-weight: 700;">Viện Hàn lâm KH&CN Việt Nam</h4>
              <div class="muted" style="margin-bottom: 10px;">Vietnam Academy of Science and Technology — VAST</div>
              <div class="desc" style="margin-bottom: 8px;">Từ ngày 01/04/2026, VAST là đơn vị sự nghiệp công lập của Ban Chấp hành Trung ương Đảng, đặt dưới sự lãnh đạo, chỉ đạo trực tiếp và thường xuyên của Bộ Chính trị, Ban Bí thư.</div>
              <div class="desc">Chức năng nổi bật gồm nghiên cứu cơ bản về khoa học tự nhiên; phát triển và tiếp nhận công nghệ; tư vấn, tham mưu chính sách; đào tạo nhân lực trình độ cao và hợp tác quốc tế.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.link_button("Giới thiệu chung VAST", VAST_INTRO_URL)
        st.link_button("Chức năng, nhiệm vụ VAST", VAST_FUNCTIONS_URL)

    with iop_col:
        st.markdown(
            """
            <div class="ui-card">
              <h4 style="color: #0F4C81; margin: 0 0 6px 0; font-size: 17px; font-weight: 700;">Viện Vật lý</h4>
              <div class="muted" style="margin-bottom: 10px;">Institute of Physics — IOP</div>
              <div class="desc" style="margin-bottom: 8px;">Viện Vật lý thực hiện nghiên cứu cơ bản, phát triển công nghệ và đào tạo nguồn nhân lực có trình độ cao trong lĩnh vực vật lý và các lĩnh vực khoa học công nghệ liên quan.</div>
              <div class="desc">Các nhiệm vụ gồm nghiên cứu; ứng dụng và chuyển giao kết quả; dịch vụ khoa học công nghệ; đào tạo và hợp tác quốc tế.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.link_button("Nguồn: Viện Vật lý", IOP_SOURCE_URL)

    # --- Nhom nghien cuu ---
    st.markdown("### Các nhóm nghiên cứu của Viện Vật lý")
    for row_start in range(0, len(RESEARCH_GROUPS), 3):
        columns = st.columns(3, gap="medium")
        for column, (title, description) in zip(
            columns, RESEARCH_GROUPS[row_start:row_start + 3]
        ):
            with column:
                st.markdown(
                    f"""
                    <div class="ui-group-card">
                      <div class="group-title">{title}</div>
                      <div class="group-desc">{description}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # --- Thong tin lien he ---
    st.markdown("### Thông tin liên hệ công khai")
    iop_contact, vast_contact = st.columns(2, gap="large")
    with iop_contact:
        st.markdown(
            """
            <div class="ui-card">
              <h4 style="color: #0F4C81; margin: 0 0 6px 0; font-size: 16px; font-weight: 700;">Viện Vật lý</h4>
              <div class="muted">📍 Địa chỉ: Số 10 Đào Tấn, Giảng Võ, Hà Nội</div>
              <div class="muted">☎️ Điện thoại: (+84 24) 38347953</div>
              <div class="muted">✉️ Email: office@iop.vast.vn</div>
              <div class="muted">⏰ Giờ làm việc: 08h30–17h00, Thứ 2 – Thứ 6</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with vast_contact:
        st.markdown(
            """
            <div class="ui-card">
              <h4 style="color: #0F4C81; margin: 0 0 6px 0; font-size: 16px; font-weight: 700;">Viện Hàn lâm KH&CN Việt Nam</h4>
              <div class="muted" style="margin-bottom: 12px;">📍 Địa chỉ: Số 18, Hoàng Quốc Việt, Nghĩa Đô, Hà Nội</div>
            </div>
            """,
            unsafe_allow_html=True,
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


def _render_publication_item(publication: dict, stt: int, profile_info: dict) -> None:
    """Hien thi 1 cong trinh theo dang card sac mau - render trong 1 khoi HTML duy nhat."""
    title = publication.get("title") or "Không tên"
    source = publication.get("source_title") or ""
    category = publication.get("category") or ""
    doi_url = publication.get("doi_url") or ""
    year = publication.get("year") or ""
    authors_text = publication.get("authors") or ""

    profiles = publication.get("profiles", [])

    # Don vi cong tac cua can bo dau tien co du lieu
    don_vi = ""
    for p in profiles:
        dv = profile_info.get(p.get("key", ""), {}).get("don_vi", "")
        if dv:
            don_vi = dv
            break

    # Chip phan loai co mau
    css_class = _category_css_class(category)
    label = _category_label(category)

    # Build cac chip HTML
    chips = [
        f'<span class="ui-meta-chip {css_class}">'
        f'<span class="dot"></span> {label}</span>'
    ]
    if source:
        chips.append(f'<span class="ui-meta-chip">{source}</span>')
    if year:
        chips.append(f'<span class="ui-meta-chip">{year}</span>')
    chips_html = "".join(chips)

    # Footer HTML: don_vi + tac gia o ben trai, DOI o ben phai
    footer_left_parts = []
    if don_vi:
        footer_left_parts.append(
            f'<span class="ui-pub-donvi">{don_vi}</span>'
        )
    if authors_text:
        footer_left_parts.append(
            f'<span class="ui-pub-tacgia">{authors_text}</span>'
        )
    footer_left_html = (
        f'<div class="ui-pub-footer-left">{"".join(footer_left_parts)}</div>'
        if footer_left_parts
        else '<div class="ui-pub-footer-left"></div>'
    )
    doi_html = (
        f'<a class="ui-pub-doi" href="{doi_url}" target="_blank">🔗 DOI</a>'
        if doi_url
        else ""
    )

    # Render card trong MOT khoi HTML duy nhat
    st.markdown(
        f"""
        <div class="ui-pub-card">
          <div class="ui-pub-header">
            <span class="ui-pub-stt">{stt}</span>
            <h2 class="ui-pub-title">{title}</h2>
          </div>
          <div class="ui-pub-meta">{chips_html}</div>
          <div class="ui-pub-footer">
            {footer_left_html}
            {doi_html}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Neu khong co authors_text ma co profiles, hien thi nut bam tac gia
    # (cac nut nay phai o ngoai card vi la Streamlit widget)
    if not authors_text and profiles:
        button_cols = st.columns(min(4, len(profiles[:4])))
        for idx, p in enumerate(profiles[:4]):
            pk = p.get("key", "")
            pname = p.get("name", "")
            with button_cols[idx]:
                if st.button(
                    pname,
                    key=f"pub_author_{stt}_{idx}_{pk}",
                    width="stretch",
                ):
                    st.session_state["viewing_profile"] = pk
                    st.session_state["view_mode"] = "public_profile"
                    st.rerun()
        if len(profiles) > 4:
            st.caption(f"+{len(profiles)-4} người khác")


def _render_publications() -> None:
    st.divider()
    st.markdown("## Công trình khoa học")
    st.caption(
        "Danh mục được tổng hợp từ dữ liệu hồ sơ hiện có. Các công trình trùng "
        "DOI hoặc trùng tên và năm được gộp lại."
    )
    publications, profile_info = _load_publications()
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

    # --- Thong ke ---
    metric_col, author_metric_col, year_metric_col = st.columns(3)
    with metric_col:
        st.metric("Công trình", len(publications))
    with author_metric_col:
        st.metric("Cán bộ có công trình", len(profile_lookup))
    with year_metric_col:
        st.metric("Năm mới nhất", latest_year)

    # --- Bo loc ---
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
        [
            "Mới nhất trước",
            "Cũ nhất trước",
            "Tên công trình A–Z",
            "Tên tác giả A–Z",
            "Đơn vị công tác A–Z",
        ],
        key="institute_pub_sort",
        on_change=_reset_publication_page,
    )

    filtered = filter_publications(
        publications,
        query=st.session_state.get("institute_pub_search", ""),
        year=st.session_state.get("institute_pub_year", "Tất cả"),
        author=st.session_state.get("institute_pub_author", "Tất cả"),
        sort_mode=st.session_state.get("institute_pub_sort", "Mới nhất trước"),
        profile_info=profile_info,
    )
    st.caption(f"Tìm thấy **{len(filtered)}** công trình phù hợp.")
    if not filtered:
        st.info("Không có công trình nào khớp điều kiện tìm kiếm.")
        return

    # --- Phan trang ---
    page_size = 10
    total_pages = max(1, (len(filtered) + page_size - 1) // page_size)
    current_page = int(st.session_state.get("institute_pub_page", 1) or 1)
    current_page = min(max(current_page, 1), total_pages)
    st.session_state["institute_pub_page"] = current_page
    start = (current_page - 1) * page_size
    page_items = filtered[start:start + page_size]

    for index, publication in enumerate(page_items, start=start + 1):
        _render_publication_item(publication, index, profile_info)

    # Nut trang truoc/sau
    pc1, pc2, pc3 = st.columns([1, 2, 1])
    with pc1:
        if current_page > 1:
            if st.button("← Trang trước", key="institute_pub_previous", width="stretch"):
                st.session_state["institute_pub_page"] = current_page - 1
                st.rerun()
    with pc2:
        st.markdown(
            f"<div class='ui-pagination'><div class='page-info'>"
            f"Trang <strong>{current_page}</strong> / <strong>{total_pages}</strong>"
            f"</div></div>",
            unsafe_allow_html=True,
        )
    with pc3:
        if current_page < total_pages:
            if st.button("Trang sau →", key="institute_pub_next", width="stretch"):
                st.session_state["institute_pub_page"] = current_page + 1
                st.rerun()


def _render_hero_banner(lang: str) -> None:
    """Banner chuẩn IOP: cột trái thông tin viện, cột phải trống, chiều cao 20vh."""
    data = _get_institute_data()
    inst_name = data["name"][lang]
    parent_name = data["parent"][lang]
    motto = data["motto"][lang]
    office = data["office"]

    # CSS áp trực tiếp lên mỗi cột, rỗng nội dung
    css = (
        "<style>"
        ".banner-left {"
        "background: linear-gradient(135deg, #0A2540 0%, #0F4C81 50%, #1E3A8A 100%);"
        "color: #FFFFFF;"
        "font-family: 'Segoe UI', 'Roboto', 'Helvetica Neue', Arial, sans-serif;"
        "padding: 24px 28px; border-radius: 16px;"
        "box-shadow: 0 10px 30px -5px rgba(10, 37, 64, 0.4);"
        "border: 1px solid rgba(255,255,255,0.15);"
        "margin-bottom: 16px; margin-right: 0;"
        "min-height: 20vh;"
        "display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center;"
        "}"
        ".banner-right-wrapper {"
        "background: linear-gradient(135deg, #0A2540 0%, #0F4C81 50%, #1E3A8A 100%);"
        "color: #FFFFFF;"
        "font-family: 'Segoe UI', 'Roboto', 'Helvetica Neue', Arial, sans-serif;"
        "padding: 8px; border-radius: 16px;"
        "box-shadow: 0 10px 30px -5px rgba(10, 37, 64, 0.4);"
        "border: 3px solid #FB7185;"
        "margin-bottom: 16px; margin-left: 0;"
        "min-height: 20vh;"
        "display: flex; flex-direction: column; gap: 4px;"
        "}"
        ".banner-right-row {"
        "flex: 1;"
        "border: 1px solid rgba(255,255,255,0.2);"
        "border-radius: 8px;"
        "padding: 6px 10px;"
        "display: flex; align-items: center; justify-content: center;"
        "font-size: 13px; color: #FFFFFF;"
        "text-align: center;"
        "}"
        ".banner-right-row:nth-child(1) { border-color: #67E8F9; }"
        ".banner-right-row:nth-child(2) { border-color: #34D399; }"
        ".banner-right-row:nth-child(3) { border-color: #FBBF24; }"
        ".banner-right-row:nth-child(4) { border-color: #FB7185; }"
        ".banner-right-row .row-label {"
        "font-weight: 600; opacity: 0.9;"
        "}"
        ".banner-right-row-1 {"
        "flex: 1;"
        "display: flex; align-items: center; gap: 6px;"
        "padding: 6px 10px;"
        "border: 1px solid rgba(255,255,255,0.2);"
        "border-radius: 8px;"
        "}"
        ".banner-right-row-1 .col-left {"
        "flex: 1;"
        "font-size: 13px; color: #FFFFFF; font-weight: 600; opacity: 0.9;"
        "}"
        ".banner-right-row-1 .lang-box {"
        "width: 44px; height: 28px;"
        "border-radius: 6px;"
        "flex-shrink: 0;"
        "display: flex; align-items: center; justify-content: center;"
        "font-size: 12px; font-weight: 700; color: #FFFFFF;"
        "}"
        ".banner-right-row-1 .lang-vie { background: #3B82F6; }"
        ".banner-right-row-1 .lang-eng { background: #10B981; }"
        ".banner-right-row-1 .lang-box:hover { opacity: 0.9; cursor: pointer; }"
        ".banner-right-row-1 .lang-box.active {"
        "background: #FFFFFF !important; color: #000000 !important;"
        "font-weight: 800 !important;"
        "}"
        ".banner-right-row-1 .lang-box.inactive {"
        "opacity: 0.5; filter: grayscale(0.3);"
        "}"
        ".banner-left .parent-name {"
        "font-size: 14px; font-weight: 700; color: #67E8F9;"
        "margin-bottom: 8px; letter-spacing: 1px; text-transform: uppercase; opacity: 0.9;"
        "}"
        ".banner-left .inst-name {"
        "font-size: 52px; font-weight: 900; color: #FFFFFF;"
        "margin: 0 0 14px 0; letter-spacing: -1px; line-height: 1.1;"
        "text-shadow: 0 4px 20px rgba(0,0,0,0.35);"
        "}"
        ".banner-left .motto {"
        "color: #CBD5E1; font-size: 16px; font-style: italic;"
        "max-width: 560px; margin: 0 auto 20px auto; line-height: 1.5; opacity: 0.9;"
        "}"
        ".banner-left .chips {"
        "display: flex; justify-content: center; gap: 8px;"
        "flex-wrap: wrap; margin-top: 4px;"
        "}"
        ".banner-left .chip {"
        "background: rgba(255,255,255,0.1); border: 1px solid rgba(255,255,255,0.2);"
        "padding: 6px 14px; border-radius: 20px; font-size: 12.5px;"
        "color: #FFFFFF; font-weight: 500; white-space: nowrap; opacity: 0.9;"
        "}"
        ".banner-left .chip a {"
        "color: #93C5FD; text-decoration: none; font-weight: 600;"
        "}"
        ".banner-right .stForm > div {"
        "background: transparent !important;"
        "border: none !important;"
        "padding: 0 !important;"
        "margin: 0 !important;"
        "}"
        ".banner-right .stForm {"
        "background: transparent !important;"
        "border: none !important;"
        "padding: 0 !important;"
        "margin: 0 !important;"
        "}"
        "</style>"
    )
    st.markdown(css, unsafe_allow_html=True)

    left_col, right_col = st.columns([5, 1], gap="small")

    with left_col:
        left_html = (
            "<div class=\"banner-left\">"
            "<div class=\"parent-name\">" + parent_name + "</div>"
            "<div class=\"inst-name\">" + inst_name + "</div>"
            "<div class=\"motto\">\"" + motto + "\"</div>"
            "<div class=\"chips\">"
            "<span class=\"chip\">📍 " + office["address"] + "</span>"
            "<span class=\"chip\">☎️ " + office["phone"] + "</span>"
            "<span class=\"chip\">✉️ " + office["email"] + "</span>"
            "<span class=\"chip\">🌐 <a href=\"" + office["website"] +
            "\" target=\"_blank\">iop.vast.vn</a></span>"
            "</div>"
            "</div>"
        )
        st.markdown(left_html, unsafe_allow_html=True)

    with right_col:
        # Form đăng nhập với nền xanh gradient giống cột 1
        st.markdown(
            """
            <style>
            .login-form .stForm {
                background: linear-gradient(135deg, #0A2540 0%, #0F4C81 50%, #1E3A8A 100%);
                border-radius: 16px;
                border: 1px solid rgba(255,255,255,0.15);
                min-height: 20vh;
                box-shadow: 0 10px 30px -5px rgba(10, 37, 64, 0.4);
                padding: 24px 20px;
                display: flex;
                flex-direction: column;
                justify-content: center;
            }
            .login-form .stForm > div {
                background: transparent !important;
            }
            .login-form .stTextInput > div > div > input {
                background: rgba(255,255,255,0.12) !important;
                color: #FFFFFF !important;
                border: 1px solid rgba(255,255,255,0.3) !important;
                border-radius: 6px !important;
            }
            .login-form .stTextInput > div > div > input::placeholder {
                color: #CBD5E1 !important;
            }
            .login-form .stFormSubmitButton > button {
                width: 100%;
                background: #2563EB !important;
                border-color: #2563EB !important;
                color: #FFFFFF !important;
                font-weight: 700 !important;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )
        
        st.markdown('<div class="login-form">', unsafe_allow_html=True)
        with st.form("banner_login_form", clear_on_submit=False):
            u = st.text_input(
                "Tên đăng nhập",
                key="banner_login_u",
                label_visibility="collapsed",
                placeholder="Tên đăng nhập",
            )
            p = st.text_input(
                "Mật khẩu",
                type="password",
                key="banner_login_p",
                label_visibility="collapsed",
                placeholder="Mật khẩu",
            )
            submitted = st.form_submit_button(
                "🔐 Đăng nhập",
                type="primary",
                use_container_width=True,
            )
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
        st.markdown('</div>', unsafe_allow_html=True)


def _render_overview_tab(lang: str, profile_info: dict, publications: list) -> None:
    """Tab 1: Tổng quan Viện (Lãnh đạo, Thống kê, Nhóm nghiên cứu & PTN, Bảng tin)."""
    data = _get_institute_data()
    stats = data["stats"]
    prev_year_pubs = stats["prev_year_publications"]

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Tổng cán bộ" if lang == "vie" else "Total Staff", stats["total_staff"])
    with col2:
        st.metric("GS / PGS / TS" if lang == "vie" else "Prof. / PhDs", stats["professors_assocs"] + stats["phds"])
    with col3:
        st.metric("Công bố năm trước" if lang == "vie" else "Prev. Year Pubs", prev_year_pubs)
    with col4:
        st.metric("Phòng & Trung tâm" if lang == "vie" else "Centers & Depts", len(data["centers_and_departments"]))

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    st.markdown(f"### {'Ban Lãnh đạo Viện' if lang == 'vie' else 'Board of Directors'}")
    lead_cols = st.columns(len(data["leadership"]))
    for idx, leader in enumerate(data["leadership"]):
        with lead_cols[idx]:
            with st.container(border=True):
                st.markdown(f"**{leader['name']}**")
                st.caption(leader["title"][lang])
                matched_pk = None
                for pk, pval in profile_info.items():
                    if _fold(leader['name']) in _fold(pval["name"]):
                        matched_pk = pk
                        break
                if matched_pk:
                    if st.button("Xem hồ sơ" if lang == "vie" else "View Profile", key=f"lead_btn_{idx}"):
                        st.session_state["viewing_profile"] = matched_pk
                        st.session_state["view_mode"] = "public_profile"
                        st.rerun()

    st.markdown(f"### {'Nhóm nghiên cứu mạnh & PTN trọng điểm' if lang == 'vie' else 'Key Labs & Research Groups'}")
    for group in data["strong_research_groups"]:
        with st.container(border=True):
            st.markdown(f"#### {group['name'][lang]}")
            st.markdown(f"**{'Trưởng nhóm' if lang == 'vie' else 'Lead'}:** {group['lead']}")
            st.markdown(f"**{'Định hướng' if lang == 'vie' else 'Focus'}:** {group['focus'][lang]}")

    st.markdown(f"### {'Bảng tin hoạt động khoa học' if lang == 'vie' else 'Activity News Feed'}")
    for act in data["activities"][:5]:
        with st.container(border=True):
            cols = st.columns([1, 4])
            with cols[0]:
                st.markdown(f"**🗓️ {act['date']}**")
                st.caption(act['category'])
            with cols[1]:
                st.markdown(f"**{act['title'][lang]}**")
                st.write(act['desc'][lang])


def _render_center_tab(center_info: dict, lang: str, profile_info: dict, publications: list) -> None:
    """Tab phòng/trung tâm trực thuộc: Mô tả, Trưởng đơn vị, Danh sách cán bộ, Thống kê sản phẩm."""
    c_name = center_info["name"][lang]
    c_desc = center_info["desc"][lang]
    c_head = center_info["head"]

    st.markdown(f"## {c_name}")
    st.write(c_desc)
    st.markdown(f"**{'Trưởng đơn vị' if lang == 'vie' else 'Head of Department'}:** {c_head}")

    st.divider()

    st.markdown(f"### {'Cán bộ thuộc đơn vị' if lang == 'vie' else 'Unit Personnel'}")
    unit_members = []
    for pk, pval in profile_info.items():
        dv = pval.get("don_vi", "")
        if _fold(c_name) in _fold(dv) or _fold(center_info["id"]) in _fold(dv):
            unit_members.append((pk, pval))

    if not unit_members:
        st.info("Đang cập nhật danh sách cán bộ thuộc đơn vị." if lang == "vie" else "Personnel list updating.")
    else:
        mem_cols = st.columns(3)
        for idx, (pk, pval) in enumerate(unit_members):
            with mem_cols[idx % 3]:
                with st.container(border=True):
                    st.markdown(f"**{pval['name']}**")
                    if st.button("Hồ sơ chi tiết" if lang == "vie" else "View Profile", key=f"unit_mem_{center_info['id']}_{pk}"):
                        st.session_state["viewing_profile"] = pk
                        st.session_state["view_mode"] = "public_profile"
                        st.rerun()

    st.divider()

    st.markdown(f"### {'Thống kê sản phẩm khoa học' if lang == 'vie' else 'Scientific Products Statistics'}")
    unit_pubs = []
    for pub in publications:
        has_unit_author = any(
            _fold(c_name) in _fold(profile_info.get(p.get("key", ""), {}).get("don_vi", ""))
            for p in pub.get("profiles", [])
        )
        if has_unit_author:
            unit_pubs.append(pub)

    st.metric("Tổng số công bố của đơn vị" if lang == "vie" else "Unit Publications", len(unit_pubs))
    if unit_pubs:
        for idx, pub in enumerate(unit_pubs[:5], 1):
            with st.container(border=True):
                st.markdown(f"**{idx}. {pub['title']}**")
                st.caption(f"{pub.get('source_title', '')} ({pub.get('year', '')})")


def _render_publications_tab(publications: list, profile_info: dict) -> None:
    """Tab cuối: Công bố khoa học chung của Viện."""
    st.markdown("## Công bố khoa học toàn viện")
    st.caption("Danh mục tổng hợp các công trình công bố từ toàn thể cán bộ nghiên cứu trong Viện.")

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
    with metric_col:
        st.metric("Công trình", len(publications))
    with author_metric_col:
        st.metric("Cán bộ có công trình", len(profile_lookup))
    with year_metric_col:
        st.metric("Năm mới nhất", latest_year)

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
        [
            "Mới nhất trước",
            "Cũ nhất trước",
            "Tên công trình A–Z",
            "Tên tác giả A–Z",
            "Đơn vị công tác A–Z",
        ],
        key="institute_pub_sort",
        on_change=_reset_publication_page,
    )

    filtered = filter_publications(
        publications,
        query=st.session_state.get("institute_pub_search", ""),
        year=st.session_state.get("institute_pub_year", "Tất cả"),
        author=st.session_state.get("institute_pub_author", "Tất cả"),
        sort_mode=st.session_state.get("institute_pub_sort", "Mới nhất trước"),
        profile_info=profile_info,
    )
    st.caption(f"Tìm thấy **{len(filtered)}** công trình phù hợp.")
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
        _render_publication_item(publication, index, profile_info)

    pc1, pc2, pc3 = st.columns([1, 2, 1])
    with pc1:
        if current_page > 1:
            if st.button("← Trang trước", key="institute_pub_previous"):
                st.session_state["institute_pub_page"] = current_page - 1
                st.rerun()
    with pc2:
        st.markdown(
            f"<div class='ui-pagination'><div class='page-info'>"
            f"Trang <strong>{current_page}</strong> / <strong>{total_pages}</strong>"
            f"</div></div>",
            unsafe_allow_html=True,
        )
    with pc3:
        if current_page < total_pages:
            if st.button("Trang sau →", key="institute_pub_next"):
                st.session_state["institute_pub_page"] = current_page + 1
                st.rerun()


def _render_iop_publications_tab(lang: str, iop_pubs: dict) -> None:
    """Tab hiển thị công báo IOP từ iop.vast.vn (đã crawl qua fetch_iop_congbo.py)."""

    if not iop_pubs:
        st.info("Chưa có dữ liệu công báo IOP. Vui lòng chạy `python fetch_iop_congbo.py` để tải dữ liệu từ iop.vast.vn.")
        return

    st.markdown("## 📚 Công báo khoa học Viện Vật lý (từ iop.vast.vn)")
    st.caption("Dữ liệu được crawl trực tiếp từ trang công bố khoa học của Viện Vật lý.")

    # Chọn năm
    years = sorted(iop_pubs.keys(), reverse=True)
    selected_year = st.selectbox(
        "Chọn năm công báo",
        years,
        index=0,
        key="iop_pub_year",
    )

    pubs = iop_pubs.get(selected_year, [])
    st.caption(f"Tìm thấy **{len(pubs)}** công báo năm {selected_year}")

    if not pubs:
        return

    # Hiển thị dưới dạng bảng đơn giản
    for pub in pubs:
        with st.container(border=True):
            col1, col2 = st.columns([6, 1])
            with col1:
                st.markdown(f"**{pub.get('Tên công trình', 'Không tên')}**")
                st.caption(f"Tác giả: {pub.get('Tác giả', '')}")
                st.caption(f"Tạp chí: {pub.get('Tạp chí', '')} | Năm: {pub.get('Năm', '')} | Loại: {pub.get('Loại', '')}")
            with col2:
                st.markdown(f"### {pub.get('STT', '')}")

    st.markdown("---")
    st.caption("Dữ liệu được crawl từ https://iop.vast.vn/congbo.php. Chạy `python fetch_iop_congbo.py` để cập nhật dữ liệu mới nhất.")


def render_institute_home(ctx: UserContext):
    """Trang chủ Viện Vật lý với Banner chuẩn IOP ở trên cùng và hệ thống Tabbed ở dưới."""
    # Inject CSS giao diện (idempotent - chạy mỗi render)
    _inject_home_css()

    # Đồng bộ ngôn ngữ từ query params (do nút VIE/ENG đặt)
    qp_lang = st.query_params.get("lang")
    if isinstance(qp_lang, list):
        qp_lang = qp_lang[0] if qp_lang else None
    if qp_lang in ("vie", "eng"):
        st.session_state["lang"] = qp_lang
    if "lang" not in st.session_state:
        st.session_state["lang"] = "vie"

    lang = st.session_state["lang"]

    # 1. Banner ở vị trí trên cùng, căn giữa ấn tượng chuẩn IOP
    _render_hero_banner(lang)

    # 2. Load du lieu
    publications, profile_info = _load_publications()

    # Load IOP publications from congbo_iop.json
    import json
    congbo_path = os.path.join(os.path.dirname(__file__), "..", "congbo_iop.json")
    congbo_path = os.path.abspath(congbo_path)
    iop_pubs = {}
    if os.path.exists(congbo_path):
        with open(congbo_path, "r", encoding="utf-8") as f:
            iop_pubs = json.load(f)

    data = _get_institute_data()
    centers = data["centers_and_departments"]
    overview_tab_title = "🏛️ Tổng quan Viện" if lang == "vie" else "Overview"
    center_tab_titles = [f"🏢 {c['name'][lang]}" for c in centers]
    pub_tab_title = "📚 Công bố khoa học" if lang == "vie" else "Publications"
    iop_tab_title = "📄 Công báo IOP" if lang == "vie" else "IOP Publications"

    # 3. Các tab con nằm ở dưới banner
    tabs = st.tabs([overview_tab_title] + center_tab_titles + [pub_tab_title, iop_tab_title])

    with tabs[0]:
        _render_overview_tab(lang, profile_info, publications)

    for idx, center in enumerate(centers):
        with tabs[idx + 1]:
            _render_center_tab(center, lang, profile_info, publications)

    with tabs[-2]:
        _render_publications_tab(publications, profile_info)

    with tabs[-1]:
        _render_iop_publications_tab(lang, iop_pubs)