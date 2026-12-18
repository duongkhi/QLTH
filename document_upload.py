# document_upload.py
# Quy trình upload tài liệu: phân biệt CV / bài báo, trích xuất, tra Crossref, chuẩn hóa Gemini, đồng bộ publications_index

import json
import os
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import requests
import streamlit as st

from storage import load_json_from_db, save_json_to_db, get_all_existing_profiles
from profile_service import sync_publications_index, _normalize_one_publication
from ai_client import generate_gemini_text_real, has_gemini_api_key

PUBLICATIONS_INDEX_KEY = "publications_index"

# ---------------------------------------------------------------------------
# BƯỚC 1: PHÂN LOẠI TÀI LIỆU (CV HOẶC BÀI BÁO)
# ---------------------------------------------------------------------------

def classify_document(text: str) -> str:
    """
    Dùng Gemini để phân loại tài liệu là 'CV' hay 'PAPER'.
    Trả về 'CV' hoặc 'PAPER'.
    """
    if not has_gemini_api_key():
        # Fallback: heuristic đơn giản
        text_lower = text.lower()
        cv_keywords = ["curriculum vitae", "cv", "hồ sơ", "education", "expérience", "work experience"]
        paper_keywords = ["abstract", "introduction", "methodology", "conclusion", "journal", "conference"]
        cv_score = sum(1 for k in cv_keywords if k in text_lower)
        paper_score = sum(1 for k in paper_keywords if k in text_lower)
        return "CV" if cv_score >= paper_score else "PAPER"

    prompt = f"""
Hãy phân loại tài liệu sau đây là loại nào: "CV" (hồ sơ cá nhân, vida, resume) hay "PAPER" (bài báo khoa học, nghiên cứu).

Chỉ trả lời duy nhất một từ: CV hoặc PAPER.

Nội dung tài liệu:
{text[:3000]}
"""
    try:
        result = generate_gemini_text_real(prompt)
        result = result.strip().upper()
        if "CV" in result:
            return "CV"
        return "PAPER"
    except Exception:
        return "PAPER"


# ---------------------------------------------------------------------------
# BƯỚC 2: TRÍCH XUẤT DANH SÁCH BÀI BÁO TỪ CV (DÙNG GEMINI)
# ---------------------------------------------------------------------------

def extract_publications_from_cv(text: str) -> List[Dict[str, Any]]:
    """
    Dùng Gemini để trích xuất danh sách bài báo từ nội dung CV.
    Trả về list các dict với các trường: ten_cong_trinh, tac_gia, noi_cong_bo, nam_cong_bo, doi, issn, loai_cong_trinh, phan_loai.
    """
    if not has_gemini_api_key():
        return []

    prompt = f"""
Bạn là một trợ lý nghiên cứu khoa học. Hãy trích xuất TẤT CẢ các bài báo công bố từ nội dung CV sau đây.

Với mỗi bài báo, hãy trích xuất các trường sau (nếu có):
- ten_cong_trinh: tên bài báo
- tac_gia: danh sách tác giả
- noi_cong_bo: tạp chí / hội nghị công bố
- nam_cong_bo: năm công bố
- doi: mã DOI (nếu có)
- issn: ISSN (nếu có)
- loai_cong_trinh: loại công trình (tạp chí, hội nghị, v.v.)
- phan_loai: phân loại chất lượng (Scopus Q1-Q4, ISI/SCI-EE, SCI, Hội nghị, Trong nước, Khác)

Trả về dưới dạng JSON array, mỗi phần tử là một đối tượng bài báo.
Chỉ trả về JSON thuần túy, không kèm markdown code block.

Nội dung CV:
{text[:6000]}
"""
    try:
        result = generate_gemini_text_real(prompt)
        # Làm sạch nếu Gemini bao bọc bằng markdown
        result = result.strip()
        if result.startswith("```json"):
            result = result[7:]
        if result.endswith("```"):
            result = result[:-3]
        result = result.strip()
        parsed = json.loads(result)
        if isinstance(parsed, list):
            return parsed
        return []
    except Exception as e:
        print(f"[Gemini CV extraction error]: {e}")
        return []


