#!/usr/bin/env python3
"""So sánh phương án đầu tư: NPV, IRR, thời gian hoàn vốn, độ nhạy.

python dau_tu.py dong_tien.csv --lai-suat 12 -o dau_tu.xlsx
Cột: phuong_an, nam, thu, chi   (năm 0 = lúc bỏ vốn, không chiết khấu)
"""
import argparse

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from xlsx_chung import (NEN_NHAP, NEN_NHOM, TIEN, LoiDuLieu, an_toan, chay, chu, doc_bang, ghi_canh_bao, ghi_hang, hang_tieu_de, luu, so,
                        tieu_de, trang_in)


def npv(r, cf):
    return sum(x / (1 + r) ** t for t, x in enumerate(cf))


def irr(cf):
    """None nếu dòng tiền không đổi dấu đúng một lần (IRR không có hoặc không duy nhất)."""
    dau = [x > 0 for x in cf if x]
    if sum(a != b for a, b in zip(dau, dau[1:])) != 1:
        return None
    lo, hi = -0.99, 10.0
    if npv(lo, cf) * npv(hi, cf) > 0:
        return None
    for _ in range(200):
        m = (lo + hi) / 2
        if npv(lo, cf) * npv(m, cf) <= 0:
            hi = m
        else:
            lo = m
    return (lo + hi) / 2


