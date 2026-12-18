import json
import pandas as pd
import requests
import time
import io

years = [2026, 2025, 2024, 2023, 2022, 2021, 2020]
all_data = {}

for y in years:
    url = f"https://iop.vast.vn/congbo.php?l=0&c=0&lang=vn&y={y}"
    try:
        print(f"Đang lấy năm {y}...")
        resp = requests.get(url, verify=False, timeout=30)
        resp.raise_for_status()
        tables = pd.read_html(io.StringIO(resp.text))
        if tables:
            df = tables[0]
            df.columns = [str(c).strip() for c in df.columns]
            all_data[str(y)] = df.to_dict(orient="records")
            print(f"  -> {len(df)} bài báo năm {y}")
        else:
            print(f"  -> Không tìm thấy bảng năm {y}")
    except Exception as e:
        print(f"  -> Lỗi năm {y}: {e}")
    time.sleep(1)

with open("congbo_iop.json", "w", encoding="utf-8") as f:
    json.dump(all_data, f, ensure_ascii=False, indent=2)

print(f"\nĐã lưu congbo_iop.json với {len(all_data)} năm")
for k, v in all_data.items():
    print(f"  {k}: {len(v)} bài")