# ---------------------------------------------------------------------------
# BƯỚC 3: TRA CROSSREF CHO MỖI BÀI BÁO
# ---------------------------------------------------------------------------

def query_crossref_by_title(title: str) -> Optional[Dict[str, Any]]:
    """
    Tra Crossref API để lấy metadata chi tiết của một bài báo dựa trên tiêu đề.
    Trả về dict chứa metadata hoặc None nếu không tìm được.
    """
    try:
        params = {
            "query.bibliographic": title,
            "rows": 1,
            "select": "DOI,title,author,published,container-title,ISSN,type,URL",
        }
        headers = {"User-Agent": "iop-upload/1.0 (mailto:office@iop.vast.vn)"}
        resp = requests.get("https://api.crossref.org/works", params=params, headers=headers, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("message", {}).get("items", [])
        if items:
            item = items[0]
            return {
                "doi": item.get("DOI", ""),
                "title": item.get("title", [""])[0] if item.get("title") else "",
                "authors": ", ".join(
                    f"{a.get('given','')} {a.get('family','')}".strip()
                    for a in item.get("author", [])
                ),
                "source_title": item.get("container-title", [""])[0] if item.get("container-title") else "",
                "year": str(item.get("published", {}).get("date-parts", [[None]])[0][0] or ""),
                "issn": ", ".join(item.get("ISSN", [])) if item.get("ISSN") else "",
                "document_type": item.get("type", ""),
                "url": item.get("URL", ""),
            }
    except Exception as e:
        print(f"[Crossref error]: {e}")
    return None


# ---------------------------------------------------------------------------
# BƯỚC 4: DÙNG GEMINI ĐỂ CHUẨN HÓA DỮ LIỆU BÀI BÁO
# ---------------------------------------------------------------------------

def normalize_publication_with_gemini(raw_pub: Dict[str, Any]) -> Dict[str, Any]:
    """
    Dùng Gemini để chuẩn hóa dữ liệu thô của một bài báo thành cấu trúc chuẩn.
    Trả về dict với các trường chuẩn.
    """
    if not has_gemini_api_key():
        # Fallback: trả về raw pub đã làm sạch
        return {
            "ten_cong_trinh": raw_pub.get("title", "") or raw_pub.get("Tên công trình", ""),
            "tac_gia": raw_pub.get("authors", "") or raw_pub.get("Tác giả", ""),
            "noi_cong_bo": raw_pub.get("source_title", "") or raw_pub.get("Tạp chí", ""),
            "nam_cong_bo": str(raw_pub.get("year", "") or raw_pub.get("Năm", "")),
            "loai_cong_trinh": raw_pub.get("document_type", "") or raw_pub.get("Loại", ""),
            "doi": raw_pub.get("doi", "") or raw_pub.get("DOI", ""),
            "issn": raw_pub.get("issn", "") or raw_pub.get("ISSN", ""),
            "phan_loai": raw_pub.get("phan_loai", "") or raw_pub.get("Phân loại", ""),
            "vai_tro": "",
            "tac_gia_chinh": False,
            "tac_gia_lien_he": False,
            "dong_tac_gia": True,
        }

    prompt = f"""
Bạn là một trợ lý nghiên cứu khoa học. Hãy chuẩn hóa dữ liệu bài báo sau đây thành cấu trúc JSON chuẩn.

Dữ liệu thô:
{json.dumps(raw_pub, ensure_ascii=False, indent=2)}

Hãy trích xuất và chuẩn hóa các trường sau (trả về JSON thuần túy, không kèm markdown):
- ten_cong_trinh: tên bài báo
- tac_gia: danh sách tác giả
- noi_cong_bo: tạp chí / hội nghị công bố
- nam_cong_bo: năm công bố (chỉ số)
- doi: mã DOI (nếu có)
- issn: ISSN (nếu có)
- loai_cong_trinh: loại công trình (tạp chí, hội nghị, v.v.)
- phan_loai: phân loại chất lượng (Scopus Q1-Q4, ISI/SCI-EE, SCI, Hội nghị quốc tế, Hội nghị trong nước, Tạp chí quốc tế, Tạp chí trong nước, Khác)
- vai_tro: vai trò của tác giả trong bài (tác giả đầu, tác giả liên hệ, đồng tác giả)
- tac_gia_chinh: true/false (là tác giả đầu tiên không)
- tac_gia_lien_he: true/false (là tác giả liên hệ)
- dong_tac_gia: true/false (là đồng tác giả)

Chỉ trả về JSON thuần túy, không giải thích thêm.
"""
    try:
        result = generate_gemini_text_real(prompt)
        result = result.strip()
        if result.startswith("```json"):
            result = result[7:]
        if result.endswith("```"):
            result = result[:-3]
        result = result.strip()
        parsed = json.loads(result)
        if isinstance(parsed, dict):
            return parsed
    except Exception as e:
        print(f"[Gemini normalize error]: {e}")
    return {}


# ---------------------------------------------------------------------------
# BƯỚC 5: ĐỒNG BỘ VÀO publications_index
# ---------------------------------------------------------------------------

def sync_normalized_publication_to_index(normalized_pub: Dict[str, Any], profile_key: Optional[str] = None) -> bool:
    """
    Đồng bộ một bài báo đã chuẩn hóa vào publications_index trên Supabase.
    """
    if not normalized_pub.get("ten_cong_trinh"):
        return False

    pub_key = _compute_pub_key({
        "doi": normalized_pub.get("doi", ""),
        "title": normalized_pub.get("ten_cong_trinh", ""),
        "year": normalized_pub.get("nam_cong_bo", ""),
    })
    if not pub_key:
        return False

    # Đọc index hiện tại
    index = load_json_from_db(PUBLICATIONS_INDEX_KEY) or {}

    entry = {
        "title": normalized_pub.get("ten_cong_trinh", ""),
        "authors": normalized_pub.get("tac_gia", ""),
        "source_title": normalized_pub.get("noi_cong_bo", ""),
        "year": str(normalized_pub.get("nam_cong_bo", "")),
        "doi": normalized_pub.get("doi", ""),
        "issn": normalized_pub.get("issn", ""),
        "index_type": normalized_pub.get("phan_loai", ""),
        "quartile": normalized_pub.get("phan_loai", ""),
        "document_type": normalized_pub.get("loai_cong_trinh", ""),
        "first_author": bool(normalized_pub.get("tac_gia_chinh", False)),
        "corresponding_author": bool(normalized_pub.get("tac_gia_lien_he", False)),
        "internal_authors": [profile_key] if profile_key else [],
        "units": [],
    }

    if pub_key in index:
        existing = index[pub_key]
        # Cập nhật nếu mới đầy đủ hơn
        for field in ("title", "authors", "source_title", "doi", "issn",
                      "index_type", "quartile", "document_type",
                      "first_author", "corresponding_author"):
            if not existing.get(field) and normalized_pub.get(field):
                existing[field] = str(normalized_pub.get(field, "")).strip()
        if not existing.get("year") and normalized_pub.get("nam_cong_bo"):
            existing["year"] = str(normalized_pub.get("nam_cong_bo", "")).strip()
        # Nối profile_key nếu chưa có
        auth_list = existing.get("internal_authors", [])
        if profile_key and profile_key not in auth_list:
            auth_list.append(profile_key)
            existing["internal_authors"] = auth_list
        index[pub_key] = existing
    else:
        index[pub_key] = entry

    save_json_to_db(PUBLICATIONS_INDEX_KEY, index)
    return True


def _compute_pub_key(pub: Dict[str, Any]) -> str:
    """Tính khóa định danh duy nhất cho một bài báo."""
    doi = str(pub.get("doi", "")).strip()
    if doi:
        return f"doi:{_norm(doi)}"
    title = _norm(pub.get("title", ""))
    year = str(pub.get("year", "")).strip()
    if title and year:
        return f"title:{title}_{year}"
    if title:
        return f"title:{title}"
    return None


def _norm(s: str) -> str:
    if not s:
        return ""
    import unicodedata
    s = unicodedata.normalize("NFD", str(s))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D").strip().lower()


# ---------------------------------------------------------------------------
# BƯỚC 6: HÀM CHÍNH - XỬ LÝ TẢI TÀI LIỆU
# ---------------------------------------------------------------------------

def process_uploaded_document(text: str, filename: str, profile_key: Optional[str] = None) -> Dict[str, Any]:
    """
    Xử lý toàn bộ quy trình upload tài liệu:
    1. Phân loại CV hoặc bài báo
    2. Nếu CV: trích xuất danh sách bài báo
    3. Đối với mỗi bài báo: tra Crossref
    4. Dùng Gemini chuẩn hóa
    5. Đồng bộ vào publications_index

    Trả về dict chứa kết quả xử lý.
    """
    result = {
        "filename": filename,
        "document_type": None,
        "total_publications": 0,
        "successful": 0,
        "failed": 0,
        "details": [],
    }

    # Bước 1: Phân loại
    doc_type = classify_document(text)
    result["document_type"] = doc_type

    publications_to_process = []

    if doc_type == "CV":
        # Bước 2: Trích xuất danh sách bài báo từ CV
        extracted = extract_publications_from_cv(text)
        publications_to_process = extracted
    else:
        # Bài báo đơn lẻ: tạo dict tạm thời
        publications_to_process = [{
            "ten_cong_trinh": text[:200],  # Dùng phần đầu làm tên tạm
            "tac_gia": "",
            "noi_cong_bo": "",
            "nam_cong_bo": "",
            "doi": "",
            "issn": "",
            "loai_cong_trinh": "",
        }]

    result["total_publications"] = len(publications_to_process)

    # Bước 3-5: Xử lý từng bài báo
    for pub in publications_to_process:
        pub_detail = {
            "title": pub.get("ten_cong_trinh", ""),
            "status": "pending",
            "crossref": None,
            "gemini": None,
            "synced": False,
        }

        # Bước 3: Tra Crossref
        crossref_data = query_crossref_by_title(pub.get("ten_cong_trinh", ""))
        pub_detail["crossref"] = crossref_data

        # Gộp dữ liệu: ưu tiên Crossref nếu có, ngược lại giữ nguyên dữ liệu gốc
        merged_pub = dict(pub)
        if crossref_data:
            # Crossref ưu tiên, nhưng giữ nguyên các trường CV đã có nếu Crossref thiếu
            for k, v in crossref_data.items():
                if v:  # Chỉ ghi đè nếu Crossref có giá trị
                    merged_pub[k] = v

        # Bước 4: Dùng Gemini chuẩn hóa
        normalized = normalize_publication_with_gemini(merged_pub)
        pub_detail["gemini"] = normalized

        # Bước 5: Đồng bộ vào publications_index
        if normalized.get("ten_cong_trinh"):
            success = sync_normalized_publication_to_index(normalized, profile_key)
            pub_detail["synced"] = success
            if success:
                result["successful"] += 1
            else:
                result["failed"] += 1
        else:
            result["failed"] += 1

        result["details"].append(pub_detail)

    return result


# ---------------------------------------------------------------------------
# HÀM TIỆN ÍCH CHO STREAMLIT UI
# ---------------------------------------------------------------------------

def extract_text_from_uploaded_file(uploaded_file) -> str:
    """
    Trích xuất text từ file upload (PDF, DOCX, TXT).
    """
    import io

    filename = uploaded_file.name.lower()
    content = uploaded_file.read()

    if filename.endswith(".pdf"):
        try:
            import PyPDF2
            reader = PyPDF2.PdfReader(io.BytesIO(content))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
            return text
        except Exception as e:
            return f"[Lỗi đọc PDF: {e}]"
    elif filename.endswith(".docx"):
        try:
            import docx
            doc = docx.Document(io.BytesIO(content))
            text = "\n".join(p.text for p in doc.paragraphs)
            return text
        except Exception as e:
            return f"[Lỗi đọc DOCX: {e}]"
    elif filename.endswith(".txt"):
        try:
            return content.decode("utf-8")
        except Exception:
            return content.decode("latin-1", errors="ignore")
    else:
        return f"[Không hỗ trợ định dạng file: {filename}]"
