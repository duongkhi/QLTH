"""
export_m20_local.py
--------------------
Script chay TOAN BO TRONG MAY TINH LOCAL (khong can Supabase, khong gui du lieu len mang).
Doc du lieu luong tu thu muc 2026LUONG va xuat ra file Excel Mau so 20 (Kho bac).

Cach su dung:
    python export_m20_local.py

Hoac chay vao file de chon thang/nam don gian.
"""

import os
import glob
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import datetime

import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter


# ============================================================
# 1. DOC DU LIEU LUONG TUNG FILE EXCEL TRONG THU MUC 2026LUONG
# ============================================================

def _to_float(val):
    """Chuyen doi gia tri ve so, neu loi tra ve 0.0."""
    if val is None or val == "":
        return 0.0
    try:
        return float(val)
    except Exception:
        return 0.0


def _strip(s):
    if s is None:
        return ""
    return str(s).strip()


def load_salary_from_folder(folder_path, thang, nam):
    """
    Doc tat ca file Excel trong thu muc, trích xuat du lieu luong theo thang/nam.
    Tra ve danh sach cac dong:
        {
          "ho_ten": str,
          "so_tk": str,          # so tai khoan (neu co, neu khong de trong)
          "ten_ngan_hang": str,  # ten ngan hang (neu co, neu khong de trong)
          "loai": str,           # "Bien che", "Hop dong", "Khac"
          "tien_luong": float,
          "pc_ld": float,
          "phu_cap": float,
          "cp_luong": float,
          "ctp_dt": float,
          "tong_cong": float,
        }
    """
    results = []

    # Tim tat ca file .xlsx trong thu muc
    xlsx_files = sorted(glob.glob(os.path.join(folder_path, "*.xlsx")))
    if not xlsx_files:
        return results

    for file_path in xlsx_files:
        try:
            wb = openpyxl.load_workbook(file_path, data_only=True)
        except Exception:
            continue

        # Cac sheet chua du lieu luong chinh
        sheet_candidates = [
            "Luong BC-KB (để đăng ký)",
            "Luong BC-KB (để đăng ký) (2530)",
            "Khac",
            "Thuong xuyen",
            "VLQT",
        ]

        for sheet_name in sheet_candidates:
            if sheet_name not in wb.sheetnames:
                continue
            ws = wb[sheet_name]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                continue

            # Tim hang header (chua "Ho va ten")
            header_idx = None
            for i, row in enumerate(rows[:20]):
                if any(cell and "Họ và tên" in str(cell) for cell in row):
                    header_idx = i
                    break
            if header_idx is None:
                continue

            header = [str(c).strip() if c else "" for c in rows[header_idx]]

            # Map chi so cot
            def col_idx(name):
                for j, h in enumerate(header):
                    if name.lower() in h.lower():
                        return j
                return -1

            idx_ten = col_idx("Họ và tên")
            idx_email = col_idx("Email")
            idx_dv = col_idx("Đơn vị")
            idx_he_so = col_idx("Hệ số lương")
            if idx_he_so == -1:
                idx_he_so = col_idx("Hệ số")
            idx_tien_luong = col_idx("Tiền lương")
            idx_tong_cong = col_idx("Tổng cộng")
            if idx_tong_cong == -1:
                idx_tong_cong = col_idx("Tổng cộng ")
            idx_pc_ld = col_idx("PCCU")
            idx_pc_ld2 = col_idx("PC LĐ")
            idx_phu_cap = col_idx("Phụ cấp")

            # Duyet tung hang du lieu
            for r in range(header_idx + 1, len(rows)):
                row = rows[r]
                if not row or all(c is None or str(c).strip() == "" for c in row):
                    continue

                ten = _strip(row[idx_ten]) if idx_ten >= 0 and idx_ten < len(row) else ""
                if not ten or ten.lower() in ("tổng cộng", "tong cong", "stt", "người lập bảng", "nguoi lap bang"):
                    continue
                # Bo qua cac hang ke ten (ten khong chua chu cai)
                if not any(c.isalpha() for c in ten):
                    continue

                # Xac dinh loai hinh luong theo ten sheet
                if "Khac" in sheet_name:
                    loai = "Khac"
                elif "Thuong xuyen" in sheet_name:
                    loai = "Khac"
                elif "VLQT" in sheet_name:
                    loai = "Khac"
                else:
                    loai = "Bien che"

                # Lay gia tri tien luong
                tien_luong = 0.0
                if idx_tien_luong >= 0 and idx_tien_luong < len(row):
                    tien_luong = round(_to_float(row[idx_tien_luong]))
                if tien_luong == 0 and idx_he_so >= 0 and idx_he_so < len(row):
                    # Neu khong co tien luong thuc, tinh tu he so * 2.340.000
                    hs = _to_float(row[idx_he_so])
                    tien_luong = round(hs * 2340000)

                pc_ld = 0.0
                if idx_pc_ld >= 0 and idx_pc_ld < len(row):
                    pc_ld = round(_to_float(row[idx_pc_ld]))
                if pc_ld == 0 and idx_pc_ld2 >= 0 and idx_pc_ld2 < len(row):
                    pc_ld = round(_to_float(row[idx_pc_ld2]))

                phu_cap = 0.0
                if idx_phu_cap >= 0 and idx_phu_cap < len(row):
                    phu_cap = round(_to_float(row[idx_phu_cap]))

                tong_cong = 0.0
                if idx_tong_cong >= 0 and idx_tong_cong < len(row):
                    tong_cong = round(_to_float(row[idx_tong_cong]))
                if tong_cong == 0:
                    tong_cong = round(tien_luong + pc_ld + phu_cap)

                results.append({
                    "ho_ten": ten,
                    "so_tk": "",  # File Excel khong co so tai khoan, de trong de ke toan dien tay
                    "ten_ngan_hang": "",
                    "loai": loai,
                    "tien_luong": tien_luong,
                    "pc_ld": pc_ld,
                    "phu_cap": phu_cap,
                    "cp_luong": 0.0,
                    "ctp_dt": 0.0,
                    "tong_cong": tong_cong,
                })

    return results


