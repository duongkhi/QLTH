# sync_iop_to_publications_index.py
# Script đồng bộ dữ liệu công báo IOP từ congbo_iop.json vào publications_index (Supabase)
# Mục đích: gộp hết công báo IOP vào key duy nhất publications_index,
# hỗ trợ tra cứu, thống kê và liên kết với user profile qua internal_authors / units.

import json
import os
import sys
from typing import Any, Dict, List, Optional

# Thêm thư mục gốc vào path để import storage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from storage import load_json_from_db, save_json_to_db

PUBLICATIONS_INDEX_KEY = "publications_index"
IOP_JSON_FILE = "congbo_iop.json"
IOP_PUBLICATIONS_KEY = "iop_publications"


def _norm(s: str) -> str:
    """Chuẩn hóa chuỗi: bỏ dấu, viết thường, xóa khoảng trắng thừa."""
    if not s:
        return ""
    import unicodedata
    s = unicodedata.normalize("NFD", str(s))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D").strip().lower()


def _compute_pub_key(pub: Dict[str, Any]) -> Optional[str]:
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


def _convert_iop_pub_to_index(record: Dict[str, Any], year_key: str) -> Optional[Dict[str, Any]]:
    """Chuyển đổi 1 bản ghi IOP sang cấu trúc publications_index."""
    ten_cong_trinh = str(record.get("Tên công trình", "") or record.get("title", "")).strip()
    if not ten_cong_trinh:
        return None

    tac_gia = str(record.get("Tác giả", "") or record.get("authors", "")).strip()
    tap_chi = str(record.get("Tạp chí", "") or record.get("source_title", "")).strip()
    nam = str(record.get("Năm", "") or record.get("year", "") or year_key).strip()
    doi = str(record.get("doi", "") or record.get("DOI", "")).strip()
    loai = str(record.get("Loại", "") or record.get("document_type", "")).strip()
    issn = str(record.get("ISSN", "") or record.get("issn", "")).strip()

    pub_key = _compute_pub_key({
        "doi": doi,
        "title": ten_cong_trinh,
        "year": nam,
    })
    if not pub_key:
        return None

    return {
        "title": ten_cong_trinh,
        "authors": tac_gia,
        "source_title": tap_chi,
        "year": nam,
        "doi": doi,
        "issn": issn,
        "index_type": loai,
        "quartile": loai,
        "document_type": loai,
        "first_author": False,
        "corresponding_author": False,
        "internal_authors": [],
        "units": [],
        "source": "iop_crawl",
    }


def sync_iop_to_publications_index(json_file: str = IOP_JSON_FILE) -> Dict[str, int]:
    """
    Đọc file congbo_iop.json và đồng bộ hết vào publications_index trên Supabase.
    Trả về thống kê: {"total": N, "added": M, "skipped": K}.
    """
    if not os.path.exists(json_file):
        print(f"[Lỗi] Không tìm thấy file {json_file}")
        return {"total": 0, "added": 0, "skipped": 0}

    with open(json_file, "r", encoding="utf-8") as f:
        all_data = json.load(f)

    index = load_json_from_db(PUBLICATIONS_INDEX_KEY) or {}

    total = 0
    added = 0
    skipped = 0

    for year_key, records in all_data.items():
        if not isinstance(records, list):
            continue
        for record in records:
            if not isinstance(record, dict):
                continue
            total += 1

            converted = _convert_iop_pub_to_index(record, year_key)
            if not converted:
                skipped += 1
                continue

            pub_key = _compute_pub_key(converted)
            if not pub_key:
                skipped += 1
                continue

            if pub_key in index:
                # Đã tồn tại: giữ nguyên, không ghi đè (tránh mất internal_authors/units)
                skipped += 1
                continue

            index[pub_key] = converted
            added += 1

    save_json_to_db(PUBLICATIONS_INDEX_KEY, index)

    print(f"\n=== KẾT QUẢ ĐỒNG BỘ IOP ===")
    print(f"Tổng số bản ghi IOP: {total}")
    print(f"Đã thêm mới: {added}")
    print(f"Bỏ qua (trùng/lỗi): {skipped}")
    print(f"Tổng entries trong publications_index: {len(index)}")

    return {"total": total, "added": added, "skipped": skipped}


def delete_iop_publications_key() -> bool:
    """Xóa key iop_publications khỏi Supabase (sau khi đã sync xong vào publications_index)."""
    try:
        from storage import delete_key_from_db
        delete_key_from_db(IOP_PUBLICATIONS_KEY)
        print(f"[Đã xóa] Key '{IOP_PUBLICATIONS_KEY}' khỏi Supabase")
        return True
    except Exception as e:
        print(f"[Lỗi xóa key {IOP_PUBLICATIONS_KEY}]: {e}")
        return False


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Đồng bộ công báo IOP vào publications_index")
    parser.add_argument("--file", default=IOP_JSON_FILE, help="File JSON chứa dữ liệu IOP (mặc định: congbo_iop.json)")
    parser.add_argument("--delete-iop-key", action="store_true",
                        help="Xóa key iop_publications khỏi Supabase sau khi sync xong")
    args = parser.parse_args()

    stats = sync_iop_to_publications_index(args.file)

    if args.delete_iop_key and stats["added"] > 0:
        confirm = input(f"\nBạn có chắc muốn xóa key '{IOP_PUBLICATIONS_KEY}' khỏi Supabase? (yes/no): ")
        if confirm.lower() == "yes":
            delete_iop_publications_key()
        else:
            print(f"[Đã hủy] Không xóa key '{IOP_PUBLICATIONS_KEY}'")
