# Hàm tiện ích dùng cho các tab Quản trị Lương
# Tách từ ui/salary_management.py để phân cấp nhỏ, dễ quản lý

import streamlit as st
import json
import io
import base64
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import pandas as pd

from storage import load_json_from_db, save_json_to_db, load_user_profile, save_user_profile
from ai_client import generate_gemini_text_real, get_client
from docx_utils import extract_text_from_pdf_bytes, fix_tcvn3_text, extract_text_from_docx
from user_service import get_salary_profiles, load_auth_config, save_auth_config
from skill_manager import run_skill, ensure_tao_bang_luong_thang_m20_skill
from security import _strip_diacritics
from config import DON_VI_CONG_TAC_VIEN, DON_VI_CONG_TAC_TONG, DON_VI_PHONG_DANH_SACH

SALARY_KEY = "salary_profiles"
SALARY_OUTPUT_KEY = "salary_output"


def _load_salary_data() -> dict:
    return load_json_from_db(SALARY_KEY) or {}


def _save_salary_data(data: dict) -> bool:
    ok = save_json_to_db(SALARY_KEY, data)
    if ok:
        load_json_from_db.clear()
    return ok


def _load_salary_outputs() -> list:
    return load_json_from_db(SALARY_OUTPUT_KEY) or []


def _save_salary_outputs(outputs: list) -> bool:
    return save_json_to_db(SALARY_OUTPUT_KEY, outputs)


def _read_pdf_first_page(file_bytes: bytes) -> str:
    try:
        import pymupdf
        with pymupdf.open(stream=file_bytes, filetype="pdf") as doc:
            if doc.page_count == 0:
                return ""
            page = doc[0]
            text = page.get_text("text")
            if not text or len(text.strip()) < 10:
                rawdict = page.get_text("rawdict")
                lines = []
                for block in rawdict.get("blocks", []):
                    for line in block.get("lines", []):
                        chars = [ch.get("c", "") for span in line.get("spans", []) for ch in span.get("chars", [])]
                        lines.append("".join(chars))
                text = "\n".join(lines)
            return fix_tcvn3_text(text or "")
    except Exception:
        return ""


def _extract_qd_luong(text: str) -> dict:
    if not text or not text.strip():
        return {}
    prompt = (
        "Ban la tro ly trich xuat thong tin tu van ban quyet dinh luong/can bo.\n"
        "Hay doc van ban sau va trich xuat cac thong tin (neu co):\n"
        "1. Ngay quyet dinh (dd/mm/yyyy)\n2. So quyet dinh\n3. Ma ngach\n4. Bac luong\n"
        "5. He so luong\n6. Luong co ban (so)\n7. Phu cap (neu co, so)\n8. Ghi chu ngan ve noi dung quyet dinh\n\n"
        "Tra ve CHI duy mot doi tuong JSON thuan khiet, khong markdown:\n"
        '{"ngay": "...", "so_quyet_dinh": "...", "ma_ngach": "...", '
        '"bac_luong": "...", "he_so_luong": "...", "luong_co_ban": "...", '
        '"phu_cap": "...", "ghi_chu": "..."}\n'
        "Neu truong nao khong co, de chuoi rong \"\".\n\nVan ban:\n" + text[:4000]
    )
    try:
        resp = generate_gemini_text_real(prompt)
        if not resp:
            return {}
        resp = resp.strip()
        if resp.startswith("```json"):
            resp = resp[7:]
        if resp.startswith("```"):
            resp = resp[3:]
        if resp.endswith("```"):
            resp = resp[:-3]
        resp = resp.strip()
        data = json.loads(resp)
        if not isinstance(data, dict):
            return {}
        return {
            "ngay": str(data.get("ngay", "") or "").strip(),
            "so_quyet_dinh": str(data.get("so_quyet_dinh", "") or "").strip(),
            "ma_ngach": str(data.get("ma_ngach", "") or "").strip(),
            "bac_luong": str(data.get("bac_luong", "") or "").strip(),
            "he_so_luong": str(data.get("he_so_luong", "") or "").strip(),
            "luong_co_ban": str(data.get("luong_co_ban", "") or "").strip(),
            "phu_cap": str(data.get("phu_cap", "") or "").strip(),
            "ghi_chu": str(data.get("ghi_chu", "") or "").strip(),
        }
    except Exception:
        return {}


