# Script kiem tra prompt Gemini truoc khi dua vao ung dung
# Dung de xac nhan prompt trich xuat bien dong luong hoat dung dung

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tabs.salary.utils import (
    _extract_text_from_image_bytes,
    extract_text_from_pdf_bytes,
    fix_tcvn3_text,
)
from ai_client import generate_gemini_text_real, has_gemini_api_key
import json


def run_prompt_with_file(file_path):
    """Kiem tra prompt Gemini voi file anh hoac PDF."""
    ext = file_path.lower().rsplit(".", 1)[-1] if "." in file_path else ""

    print("Dang xu ly file:", file_path)
    print("Dinh dang:", ext.upper())
    print("-" * 60)

    # Kiem tra khoa Gemini doc lap voi NVIDIA
    if not has_gemini_api_key():
        print("Chua cau hinh GEMINI_API_KEY!")
        return
    print("Da cau hinh GEMINI_API_KEY")

    # Doc noi dung file
    try:
        with open(file_path, "rb") as f:
            raw_bytes = f.read()
    except Exception as e:
        print("Khong doc duoc file:", e)
        return

    if ext == "pdf":
        raw = extract_text_from_pdf_bytes(raw_bytes)
    elif ext in ("png", "jpg", "jpeg"):
        raw = _extract_text_from_image_bytes(raw_bytes, os.path.basename(file_path))
    else:
        print("Khong ho tro dinh dang:", ext)
        return

    raw = fix_tcvn3_text(raw)[:4000]
    print("\nNoi dung trich xuat (do dai:", len(raw), "ky tu):")
    print(raw[:500])
    if len(raw) > 500:
        print("...")

    # Prompt dung trong ung dung
    prompt = (
        "Day la thong tin bien dong ve luong cua mot nguoi. Hay trich xuat cac thong tin quan trong de co the bo sung vao cac truong sau (ghep danh sach cac truong):\n"
        "- ngay (dd/mm/yyyy): ngay hieu luc cua quyet dinh\n"
        "- so_quyet_dinh: so quyet dinh\n"
        "- ma_ngach: ma ngach (neu co)\n"
        "- he_so_luong: he so luong moi\n"
        "- luong_co_ban: luong co ban moi\n"
        "- phu_cap: phu cap (neu co)\n"
        "- tien_luong: tien luong moi\n"
        "- tong_cong: tong cong moi\n"
        "- ghi_chu: ghi chu bo sung\n"
        "- ly_do_bien_dong: ly do bien dong luong\n"
        "Tra ve CHI duy nhat mot doi tuong JSON thuan khiet, khong duoc ke markdown, khong duoc boc trong ```json ..., khong giai them.\n\n"
        f'Noi dung minh chung:\n"""{raw}"""\n'
    )

    print("\nDang goi Gemini de phan tich...")
    try:
        jt, model_name = generate_gemini_text_real(prompt)
        if not jt:
            print("Khong nhan duoc phan hoi tu Gemini")
            return

        cleaned = jt.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

        result = json.loads(cleaned)

        print("\nKet qua trich xuat tu Gemini:")
        print("-" * 60)
        for key, value in result.items():
            print("  ", key, ":", value)
        print("-" * 60)

    except Exception as e:
        print("Loi goi Gemini hoac parse JSON:", e)
        print("\nPhan hoi tho tu Gemini (neu co):")
        print(jt[:1000] if jt else "Khong co phan hoi")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Cach dung: uv run python test_gemini_prompt.py <duong_dan_file>")
        print("Vi du:   uv run python test_gemini_prompt.py quyet_dinh.jpg")
        sys.exit(1)

    file_path = sys.argv[1]
    if not os.path.exists(file_path):
        print("Khong tim thay file:", file_path)
        sys.exit(1)

    run_prompt_with_file(file_path)
