# sync_iop_doi.py
import json
import time
import os
import requests

INPUT_FILE = "congbo_iop.json"
OUTPUT_FILE = "congbo_iop_with_doi.json"
SUPABASE_KEY = "iop_publications"

# Crossref API endpoint
CROSSREF_URL = "https://api.crossref.org/works"


def load_existing():
    """Load dữ liệu đã crawl từ IOP."""
    if not os.path.exists(INPUT_FILE):
        print(f"Không tìm thấy {INPUT_FILE}. Vui lòng chạy fetch_iop_congbo.py trước.")
        return {}
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def load_existing_doi():
    """Load file có DOI đã tra (nếu có) để không tra lại."""
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def query_crossref(title: str) -> str | None:
    """Tra DOI từ Crossref dựa trên tên công trình."""
    try:
        params = {
            "query.bibliographic": title,
            "rows": 1,
            "select": "DOI,title,author,published,URL",
        }
        headers = {"User-Agent": "iop-sync/1.0 (mailto:office@iop.vast.vn)"}
        resp = requests.get(CROSSREF_URL, params=params, headers=headers, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("message", {}).get("items", [])
        if items:
            doi = items[0].get("DOI")
            if doi:
                return doi
    except Exception as e:
        print(f"      Lỗi Crossref: {e}")
    return None


def save_to_supabase(all_data: dict):
    """Hàm này đã bị bỏ qua. Key 'iop_publications' đã được xóa khỏi Supabase.
    Dữ liệu IOP hiện được đồng bộ trực tiếp vào 'publications_index' qua sync_iop_to_publications_index.py."""
    print("[Thông báo] Hàm save_to_supabase đã bị vô hiệu hóa. Key 'iop_publications' không còn tồn tại.")
    print("Hãy dùng 'sync_iop_to_publications_index.py' để đồng bộ vào 'publications_index'.")


def main():
    all_data = load_existing()
    if not all_data:
        return

    existing = load_existing_doi()

    total = sum(len(v) for v in all_data.values())
    processed = 0
    found_doi = 0

    print(f"Bắt đầu tra DOI cho {total} bài báo...")

    for year, pubs in all_data.items():
        for pub in pubs:
            stt = pub.get("STT", "?")
            title = pub.get("Tên công trình", "")
            key = f"{year}_{stt}"

            # Nếu đã có DOI thì bỏ qua
            if key in existing and existing[key].get("doi"):
                processed += 1
                if existing[key].get("doi"):
                    found_doi += 1
                # Gộp vào all_data
                all_data[year][pubs.index(pub)]["doi"] = existing[key].get("doi", "")
                continue

            print(f"  [{processed+1}/{total}] {year}#{stt}: {title[:60]}...")
            doi = query_crossref(title)
            if doi:
                print(f"      DOI: {doi}")
                found_doi += 1
            else:
                print(f"      -> Không tìm thấy DOI")
                doi = ""

            pub["doi"] = doi
            all_data[year][pubs.index(pub)]["doi"] = doi
            processed += 1

            # Lưu tiến độ mỗi 10 bài để tránh mất dữ liệu khi lỗi
            if processed % 10 == 0:
                with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
                    json.dump(all_data, f, ensure_ascii=False, indent=2)

            time.sleep(0.1)  # Tránh rate limit Crossref

    # Lưu cuối cùng
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)

    print(f"\nHoàn tất: {processed}/{total} bài đã xử lý, tìm thấy DOI cho {found_doi} bài.")
    print(f"File kết quả: {OUTPUT_FILE}")

    # Đồng bộ lên Supabase
    save_to_supabase(all_data)


if __name__ == "__main__":
    main()
