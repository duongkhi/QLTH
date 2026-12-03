"""
Script migration: them truong da_truy_linh vao moi muc trong lich_su_bien_dong_luong
trong key salary_profiles tren Supabase.

Tam thoi coi tat ca bien dynamic hien co da truy linh (da_truy_linh = true).

Chay local:
    uv run python migrate_da_truy_linh.py --yes
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from storage import load_json_from_db, save_json_to_db

SALARY_KEY = "salary_profiles"


def migrate(confirm: bool = False):
    data = load_json_from_db(SALARY_KEY) or {}
    if not isinstance(data, dict):
        print("Du lieu salary_profiles khong dung dinh dang dict.")
        return

    total_profiles = 0
    total_variations = 0
    total_updated = 0

    for uid, rec in data.items():
        if not isinstance(rec, dict):
            continue
        total_profiles += 1
        lich_su = rec.get("lich_su_bien_dong_luong", [])
        if not isinstance(lich_su, list):
            continue
        changed = False
        for item in lich_su:
            if not isinstance(item, dict):
                continue
            total_variations += 1
            if "da_truy_linh" not in item:
                item["da_truy_linh"] = True
                changed = True
                total_updated += 1
        if changed:
            rec["lich_su_bien_dong_luong"] = lich_su
            rec["cap_nhat_luc"] = rec.get("cap_nhat_luc") or ""
            # cap_nhat_luc se duoc cap nhat boi form neu can, o day chi danh dau da doi

    print(f"Tong so profile: {total_profiles}")
    print(f"Tong so muc bien dong: {total_variations}")
    print(f"Tong so muc duoc them da_truy_linh: {total_updated}")

    if not total_updated:
        print("Khong co muc can cap nhat.")
        return

    if not confirm:
        ans = input("\nLuu thay doi vao Supabase? (yes/no): ").strip().lower()
        if ans != "yes":
            print("Da huy.")
            return

    ok = save_json_to_db(SALARY_KEY, data)
    if ok:
        print("\nDa luu thanh cong vao Supabase.")
    else:
        print("\nLuu that bai.")


if __name__ == "__main__":
    confirm = "--yes" in sys.argv
    migrate(confirm=confirm)
