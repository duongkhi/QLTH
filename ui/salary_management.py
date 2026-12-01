# ui/salary_management.py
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
from docx_utils import extract_text_from_pdf_bytes, fix_tcvn3_text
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
        "Ban la tro ly trich xuat thong tin tu van ban quyet dinh luong/can bo.\\n"
        "Hay doc van ban sau va trich xuat cac thong tin (neu co):\\n"
        "1. Ngay quyet dinh (dd/mm/yyyy)\\n2. So quyet dinh\\n3. Ma ngach\\n4. Bac luong\\n"
        "5. He so luong\\n6. Luong co ban (so)\\n7. Phu cap (neu co, so)\\n8. Ghi chu ngan ve noi dung quyet dinh\\n\\n"
        "Tra ve CHI duy mot doi tuong JSON thuan khiet, khong markdown:\\n"
        '{"ngay": "...", "so_quyet_dinh": "...", "ma_ngach": "...", '
        '"bac_luong": "...", "he_so_luong": "...", "luong_co_ban": "...", '
        '"phu_cap": "...", "ghi_chu": "..."}\\n'
        "Neu truong nao khong co, de chuoi rong \\\"\\\".\\n\\nVan ban:\\n" + text[:4000]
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
    return max(lich_su, key=lambda b: (b.get("nam", 0), b.get("thang", 0)))


def _find_users_by_name(q: str, users_with_salary: dict) -> list:
    """Tra ve danh sach (uid, rec) chua tu khoa tim kiem (bo dau, hoa/thuong).
    Tim theo ho ten hoac don vi cong tac. Neu khong co tu khoa -> tra ve []."""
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
            import streamlit as st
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
        body += f"- Ghi chu: {ghi_chu}\\n"
    body += """
Trong trong,
Phong Ke toan - Vien Vat ly

"""
    return body