# ============================================================
# 2. TAO FILE EXCEL MAU SO 20
# ============================================================

def export_m20_excel(data, thang, nam, don_vi, ma_so_dv, tai_khoan_dv, noi_dung, output_path):
    """
    Tao file Excel Mau so 20 tu danh sach du lieu luong.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "M20"

    thin = Side(style="thin", color="000000")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    font_title = Font(name="Times New Roman", size=13, bold=True)
    font_header = Font(name="Times New Roman", size=11, bold=True)
    font_body = Font(name="Times New Roman", size=11)
    font_bold = Font(name="Times New Roman", size=11, bold=True)
    align_center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    # --- Phan dau ---
    ws["J1"] = "Mau so 20"
    ws["J1"].font = font_title
    ws["J1"].alignment = align_center

    ws.merge_cells("A3:U3")
    ws["A3"] = "DANH SACH THANH TOAN CHO DOI TUONG THU HUONG"
    ws["A3"].font = font_title
    ws["A3"].alignment = align_center

    ws.merge_cells("A4:U4")
    ws["A4"] = "(Ke them Giay rut du toan/uy nhiem chi so CKKB 273,274,275,276)"
    ws["A4"].font = font_body

    ws["A5"] = "1."
    ws["B5"] = f"Don vi giao dich: {don_vi}"
    ws["A6"] = "2."
    ws["B6"] = f"Ma so don vi co quan he voi ngan sach: {ma_so_dv}"
    ws["A7"] = "3."
    ws["B7"] = f"Tai khoan thanh toan cua don vi: {tai_khoan_dv}"
    ws["A8"] = "4."
    ws["B8"] = f"Noi dung thanh toan: {noi_dung}"
    for r in range(5, 9):
        ws[f"A{r}"].font = font_body
        ws[f"B{r}"].font = font_body

    ws["J9"] = "(Don vi: Dong)"
    ws["J9"].font = font_body

    # --- Header cot ---
    ws["A10"] = "STT"
    ws["B10"] = "Doi tuong thue huong"
    ws["C10"] = "Tai khoan ngan hang"
    ws["J10"] = "So tien"
    for col in ["A", "B", "C", "J"]:
        ws[f"{col}10"].font = font_header
        ws[f"{col}10"].alignment = align_center
        ws[f"{col}10"].border = border

    ws["C11"] = "So tai khoan doi tuong thue huong"
    ws["D11"] = "Ten ngan hang"
    ws["E11"] = "Luong"
    ws["F11"] = "PCCU"
    ws["G11"] = "PC tro ly"
    ws["H11"] = "CP luong"
    ws["I11"] = "CTP, DT"
    for col in ["C", "D", "E", "F", "G", "H", "I", "J"]:
        ws[f"{col}11"].font = font_header
        ws[f"{col}11"].alignment = align_center
        ws[f"{col}11"].border = border

    ws["A12"] = "(1)"
    ws["B12"] = "(2)"
    ws["C12"] = "(3)"
    ws["J12"] = "(4)"

    ws["B13"] = "Tong so"
    ws["B13"].font = font_bold

    ws["A14"] = "I."
    ws["B14"] = "Cong chuc"
    ws["A14"].font = font_bold
    ws["B14"].font = font_bold

    ws["A15"] = "II."
    ws["B15"] = "Vien chuc"
    ws["A15"].font = font_bold
    ws["B15"].font = font_bold

    # --- Phan loai du lieu ---
    rows_bien_che = [r for r in data if r["loai"].lower() in ("bien che", "vien chuc", "cong chuc")]
    rows_hop_dong = [r for r in data if r["loai"].lower() in ("hop dong", "lao dong hop dong")]
    rows_khac = [r for r in data if r not in rows_bien_che and r not in rows_hop_dong]

    rows_bien_che.sort(key=lambda r: r["ho_ten"])
    rows_hop_dong.sort(key=lambda r: r["ho_ten"])
    rows_khac.sort(key=lambda r: r["ho_ten"])

    # --- Vien chuc (bat dau dong 16) ---
    start_vc = 16
    for i, row in enumerate(rows_bien_che, start=start_vc):
        ws.cell(row=i, column=1, value=i - start_vc + 1)
        ws.cell(row=i, column=2, value=row["ho_ten"])
        ws.cell(row=i, column=3, value=row["so_tk"])
        ws.cell(row=i, column=4, value=row["ten_ngan_hang"])
        ws.cell(row=i, column=5, value=row["tien_luong"])
        ws.cell(row=i, column=6, value=row["pc_ld"])
        ws.cell(row=i, column=7, value=row["phu_cap"])
        ws.cell(row=i, column=8, value=row["cp_luong"])
        ws.cell(row=i, column=9, value=row["ctp_dt"])
        ws.cell(row=i, column=10, value=f"=SUM(E{i}:I{i})")
        for c in range(1, 11):
            cell = ws.cell(row=i, column=c)
            cell.border = border
            cell.font = font_body
            if c in (5, 6, 7, 8, 9, 10):
                cell.number_format = "#,##0"
                cell.alignment = align_right
            else:
                cell.alignment = align_left

    end_vc = start_vc + len(rows_bien_che) - 1
    if end_vc < start_vc:
        end_vc = start_vc

    dong_tong_vc = end_vc + 1
    ws.cell(row=dong_tong_vc, column=2, value="Tong so Vien chuc")
    ws.cell(row=dong_tong_vc, column=2).font = font_bold
    for col_letter in ["E", "F", "G", "H", "I", "J"]:
        cell = ws[f"{col_letter}{dong_tong_vc}"]
        if len(rows_bien_che) > 0:
            cell.value = f"=SUM({col_letter}{start_vc}:{col_letter}{end_vc})"
        else:
            cell.value = 0
        cell.font = font_bold
        cell.number_format = "#,##0"
        cell.alignment = align_right
        cell.border = border

    # --- Hop dong ---
    dong_hd_header = dong_tong_vc + 1
    ws.cell(row=dong_hd_header, column=1, value="III.")
    ws.cell(row=dong_hd_header, column=2, value="Lao dong hop dong")
    ws.cell(row=dong_hd_header, column=1).font = font_bold
    ws.cell(row=dong_hd_header, column=2).font = font_bold

    start_hd = dong_hd_header + 1
    for i, row in enumerate(rows_hop_dong, start=start_hd):
        ws.cell(row=i, column=1, value=i - start_hd + 1)
        ws.cell(row=i, column=2, value=row["ho_ten"])
        ws.cell(row=i, column=3, value=row["so_tk"])
        ws.cell(row=i, column=4, value=row["ten_ngan_hang"])
        ws.cell(row=i, column=5, value=row["tien_luong"])
        ws.cell(row=i, column=6, value=row["pc_ld"])
        ws.cell(row=i, column=7, value=row["phu_cap"])
        ws.cell(row=i, column=8, value=row["cp_luong"])
        ws.cell(row=i, column=9, value=row["ctp_dt"])
        ws.cell(row=i, column=10, value=f"=SUM(E{i}:I{i})")
        for c in range(1, 11):
            cell = ws.cell(row=i, column=c)
            cell.border = border
            cell.font = font_body
            if c in (5, 6, 7, 8, 9, 10):
                cell.number_format = "#,##0"
                cell.alignment = align_right
            else:
                cell.alignment = align_left

    end_hd = start_hd + len(rows_hop_dong) - 1
    if end_hd < start_hd:
        end_hd = start_hd

    dong_tong_hd = end_hd + 1
    ws.cell(row=dong_tong_hd, column=2, value="Tong so Lao dong hop dong")
    ws.cell(row=dong_tong_hd, column=2).font = font_bold
    for col_letter in ["E", "F", "G", "H", "I", "J"]:
        cell = ws[f"{col_letter}{dong_tong_hd}"]
        if len(rows_hop_dong) > 0:
            cell.value = f"=SUM({col_letter}{start_hd}:{col_letter}{end_hd})"
        else:
            cell.value = 0
        cell.font = font_bold
        cell.number_format = "#,##0"
        cell.alignment = align_right
        cell.border = border

    # --- Doi tuong khac ---
    dong_khac_header = dong_tong_hd + 1
    ws.cell(row=dong_khac_header, column=1, value="IV.")
    ws.cell(row=dong_khac_header, column=2, value="Doi tuong khac")
    ws.cell(row=dong_khac_header, column=1).font = font_bold
    ws.cell(row=dong_khac_header, column=2).font = font_bold

    start_khac = dong_khac_header + 1
    for i, row in enumerate(rows_khac, start=start_khac):
        ws.cell(row=i, column=1, value=i - start_khac + 1)
        ws.cell(row=i, column=2, value=row["ho_ten"])
        ws.cell(row=i, column=3, value=row["so_tk"])
        ws.cell(row=i, column=4, value=row["ten_ngan_hang"])
        ws.cell(row=i, column=5, value=row["tien_luong"])
        ws.cell(row=i, column=6, value=row["pc_ld"])
        ws.cell(row=i, column=7, value=row["phu_cap"])
        ws.cell(row=i, column=8, value=row["cp_luong"])
        ws.cell(row=i, column=9, value=row["ctp_dt"])
        ws.cell(row=i, column=10, value=f"=SUM(E{i}:I{i})")
        for c in range(1, 11):
            cell = ws.cell(row=i, column=c)
            cell.border = border
            cell.font = font_body
            if c in (5, 6, 7, 8, 9, 10):
                cell.number_format = "#,##0"
                cell.alignment = align_right
            else:
                cell.alignment = align_left

    end_khac = start_khac + len(rows_khac) - 1
    if end_khac < start_khac:
        end_khac = start_khac

    dong_tong_khac = end_khac + 1
    ws.cell(row=dong_tong_khac, column=2, value="Tong so Doi tuong khac")
    ws.cell(row=dong_tong_khac, column=2).font = font_bold
    for col_letter in ["E", "F", "G", "H", "I", "J"]:
        cell = ws[f"{col_letter}{dong_tong_khac}"]
        if len(rows_khac) > 0:
            cell.value = f"=SUM({col_letter}{start_khac}:{col_letter}{end_khac})"
        else:
            cell.value = 0
        cell.font = font_bold
        cell.number_format = "#,##0"
        cell.alignment = align_right
        cell.border = border

    # --- Tong cong toan bang (dong 13) ---
    tong_vc_cell = f"J{dong_tong_vc}"
    tong_hd_cell = f"J{dong_tong_hd}"
    tong_khac_cell = f"J{dong_tong_khac}"
    for col_letter in ["E", "F", "G", "H", "I", "J"]:
        cell = ws[f"{col_letter}13"]
        cell.value = f"={col_letter}{dong_tong_vc}+{col_letter}{dong_tong_hd}+{col_letter}{dong_tong_khac}"
        cell.font = font_bold
        cell.number_format = "#,##0"
        cell.alignment = align_right
        cell.border = border
    ws["B13"].border = border

    # --- Phan duoi bang ---
    dong_chu = dong_tong_khac + 2
    ws.merge_cells(f"A{dong_chu}:U{dong_chu}")
    ws[f"A{dong_chu}"] = f"Tong tien bang chu: (chi tiet xem o cot J dong 13)"
    ws[f"A{dong_chu}"].font = font_body

    dong_ngay = dong_chu + 1
    ws.merge_cells(f"D{dong_ngay}:U{dong_ngay}")
    ws[f"D{dong_ngay}"] = f"Ha Noi, ngay {datetime.now().day} thang {datetime.now().month} nam {datetime.now().year}"
    ws[f"D{dong_ngay}"].font = font_body

    dong_ky1 = dong_ngay + 1
    ws.merge_cells(f"A{dong_ky1}:C{dong_ky1}")
    ws[f"A{dong_ky1}"] = "NGUOI LAP                                        KE TOAN TRUONG"
    ws[f"A{dong_ky1}"].font = font_bold

    ws.merge_cells(f"D{dong_ky1}:F{dong_ky1}")
    ws[f"D{dong_ky1}"] = "THU TRUONG DON VI"
    ws[f"D{dong_ky1}"].font = font_bold

    dong_ten = dong_ky1 + 6
    ws.merge_cells(f"A{dong_ten}:C{dong_ten}")
    ws[f"A{dong_ten}"] = "(Ky, ghi ho ten)"
    ws[f"A{dong_ten}"].font = font_body

    ws.merge_cells(f"D{dong_ten}:F{dong_ten}")
    ws[f"D{dong_ten}"] = "(Ky, ghi ho ten va dong dau)"
    ws[f"D{dong_ten}"].font = font_body

    dong_kb = dong_ten + 3
    ws.merge_cells(f"A{dong_kb}:C{dong_kb}")
    ws[f"A{dong_kb}"] = "KHO BAC NHA NUOC KHU VUC I"
    ws[f"A{dong_kb}"].font = font_bold

    dong_ngay_kb = dong_kb + 1
    ws.merge_cells(f"D{dong_ngay_kb}:F{dong_ngay_kb}")
    ws[f"D{dong_ngay_kb}"] = "Ngay …… thang …… nam 2026"
    ws[f"D{dong_ngay_kb}"].font = font_body

    dong_nhan = dong_ngay_kb + 1
    ws.merge_cells(f"A{dong_nhan}:C{dong_nhan}")
    ws[f"A{dong_nhan}"] = "NGUOI NHAN HO SO"
    ws[f"A{dong_nhan}"].font = font_bold

    ws.merge_cells(f"D{dong_nhan}:F{dong_nhan}")
    ws[f"D{dong_nhan}"] = "LANH DAO KHO BAC NHA NUOC KHU VUC / LANH DAO PHONG THUOC KBNN KHU VUC"
    ws[f"D{dong_nhan}"].font = font_bold

    ws.merge_cells(f"A{dong_nhan+1}:C{dong_nhan+1}")
    ws[f"A{dong_nhan+1}"] = "(Ky, ghi ho ten)"
    ws[f"A{dong_nhan+1}"].font = font_body

    ws.merge_cells(f"D{dong_nhan+1}:F{dong_nhan+1}")
    ws[f"D{dong_nhan+1}"] = "(Ky, ghi ho ten va dong dau)"
    ws[f"D{dong_nhan+1}"].font = font_body

    # Do rong cot
    widths = {"A": 6, "B": 35, "C": 22, "D": 25, "E": 14, "F": 12, "G": 12, "H": 12, "I": 12, "J": 16}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w

    wb.save(output_path)


# ============================================================
# 3. GIAO DIEN CHON THANG/NAM (Tkinter)
# ============================================================

def main():
    root = tk.Tk()
    root.title("Xuat bang thanh toan luong Mau so 20 (Local)")
    root.geometry("500x320")

    tk.Label(root, text="Thu muc chua file luong:").pack(pady=(15, 0))
    folder_var = tk.StringVar(value=r"D:\OneDrive\Personal\Programing\Python\autofill\2026LUONG")
    folder_frame = tk.Frame(root)
    folder_frame.pack(pady=(0, 10), fill="x", padx=20)
    tk.Entry(folder_frame, textvariable=folder_var, width=50).pack(side="left", fill="x", expand=True)
    tk.Button(folder_frame, text="Chon...", command=lambda: folder_var.set(
        filedialog.askdirectory(initialdir=folder_var.get()) or folder_var.get()
    )).pack(side="left", padx=(5, 0))

    tk.Label(root, text="Thang:").pack(pady=(5, 0))
    thang_var = tk.IntVar(value=datetime.now().month)
    tk.Spinbox(root, from_=1, to=12, textvariable=thang_var, width=5).pack()

    tk.Label(root, text="Nam:").pack(pady=(5, 0))
    nam_var = tk.IntVar(value=datetime.now().year)
    tk.Spinbox(root, from_=2020, to=2030, textvariable=nam_var, width=5).pack()

    tk.Label(root, text="Don vi giao dich:").pack(pady=(10, 0))
    dv_var = tk.StringVar(value="Vien Vat ly")
    tk.Entry(root, textvariable=dv_var, width=40).pack()

    tk.Label(root, text="Ma so don vi:").pack(pady=(5, 0))
    ms_var = tk.StringVar(value="1056734")
    tk.Entry(root, textvariable=ms_var, width=20).pack()

    def on_xuat():
        folder = folder_var.get().strip()
        if not os.path.isdir(folder):
            messagebox.showerror("Loi", "Thu muc khong ton tai.")
            return
        thang = thang_var.get()
        nam = nam_var.get()
        don_vi = dv_var.get().strip()
        ma_so_dv = ms_var.get().strip()

        data = load_salary_from_folder(folder, thang, nam)
        if not data:
            messagebox.showwarning("Canh bao", f"Khong tim thay du lieu luong thang {thang:02d}/{nam}.")
            return

        # Chon file xuat
        default_name = f"M20_thanh_toan_luong_{thang:02d}_{nam}.xlsx"
        out = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            initialfile=default_name,
            filetypes=[("Excel files", "*.xlsx")],
        )
        if not out:
            return

        try:
            export_m20_excel(
                data=data,
                thang=thang,
                nam=nam,
                don_vi=don_vi,
                ma_so_dv=ma_so_dv,
                tai_khoan_dv="",  # Khong luu tai khoan ngan hang
                noi_dung=f"Thanh toan luong thang {thang:02d}/{nam}",
                output_path=out,
            )
            messagebox.showinfo(
                "Thanh cong",
                f"Da xuat file M20:\n{out}\n\n"
                f"Tong: Vien chuc {len([r for r in data if r['loai'].lower() in ('bien che','vien chuc','cong chuc')])}, "
                f"Hop dong {len([r for r in data if r['loai'].lower() in ('hop dong','lao dong hop dong')])}, "
                f"Khac {len([r for r in data if r['loai'].lower() not in ('bien che','vien chuc','cong chuc','hop dong','lao dong hop dong')])}"
            )
        except Exception as e:
            messagebox.showerror("Loi", f"Khong xuat duoc file: {e}")

    btn_frame = tk.Frame(root)
    btn_frame.pack(pady=25)
    tk.Button(btn_frame, text="Xuat file Excel M20", command=on_xuat, bg="#4CAF50", fg="white", width=25).pack()
    tk.Button(btn_frame, text="Thoat", command=root.destroy, width=25).pack(pady=(5, 0))

    root.mainloop()


if __name__ == "__main__":
    main()