def _loc_lich_su_tu_nam_truoc(lich_su: list) -> list:
    if not lich_su:
        return []
    now = datetime.now()
    nam_truoc = now.year - 1
    tu_ngay = datetime(nam_truoc, 1, 1)
    ket_qua = []
    for item in lich_su:
        try:
            d = datetime.strptime(item.get("ngay", ""), "%d/%m/%Y")
            if d >= tu_ngay:
                ket_qua.append(item)
        except Exception:
            ket_qua.append(item)
    return ket_qua


def _get_latest_change(rec: dict) -> dict:
    lich_su = rec.get("lich_su_bien_dong_luong", [])
    if not lich_su:
        return {}
    def _key(b):
        try:
            return (int(b.get("nam", 0)), int(b.get("thang", 0)))
        except Exception:
            return (0, 0)
    return max(lich_su, key=_key)


def _find_users_by_name(q: str, users_with_salary: dict) -> list:
    """Tra ve danh sach (uid, rec) chua tu khoa tim kiem (bo dau, hoa/thuong)."""
    if not q or not q.strip():
        return []
    q_norm = _strip_diacritics(q.strip().lower()).replace(" ", "")
    matched = []
    for uid, rec in users_with_salary.items():
        ten = rec.get("ho_va_ten", "")
        dv = rec.get("don_vi_cong_tac_phong", "") or rec.get("don_vi_cong_tac", "")
        ten_norm = _strip_diacritics(ten.lower()).replace(" ", "")
        dv_norm = _strip_diacritics(str(dv).lower()).replace(" ", "")
        if q_norm in ten_norm or q_norm in dv_norm:
            matched.append((uid, rec))
    return matched


def _load_smtp_config() -> dict:
    cfg = load_json_from_db("smtp_config") or {}
    if not isinstance(cfg, dict):
        cfg = {}
    return cfg


def _save_smtp_config(cfg: dict) -> bool:
    return save_json_to_db("smtp_config", cfg)


def _send_salary_email(to_email: str, subject: str, body: str) -> bool:
    cfg = _load_smtp_config()
    smtp_server = cfg.get("smtp_server", "")
    try:
        smtp_port = int(cfg.get("smtp_port", 587) or 587)
    except Exception:
        smtp_port = 587
    smtp_user = cfg.get("smtp_user", "")
    smtp_password = cfg.get("smtp_password", "")
    smtp_from = cfg.get("smtp_from", smtp_user)
    if not smtp_server:
        try:
            smtp_server = st.secrets.get("SMTP_SERVER", "")
            smtp_port = int(st.secrets.get("SMTP_PORT", 587))
            smtp_user = st.secrets.get("SMTP_USER", "")
            smtp_password = st.secrets.get("SMTP_PASSWORD", "")
            smtp_from = st.secrets.get("SMTP_FROM", smtp_user)
        except Exception:
            pass
    if smtp_server and smtp_user and smtp_password:
        try:
            msg = MIMEMultipart()
            msg["From"] = smtp_from
            msg["To"] = to_email
            msg["Subject"] = subject
            msg.attach(MIMEText(body, "plain", "utf-8"))
            server = smtplib.SMTP(smtp_server, smtp_port, timeout=30)
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
            server.quit()
            print(f"[Email] Da gui den {to_email}: {subject}")
            return True
        except Exception as e:
            print(f"[Email] Loi gui den {to_email}: {e}")
            return False
    else:
        print("=" * 60)
        print(f"[EMAIL PREVIEW] To: {to_email}")
        print(f"[EMAIL PREVIEW] Subject: {subject}")
        print("-" * 60)
        print(body)
        print("=" * 60)
        return True