def hoan_von(cf):
    """Số năm, nội suy trong năm; None nếu chưa hoàn vốn hoặc lại âm về sau."""
    lk, kq = 0.0, None
    for t, x in enumerate(cf):
        truoc, lk = lk, lk + x
        if lk >= 0 and truoc < 0:
            kq = t - 1 + -truoc / x
        elif lk < 0:
            kq = None
    return kq


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("bang")
    p.add_argument("--lai-suat", type=float, required=True, help="%% chiết khấu mỗi năm")
    p.add_argument("-o", "--ra", default="dau_tu.xlsx")
    a = p.parse_args()
    if not 0 <= a.lai_suat <= 100:
        p.error("lãi suất phải trong 0-100")
    pa = {}
    for d in doc_bang(a.bang, ["phuong_an", "nam", "thu", "chi"]):
        n = so(d, "nam")
        o = pa.setdefault(chu(d, "phuong_an"), {})
        if n != int(n) or n > 50 or int(n) in o:
            raise LoiDuLieu(f"Dòng {d['_hang']}: năm phải là số nguyên 0-50 và không lặp trong cùng phương án")
        o[int(n)] = (so(d, "thu", 0.0), so(d, "chi", 0.0))
    N = max(max(v) for v in pa.values())
    r = a.lai_suat / 100

    wb = Workbook()
    ws = wb.active
    ws.title = "So sánh"
    tieu_de(ws, "SO SÁNH PHƯƠNG ÁN", 11)
    ghi_hang(ws, 2, ["Lãi suất chiết khấu", r], {2: "0.0%"})
    ws["B2"].fill = NEN_NHAP
    hang_tieu_de(ws, 4, ["Phương án", "NPV", "IRR", "Hoàn vốn (năm)", "NPV: thu -10%", "NPV: thu -20%", "NPV: chi +10%", "Số năm", "NPV: thu -15%", "NPV: chậm 1 năm", "NPV: cả ba"],
                 [36, 20, 10, 12, 20, 20, 20, 9, 20, 20, 20])
    ct = wb.create_sheet("Dòng tiền")
    hang_tieu_de(ct, 1, ["Phương án", "Khoản"] + [f"Năm {t}" for t in range(N + 1)], [36, 10] + [17] * (N + 1))
    cuoi = get_column_letter(3 + N)
    ket, cb = [], []
    nho = max(abs(x) for v in pa.values() for t in v.values() for x in t) < 1000  # nhập theo tỷ: cần số lẻ
    dtien, le = ("#,##0.00", 2) if nho else (TIEN, 0)
    for k, (ten, v) in enumerate(pa.items()):
        thu = [v.get(t, (0, 0))[0] for t in range(N + 1)]
        chi = [v.get(t, (0, 0))[1] for t in range(N + 1)]
        h = 2 + 3 * k
        cot = [get_column_letter(3 + t) for t in range(N + 1)]
        dd = {j: TIEN for j in range(3, 4 + N)}
        ghi_hang(ct, h, [an_toan(ten), "Thu", *thu], dd)
        ghi_hang(ct, h + 1, [None, "Chi", *chi], dd)
        ghi_hang(ct, h + 2, [None, "Thuần"] + [f"={c}{h}-{c}{h + 1}" for c in cot], dd, dam=True, nen=NEN_NHOM)
        pv = lambda x: f"'Dòng tiền'!C{x}" + (f"+NPV($B$2,'Dòng tiền'!D{x}:{cuoi}{x})" if N else "")  # noqa: E731
        cf = [x - y for x, y in zip(thu, chi)]
        i, hv = irr(cf), hoan_von(cf)
        kb = [npv(r, cf), *(npv(r, [x * f - y * g for x, y in zip(thu, chi)]) for f, g in ((0.9, 1), (0.8, 1), (1, 1.1), (0.85, 1)))]
        # Chậm 1 năm: chi giữ nguyên thời điểm, toàn bộ khoản thu lùi một năm.
        lui = [0.0, *thu]
        kb += [npv(r, [x * f - y * g for x, y in zip(lui, [*chi, 0.0])]) for f, g in ((1, 1), (0.85, 1.1))]
        kb = [round(x, le) + 0.0 for x in kb]
        ghi_hang(ws, 5 + k, [an_toan(ten), f"={pv(h + 2)}", i if i is not None else "không xác định", hv if hv is not None else "chưa hoàn vốn",
                             f"=0.9*({pv(h)})-({pv(h + 1)})", f"=0.8*({pv(h)})-({pv(h + 1)})", f"=({pv(h)})-1.1*({pv(h + 1)})", max(v),
                             f"=0.85*({pv(h)})-({pv(h + 1)})", f"=({pv(h)})/(1+$B$2)-({pv(h + 1)})", f"=0.85*({pv(h)})/(1+$B$2)-1.1*({pv(h + 1)})"],
                 {2: dtien, 3: "0.0%", 4: "0.0", 5: dtien, 6: dtien, 7: dtien, 9: dtien, 10: dtien, 11: dtien})
        ket.append((ten, kb, i, hv))
        if kb[0] > 0 > min(kb[1], kb[3]):
            cb.append(f"{ten}: NPV đổi dấu khi thu giảm 10% hoặc chi tăng 10%, phương án mong manh")
        if 0 not in v:
            cb.append(f"{ten}: không có dữ liệu năm 0")
    if len({max(v) for v in pa.values()}) > 1:
        cb.append("Các phương án có số năm khác nhau; quy về cùng kỳ trước khi so NPV")
    ghi_canh_bao(ws, 6 + len(pa), cb)
    trang_in(ws)
    trang_in(ct)
    luu(wb, a.ra)

    print(f"Đã ghi {a.ra}")
    for ten, kb, i, hv in sorted(ket, key=lambda x: -x[1][0]):
        print(f"  {ten}: NPV {kb[0]:,.{le}f}; IRR {'không xác định' if i is None else f'{i * 100:.1f}%'}; "
              f"hoàn vốn {'chưa' if hv is None else f'{hv:.1f} năm'}; thu -10%: {kb[1]:,.{le}f}; thu -15%: {kb[4]:,.{le}f}; thu -20%: {kb[2]:,.{le}f}; chi +10%: {kb[3]:,.{le}f}; "
              f"chậm 1 năm: {kb[5]:,.{le}f}; thu -15%, chi +10% và chậm 1 năm: {kb[6]:,.{le}f}")


if __name__ == "__main__":
    chay(main)