# =====================================================================
# TAB TỔNG HỢP (mới)
# =====================================================================
def _render_salary_upload_section(ctx, target_uid: str, key_prefix: str, stage_key: str) -> dict | None:
    """Render khung upload minh chứng cho biến động lương mới.
    Trả về dict dữ liệu trích xuất nếu đã xác nhận áp dụng, hoặc None."""
    import streamlit as st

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
                from docx_utils import extract_text_from_docx
                raw = extract_text_from_docx(io.BytesIO(raw_bytes))
            raw = fix_tcvn3_text(raw)[:4000]
            prog.progress(40, text="🤖 AI đang trích xuất thông tin...")
            prompt = (
                "Trích xuất thông tin quyết định lương từ văn bản sau thành JSON "
                "(key viết thường, gạch dưới, tiếng Việt không dấu). Trường nào không có thì để null hoặc bỏ qua.\\n"
                "Các trường có thể có: 'ngay' (dd/mm/yyyy), 'so_quyet_dinh', 'ma_ngach', 'bac_luong', "
                "'he_so_luong', 'luong_co_ban', 'phu_cap', 'tien_luong', 'tong_cong', 'ghi_chu'.\\n\\n"
                f'Văn bản:\\n\"\"\"{raw}\"\"\"'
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


def render_salary_management_page(ctx):
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.title("💰 Quản trị Lương")
    st.caption("Chi Admin và Kế toán lương (Manager được phân quyền) được truy cập.")
    data = get_salary_profiles()
    if not isinstance(data, dict):
        data = {}
    users_with_salary = {}
    for uid, rec in data.items():
        if not isinstance(rec, dict):
            continue
        # Hiện hết tất cả entry (không lọc theo có lịch sử hay không) để tìm kiếm và phát hiện dữ liệu sai
        users_with_salary[uid] = rec
    latest_map = {}
    for uid, rec in users_with_salary.items():
        latest_map[uid] = _get_latest_change(rec)

    tab_tong_hop, tab_tao_bang, tab_thong_bao = st.tabs(["📊 Tổng hợp", "📅 Tạo bảng lương tháng", "📋 Thông báo lương"])

    # =========================================================
    # TAB TỔNG HỢP (mới)
    # =========================================================
    with tab_tong_hop:
        st.markdown("### 📊 Tổng hợp lương tháng")
        st.caption("Danh sách tất cả cán bộ có hồ sơ lương. Bạn có thể sắp xếp bằng cách nhấn vào tiêu đề cột.")

        # =========================================================
        # BẢNG TỔNG HỢP CŨ (giữ nguyên)
        # =========================================================
        users_with_salary_all = {}
        for uid, rec in data.items():
            if not isinstance(rec, dict):
                continue
            # Hiện hết tất cả entry trong salary_profiles (không lọc theo có lịch sử hay không)
            # để dễ dàng phát hiện dữ liệu sai (ví dụ entry "Tổng cộng", đơn vị trống, ...)
            users_with_salary_all[uid] = rec

        if users_with_salary_all:
            # Tính latest cho từng người
            latest_map_all = {}
            for uid, rec in users_with_salary_all.items():
                latest_map_all[uid] = _get_latest_change(rec)

            # Xây dựng danh sách hàng để hiển thị bảng tổng hợp (sort toàn bộ + phân trang)
            rows = []
            for uid, rec in users_with_salary_all.items():
                latest = latest_map_all.get(uid, {})
                tong_cong = latest.get("tong_cong", "")
                try:
                    tong_cong_num = float(tong_cong) if tong_cong not in (None, "") else 0
                except Exception:
                    tong_cong_num = 0
                rows.append({
                    "Họ tên": rec.get("ho_va_ten", uid),
                    "Đơn vị": rec.get("don_vi_cong_tac_phong") or "—",
                    "Bậc lương": str(latest.get("bac_luong", "") or "—"),
                    "Hệ số lương": str(latest.get("he_so_luong", "") or "—"),
                    "Hệ số độc hại theo vị trí": str(latest.get("he_so_doc_hai_theo_vi_tri", "") or "—"),
                    "Hệ số phụ cấp LD": str(latest.get("pc_ld", "") or "—"),
                    "Lương thực nhận": tong_cong_num,
                })

            df = pd.DataFrame(rows)
            st.caption(f"Tổng số: {len(df)} cán bộ có hồ sơ lương. Nhấn vào tiêu đề cột để sắp xếp (A→Z hoặc thấp→cao).")
            st.dataframe(
                df,
                width='stretch',
                height=420,
                hide_index=True,
                column_config={
                    "Lương thực nhận": st.column_config.NumberColumn("Lương thực nhận", format="%,.0f đ"),
                },
            )
        else:
            st.info("Chưa có hồ sơ lương nào trong hệ thống.")

        st.markdown("---")

        # =========================================================
        # NẠP BẢNG LƯƠNG THÁNG TỪ EXCEL
        # =========================================================
        st.markdown("### 📥 Nạp bảng lương tháng từ Excel")
        st.caption("File Excel có cấu trúc giống bảng tháng 11 (cột: Họ và tên, Email, Hệ số lương, Tổng cộng, ...). Mỗi dòng sẽ được kiểm tra trước khi ghi, chỉ thêm biến động khi thông tin thực sự thay đổi so với tháng gần nhất.")

        up_cols = st.columns([2, 1, 1])
        with up_cols[0]:
            up_file = st.file_uploader("Chọn file Excel (.xlsx, .xls)", type=["xlsx", "xls"], key="salary_month_upload")
        with up_cols[1]:
            up_thang = st.number_input("Tháng", min_value=1, max_value=12, value=10, key="salary_month_thang")
        with up_cols[2]:
            up_nam = st.number_input("Năm", min_value=2020, max_value=2030, value=2026, key="salary_month_nam")

        if up_file:
            try:
                df_up = pd.read_excel(up_file)
                st.info(f"Đã đọc file: {len(df_up)} dòng.")
            except Exception as e:
                st.error(f"❌ Không đọc được file Excel: {e}")
                df_up = None

            if df_up is not None and st.button("💾 Nạp dữ liệu vào bảng lương", key="btn_nap_luong_thang", type="primary", width='stretch'):
                load_json_from_db.clear()
                data = get_salary_profiles()
                if not isinstance(data, dict):
                    data = {}

                tao_moi = 0
                bo_qua_giong = 0
                khong_tim_thay = []

                for _, row in df_up.iterrows():
                    ten = str(row.get("Họ và tên", "")).strip()
                    email = str(row.get("Email", "")).strip()
                    he_so = str(row.get("Hệ số lương", "")).strip()
                    tong_cong = str(row.get("Tổng cộng", "")).strip()

                    if not ten and not email:
                        continue

                    # ---------- BƯỚC 1: TÌM CÁ NHÂN TRONG BẢNG TỔNG HỢP ----------
                    # Ưu tiên 1: khớp theo Họ và tên. Nếu có nhiều trùng tên -> dùng Email để phân biệt.
                    found_key = None
                    match_by_name = []
                    for k, v in data.items():
                        hv = str(v.get("ho_va_ten", "")).strip()
                        em = str(v.get("email", "")).strip()
                        if ten and hv.lower() == ten.lower():
                            match_by_name.append((k, v))

                    if len(match_by_name) == 1:
                        found_key = match_by_name[0][0]
                    elif len(match_by_name) > 1:
                        # Có nhiều trùng tên -> dùng Email để phân biệt
                        if email:
                            for k, v in match_by_name:
                                em = str(v.get("email", "")).strip()
                                if em == email:
                                    found_key = k
                                    break
                        if not found_key:
                            # Vẫn không phân biệt được -> bỏ qua, báo không tìm thấy duy nhất
                            khong_tim_thay.append(f"{ten} (trùng tên, cần email)")
                            continue
                    elif len(match_by_name) == 0:
                        # Không tìm theo tên -> thử theo Email
                        if email:
                            for k, v in data.items():
                                em = str(v.get("email", "")).strip()
                                if em == email:
                                    found_key = k
                                    break
                        if not found_key:
                            khong_tim_thay.append(ten or email)
                            continue

                    entry = data[found_key]
                    lich_su = entry.get("lich_su_bien_dong_luong", [])
                    if not isinstance(lich_su, list):
                        lich_su = []

                    # ---------- BƯỚC 2: SO SÁNH TRƯỚC KHI GHI ----------
                    # Tìm bản ghi tháng gần nhất trước và gần nhất sau tháng nhập
                    thang_moi = int(up_thang)
                    nam_moi = int(up_nam)
                    key_moi = f"{nam_moi:04d}-{thang_moi:02d}"

                    truoc = None  # bản ghi gần nhất trước tháng moi
                    sau = None    # bản ghi gần nhất sau thang moi
                    for o in lich_su:
                        try:
                            o_nam = int(o.get("nam", 0))
                            o_thang = int(o.get("thang", 0))
                            o_key = f"{o_nam:04d}-{o_thang:02d}"
                        except Exception:
                            continue
                        if o_key < key_moi:
                            if truoc is None or o_key > f"{int(truoc.get('nam',0)):04d}-{int(truoc.get('thang',0)):02d}":
                                truoc = o
                        elif o_key > key_moi:
                            if sau is None or o_key < f"{int(sau.get('nam',0)):04d}-{int(sau.get('thang',0)):02d}":
                                sau = o

                    # Chuẩn hóa giá trị tháng mới từ Excel
                    try:
                        he_so_moi = float(he_so) if he_so else 0
                    except Exception:
                        he_so_moi = 0
                    try:
                        tong_cong_moi = float(tong_cong) if tong_cong else 0
                    except Exception:
                        tong_cong_moi = 0

                    # So sánh với bản ghi gần nhất sau (tháng 11 nếu nhập tháng 10)
                    can_ghi = True
                    ly_do_bien_dong = f"Cập nhật lương tháng {thang_moi}/{nam_moi}"
                    if sau is not None:
                        he_so_sau = sau.get("he_so_luong", "")
                        tong_cong_sau = sau.get("tong_cong", "")
                        try:
                            he_so_sau_n = float(he_so_sau) if he_so_sau not in (None, "") else 0
                        except Exception:
                            he_so_sau_n = 0
                        try:
                            tong_cong_sau_n = float(tong_cong_sau) if tong_cong_sau not in (None, "") else 0
                        except Exception:
                            tong_cong_sau_n = 0

                        if he_so_moi == he_so_sau_n and tong_cong_moi == tong_cong_sau_n:
                            # Giống hoàn toàn tháng sau -> không ghi tháng moi
                            can_ghi = False
                            bo_qua_giong += 1
                        else:
                            # Có sự khác biệt -> ghi chú biến động
                            parts = []
                            if he_so_moi != he_so_sau_n:
                                parts.append(f"Hệ số lương {he_so_sau_n} → {he_so_moi}")
                            if tong_cong_moi != tong_cong_sau_n:
                                parts.append(f"Tổng công {tong_cong_sau_n:,.0f} → {tong_cong_moi:,.0f} đ")
                            if parts:
                                ly_do_bien_dong = "; ".join(parts)
                    elif truoc is not None:
                        # Không có tháng sau, chỉ có tháng trước -> nếu giống tháng trước thì bỏ qua
                        he_so_truoc = truoc.get("he_so_luong", "")
                        tong_cong_truoc = truoc.get("tong_cong", "")
                        try:
                            he_so_truoc_n = float(he_so_truoc) if he_so_truoc not in (None, "") else 0
                        except Exception:
                            he_so_truoc_n = 0
                        try:
                            tong_cong_truoc_n = float(tong_cong_truoc) if tong_cong_truoc not in (None, "") else 0
                        except Exception:
                            tong_cong_truoc_n = 0

                        if he_so_moi == he_so_truoc_n and tong_cong_moi == tong_cong_truoc_n:
                            can_ghi = False
                            bo_qua_giong += 1

                    if not can_ghi:
                        continue

                    # ---------- BƯỚC 3: GHI BẢN GHI BIẾN ĐỘNG THÁNG MOI ----------
                    # Nếu cùng nam/thang da co -> ghi de ban ghi do
                    da_co = False
                    for i, o in enumerate(lich_su):
                        try:
                            o_nam = int(o.get("nam", 0))
                            o_thang = int(o.get("thang", 0))
                        except Exception:
                            continue
                        if o_nam == nam_moi and o_thang == thang_moi:
                            lich_su[i] = {
                                "nam": str(nam_moi),
                                "thang": str(thang_moi),
                                "ngay_hieu_luc": f"01/{thang_moi:02d}/{nam_moi}",
                                "quyet_dinh_so": "",
                                "bac_luong": "",
                                "he_so_luong": str(he_so_moi),
                                "luong_co_ban": "",
                                "pc_ld": "",
                                "tien_luong": "",
                                "phu_cap": "",
                                "tong_cong": str(tong_cong_moi),
                                "ghi_chu": f"Nạp từ Excel tháng {thang_moi}/{nam_moi}",
                                "ly_do_bien_dong": ly_do_bien_dong,
                            }
                            da_co = True
                            break

                    if not da_co:
                        lich_su.append({
                            "nam": str(nam_moi),
                            "thang": str(thang_moi),
                            "ngay_hieu_luc": f"01/{thang_moi:02d}/{nam_moi}",
                            "quyet_dinh_so": "",
                            "bac_luong": "",
                            "he_so_luong": str(he_so_moi),
                            "luong_co_ban": "",
                            "pc_ld": "",
                            "tien_luong": "",
                            "phu_cap": "",
                            "tong_cong": str(tong_cong_moi),
                            "ghi_chu": f"Nạp từ Excel tháng {thang_moi}/{nam_moi}",
                            "ly_do_bien_dong": ly_do_bien_dong,
                        })

                    entry["lich_su_bien_dong_luong"] = lich_su
                    entry["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

                    # Cập nhật đơn vị công tác phòng nếu có trong file
                    dv = str(row.get("Đơn vị", "")).strip()
                    if dv:
                        entry["don_vi_cong_tac_phong"] = dv

                    if da_co:
                        cap_nhat += 1
                    else:
                        tao_moi += 1

                if _save_salary_data(data):
                    load_json_from_db.clear()
                    msg = f"✅ Hoàn tất nạp bảng lương tháng {thang_moi}/{nam_moi}: tạo mới {tao_moi}, cập nhật {cap_nhat}, bỏ qua (giống tháng sau) {bo_qua_giong}."
                    st.success(msg)
                    if khong_tim_thay:
                        st.warning(f"⚠️ Không tìm thấy hồ sơ lương cho: {', '.join(khong_tim_thay[:10])}{'...' if len(khong_tim_thay) > 10 else ''}")
                    st.rerun()
                else:
                    st.error("❌ Không lưu được dữ liệu vào Supabase.")

        st.markdown("---")

        # =========================================================
        # TẠO HỒ SƠ LƯƠNG MỚI (lên trên cùng)
        # =========================================================
        st.markdown("### ➕ Tạo hồ sơ lương mới")
        st.caption("Bắt buộc chọn username (từ danh sách user), điền fullname và email. Biến động để rỗng.")

        # Lấy danh sách user từ auth_config
        load_json_from_db.clear()
        cfg = load_auth_config() or {}
        all_users = list(cfg.get("users", {}).keys())

        create_cols = st.columns([2, 2, 2])
        with create_cols[0]:
            new_sal_username = st.selectbox(
                "Username (từ danh sách user):",
                options=all_users,
                key="new_sal_username",
            )
        with create_cols[1]:
            new_sal_fullname = st.text_input("Họ và tên (fullname):", key="new_sal_fullname")
        with create_cols[2]:
            new_sal_email = st.text_input("Email:", key="new_sal_email")

        if st.button("💾 Tạo hồ sơ lương", key="btn_create_salary_new", type="primary", width='stretch'):
            if not new_sal_username:
                st.error("❌ Chọn username.")
            elif new_sal_username in data:
                st.error(f"❌ Hồ sơ lương '{new_sal_username}' đã tồn tại.")
            elif not new_sal_fullname:
                st.error("❌ Nhập họ và tên.")
            else:
                new_entry = {
                    "ho_va_ten": new_sal_fullname.strip(),
                    "don_vi_cong_tac_phong": "",
                    "don_vi_cong_tac_vien": "",
                    "don_vi_cong_tac_tong": "",
                    "email": new_sal_email.strip(),
                    "cap_nhat_luc": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                    "lich_su_bien_dong_luong": [],
                }
                data[new_sal_username] = new_entry
                if _save_salary_data(data):
                    load_json_from_db.clear()
                    # Cập nhật auth_config: gán salary_profile_id cho user này
                    if new_sal_username in cfg["users"]:
                        cfg["users"][new_sal_username]["salary_profile_id"] = new_sal_username
                        save_auth_config(cfg)
                    st.success(f"✅ Đã tạo hồ sơ lương mới cho {new_sal_username}.")
                    st.rerun()
                else:
                    st.error("❌ Không tạo được hồ sơ lương.")

        # =========================================================
        # TÌM KIẾM CHI TIẾT CÁN BỘ (mới)
        # =========================================================
        st.markdown("---")
        st.markdown("### 🔍 Tra cứu & Quản lý chi tiết cán bộ")
        st.caption("Nhập họ tên cán bộ để xem chi tiết các lần biến động lương.")

        if "salary_th_search" not in st.session_state:
            st.session_state["salary_th_search"] = ""
        if "salary_th_search_input" not in st.session_state:
            st.session_state["salary_th_search_input"] = ""

        def _on_th_search_change():
            st.session_state["salary_th_search"] = st.session_state.get("salary_th_search_input", "")
            st.session_state["salary_th_view_uid"] = None
            st.session_state["salary_th_edit_uid"] = None
            st.session_state["salary_th_multi"] = None

        search_q = st.text_input(
            "🔍 Nhập họ tên cán bộ",
            placeholder="Nhập họ và tên cán bộ cần tra cứu...",
            key="salary_th_search_input",
            on_change=_on_th_search_change,
            label_visibility="collapsed",
        )

        search_lower = (st.session_state.get("salary_th_search", "") or "").strip().lower()

        view_uid = st.session_state.get("salary_th_view_uid")
        edit_uid = st.session_state.get("salary_th_edit_uid")
        multi_match = st.session_state.get("salary_th_multi")

        if search_q:
            matched = _find_users_by_name(search_q, users_with_salary)
            if not matched:
                st.warning(f"⚠️ Không tìm thấy cán bộ nào phù hợp với '{search_q}'")
                view_uid = None
            else:
                st.info(f"🔍 Tìm thấy **{len(matched)}** kết quả phù hợp với '{search_q}'")
                # Hiển thị danh sách tất cả kết quả tìm thấy, mỗi dòng có nút xem chi tiết
                for uid, rec in matched:
                    ten = rec.get("ho_va_ten", uid)
                    dv = rec.get("don_vi_cong_tac_phong") or rec.get("don_vi_cong_tac") or "—"
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        st.markdown(f"**{ten}** (@{uid}) — {dv}")
                    with c2:
                        if st.button("Xem chi tiết", key=f"view_salary_{uid}", width='stretch'):
                            st.session_state["salary_th_view_uid"] = uid
                            st.session_state["salary_th_edit_uid"] = None
                            st.session_state["salary_th_multi"] = None
                            view_uid = uid

        # ---------- HIỂN THỊ CHI TIẾT CÁN BỘ ĐÃ TÌM ----------
        if view_uid and view_uid in users_with_salary:
            rec = users_with_salary[view_uid]
            ho_ten = rec.get("ho_va_ten", view_uid)
            lich_su = rec.get("lich_su_bien_dong_luong", [])
            if not isinstance(lich_su, list):
                lich_su = []

            st.markdown("---")
            st.markdown(f"### 👤 {ho_ten} (@{view_uid})")
            info_cols = st.columns(4)
            with info_cols[0]:
                st.markdown(f"**Đơn vị:** {rec.get('don_vi_cong_tac_phong') or '—'}")
            with info_cols[1]:
                st.markdown(f"**Email:** {rec.get('email') or '—'}")
            with info_cols[2]:
                st.markdown(f"**Cập nhật lần cuối:** {rec.get('cap_nhat_luc') or '—'}")
            with info_cols[3]:
                st.markdown(f"**Số lần biến động:** {len(lich_su)}")

            # Nút xóa toàn bộ hồ sơ lương (luôn hiện, dù có biến động hay không)
            if st.button(
                "🗑️ Xóa toàn bộ hồ sơ lương của người này",
                key=f"btn_del_all_salary_{view_uid}",
                type="secondary",
                width='stretch',
            ):
                st.session_state["confirm_delete_salary_uid"] = view_uid
                st.session_state["confirm_delete_salary_name"] = ho_ten
                st.rerun()

            if st.session_state.get("confirm_delete_salary_uid") == view_uid:
                c_del1, c_del2 = st.columns([1, 1])
                with c_del1:
                    if st.button("✅ Xác nhận xóa", key=f"btn_confirm_del_salary_{view_uid}", type="primary", width='stretch'):
                        del_uid = st.session_state["confirm_delete_salary_uid"]
                        if del_uid in data:
                            # Xoa hoan toan key khoi dict luong (khong chi lam trong lich su)
                            data.pop(del_uid, None)
                            if _save_salary_data(data):
                                load_json_from_db.clear()
                                st.session_state.pop("confirm_delete_salary_uid", None)
                                st.session_state.pop("confirm_delete_salary_name", None)
                                st.session_state.pop("salary_th_view_uid", None)
                                st.session_state.pop("salary_th_edit_uid", None)
                                st.success(f"✅ Đã xóa toàn bộ hồ sơ lương của {del_uid}.")
                                st.rerun()
                            else:
                                st.error("❌ Không xóa được dữ liệu.")
                        else:
                            st.error("❌ Không tìm thấy người này trong dữ liệu.")
                with c_del2:
                    if st.button("❌ Hủy", key=f"btn_cancel_del_salary_{view_uid}", type="secondary", width='stretch'):
                        st.session_state.pop("confirm_delete_salary_uid", None)
                        st.session_state.pop("confirm_delete_salary_name", None)
                        st.rerun()

            # ---------- SỬA CHI TIẾT HỒ SƠ LƯƠNG (chỉ Admin / Kế toán) ----------

            user_role = getattr(ctx, "role", None) or st.session_state.get("role", "")
            can_edit_salary_profile = user_role in ("admin", "ke_toan")

            if can_edit_salary_profile:
                cfg2 = load_auth_config() or {}
                all_users2 = list(cfg2.get("users", {}).keys())

                with st.expander(f"✏️ Sửa chi tiết hồ sơ lương của {ho_ten} (@{view_uid})", expanded=False):
                    st.caption("Chọn username, hệ thống sẽ tự động lấy fullname và đơn vị công tác (phòng) từ hồ sơ cá nhân trên Supabase để đồng bộ vào salary. Viện và Tổng là hằng số chung cho toàn hệ thống.")

                    e_cols = st.columns(2)
                    with e_cols[0]:
                        default_idx = all_users2.index(view_uid) if view_uid in all_users2 else 0
                        new_username = st.selectbox(
                            "Username:",
                            options=all_users2,
                            index=default_idx,
                            key=f"edit_sal_username_{view_uid}",
                        )
                    with e_cols[1]:
                        # Lay thong tin tu userprofile cua username da chon de hien thi (chi doc)
                        prof_preview = load_user_profile(new_username) or {}
                        preview_fullname = prof_preview.get("ho_va_ten", "") or ""
                        preview_dv_phong = prof_preview.get("don_vi_cong_tac_phong", "") or prof_preview.get("don_vi_cong_tac", "") or ""
                        st.text_input("Họ và tên (từ profile):", value=preview_fullname, key=f"edit_sal_fullname_preview_{view_uid}", disabled=True)
                        st.text_input("Đơn vị công tác phòng (từ profile):", value=preview_dv_phong, key=f"edit_sal_dv_preview_{view_uid}", disabled=True)

                    cur_email = rec.get("email", "")
                    cur_dv_phong = rec.get("don_vi_cong_tac_phong", "") or ""

                    new_email = st.text_input("Email:", value=cur_email, key=f"edit_sal_email_{view_uid}")
                    new_dv_phong = st.selectbox("Đơn vị công tác (phòng):", options=DON_VI_PHONG_DANH_SACH, index=(DON_VI_PHONG_DANH_SACH.index(cur_dv_phong) if cur_dv_phong in DON_VI_PHONG_DANH_SACH else 0), key=f"edit_sal_dv_phong_{view_uid}")

                    if st.button("💾 Lưu chi tiết", key=f"btn_save_sal_detail_{view_uid}", type="primary", width='stretch'):
                        if new_username != view_uid and new_username in data:
                            st.error(f"❌ Username '{new_username}' đã có hồ sơ lương.")
                            st.stop()

                        # Lay fullname va don vi cong tac PHONG tu userprofile cua username da chon (dong bo)
                        prof = load_user_profile(new_username) or {}
                        synced_fullname = prof.get("ho_va_ten", "") or ""
                        synced_dv_phong = prof.get("don_vi_cong_tac_phong", "") or prof.get("don_vi_cong_tac", "") or ""

                        # Neu nguoi dung chon phong trong selectbox, ưu tiên giá trị đó
                        if new_dv_phong:
                            synced_dv_phong = new_dv_phong

                        # 1. Cap nhat salary_profiles (doi key neu can)
                        if view_uid in data:
                            entry = data.pop(view_uid)
                            entry["ho_va_ten"] = synced_fullname
                            entry["don_vi_cong_tac_phong"] = synced_dv_phong.strip()
                            entry["don_vi_cong_tac_vien"] = DON_VI_CONG_TAC_VIEN
                            entry["don_vi_cong_tac_tong"] = DON_VI_CONG_TAC_TONG
                            entry["email"] = new_email.strip()
                            entry["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                            data[new_username] = entry
                            if _save_salary_data(data):
                                load_json_from_db.clear()
                            else:
                                st.error("❌ Không lưu được hồ sơ lương.")
                                st.stop()
                        else:
                            st.error("❌ Không tìm thấy hồ sơ này.")
                            st.stop()

                        # 2. Cap nhat auth_config: chuyen salary_profile_id tu key cu sang key moi
                        for uname, urec in cfg2.get("users", {}).items():
                            if urec.get("salary_profile_id") == view_uid:
                                urec["salary_profile_id"] = new_username
                        save_auth_config(cfg2)

                        # 3. Cap nhat userprofile neu co user lien ket (ghi don vi cong tac phong va fullname)
                        if new_username in cfg2["users"]:
                            prof_update = load_user_profile(new_username) or {}
                            prof_update["ho_va_ten"] = synced_fullname
                            prof_update["don_vi_cong_tac_phong"] = synced_dv_phong.strip()
                            save_user_profile(new_username, prof_update)

                        st.success(f"✅ Đã cập nhật chi tiết hồ sơ lương: {new_username}.")
                        st.session_state["salary_th_view_uid"] = new_username
                        st.rerun()

            # ---------- DANH SÁCH CÁC LẦN BIẾN ĐỘNG ----------
            st.markdown("#### 📜 Lịch sử biến động lương")
            editing = False
            if not lich_su:
                st.info("Chưa có lần biến động lương nào.")
            else:
                lich_su_sorted = sorted(
                    lich_su,
                    key=lambda b: (int(b.get("nam") or 0), int(b.get("thang") or 0)),
                    reverse=True,
                )
                for idx, item in enumerate(lich_su_sorted):
                    if not isinstance(item, dict):
                        continue
                    fields = {
                        "Năm": item.get("nam", ""),
                        "Tháng": item.get("thang", ""),
                        "Ngày hiệu lực": item.get("ngay_hieu_luc", ""),
                        "Số quyết định": item.get("quyet_dinh_so", ""),
                        "Bậc lương": item.get("bac_luong", ""),
                        "Hệ số lương": item.get("he_so_luong", ""),
                        "Lương cơ bản": item.get("luong_co_ban", ""),
                        "Hệ số phụ cấp LD": item.get("pc_ld", ""),
                        "Tiền lương": item.get("tien_luong", ""),
                        "Phụ cấp": item.get("phu_cap", ""),
                        "Tổng công": item.get("tong_cong", ""),
                        "Ghi chú": item.get("ghi_chu", ""),
                        "Lý do biến động": item.get("ly_do_bien_dong", ""),
                    }
                    non_empty = {k: v for k, v in fields.items() if str(v or "").strip() != ""}

                    with st.expander(
                        f"🔹 Lần #{idx + 1} - {item.get('nam', '')}/{item.get('thang', '')} - "
                        f"{item.get('ly_do_bien_dong') or 'Biến động lương'}",
                        expanded=False,
                    ):
                        items_list = list(non_empty.items())
                        half = (len(items_list) + 1) // 2
                        col_a, col_b = st.columns(2)
                        with col_a:
                            for k, v in items_list[:half]:
                                st.markdown(f"**{k}:** {v}")
                        with col_b:
                            for k, v in items_list[half:]:
                                st.markdown(f"**{k}:** {v}")

                        st.markdown("---")
                        s_cols = st.columns([1, 1, 1])
                        tmp_key = f"salary_th_item_edit_{view_uid}_{idx}"
                        if tmp_key not in st.session_state:
                            st.session_state[tmp_key] = dict(item)

                        with s_cols[0]:
                            if st.button("💾 Lưu", key=f"salary_th_save_item_{view_uid}_{idx}", type="primary", width='stretch'):
                                tmp = st.session_state[tmp_key]
                                moi = {
                                    "nam": str(tmp.get("nam", "") or ""),
                                    "thang": str(tmp.get("thang", "") or ""),
                                    "ngay_hieu_luc": str(tmp.get("ngay_hieu_luc", "") or ""),
                                    "quyet_dinh_so": str(tmp.get("quyet_dinh_so", "") or ""),
                                    "bac_luong": str(tmp.get("bac_luong", "") or ""),
                                    "he_so_luong": str(tmp.get("he_so_luong", "") or ""),
                                    "luong_co_ban": str(tmp.get("luong_co_ban", "") or ""),
                                    "pc_ld": str(tmp.get("pc_ld", "") or ""),
                                    "tien_luong": str(tmp.get("tien_luong", "") or ""),
                                    "phu_cap": str(tmp.get("phu_cap", "") or ""),
                                    "tong_cong": str(tmp.get("tong_cong", "") or ""),
                                    "ghi_chu": str(tmp.get("ghi_chu", "") or ""),
                                    "ly_do_bien_dong": str(tmp.get("ly_do_bien_dong", "") or ""),
                                }
                                replaced = False
                                for i_orig, orig in enumerate(rec["lich_su_bien_dong_luong"]):
                                    if (str(orig.get("nam", "")) == str(item.get("nam", "")) and
                                        str(orig.get("thang", "")) == str(item.get("thang", "")) and
                                        str(orig.get("ly_do_bien_dong", "")) == str(item.get("ly_do_bien_dong", ""))):
                                        rec["lich_su_bien_dong_luong"][i_orig] = moi
                                        replaced = True
                                        break
                                if not replaced:
                                    rec["lich_su_bien_dong_luong"].append(moi)
                                rec["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                                data[view_uid] = rec
                                if _save_salary_data(data):
                                    st.success("✅ Đã lưu biến động lương.")
                                    st.session_state.pop(tmp_key, None)
                                    st.session_state.pop(f"{tmp_key}_editing", None)
                                    st.rerun()
                                else:
                                    st.error("❌ Không lưu được dữ liệu.")
                        with s_cols[1]:
                            if st.button("🗑️ Xóa", key=f"salary_th_del_item_{view_uid}_{idx}", type="secondary", width='stretch'):
                                new_list = [
                                    o for o in rec["lich_su_bien_dong_luong"]
                                    if not (
                                        str(o.get("nam", "")) == str(item.get("nam", "")) and
                                        str(o.get("thang", "")) == str(item.get("thang", "")) and
                                        str(o.get("ly_do_bien_dong", "")) == str(item.get("ly_do_bien_dong", ""))
                                    )
                                ]
                                rec["lich_su_bien_dong_luong"] = new_list
                                rec["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                                data[view_uid] = rec
                                if _save_salary_data(data):
                                    st.success("✅ Đã xóa biến động lương.")
                                    st.session_state.pop(tmp_key, None)
                                    st.rerun()
                                else:
                                    st.error("❌ Không xóa được dữ liệu.")
                        with s_cols[2]:
                            if st.button("✏️ Sửa", key=f"salary_th_edit_item_{view_uid}_{idx}", width='stretch'):
                                st.session_state[tmp_key] = dict(item)
                                st.session_state[f"{tmp_key}_editing"] = True
                                st.rerun()

                        editing = st.session_state.get(f"{tmp_key}_editing", False)
                        tmp = st.session_state.get(tmp_key, dict(item))
                        if editing:
                            st.markdown("**Chỉnh sửa các trường (để trống nếu không cần):**")
                            e_cols = st.columns(2)
                            edit_keys = [
                                ("nam", "Năm"), ("thang", "Tháng"), ("ngay_hieu_luc", "Ngày hiệu lực"),
                                ("quyet_dinh_so", "Số quyết định"), ("bac_luong", "Bậc lương"),
                                ("he_so_luong", "Hệ số lương"), ("luong_co_ban", "Lương cơ bản"),
                                ("pc_ld", "Hệ số phụ cấp LD"), ("tien_luong", "Tiền lương"),
                                ("phu_cap", "Phụ cấp"), ("tong_cong", "Tổng công"),
                                ("ghi_chu", "Ghi chú"), ("ly_do_bien_dong", "Lý do biến động"),
                            ]
                            for k, label in edit_keys:
                                with e_cols[edit_keys.index((k, label)) % 2]:
                                    tmp[k] = st.text_input(
                                        label,
                                        value=str(tmp.get(k, "") or ""),
                                        key=f"salary_th_item_field_{view_uid}_{idx}_{k}",
                                    )

            # Nút Hủy sửa (nếu đang ở chế độ chỉnh sửa)
            if editing:
                h_cols = st.columns([1, 1])
                with h_cols[0]:
                    if st.button("❌ Hủy sửa", key=f"salary_th_cancel_edit_{view_uid}_{idx}", type="secondary", width='stretch'):
                        st.session_state.pop(tmp_key, None)
                        st.session_state.pop(f"{tmp_key}_editing", None)
                        st.rerun()

            # ---------- TẠO MỚI BIẾN ĐỘNG ----------
            st.markdown("---")
            st.markdown("#### ➕ Tạo biến động lương mới")
            new_key = f"salary_th_new_{view_uid}"
            if new_key not in st.session_state:
                st.session_state[new_key] = {}

            with st.form(key=f"salary_th_new_form_{view_uid}", clear_on_submit=False):
                n_cols = st.columns(2)
                new_fields = {}
                field_defs = [
                    ("nam", "Năm", n_cols[0]),
                    ("thang", "Tháng", n_cols[1]),
                    ("ngay_hieu_luc", "Ngày hiệu lực (dd/mm/yyyy)", n_cols[0]),
                    ("quyet_dinh_so", "Số quyết định", n_cols[1]),
                    ("bac_luong", "Bậc lương", n_cols[0]),
                    ("he_so_luong", "Hệ số lương", n_cols[1]),
                    ("luong_co_ban", "Lương cơ bản", n_cols[0]),
                    ("pc_ld", "Hệ số phụ cấp LD", n_cols[1]),
                    ("tien_luong", "Tiền lương", n_cols[0]),
                    ("phu_cap", "Phụ cấp", n_cols[1]),
                    ("tong_cong", "Tổng công", n_cols[0]),
                    ("ghi_chu", "Ghi chú", n_cols[1]),
                    ("ly_do_bien_dong", "Lý do biến động (bắt buộc)", n_cols[0]),
                ]
                for k, label, col in field_defs:
                    with col:
                        new_fields[k] = st.text_input(label, key=f"salary_th_new_field_{view_uid}_{k}")

                st.markdown("**📎 Minh chứng (tùy chọn):**")
                extracted_new = _render_salary_upload_section(
                    ctx=ctx,
                    target_uid=view_uid,
                    key_prefix=f"salary_th_new_upload_{view_uid}",
                    stage_key=f"salary_th_new_upload_stage_{view_uid}",
                )
                if extracted_new:
                    for k, v in extracted_new.items():
                        if k in ("mat_khau_moi",):
                            continue
                        if v not in (None, "", [], {}) and not new_fields.get(k):
                            new_fields[k] = str(v)

                submitted_new = st.form_submit_button("💾 Lưu biến động mới", type="primary", width='stretch')
                if submitted_new:
                    if not new_fields.get("ly_do_bien_dong"):
                        st.error("❌ Vui lòng nhập lý do biến động.")
                    else:
                        moi = {k: str(v or "") for k, v in new_fields.items()}
                        try:
                            moi["nam"] = int(moi.get("nam") or 0) or datetime.now().year
                        except Exception:
                            moi["nam"] = datetime.now().year
                        try:
                            moi["thang"] = int(moi.get("thang") or 0) or datetime.now().month
                        except Exception:
                            moi["thang"] = datetime.now().month
                        rec["lich_su_bien_dong_luong"].append(moi)
                        rec["lich_su_bien_dong_luong"] = sorted(
                            rec["lich_su_bien_dong_luong"],
                            key=lambda b: (int(b.get("nam") or 0), int(b.get("thang") or 0)),
                        )
                        rec["cap_nhat_luc"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
                        data[view_uid] = rec
                        if _save_salary_data(data):
                            st.success("✅ Đã tạo biến động lương mới.")
                            st.session_state[new_key] = {}
                            st.session_state.pop(f"salary_th_new_upload_stage_{view_uid}", None)
                            st.session_state.pop(f"salary_th_new_upload_{view_uid}_bytes", None)
                            st.session_state.pop(f"salary_th_new_upload_{view_uid}_name", None)
                            st.session_state.pop(f"salary_th_new_upload_{view_uid}_extracted", None)
                            st.rerun()
                        else:
                            st.error("❌ Không lưu được dữ liệu.")

        elif search_q and not view_uid and not multi_match:
            st.warning(f"⚠️ Không tìm thấy cán bộ có họ tên: {search_q}")
        elif not search_q:
            st.info("💡 Nhập họ tên cán bộ vào ô tìm kiếm ở trên để bắt đầu quản lý lương.")

        # (Chức năng tạo bảng lương tháng đã chuyển sang tab "📅 Tạo bảng lương tháng")

    # =========================================================
        # (Đã chuyển sang tab "📅 Tạo bảng lương tháng")

    # =========================================================
    # TAB TẠO BẢNG LƯƠNG THÁNG (mới)
    # =========================================================
    with tab_tao_bang:
        import tkinter as tk
        from tkinter import filedialog

        def _chon_thu_muc(duong_dan_hien_tai: str) -> str:
            """Mở cửa sổ chọn thư mục (chỉ hoạt động khi chạy local trên máy tính)."""
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            thu_muc = filedialog.askdirectory(
                initialdir=duong_dan_hien_tai if duong_dan_hien_tai else None,
                title="Chọn thư mục",
            )
            root.destroy()
            return thu_muc or duong_dan_hien_tai

        st.markdown("### 📅 Tạo bảng lương tháng mới (Mẫu số 20)")
        st.caption("Sao chép bảng tháng gần nhất, đổi tên và cập nhật từ database. Chỉ Admin/Manager/Kế toán được dùng.")

        # Kiểm tra quyền
        user_role = getattr(ctx, "role", None) or st.session_state.get("role", "")
        can_create = user_role in ("admin", "manager", "ke_toan")

        if not can_create:
            st.warning("⚠️ Bạn không có quyền tạo bảng lương tháng.")
        else:
            # Lưu đường dẫn thư mục (local, không gửi lên cloud)
            if "luong_folder_path" not in st.session_state:
                st.session_state["luong_folder_path"] = ""
            if "bien_dong_folder_path" not in st.session_state:
                st.session_state["bien_dong_folder_path"] = ""
            if "luu_tru_bien_dong_folder_path" not in st.session_state:
                st.session_state["luu_tru_bien_dong_folder_path"] = ""

            st.markdown("#### 📁 Chọn thư mục quản lý")
            c1, c2, c3 = st.columns(3)
            with c1:
                st.text_input(
                    "Thư mục bảng lương",
                    value=st.session_state["luong_folder_path"],
                    placeholder="Chọn thư mục chứa file Excel lương...",
                )
                if st.button("📁 Chọn", key="btn_chon_luong_folder", width='stretch'):
                    moi = _chon_thu_muc(st.session_state["luong_folder_path"])
                    st.session_state["luong_folder_path"] = moi
                    st.rerun()
            with c2:
                st.text_input(
                    "Thư mục biến động (mới)",
                    value=st.session_state["bien_dong_folder_path"],
                    placeholder="Chọn thư mục chứa file biến động...",
                )
                if st.button("📁 Chọn", key="btn_chon_bien_dong_folder", width='stretch'):
                    moi = _chon_thu_muc(st.session_state["bien_dong_folder_path"])
                    st.session_state["bien_dong_folder_path"] = moi
                    st.rerun()
            with c3:
                st.text_input(
                    "Thư mục lưu trữ biến động",
                    value=st.session_state["luu_tru_bien_dong_folder_path"],
                    placeholder="Chọn thư mục lưu file đã phân tích...",
                )
                if st.button("📁 Chọn", key="btn_chon_luu_tru_folder", width='stretch'):
                    moi = _chon_thu_muc(st.session_state["luu_tru_bien_dong_folder_path"])
                    st.session_state["luu_tru_bien_dong_folder_path"] = moi
                    st.rerun()

            st.markdown("---")

            # Kiểm tra và cài đặt skill
            skill_name = "tao_bang_luong_thang_m20"
            from skill_manager import can_use_skill as _can_use_skill
            has_skill = _can_use_skill(skill_name, ctx.username)

            if not has_skill:
                if st.button("⬇️ Tải/Cài đặt skill tạo bảng lương tháng", key="btn_install_skill", type="primary", width='stretch'):
                    from skill_manager import add_allowed_user as _add_allowed_user
                    _add_allowed_user(skill_name, ctx.username)
                    st.success(f"✅ Đã cài đặt skill '{skill_name}' cho bạn.")
                    st.rerun()
            else:
                st.info(f"✅ Skill '{skill_name}' đã có sẵn cho bạn.")

            st.markdown("---")

            # Nut tao bang luong thang
            m_cols = st.columns([1, 1, 2])
            with m_cols[0]:
                m_thang = st.number_input("Tháng", min_value=1, max_value=12, value=12, key="m20_create_thang")
            with m_cols[1]:
                m_nam = st.number_input("Năm", min_value=2020, max_value=2030, value=2026, key="m20_create_nam")
            with m_cols[2]:
                st.write("")
                st.write("")

            if st.button("📋 Tạo bảng lương tháng", key="btn_tao_bang_luong", type="primary", width='stretch'):
                if not st.session_state.get("luong_folder_path"):
                    st.error("❌ Vui lòng chọn thư mục quản lý bảng lương trước.")
                elif not has_skill:
                    st.error("❌ Vui lòng cài đặt skill trước khi tạo bảng lương.")
                else:
                    with st.spinner("⏳ Đang tạo bảng lương tháng..."):
                        result = run_skill(
                            skill_name=skill_name,
                            args={
                                "thang": int(m_thang),
                                "nam": int(m_nam),
                                "folder_path": st.session_state["luong_folder_path"],
                            },
                            username=ctx.username,
                            allowed_profiles=ctx.allowed_profiles,
                        )
                    if "error" in result:
                        if result.get("file_exists"):
                            st.warning(f"⚠️ {result['error']}")
                            if st.button("✅ Đồng ý ghi đè file", key="btn_ghi_de", type="primary"):
                                result2 = run_skill(
                                    skill_name=skill_name,
                                    args={
                                        "thang": int(m_thang),
                                        "nam": int(m_nam),
                                        "folder_path": st.session_state["luong_folder_path"],
                                        "overwrite": True,
                                    },
                                    username=ctx.username,
                                    allowed_profiles=ctx.allowed_profiles,
                                )
                                if "error" in result2:
                                    st.error(f"❌ {result2['error']}")
                                else:
                                    st.success(f"✅ {result2['message']}")
                                    st.info(f"File mới: {result2.get('dst_file', '')}")
                                    st.info(f"Sửa: {result2.get('sua', 0)} | Giữ nguyên: {result2.get('bo', 0)}")
                                    if result2.get("khong_tim_thay"):
                                        st.warning(f"⚠️ Không tìm thấy: {', '.join(result2['khong_tim_thay'])}")
                        else:
                            st.error(f"❌ {result['error']}")
                    else:
                        st.success(f"✅ {result['message']}")
                        st.info(f"File nguồn: {result.get('src_file', '')}")
                        st.info(f"File mới: {result.get('dst_file', '')}")
                        st.info(f"Sửa: {result.get('sua', 0)} | Giữ nguyên: {result.get('bo', 0)}")
                        if result.get("khong_tim_thay"):
                            st.warning(f"⚠️ Không tìm thấy: {', '.join(result['khong_tim_thay'])}")

    # =========================================================
        h_title, h_cfg = st.columns([6, 1])
        with h_title:
            st.markdown("### 📋 Thông báo lương")
            st.caption("Tạo mẫu thông báo lương theo loại (Biên chế / Hợp đồng / Khác) và gửi email.")
        with h_cfg:
            st.write("")
            if st.button("⚙️ Cấu hình", key="btn_smtp_config", width='stretch'):
                st.session_state["smtp_config_open"] = True

        if st.session_state.get("smtp_config_open", False):
            smtp_cfg = _load_smtp_config()
            with st.popover("⚙️ Cấu hình SMTP gửi thông báo lương", width='stretch'):
                st.markdown("**Cấu hình SMTP**")
                with st.form("form_smtp_config_popover", clear_on_submit=False):
                    s_c1, s_c2 = st.columns(2)
                    s_server = s_c1.text_input("SMTP Server", value=smtp_cfg.get("smtp_server", ""), key="pop_smtp_server")
                    s_port = s_c2.text_input("Port", value=str(smtp_cfg.get("smtp_port", 587)), key="pop_smtp_port")
                    s_user = s_c1.text_input("Tài khoản SMTP", value=smtp_cfg.get("smtp_user", ""), key="pop_smtp_user")
                    s_pass = s_c2.text_input("Mật khẩu SMTP", type="password", value=smtp_cfg.get("smtp_password", ""), key="pop_smtp_password")
                    s_from = s_c1.text_input("Email gửi từ (From)", value=smtp_cfg.get("smtp_from", smtp_cfg.get("smtp_user", "")), key="pop_smtp_from")
                    st.info("💡 Nếu dùng Gmail, hãy tạo App Password (Mật khẩu ứng dụng) thay vì mật khẩu đăng nhập thường.")
                    pc1, pc2 = st.columns(2)
                    with pc1:
                        if st.form_submit_button("💾 Lưu", width='stretch'):
                            new_cfg = {
                                "smtp_server": (s_server or "").strip(),
                                "smtp_port": (s_port or "").strip(),
                                "smtp_user": (s_user or "").strip(),
                                "smtp_password": (s_pass or "").strip(),
                                "smtp_from": ((s_from or s_user or "").strip()),
                            }
                            if _save_smtp_config(new_cfg):
                                st.success("✅ Đã lưu cấu hình SMTP.")
                                st.session_state["smtp_config_open"] = False
                                st.rerun()
                            else:
                                st.error("❌ Không lưu được cấu hình SMTP.")
                    with pc2:
                        if st.form_submit_button("❌ Đóng", width='stretch'):
                            st.session_state["smtp_config_open"] = False
                            st.rerun()
            smtp_cfg = _load_smtp_config()
            if smtp_cfg.get("smtp_server"):
                st.success(f"✅ Đã cấu hình SMTP: {smtp_cfg.get('smtp_server')} (tài khoản: {smtp_cfg.get('smtp_user')})")
            else:
                st.info("Chưa cấu hình SMTP. Hệ thống sẽ chỉ preview nội dung email ra terminal.")

        st.markdown("---")
        st.markdown("#### 🔍 Tìm kiếm người nhận")
        if "salary_notice_search" not in st.session_state:
            st.session_state["salary_notice_search"] = ""
        if "salary_notice_search_input" not in st.session_state:
            st.session_state["salary_notice_search_input"] = ""

        def _on_notice_search_change():
            st.session_state["salary_notice_search"] = st.session_state.get("salary_notice_search_input", "")
            st.session_state["salary_notice_selected_uid"] = ""

        search_notice = st.text_input(
            "Nhập username hoặc fullname",
            value=st.session_state.get("salary_notice_search", ""),
            placeholder="Nhập username hoặc họ tên...",
            key="salary_notice_search_input",
            on_change=_on_notice_search_change,
            label_visibility="collapsed",
        )
        search_notice_lower = (st.session_state.get("salary_notice_search", "") or "").strip().lower()
        matched_uid = None
        matched_rec = None
        if search_notice_lower:
            for uid, rec in users_with_salary.items():
                ho_ten = rec.get("ho_va_ten", uid)
                email = rec.get("email", "")
                if search_notice_lower in uid.lower() or search_notice_lower in ho_ten.lower() or search_notice_lower in email.lower():
                    matched_uid = uid
                    matched_rec = rec
                    break

        if matched_uid and matched_rec:
            st.session_state["salary_notice_selected_uid"] = matched_uid
            ho_ten = matched_rec.get("ho_va_ten", matched_uid)
            email = matched_rec.get("email", "")
            latest = latest_map.get(matched_uid, {})
            loai = latest.get("loai", "Khác")
            st.success(f"✅ Tìm thấy: **{ho_ten}** (@{matched_uid})")
            st.markdown(f"**Email:** {email if email else '—'}")
            st.markdown(f"**Loại:** {loai}")

            st.markdown("#### 📋 Chọn loại thông báo")
            loai_selected = st.session_state.get("notice_loai_selected", loai)
            loai_col1, loai_col2, loai_col3 = st.columns(3)
            with loai_col1:
                if st.checkbox("Biên chế", value=(loai_selected == "Biên chế"), key="cb_loai_bien_che"):
                    loai_selected = "Biên chế"
                    st.session_state["notice_loai_selected"] = "Biên chế"
            with loai_col2:
                if st.checkbox("Hợp đồng", value=(loai_selected == "Hợp đồng"), key="cb_loai_hop_dong"):
                    loai_selected = "Hợp đồng"
                    st.session_state["notice_loai_selected"] = "Hợp đồng"
            with loai_col3:
                if st.checkbox("Khác", value=(loai_selected == "Khác"), key="cb_loai_khac"):
                    loai_selected = "Khác"
                    st.session_state["notice_loai_selected"] = "Khác"
            notice_body = _build_notice_body(ho_ten, str(latest.get("thang", "")), str(latest.get("nam", "")), loai_selected, latest)
            st.markdown("#### 📄 Xem trước nội dung email")
            st.text_area("Nội dung email", value=notice_body, height=300, key="notice_preview_body")
            st.markdown("#### 👥 Chọn người nhận")
            preset_options = []
            preset_data = {}
            if email:
                label_1 = f"👤 Người vừa tìm thấy: {ho_ten}"
                preset_options.append(label_1)
                preset_data[label_1] = [{"uid": matched_uid, "ho_ten": ho_ten, "email": email}]
            phong_set = sorted({r2.get("don_vi_cong_tac_phong", "") for r2 in users_with_salary.values() if r2.get("don_vi_cong_tac_phong")})
            for p in phong_set:
                label_p = f"🏢 Phòng: {p}"
                preset_options.append(label_p)
                recv_list = []
                for u2, r2 in users_with_salary.items():
                    if r2.get("don_vi_cong_tac_phong") == p and r2.get("email"):
                        recv_list.append({"uid": u2, "ho_ten": r2.get("ho_va_ten", u2), "email": r2.get("email")})
                preset_data[label_p] = recv_list
            loai_map = {"Biên chế": "Biên chế", "Hợp đồng": "Hợp đồng"}
            for loai_val, label_loai in loai_map.items():
                label_l = f"🏷️ Loại: {label_loai}"
                preset_options.append(label_l)
                recv_list = []
                for u2, r2 in users_with_salary.items():
                    if _get_latest_change(r2).get("loai") == loai_val and r2.get("email"):
                        recv_list.append({"uid": u2, "ho_ten": r2.get("ho_va_ten", u2), "email": r2.get("email")})
                preset_data[label_l] = recv_list
            label_all = "📋 Tất cả cán bộ"
            preset_options.append(label_all)
            recv_all = []
            for u2, r2 in users_with_salary.items():
                if r2.get("email"):
                    recv_all.append({"uid": u2, "ho_ten": r2.get("ho_va_ten", u2), "email": r2.get("email")})
            preset_data[label_all] = recv_all

            selected_preset = st.selectbox("Chọn nhóm người nhận", options=preset_options, key="notice_preset_select")
            recv_list = preset_data.get(selected_preset, [])
            if recv_list:
                st.info(f"Đã chọn **{len(recv_list)}** người nhận có email.")
                st.caption(", ".join([f"{r['ho_ten']} ({r['email']})" for r in recv_list[:5]]) + ("..." if len(recv_list) > 5 else ""))
            else:
                st.warning("⚠️ Nhóm này chưa có người nhận nào có email.")
            subject_default = f"[Lương tháng {latest.get('thang', '')}/{latest.get('nam', '')}] Thông báo lương của {ho_ten}"
            subject = st.text_input("Tiêu đề email", value=subject_default, key="notice_subject")
            body = st.text_area("Nội dung email (có thể chỉnh sửa)", value=notice_body, height=350, key="notice_body")
            if st.button("📧 Gửi thông báo lương", type="primary", key="btn_send_notice", width='stretch'):
                if not recv_list:
                    st.warning("⚠️ Không có người nhận nào trong nhóm đã chọn.")
                else:
                    sent_count = 0
                    fail_count = 0
                    for r in recv_list:
                        ok = _send_salary_email(r["email"], subject, body)
                        if ok:
                            sent_count += 1
                        else:
                            fail_count += 1
                    if sent_count > 0:
                        st.success(f"✅ Đã gửi thông báo lương cho {sent_count} người.")
                    if fail_count > 0:
                        st.error(f"❌ Không gửi được cho {fail_count} người.")
        else:
            if search_notice_lower:
                st.warning("Không tìm thấy cán bộ nào khớp với từ khóa tìm kiếm.")
            else:
                st.info("Nhập username hoặc fullname vào ô tìm kiếm ở trên để tra cứu và tạo thông báo lương.")

    st.markdown('</div>', unsafe_allow_html=True)