def _fmt_num(val) -> str:
    if val is None or val == "":
        return "—"
    try:
        return f"{float(val):,.0f}"
    except Exception:
        return str(val)


def _fmt_he_so(val) -> str:
    if val is None or val == "":
        return "—"
    try:
        return f"{float(val):,.2f}"
    except Exception:
        return str(val)


def _build_notice_detail(ho_ten: str, thang: str, nam: str, nguon_luong: str, latest: dict) -> str:
    """Tao noi dung thong bao luong chi tiet theo 3 loai: Bien che / Hop dong / Khac."""
    he_so = latest.get("he_so_luong", "")
    tien_luong = latest.get("tien_luong", "")
    tong_cong = latest.get("tong_cong", "")
    bac_luong = latest.get("bac_luong", "")
    luong_cb = latest.get("luong_cb", "")
    ghi_chu = latest.get("ghi_chu", "")
    ngay_hl = latest.get("ngay_hieu_luc", "")
    qd_so = latest.get("quyet_dinh_so", "")

    he_so_vk = latest.get("he_so_vuot_khung", "")
    hs_dh_vt = latest.get("he_so_doc_hai_theo_vi_tri", "")
    hs_dh_tien = latest.get("he_so_doc_hai_tien", "")
    pc_ld = latest.get("pc_ld", "")
    doc_hai_luong = latest.get("doc_hai_theo_luong", "")
    doc_hai_tien = latest.get("doc_hai_tien", "")
    truy_linh = latest.get("truy_linh", "")
    bhiem = latest.get("bhiem_10_5", "")
    truy_thu = latest.get("truy_thu", "")
    tien_thue = latest.get("tien_tinh_thue", "")
    tien_phu_cap_luong = latest.get("tien_phu_cap_luong", "")
    tien_phu_cap_ctp = latest.get("tien_phu_cap_ctp", "")

    header = f"""THÔNG BÁO LƯƠNG THÁNG {thang}/{nam}

Kính gửi Ông/Bà: {ho_ten},

Tại đây là thông báo chi tiết tiền lương tháng {thang}/{nam} của quý vị.

"""

    # ---------- LOAI BIEN CHE: bang 13 muc giong mau ----------
    if nguon_luong == "Bien che":
        body = header
        body += """| STT | NỘI DUNG | SỐ LIỆU TƯƠNG ỨNG |
|-----|----------|-------------------|
| (1) | Hệ số lương | {hsl} |
| (2) | Hệ số phụ cấp lành đáo | {pcld} |
| (3) | Vượt khung | {vk} |
| (4) | Hệ số vượt khung = (1) × (3) | {hsvk} |
| (5) | Phần trăm lương đơn vị | 100% |
| (6) | Tiền lương = [(1) + (2) + (4)] × (5) × 2.340.000 | {tien_luong} |
| (7) | Hệ số độc hại theo lương | {hsdl} |
| (8) | Độc hại theo lương = [(1)+(4)]×(7)×2.340.000 | {dh_luong} |
| (9) | Hệ số độc hại bảng tiền | {hsdbt} |
| (10)| Độc hại bảng tiền = (9) × 2.340.000 | {dh_tien} |
| (11)| Tự lĩnh | {tl} |
| (12)| Trừ tiền BHXH = [(1) + (2) + (4)] × 2.340.000 × 10,5% | {bh} |
| (13)| Trừ thu | {tt} |
| | **Tổng số tiền được nhận** = [(6)+(8)+(10)+(11)-(12)-(13)] | **{tong}** |

""".format(
            hsl=_fmt_he_so(he_so),
            pcld=_fmt_num(pc_ld),
            vk=_fmt_num(he_so_vk),
            hsvk=_fmt_he_so(he_so_vk),
            tien_luong=_fmt_num(tien_luong),
            hsdl=_fmt_num(hs_dh_vt),
            dh_luong=_fmt_num(doc_hai_luong),
            hsdbt=_fmt_num(hs_dh_tien),
            dh_tien=_fmt_num(doc_hai_tien),
            tl=_fmt_num(truy_linh),
            bh=_fmt_num(bhiem),
            tt=_fmt_num(truy_thu),
            tong=_fmt_num(tong_cong),
        )
    # ---------- LOAI HOP DONG: bang 7 muc giong mau ----------
    elif nguon_luong == "Hop dong":
        body = header
        body += """| STT | NỘI DUNG | SỐ LIỆU TƯƠNG ỨNG |
|-----|----------|-------------------|
| (1) | Hệ số lương | {hsl} |
| (2) | Tiền phụ cấp lương | {tpl} |
| (3) | Tiền phụ cấp CTP | {ctp} |
| (4) | Tiền Lương = (1) × 2.340.000 + (2) | {tien_luong} |
| (5) | Trừ tự lĩnh | {tl} |
| (6) | Trừ tiền BHXH = 10,5% × 2.340.000 × (1) | {bh} |
| (7) | Trừ thu | {tt} |
| | **Tổng số tiền được nhận: (2)+(3)+(4)-(5)-(6)-(7)** | **{tong}** |

""".format(
            hsl=_fmt_he_so(he_so),
            tpl=_fmt_num(tien_phu_cap_luong),
            ctp=_fmt_num(tien_phu_cap_ctp),
            tien_luong=_fmt_num(tien_luong),
            tl=_fmt_num(truy_linh),
            bh=_fmt_num(bhiem),
            tt=_fmt_num(truy_thu),
            tong=_fmt_num(tong_cong),
        )
    # ---------- LOAI KHAC: bang don giản ----------
    else:
        body = header
        body += """| STT | NỘI DUNG | SỐ LIỆU TƯƠNG ỨNG |
|-----|----------|-------------------|
| (1) | Hệ số lương | {hsl} |
| (2) | Tiền lương | {tien_luong} |
| (3) | Phụ cấp | {pc} |
| (4) | Tổng thực lĩnh | {tong} |

""".format(
            hsl=_fmt_he_so(he_so),
            tien_luong=_fmt_num(tien_luong),
            pc=_fmt_num(pc_ld),
            tong=_fmt_num(tong_cong),
        )

    # ---------- Phan duoi bang (Luan ly) ----------
    body += """Lương lý: Theo quy định lương hiện hành của đơn vị.
Thông báo này được hệ thống tạo tự động từ dữ liệu lương tháng {thang}/{nam}.
Vui lòng kiểm tra và liên hệ Phòng Kế toán nếu có thắc mắc.

Trân trọng,
Phòng Kế toán - Viện Vật lý

""".format(thang=thang, nam=nam)

    if ghi_chu:
        body += f"\nGhi chú: {ghi_chu}\n"

    if ngay_hl or qd_so:
        body += f"\nNgày hiệu lực: {ngay_hl or '—'} | Số quyết định: {qd_so or '—'}\n"

    return body


