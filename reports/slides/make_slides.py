"""Dung bo slide thuyet trinh cua nhom (TV6) tu khuon chung reports/slides/khuon_slide.pptx.

    python reports/slides/make_slides.py          # -> reports/slides/slide_nhom.pptx (+ .pdf neu co PowerPoint)

Slide dau tien: cong viec va % dong gop cua tung thanh vien (yeu cau mon hoc; dien ho ten va % truoc khi nop).
Moi thanh vien co 1-2 slide noi dung (ban nhap tu chuong cua tung nguoi; ai muon thay thi sua danh sach SLIDES).
Cau chuyen dung quanh mua 2024-25. So lieu lay tu du lieu tren may (data/business/, tag khoa v2026-11-30-2) va
reports/tv6/cau_chuyen_2024_25.json (python pipelines/06_dashboard.py --figures), de khop voi Chuong 6.
Xuat PDF: tu dong qua PowerPoint (Windows); khong co PowerPoint thi mo .pptx va Save As PDF.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Pt

R = Path(__file__).resolve().parents[1]           # reports/
ROOT = R.parent
sys.path.insert(0, str(ROOT / "src"))
TEMPLATE = R / "slides" / "khuon_slide.pptx"
OUT = R / "slides" / "slide_nhom.pptx"
FIG = R / "figures"

FONT = "Arial"
INK = RGBColor(0x22, 0x22, 0x22)
MUTED = RGBColor(0x66, 0x66, 0x66)
BLUE = RGBColor(0x00, 0x72, 0xB2)
ORANGE = RGBColor(0xE6, 0x9F, 0x00)
VERMILION = RGBColor(0xD5, 0x5E, 0x00)
GREEN = RGBColor(0x00, 0x9E, 0x73)
LIGHT = RGBColor(0xF2, 0xF5, 0xF8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


# ============================== So lieu ==============================

def numbers() -> dict:
    """So lieu dung trong slide, tinh tu du lieu nhu Chuong 6 (khong chep tay)."""
    os.environ.setdefault("FLUWATCH_DASHBOARD_LOCAL", "1")
    from fluwatch.dashboard import datasource as DS
    from fluwatch.dashboard import metrics as M
    from fluwatch.dashboard import style as S

    b = DS.load_bundle(DS.resolve_version())
    us = M.us_thresholds(b.thresholds)
    r = M.rollup(b.fw, b.dim_state, sorted(b.dim_state["state"]), us)
    k = M.kpi(r, "rate_flu")
    lv = M.current_levels(b.fw, b.last_week)["alert"].value_counts()
    _, ph = M.latest_phase(b.phase, sorted(b.dim_state["state"]))
    by = M.confirmed_by_week(b.fw, b.current_season)
    now, med, rank, n_s = M.onset_progress(b.milestones, sorted(b.dim_state["state"]), b.current_season, by)
    ev = b.model_eval
    t1, t2 = ev["targets"]["y_exceed_1w"]["models"], ev["targets"]["y_exceed_2w"]["models"]
    at = ev["backtest"]["alert_timing"]
    sh = b.shaman
    q = b.quality.get("rules", [])
    inj = M.parse_injection_summary(b.injection_md)
    ins = b.insights
    story = json.loads((R / "tv6" / "cau_chuyen_2024_25.json").read_text(encoding="utf-8"))
    fc = M.live_forecast(b.forecast)
    return {
        "S": S, "last_week": S.date(b.last_week), "season": b.current_season,
        "rate": S.num(k.value, 2), "wow": S.pct(k.wow), "ratio_ly": S.num(k.value / k.last_season, 1),
        "rising": M.weeks_rising(r[r["season"] == b.current_season]),
        "n_cao": int(lv.get("cao", 0)), "n_tb": int(lv.get("trung_binh", 0)), "n_thap": int(lv.get("thap", 0)),
        "n_started": int(ph.isin(["dang_len", "dinh", "dang_giam"]).sum()),
        "by": by, "onset_now": now, "onset_med": S.num(med, 0), "onset_rank": f"{rank}/{n_s}",
        "auc1": S.num(t1["full"]["auc"], 3), "auc1_ht": S.num(t1["hien_trang"]["auc"], 3),
        "auc2": S.num(t2["full"]["auc"], 3), "auc2_ht": S.num(t2["hien_trang"]["auc"], 3),
        "ppv1": S.num(t1["full"]["at_train_threshold"]["ppv"] * 100, 0),
        "bt": f"{at['states_alerted_by_first_high']}/{at['states_reached_high']}",
        "bt_lead": S.num(at["lead_weeks_median"], 0), "bt_false": at["states_alerted_but_never_high"],
        "sh_obs": S.num(abs(sh.get("t_obs", float("nan"))), 3), "sh_null": S.num(sh.get("t_null_mean"), 3),
        "sh_p": S.num(sh.get("p_one_sided"), 4), "sh_pairs": int(sh.get("n_pairs", 0)),
        "rules_ok": sum(1 for x in q if x["status"] == "DAT"), "rules_n": len(q),
        "inj": f"{inj.iloc[0]['bat_duoc']}/{inj.iloc[0]['so_loi']}" if len(inj) else "–",
        "rho": S.num(ins["spread_direction"]["rho_lat"], 2),
        "rho_seasons": f"{ins['spread_direction']['seasons_rho_lat_positive']}/{ins['spread_direction']['n_seasons']}",
        "geo": S.num(ins["cluster"]["geography"]["same_cluster_share"] * 100, 0),
        "geo_null": S.num(ins["cluster"]["geography"]["null_share"] * 100, 0),
        "fc_cao2": int((fc[fc["horizon"] == 2]["alert_level"] == "cao").sum()),
        "fc_exp2": S.num(fc[fc["horizon"] == 2]["prob_exceed"].sum(), 0),
        "story": story["describe"], "retro": story["retro_alert"], "version": "v2026-11-30-2",
    }


# ============================== Ve slide ==============================

def text(slide, x, y, w, h, lines, size=18, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         space=6):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for i, line in enumerate(lines if isinstance(lines, list) else [lines]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        run = p.add_run()
        run.text = line
        run.font.name, run.font.size, run.font.bold, run.font.color.rgb = FONT, Pt(size), bold, color
        p.space_after = Pt(space)
    return tb


def top_bar(slide, color=BLUE):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Emu(91440))
    s.fill.solid()
    s.fill.fore_color.rgb = color
    s.line.fill.background()


def footer(slide, n, who=""):
    text(slide, M, H - Emu(420000), Emu(6000000), Emu(300000), who, size=10, color=MUTED)
    text(slide, M, H - Emu(420000), W - 2 * M, Emu(300000),
         f"Dashboard giám sát và cảnh báo sớm mùa cúm · {n}", size=10, color=MUTED, align=PP_ALIGN.RIGHT)


def picture(slide, path: Path, x, y, w, h):
    """Chen hinh vua khung, giu ty le, can giua. Anh chup dashboard (tv6_trang*) cat bo thanh ben cho chu to hon."""
    if path.name.startswith("tv6_trang"):
        im = Image.open(path)
        im = im.crop((int(im.size[0] * 0.226), 0, im.size[0], im.size[1]))   # thanh ben = 22,4% be ngang
        path = Path(tempfile.gettempdir()) / f"slide_{path.name}"
        im.save(path)
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = int(iw * scale), int(ih * scale)
    slide.shapes.add_picture(str(path), x + (w - pw) // 2, y + (h - ph) // 2, pw, ph)


def new_slide(title, n, who="", notes=""):
    s = prs.slides.add_slide(BLANK)
    top_bar(s)
    text(s, M, Emu(230000), W - 2 * M, Emu(950000), title, size=24, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    footer(s, n, who)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def fig_slide(title, image, bullets, n, who, notes, source=""):
    s = new_slide(title, n, who, notes)
    top, h = Emu(1250000), Emu(4900000)
    wl = int((W - 2 * M) * 0.64)
    picture(s, FIG / image, M, top, wl, h)
    text(s, M + wl + Emu(250000), top + Emu(100000), W - 2 * M - wl - Emu(250000), h - Emu(400000),
         [f"• {b}" for b in bullets], size=15, space=10)
    if source:
        text(s, M + wl + Emu(250000), top + h - Emu(350000), W - 2 * M - wl - Emu(250000), Emu(350000), source,
             size=10, color=MUTED)
    return s


def wide_slide(title, image, caption, n, who, notes):
    s = new_slide(title, n, who, notes)
    picture(s, FIG / image, M, Emu(1200000), W - 2 * M, Emu(4800000))
    text(s, M, Emu(6050000), W - 2 * M, Emu(350000), caption, size=12, color=MUTED)
    return s


def two_cols(slide, left_head, left, right_head, right, y=Emu(1300000), size=15):
    """Hai cot chu, tieu de cot dam mau xanh."""
    cw = int((W - 2 * M) * 0.48)
    for k, (head, items) in enumerate(((left_head, left), (right_head, right))):
        x = M + k * int((W - 2 * M) * 0.52)
        text(slide, x, y, cw, Emu(450000), head, size=size + 2, bold=True, color=BLUE)
        text(slide, x, y + Emu(500000), cw, Emu(4200000), [f"• {i}" for i in items], size=size, space=10)


def section(title, sub, n):
    s = prs.slides.add_slide(BLANK)
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BLUE
    bg.line.fill.background()
    text(s, M, Emu(2500000), W - 2 * M, Emu(900000), title, size=36, bold=True, color=WHITE)
    text(s, M, Emu(3450000), W - 2 * M, Emu(700000), sub, size=18, color=WHITE)
    return s


def table(slide, rows, x, y, w, h, widths, size=13, header_fill=BLUE):
    t = slide.shapes.add_table(len(rows), len(rows[0]), x, y, w, h).table
    for j, frac in enumerate(widths):
        t.columns[j].width = int(w * frac)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.text = val
            for p in c.text_frame.paragraphs:
                for r_ in p.runs:
                    r_.font.name, r_.font.size = FONT, Pt(size + (1 if i == 0 else 0))
                    r_.font.bold = i == 0
                    r_.font.color.rgb = WHITE if i == 0 else INK
            c.fill.solid()
            c.fill.fore_color.rgb = header_fill if i == 0 else (LIGHT if i % 2 else WHITE)
    return t


def flow(slide, steps, y, n_color=BLUE):
    """So do luong du lieu: cac hop noi bang mui ten."""
    k = len(steps)
    gap = Emu(180000)
    bw = int((W - 2 * M - gap * (k - 1)) / k)
    for i, (head, body) in enumerate(steps):
        x = M + i * (bw + gap)
        box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, bw, Emu(1650000))
        box.fill.solid()
        box.fill.fore_color.rgb = LIGHT
        box.line.color.rgb = n_color
        text(slide, x + Emu(60000), y + Emu(60000), bw - Emu(120000), Emu(400000), head, size=15, bold=True,
             color=n_color)
        text(slide, x + Emu(60000), y + Emu(480000), bw - Emu(120000), Emu(1150000), body, size=12, space=2)
        if i < k - 1:
            a = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, x + bw + Emu(20000), y + Emu(700000), gap - Emu(40000),
                                       Emu(250000))
            a.fill.solid()
            a.fill.fore_color.rgb = n_color
            a.line.fill.background()


# ============================== Bo slide ==============================

def build(N: dict):
    st = N["story"]
    rt = N["retro"]
    n = 0

    def nx():
        nonlocal n
        n += 1
        return n

    # 1. Phan cong va % dong gop (yeu cau mon hoc: slide dau tien)
    s = prs.slides.add_slide(BLANK)
    nx()
    top_bar(s)
    text(s, M, Emu(200000), W - 2 * M, Emu(600000), "Hệ thống dashboard giám sát và cảnh báo sớm mùa cúm theo bang ở Mỹ",
         size=24, bold=True)
    text(s, M, Emu(780000), W - 2 * M, Emu(400000), "Phân công công việc và mức đóng góp", size=17, bold=True, color=BLUE)
    rows = [("Thành viên", "Vai trò", "Công việc chính", "Đóng góp"),
            ("TV1 · Đặng Trung Hiếu", "Thu thập, tự động hóa, bảo toàn dữ liệu; điều phối",
             "9 nguồn dữ liệu; server tự động hằng tuần (GitHub Actions); sha256, tag phiên bản, sao lưu, khôi phục; "
             "tích hợp TV2–TV5; duyệt PR; ghép báo cáo; Chương 0, 1, 2.1", "20%"),
            ("TV2 · Nguyễn Quang Kiên", "Kho dữ liệu, chất lượng",
             "clean/, business/ star schema, DuckDB OLAP; 28 quy tắc chất lượng 4 mức; kiểm tra trên dữ liệu chèn lỗi; "
             "từ điển dữ liệu, lineage; Chương 2.2–2.4", "16%"),
            ("TV3 · Đào Duy Anh", "Mùa vụ, EDA, phân cụm",
             "Mức nền, khởi phát có điều kiện xét nghiệm, đỉnh, độ nặng; EDA; phân cụm bang; Kruskal-Wallis (RQ1–RQ3); "
             "Chương 3", "16%"),
            ("TV4 · Nguyễn Trọng Dũng", "Giả lập, yếu tố ảnh hưởng; quản lý tiến độ",
             "Bảng bằng chứng; tương quan trễ; kiểm chứng Shaman; Negative Binomial + LR test; giả lập kiểm tra phương "
             "pháp; dữ liệu chèn lỗi; what-if (RQ4); Chương 4", "16%"),
            ("TV5 · Bùi Công Hoan", "Mô hình cảnh báo",
             "Logistic vượt ngưỡng 1–2 tuần và khởi phát; ROC/AUC, DeLong, calibration, Hosmer-Lemeshow; backtest như "
             "lúc công bố (RQ5); Chương 5", "16%"),
            ("TV6 · Đinh Bảo Long", "Dashboard, kể chuyện",
             "Dashboard Streamlit 5 trang + Phương pháp, tự cập nhật từ Hugging Face; câu chuyện 2024-25; Chương 6, "
             "Kết luận; slide", "16%")]
    table(s, rows, M, Emu(1250000), W - 2 * M, Emu(4900000), [0.17, 0.19, 0.55, 0.09], size=12)
    footer(s, n)
    s.notes_slide.notes_text_frame.text = ("Yêu cầu môn học: slide đầu tiên ghi công việc và % đóng góp từng người. "
                                           "% đóng góp nhóm chốt ngày 01/12/2026, khớp bảng trong Tóm tắt báo cáo.")

    # 2. Bai toan
    s = new_slide("Cán bộ y tế cần biết sớm: mùa cúm đã đến chưa, nặng đến đâu, sắp tới ra sao", nx(), "TV1",
                  "Bài toán và người dùng. Mỗi câu hỏi nghiên cứu ứng với một trang dashboard.")
    two_cols(s, "5 câu hỏi nghiên cứu",
             ["RQ1. Mùa cúm đã bắt đầu chưa, đang ở giai đoạn nào?",
              "RQ2. Năm nay sớm hay muộn, nhẹ hay nặng so với các mùa trước?",
              "RQ3. Bang nào lên trước, bang nào giống nhau, cúm lan đi đâu?",
              "RQ4. Độ ẩm, PM2.5, vaccine, kỳ nghỉ lễ đi kèm mùa cúm thế nào, trễ bao nhiêu tuần?",
              "RQ5. 1–2 tuần tới có vượt ngưỡng báo động không, cần chuẩn bị gì?"],
             "Phạm vi và người dùng",
             ["50 bang + DC, theo tuần MMWR, 2010 → 21/11/2026",
              "9 nguồn: ILINet, NHSN, NSSP, xét nghiệm, FluSurv, nước thải, vaccine, thời tiết, PM2.5",
              "Cán bộ y tế dự phòng cấp bang (tương đương CDC tỉnh)", "Quản lý bệnh viện lên kế hoạch giường bệnh"])

    # 3-5. Du lieu
    section("Phần 1 · Dữ liệu", "Thu thập tự động, bảo toàn dữ liệu thô (TV1) · Kho dữ liệu và chất lượng (TV2)", nx())
    s = new_slide("Dữ liệu tự cập nhật mỗi thứ Bảy; mọi tệp thô được lưu nguyên trạng và kiểm chứng", nx(), "TV1",
                  "Server tự động: GitHub Actions chạy crawl_cdc.yml và weekly_update.yml mỗi thứ Bảy; dữ liệu đẩy lên "
                  "Hugging Face, gắn tag phiên bản, sao lưu sang repo riêng tư.")
    flow(s, [("9 nguồn", "Delphi API (ILINet, NHSN, NSSP, xét nghiệm, FluSurv, NWSS), CDC qua GitHub Actions (nước thải, "
                         "vaccine), Open-Meteo, EPA"),
             ("raw/", "Lưu nguyên trạng theo ngày tải; manifest ghi URL, thời điểm, sha256; chỉ thêm, không ghi đè"),
             ("clean/ → business/", "Mỗi nguồn một bảng chuẩn hóa; star schema fact_flu_week, dim_*; DuckDB OLAP"),
             ("Phân tích", "Mốc mùa (TV3), yếu tố (TV4), mô hình cảnh báo (TV5) chạy lại mỗi tuần"),
             ("Dashboard", "Đọc thẳng từ Hugging Face, tự cập nhật (TV6)")], Emu(1450000))
    text(s, M, Emu(3400000), W - 2 * M, Emu(2500000),
         ["• Kiểm tra toàn vẹn manifest ↔ tệp ↔ Hugging Face; tag phiên bản mỗi lần cập nhật; bản sao lưu riêng tư; "
          "chạy thử khôi phục đạt 6/6 bảng",
          "• Nguồn CDC bị chặn từ Việt Nam được tải qua máy chủ GitHub ở Mỹ",
          "• Cổng chất lượng: audit và quy tắc mức lỗi không đạt thì không đẩy dữ liệu lên"], size=15, space=10)
    fig_slide(f"Kho star schema; {N['rules_ok']}/{N['rules_n']} quy tắc chất lượng đạt, kiểm tra độc lập còn tìm ra "
              "lỗ hổng thật", "tv6_trang6_suc_khoe_du_lieu.png",
              ["fact_flu_week: 51 bang × 882 tuần, 90 cột; dim_state, dim_time, dim_source; DuckDB cho roll-up, drill-down",
               "28 quy tắc ở 4 mức: giá trị, bản ghi, quan hệ, nhiều bảng; tổng 51 bang khớp từng ca với số toàn quốc",
               f"Bộ dữ liệu chèn lỗi của TV4: bắt {N['inj']} lỗi, 0 báo động giả",
               "52 lỗi lọt đều là num_ili: bộ quy tắc chưa đối chiếu num_ili với ili_pct"],
              nx(), "TV2", "Ảnh: trang Sức khỏe dữ liệu trên dashboard. Nhấn mạnh: kiểm tra do người khác dựng lỗi "
                           "đã tìm ra lỗ hổng mà bộ lỗi tự sinh không thấy.")

    # 6-10. Mua vu, yeu to
    section("Phần 2 · Mùa vụ và yếu tố ảnh hưởng", "Mốc mùa, EDA, phân cụm (TV3) · Độ ẩm, PM2.5, vaccine (TV4)", nx())
    fig_slide(f"Mùa {N['season']} đến sớm: {N['onset_now']} bang khởi phát đến tuần {N['by']}, sớm thứ "
              f"{N['onset_rank']} mùa", "tv3_season_overlay.png",
              [f"Cùng thời điểm các mùa trước: trung vị {N['onset_med']} bang",
               "Khởi phát = 3 tuần liên tiếp trên mức nền, kèm xét nghiệm dương tính ≥ 2% (tránh khởi phát giả do COVID, RSV)",
               "Một định nghĩa chung cho cả nhóm: TV4, TV5 dùng lại"],
              nx(), "TV3", "Số liệu đến tuần 21/11/2026 (tag khóa v2026-11-30-2).", "Nguồn: Chương 3")
    fig_slide(f"Cúm lan từ Nam lên Bắc (ρ = {N['rho']}, lặp lại {N['rho_seasons']} mùa); bang láng giềng có nhịp "
              "giống nhau", "tv3_onset_latitude.png",
              ["Không theo hướng Đông – Tây (kinh độ p = 0,21)",
               f"Phân cụm không dùng tọa độ vẫn ra cụm liền nhau: {N['geo']}% bang cùng cụm với láng giềng "
               f"(ngẫu nhiên {N['geo_null']}%)",
               "ILI là tín hiệu báo sớm nhất: nửa đỉnh trước nhập viện 2,5 tuần"],
              nx(), "TV3", "", "Nguồn: Chương 3")
    fig_slide(f"Độ ẩm thấp bất thường 2–4 tuần trước khởi phát (kiểm chứng Shaman, p = {N['sh_p']})",
              "tv4_shaman_permutation.png",
              [f"{N['sh_pairs']} cặp bang-mùa, 48 bang lục địa + DC",
               f"Trước khởi phát: −{N['sh_obs']} g/m³; tuần ngẫu nhiên: +{N['sh_null']} g/m³",
               "Kết luận phụ thuộc định nghĩa khởi phát: bỏ điều kiện xét nghiệm thì mất tín hiệu (p = 0,30)"],
              nx(), "TV4", "Kiểm định hoán vị 10.000 lần.", "Nguồn: Chương 4 [Shaman et al. 2010]")
    fig_slide("Độ ẩm cao → ILI thấp; PM2.5 cao → ILI cao; vaccine chưa đủ bằng chứng", "tv4_forest_rate_ratio.png",
              ["Negative Binomial: offset số bệnh nhân, hiệu ứng cố định bang, mùa, tuần trong mùa",
               "RR độ ẩm 0,975–0,981 (trễ 1–4 tuần); PM2.5 1,06–1,08 / 10 µg/m³",
               "Vaccine RR 1,007 (KTC 0,85–1,20); nghỉ lễ 1,107 do mẫu số giảm",
               "Giả lập: KTC thường báo nhầm 18%, KTC theo cụm bang 8%"],
              nx(), "TV4", "Trục log; KTC 95% từ sai số chuẩn cụm theo bang.", "Nguồn: Chương 4")

    # 11-13. Canh bao
    section("Phần 3 · Cảnh báo sớm", "Mô hình logistic, ROC, calibration, backtest (TV5)", nx())
    fig_slide(f"Mô hình hơn mô hình nền hiện trạng: AUC {N['auc1']} so với {N['auc1_ht']} (1 tuần), {N['auc2']} so với "
              f"{N['auc2_ht']} (2 tuần)", "tv5_roc_compare.png",
              ["Huấn luyện 2022-23 → 2024-25, kiểm tra trên mùa 2025-26",
               "Thêm nước thải, cấp cứu không cải thiện (DeLong p = 0,35; 0,26)",
               "Báo khởi phát: logistic (0,833) không hơn tỷ số ILI/mức nền (0,845; p = 0,66), kết quả âm tính trung thực"],
              nx(), "TV5", "", "Nguồn: Chương 5")
    fig_slide(f"Với số liệu đúng như lúc công bố, {N['bt']} bang được cảnh báo trước hoặc đúng tuần lên mức Cao",
              "tv5_backtest_timeline.png",
              [f"Sớm trung vị {N['bt_lead']} tuần; {N['bt_false']} bang báo động nhưng không lên Cao",
               "Số sơ bộ chỉ làm AUC giảm 0,002–0,004",
               "Thiếu ILI lúc công bố → tự lùi về mô hình chỉ nhập viện"],
              nx(), "TV5", "Backtest dùng lịch sử sửa số của Delphi.", "Nguồn: Chương 5")

    # 14-18. Dashboard va cau chuyen 2024-25
    section("Phần 4 · Dashboard và câu chuyện mùa 2024-25", "Đưa kết quả đến cán bộ y tế (TV6)", nx())
    fig_slide(f"Tuần {N['last_week']}: {N['n_started']}/51 bang đã vào mùa cúm, {N['n_tb']} bang mức Trung bình, "
              f"{N['n_cao']} bang mức Cao", "tv6_trang1_hien_tai.png",
              ["5 trang ↔ RQ1–RQ5, trang Phương pháp cho người làm mô hình",
               "Đọc thẳng từ Hugging Face, tự cập nhật mỗi thứ Bảy; khóa được đúng bản số liệu",
               "Tile map, Okabe-Ito, mức cảnh báo = màu + ○◐● + chữ; sơ bộ nét đứt",
               "Tiêu đề là câu kết luận, tính lại từ số liệu"],
              nx(), "TV6", f"Nhập viện {N['rate']}/100.000, {N['wow']} so với tuần trước, tăng {N['rising']} tuần liên tiếp, "
                           f"gấp {N['ratio_ly']} lần cùng kỳ. Demo trực tiếp nếu có mạng.")
    fig_slide(f"Mùa 2024-25 khởi phát muộn nhưng nặng nhất kể từ khi có NHSN: đỉnh {st['peak_n_high']}/51 bang mức Cao",
              "tv6_trang3_dia_ly_2024_25.png",
              [f"Khởi phát trung vị tuần {int(st['onset_median_week'])} (mùa trước: tuần {int(st['onset_median_history'])})",
               f"Đỉnh {N['S'].date(st['peak_week'])}: {N['S'].num(st['peak_rate'], 1)}/100.000 dân, sau đợt 1 ngày "
               f"{N['S'].date(st['first_wave_week'])}",
               f"{N['S'].num(st['hosp_total'], 0)} ca nhập viện, gấp {N['S'].num(st['hosp_total'] / st['hosp_by_season']['2023-24'], 1)}"
               " lần 2023-24",
               "Lan theo bậc thang: AZ, NJ, CA (tuần 5) → WY, WV, MT (tuần 19)"],
              nx(), "TV6", "Bài học: khởi phát muộn không có nghĩa là mùa nhẹ.")
    wide_slide(f"Nếu dashboard đã chạy: {rt['states_alerted_by_first_high']}/{rt['states_reached_high']} bang được cảnh "
               f"báo trước hoặc đúng tuần lên mức Cao (sớm trung vị {N['S'].num(rt['lead_weeks_median'], 0)} tuần)",
               "tv6_cau_chuyen_2024_25.png",
               "Mô hình của TV5 chỉ học 2022-23, 2023-24 rồi dự báo 2024-25 (số liệu đã sửa, là cận trên của thực tế).",
               nx(), "TV6", "Đường xanh (đã nhận cảnh báo) luôn đi trước đường đỏ cam (đã lên mức Cao).")
    fig_slide(f"Cảnh báo đi kèm hành động, và nói thẳng về báo động giả: {N['fc_cao2']} bang báo Cao, kỳ vọng "
              f"~{N['fc_exp2']} bang thật sự vượt", "tv6_trang5_canh_bao.png",
              ["Ngưỡng chọn để bắt ~95% tuần vượt ngưỡng",
               f"Cứ 100 lần báo Cao trước 1 tuần thì ~{N['ppv1']} lần đúng",
               "Bảng hành động: truyền thông, tiêm chủng, giường bệnh, giám sát",
               "What-if vaccine (giả lập): chưa đủ bằng chứng ILI giảm"],
              nx(), "TV6", "Mức cảnh báo đáng tin hơn con số phần trăm ở tầm 2 tuần (Chương 5).")

    # 19-21. Ket luan
    s = new_slide("Kết luận: trả lời 5 câu hỏi nghiên cứu", nx(), "TV6", "Mỗi RQ một câu, số liệu tag khóa v2026-11-30-2.")
    rows = [("RQ", "Câu trả lời"),
            ("RQ1", f"{N['n_started']}/51 bang đã khởi phát, đang lên; {N['n_cao']} bang mức Cao (tuần {N['last_week']})"),
            ("RQ2", f"Đến sớm (sớm thứ {N['onset_rank']} mùa); độ nặng chưa kết luận: 2024-25 khởi phát muộn vẫn nặng nhất"),
            ("RQ3", f"Lan Nam → Bắc (ρ = {N['rho']}); bang láng giềng thường cùng cụm ({N['geo']}% so với "
                    f"ngẫu nhiên {N['geo_null']}%)"),
            ("RQ4", "Độ ẩm thấp bất thường trước 1–4 tuần, PM2.5 cao; vaccine chưa đủ bằng chứng"),
            ("RQ5", f"AUC {N['auc1']} (1 tuần), {N['auc2']} (2 tuần); {N['bt']} bang được cảnh báo kịp, sớm ~1 tuần")]
    table(s, rows, M, Emu(1350000), W - 2 * M, Emu(4300000), [0.1, 0.9], size=15)
    s = new_slide("Liên hệ Việt Nam: chuyển được phương pháp và hạ tầng, không chép được hệ số", nx(), "TV6",
                  "Thai et al. 2015 (Epidemics): ở Việt Nam độ ẩm cao đi kèm ILI tăng, ngược vùng ôn đới.")
    two_cols(s, "Khác biệt cần tính đến",
             ["Ở Việt Nam, độ ẩm tuyệt đối CAO đi kèm ILI tăng (Thai et al. 2015); ở Mỹ ngược lại",
              "Miền Bắc có mùa đông lạnh, miền Nam nhiệt đới: phải ước lượng lại theo vùng",
              "Tết làm lượt khám thường quy giảm → ILI% tăng giả: đánh dấu tuần Tết, đọc kèm xét nghiệm",
              "Chưa có số nhập viện theo tỉnh, theo tuần công khai như NHSN"],
             "Dùng lại được",
             ["Thu thập tự động, lưu dữ liệu thô kèm nhật ký, cổng chất lượng",
              "Khởi phát có điều kiện xét nghiệm (COVID-19, RSV cùng lưu hành)",
              "Tile map 34 tỉnh, thành (Nghị quyết 202/2025/QH15); dữ liệu thời tiết Open-Meteo phủ toàn cầu",
              "Bước đầu: thí điểm vài tỉnh với ILI + xét nghiệm + thời tiết, rồi backtest trước khi dùng"])
    s = prs.slides.add_slide(BLANK)
    nx()
    top_bar(s)
    text(s, M, Emu(2000000), W - 2 * M, Emu(900000), "Cảm ơn thầy và các bạn đã lắng nghe", size=34, bold=True,
         align=PP_ALIGN.CENTER)
    text(s, M, Emu(3100000), W - 2 * M, Emu(1600000),
         ["Dashboard: (điền địa chỉ Streamlit Cloud)", "Dữ liệu: huggingface.co/datasets/DragonBornRay/FluDataset",
          "Chạy lại toàn bộ: python pipelines/01_ingest.py … 06_dashboard.py"], size=17, color=MUTED,
         align=PP_ALIGN.CENTER)
    footer(s, n)


def export_pdf(pptx: Path) -> Path | None:
    """Xuat PDF bang PowerPoint (Windows). Khong co PowerPoint thi bo qua."""
    if os.name != "nt":
        return None
    pdf = pptx.with_suffix(".pdf")
    ps = (f"$p = New-Object -ComObject PowerPoint.Application; "
          f"$d = $p.Presentations.Open('{pptx}', $true, $false, $false); "
          f"$d.SaveAs('{pdf}', 32); $d.Close(); $p.Quit()")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    return pdf if r.returncode == 0 and pdf.exists() else None


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    prs = Presentation(TEMPLATE)
    ids = prs.slides._sldIdLst            # xoa slide mau, giu kich thuoc va phong cua khuon
    for sid in list(ids):
        prs.part.drop_rel(sid.rId)
        ids.remove(sid)
    W, H = prs.slide_width, prs.slide_height
    M = Emu(457200)
    BLANK = prs.slide_layouts[6]
    build(numbers())
    prs.save(OUT)
    print("Ghi", OUT.relative_to(ROOT).as_posix(), f"({len(prs.slides)} slide)")
    pdf = export_pdf(OUT)
    print("Ghi", pdf.relative_to(ROOT).as_posix() if pdf else "PDF: không có PowerPoint, mở .pptx rồi Save As PDF")