def _build_notice_body(ho_ten: str, thang: str, nam: str, loai: str, latest: dict) -> str:
    he_so = latest.get("he_so_luong", "")
    tien_luong = latest.get("tien_luong", "")
    tong_cong = latest.get("tong_cong", "")
    bac_luong = latest.get("bac_luong", "")
    luong_cb = latest.get("luong_cb", "")
    ghi_chu = latest.get("ghi_chu", "")
    if loai == "Bien che":
        loai_display = "Bien che"
    elif loai == "Hop dong":
        loai_display = "Hop dong"
    else:
        loai_display = "Khac"
    body = f"""Kính gửi {ho_ten},

Day la thong bao luong thang {thang}/{nam} cua ban.

Loai hinh lao dong: {loai_display}
- Bac luong: {bac_luong if bac_luong else '—'}
- He so luong: {he_so if he_so else '—'}
- Luong co ban: {luong_cb if luong_cb else '—'}
- Tien luong: {tien_luong if tien_luong else '—'}
- Tong luong thuc linh: {tong_cong if tong_cong else '—'}

"""
    if ghi_chu:
        body += f"- Ghi chu: {ghi_chu}\n"
    body += """\nTrong trong,\nPhong Ke toan - Vien Vat ly\n"""
    return body


def _render_salary_upload_section(ctx, target_uid: str, key_prefix: str, stage_key: str) -> dict | None:
    """Render khung upload minh chứng cho biến động lương mới."""
    extracted = None

    if st.session_state.get(stage_key) is None:
        upf = st.file_uploader(
            "📎 Tải lên minh chứng quyết định lương (.docx, .pdf)",
            type=["docx", "pdf"],
            key=f"{key_prefix}_uploader",
        )
        if upf:
            st.session_state[f"{key_prefix}_bytes"] = upf.getvalue()
            st.session_state[f"{key_prefix}_name"] = upf.name
            st.session_state[stage_key] = "processing"
            st.rerun()
        return None

    if st.session_state.get(stage_key) == "processing":
        if not get_client():
            st.error("⚠️ Chưa cấu hình GEMINI_API_KEY. Không thể trích xuất từ file.")
            st.session_state[stage_key] = None
            return None
        prog = st.progress(10, text="📄 Đang đọc file...")
        try:
            raw_bytes = st.session_state.get(f"{key_prefix}_bytes")
            filename = st.session_state.get(f"{key_prefix}_name", "minh_chung.docx")
            if filename.lower().endswith(".pdf"):
                raw = extract_text_from_pdf_bytes(raw_bytes)
            else:
                raw = extract_text_from_docx(io.BytesIO(raw_bytes))
            raw = fix_tcvn3_text(raw)[:4000]
            prog.progress(40, text="🤖 AI đang trích xuất thông tin...")
            prompt = (
                "Trích xuất thông tin quyết định lương từ văn bản sau thành JSON "
                "(key viết thường, gạch dưới, tiếng Việt không dấu). Trường nào không có thì để null hoặc bỏ qua.\n"
                "Các trường có thể có: 'ngay' (dd/mm/yyyy), 'so_quyet_dinh', 'ma_ngach', "
                "'he_so_luong', 'luong_co_ban', 'phu_cap', 'tien_luong', 'tong_cong', 'ghi_chu'.\n\n"
                f'Văn bản:\n"""{raw}"""'
            )
            jt = generate_gemini_text_real(prompt)
            if not jt:
                st.error("❌ Không trích xuất được thông tin từ file.")
                st.session_state[stage_key] = None
                return None
            cleaned = jt.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            extracted = json.loads(cleaned)
            prog.progress(100, text="✅ Hoàn tất")
            st.session_state[f"{key_prefix}_extracted"] = extracted
            st.session_state[stage_key] = "review"
            st.rerun()
        except Exception as e:
            prog.empty()
            st.error(f"Lỗi đọc file: {e}")
            st.session_state[stage_key] = None
            return None

    if st.session_state.get(stage_key) == "review":
        extracted = st.session_state.get(f"{key_prefix}_extracted") or {}
        filename = st.session_state.get(f"{key_prefix}_name", "file")
        st.success(f"✅ Trích xuất được **{len(extracted)} trường** từ '{filename}'.")
        with st.expander("👁️ Xem dữ liệu trích xuất từ minh chứng", expanded=True):
            st.json(extracted)
        c_apply, c_cancel = st.columns(2)
        with c_apply:
            if st.button("💾 Áp dụng vào biểu mẫu", key=f"{key_prefix}_apply", type="primary"):
                st.session_state[stage_key] = None
                st.session_state.pop(f"{key_prefix}_bytes", None)
                st.session_state.pop(f"{key_prefix}_name", None)
                st.session_state.pop(f"{key_prefix}_extracted", None)
                return extracted
        with c_cancel:
            if st.button("❌ Hủy", key=f"{key_prefix}_cancel"):
                st.session_state[stage_key] = None
                st.session_state.pop(f"{key_prefix}_bytes", None)
                st.session_state.pop(f"{key_prefix}_name", None)
                st.session_state.pop(f"{key_prefix}_extracted", None)
                st.rerun()
        return None

    return None
