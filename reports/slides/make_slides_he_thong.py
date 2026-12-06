"""Bo slide thuyet trinh ve he thong (TV6), dung tu khuon chung reports/slides/khuon_slide.pptx.

    python reports/slides/make_slides_he_thong.py            # -> reports/slides/slide_he_thong.pptx (+ .pdf)
    python reports/slides/make_slides_he_thong.py --chup     # chup lai trang Dia ly mua hien tai roi dung slide
    python reports/slides/make_slides_he_thong.py --no-pdf   # khong xuat PDF

Thu tu theo yeu cau mon hoc: slide 1 la cong viec va % dong gop tung thanh vien (dien MEMBERS ben duoi);
1 Tong quan, 2 Nguon du lieu, 3 Tien xu ly va kiem dinh, 4 Luu tru, 5 Phan tich va mo hinh (phan bo sung),
6 Giao dien va storytelling, 7 Ket luan.

So lieu khong chep tay: doc tu file tren may (data/business/ cua tag v2026-11-30-2, data/clean/_clean_log.json,
data/reference/, reports/data_quality/, reports/tv4/, reports/tv6/cau_chuyen_2026_27.json, docs/ do pipelines sinh
ra), cung ban voi Chuong 3-7; rieng nhat ky raw/manifest.jsonl tai dung tag tu Hugging Face vao cache (khong ghi de
data/), mat mang thi doc data/raw/manifest.jsonl. Anh dashboard: reports/figures/tv6_trang*.png (pipelines/06_dashboard.py
--figures); rieng trang Dia ly cua mua hien tai chup rieng cho slide vao reports/slides/hinh/ (--chup).
Xuat PDF qua PowerPoint (Windows): mo ban sao an, khong dong cua so PowerPoint dang mo cua nguoi dung.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import pandas as pd
from lxml import etree
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

R = Path(__file__).resolve().parents[1]           # reports/
ROOT = R.parent
sys.path.insert(0, str(ROOT / "src"))
TEMPLATE = R / "slides" / "khuon_slide.pptx"
OUT = R / "slides" / "slide_he_thong.pptx"
HINH = R / "slides" / "hinh"
FIG = R / "figures"
DATA = ROOT / "data"
DOCS = ROOT / "docs"

# ============================== Dien truoc khi trinh bay ==============================
# Slide dau tien (yeu cau mon hoc): ho ten va % dong gop, tong 100%.
MEMBERS = [
    ("TV1 · Đặng Trung Hiếu", "Thu thập, tự động hóa, bảo toàn dữ liệu; điều phối",
     "9 nguồn dữ liệu; 2 workflow GitHub Actions chạy mỗi thứ Bảy; nhật ký sha256, tag phiên bản, sao lưu, "
     "khôi phục; tích hợp pipeline; ghép báo cáo", "20%"),
    ("TV2 · Nguyễn Quang Kiên", "Kho dữ liệu, chất lượng dữ liệu",
     "clean/, star schema business/, DuckDB OLAP; 28 quy tắc chất lượng 4 mức; kiểm tra trên dữ liệu chèn lỗi; "
     "từ điển dữ liệu, lineage", "16%"),
    ("TV3 · Đào Duy Anh", "Mùa vụ, EDA, phân cụm (RQ1–RQ3)",
     "Mức nền, khởi phát có điều kiện xét nghiệm, đỉnh, độ nặng; EDA; phân cụm Ward; Kruskal-Wallis", "16%"),
    ("TV4 · Nguyễn Trọng Dũng", "Giả lập, yếu tố ảnh hưởng (RQ4)",
     "Tương quan trễ; kiểm chứng Shaman; Negative Binomial; giả lập kiểm tra phương pháp; dữ liệu chèn lỗi; "
     "what-if; quản lý tiến độ", "16%"),
    ("TV5 · Bùi Công Hoan", "Mô hình cảnh báo (RQ5)",
     "Logistic vượt ngưỡng 1–2 tuần và khởi phát; ROC/AUC, DeLong, hiệu chỉnh, Hosmer-Lemeshow; backtest như "
     "lúc công bố", "16%"),
    ("TV6 · Đinh Bảo Long", "Dashboard, kể chuyện bằng dữ liệu",
     "Dashboard Streamlit 5 trang + trang Phương pháp, tự cập nhật từ Hugging Face; câu chuyện mùa 2026-27; "
     "Chương 6, Kết luận; slide", "16%"),
]
DASHBOARD_URL = "(điền địa chỉ dashboard trên Streamlit Cloud)"
DATA_TAG = "v2026-11-30-2"
HF_REPO_ID = "DragonBornRay/FluDataset"
HF_DATASET = f"huggingface.co/datasets/{HF_REPO_ID}"
REPO = "github.com/darrelle142/it5425-biomed-flu"
# Thanh vien phu trach tung phan (ghi tren slide mo dau moi phan)
OWNERS = {1: "cả nhóm", 2: "TV1", 3: "TV2 (dữ liệu chèn lỗi: TV4)", 4: "TV2 (Hugging Face, tag, sao lưu: TV1)",
          5: "TV3, TV4, TV5", 6: "TV6", 7: "cả nhóm"}

# ============================== Mau, chu (khop khuon) ==============================
FONT = "Arial"
MONO = "Consolas"
INK = RGBColor(0x22, 0x22, 0x22)
MUTED = RGBColor(0x66, 0x66, 0x66)
BLUE = RGBColor(0x00, 0x72, 0xB2)
ORANGE = RGBColor(0xE6, 0x9F, 0x00)
VERMILION = RGBColor(0xD5, 0x5E, 0x00)
SKY = RGBColor(0x56, 0xB4, 0xE9)
GREEN = RGBColor(0x00, 0x9E, 0x73)
LIGHT = RGBColor(0xF2, 0xF5, 0xF8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xC9, 0xD3, 0xDD)
GRID = RGBColor(0xE3, 0xE7, 0xEB)
PALE_BLUE = RGBColor(0xDC, 0xEB, 0xF6)

FOOTER = "Dashboard giám sát và cảnh báo sớm mùa cúm"
SW, SH = 13.333, 7.5          # kich thuoc slide (in)
M = 0.5                       # le
CW = SW - 2 * M               # be ngang vung noi dung
TOP = 1.32                    # dinh vung noi dung (duoi tieu de)
BOTTOM = 6.86                 # day vung noi dung (tren chan trang)

# Trang Dia ly cua mua hien tai: chup rieng (viewport 1500 x 2100, x2), ghep 2 dai ngang de bo khoang trong giua trang
P3_FILE = HINH / "tv6_trang3_dia_ly_2026_27.png"
P3_X = (0.226, 0.965)
P3_BANDS = [(0.1315, 0.383), (0.458, 0.742)]


def I(x: float) -> Emu:
    return Emu(int(round(x * 914400)))


def vn(x, d=0) -> str:
    """So kieu Viet Nam: 1.234,5."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    s = f"{x:,.{d}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".").replace("-", "−")


def dmy(s, year=True) -> str:
    t = pd.Timestamp(s)
    return t.strftime("%d/%m/%Y" if year else "%d/%m")


# ============================== So lieu ==============================

def _md_table(path: Path, heading: str) -> list[list[str]]:
    """Doc bang Markdown dau tien ngay sau dong tieu de `heading` (bo dong tieu de cot va dong ---)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    i = next(k for k, ln in enumerate(lines) if ln.strip().startswith(heading))
    rows, started = [], False
    for ln in lines[i:]:
        if ln.startswith("|"):
            started = True
            rows.append([c.strip() for c in ln.strip().strip("|").split("|")])
        elif started:
            break
    return [r for r in rows[2:]]


def dictionary() -> dict:
    """docs/tu_dien_du_lieu.md (TV2 sinh tu catalog.py va parquet that): bang -> {cot: (kieu, % thieu, y nghia)}."""
    out, cur = {}, None
    for ln in (DOCS / "tu_dien_du_lieu.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"## `(\w+)`", ln)
        if m:
            cur = m.group(1)
            out[cur] = {"cols": {}}
            continue
        if cur and "dòng ×" in ln and "shape" not in out[cur]:
            mm = re.search(r"Khóa chính: (.+?)\. ([\d.]+) dòng × (\d+) cột", ln)
            if mm:
                out[cur]["key"] = mm.group(1).replace(". ", ", ").replace("`", "")
                out[cur]["shape"] = (int(mm.group(2).replace(".", "")), int(mm.group(3)))
        if cur and ln.startswith("| `"):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            for name in re.findall(r"`(\w+)`", cells[0]):
                out[cur]["cols"][name] = (cells[1], cells[2], cells[3])
    return out


def numbers() -> dict:
    """Moi so dung trong slide, doc tu file tren may (cung ban voi bao cao)."""
    N: dict = {}
    rd = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))  # noqa: E731
    st = rd(R / "tv6" / "cau_chuyen_2026_27.json")
    N["story"] = st
    N["meta"] = rd(DATA / "business" / "_business_meta.json")
    N["clean"] = rd(DATA / "clean" / "_clean_log.json")
    N["quality"] = rd(R / "data_quality" / "results.json")
    N["ev"] = rd(DATA / "business" / "model_eval.json")
    N["ins"] = rd(DATA / "business" / "season_insights.json")
    N["shaman"] = rd(R / "tv4" / "shaman.json")
    N["shaman_sens"] = pd.read_csv(R / "tv4" / "shaman_do_nhay.csv").set_index("dinh_nghia")
    N["rr"] = pd.read_csv(DATA / "business" / "risk_rate_ratios.csv")
    N["roc"] = pd.read_csv(DATA / "business" / "roc_points.csv")
    N["simchk"] = pd.read_csv(R / "tv4" / "kiem_tra_phuong_phap.csv")
    N["lead"] = pd.read_csv(DATA / "business" / "season_signal_lead.csv")
    N["dict"] = dictionary()

    # Du lieu tho: nhat ky nguon goc cua dung tag (data/raw tren may co the moi hon tag)
    try:
        from huggingface_hub import hf_hub_download
        mpath = Path(hf_hub_download(HF_REPO_ID, "raw/manifest.jsonl", repo_type="dataset", revision=DATA_TAG))
    except Exception as e:  # noqa: BLE001  (mat mang, chua dang nhap...)
        print(f"Khong tai duoc manifest cua tag {DATA_TAG} ({type(e).__name__}): dung data/raw/manifest.jsonl",
              file=sys.stderr)
        mpath = DATA / "raw" / "manifest.jsonl"
    man = [json.loads(ln) for ln in mpath.read_text(encoding="utf-8").splitlines() if ln.strip()]
    failed = [r for r in man if r.get("http_status") not in (200, "manual")]

    def last_file(source, pattern):
        fs = [r["file"] for r in man if r["source"] == source and re.search(pattern, r.get("file") or "")]
        return fs[-1].split("raw/", 1)[-1] if fs else None
    folder_day = [re.search(r"/(\d{4}-\d{2}-\d{2})/", r.get("file") or "") for r in man]
    N["raw"] = {
        "rows": len(man), "sources": len({r["source"] for r in man}),
        "ok": sum(1 for r in man if r.get("http_status") == 200),
        "manual": sum(1 for r in man if r.get("http_status") == "manual"),
        "failed": len(failed),
        "codes": [c for c, _ in Counter(r.get("http_status") for r in failed).most_common()],
        "gb": sum(r.get("bytes") or 0 for r in man) / 1e9,
        "days": sorted({m.group(1) for m in folder_day if m}),       # thu muc ngay tai raw/<nguon>/<ngay>/
        "example": [r for r in man if r["source"] == "fluview_ilinet"
                    and (r.get("file") or "").endswith("/ili__state.csv.gz")][-1],
        "tree": [last_file("fluview_ilinet", r"/ili__state\.csv\.gz$"),
                 last_file("fluview_ilinet", r"/archive__ili__state\.csv\.gz$"),
                 last_file("cdc_wastewater_wval", r"\.csv$"),
                 last_file("openmeteo_weather_cities", r"/ak__juneau\.json\.gz$"),
                 last_file("epa_airdata", r"/daily_88101_2024\.zip$")],
    }

    # Do phu NHSN, ILINet; so do thi do thoi tiet moi bang (tu kho va bang tra cuu)
    fw = pd.read_parquet(DATA / "business" / "fact_flu_week.parquet",
                         columns=["state", "week", "season", "rate_flu", "cdc_level", "ili_pct"])
    nh = fw[fw["rate_flu"].notna()]
    n_st = nh.groupby("season")["state"].nunique()
    high = fw[fw["cdc_level"] >= 3].groupby("season").size()              # vuot muc Cao = cdc_level >= 3 (TV5)
    has_ili = fw.assign(h=fw["ili_pct"].notna()).groupby(["state", "season"])["h"].any().unstack()
    has_ili = has_ili.loc[:, has_ili.any()]                  # bo mua dau chuoi chua bang nao co ILI
    gaps ={st: [s for s in has_ili.columns if not has_ili.loc[st, s]] for st in has_ili.index}
    N["cover"] = {"nhsn_first": nh["week"].min(), "nhsn_full": n_st[n_st == 51].index.min(),
                  "high": high.to_dict(),
                  "ili_season": {s: sorted(st for st, g in gaps.items() if g == [s]) for s in has_ili.columns},
                  "ili_long": {st: (g[0], g[-1]) for st, g in gaps.items() if len(g) > 1}}
    cities = pd.read_csv(DATA / "reference" / "cities.csv")
    per = cities.groupby("state").size()
    N["cities"] = {"n": len(cities), "min": int(per.min()), "max": int(per.max()), "full": int((per == per.max()).sum())}

    # Kiem tra tren du lieu chen loi (TV2 chay tren bo loi cua TV4)
    inj = (R / "data_quality" / "injection_test.md").read_text(encoding="utf-8")
    m = re.search(r"\| TV4 \(`[^`]+`\) \| (\d+) \| (\d+) \| \*\*([\d.]+)%\*\* \| [^|]+ \| (\d+) \| (\d+) \|", inj)
    N["inj"] = {"n": int(m.group(1)), "caught": int(m.group(2)), "recall": float(m.group(3)), "false": int(m.group(5))}
    types = {}
    for key in ("missing_block", "preliminary_revised", "duplicate", "missing_random"):
        mm = re.search(rf"\(`{key}`\) \| (\d+) \| (\d+) \| ([\d.]+)%", inj)
        types[key] = (int(mm.group(1)), int(mm.group(2)), float(mm.group(3)))
    N["inj"]["types"] = types
    tv4 = inj.split("## TV4", 1)[1].split("\n## ", 1)[0]
    missed = re.findall(r"^\| \d+ \| \w+ \| \w+ \| [\d-]+ \| (\w+) \|", tv4, flags=re.M)
    N["inj"]["missed_cols"] = pd.Series(missed).value_counts().to_dict()
    seeds = re.findall(r"^\| (\d) \| `(raw|consistent)` \| (\d+) \| (\d+) \(([\d.]+)%\) \|", inj, flags=re.M)
    N["inj"]["seeds"] = [(int(a), b, int(c), int(d), float(e)) for a, b, c, d, e in seeds]

    # Quy tac cap nhat 4 tuan: % bang-tuan lech > 5% theo do tre cong bo (docs/quan_tri_du_lieu.md muc 3.1)
    rows = _md_table(DOCS / "quan_tri_du_lieu.md", "| Độ trễ từ tuần số liệu")
    rev = {"NHSN nhập viện": [], "NSSP cấp cứu": [], "ILINet ILI%": []}
    lags = []
    for r in rows:
        k = int(re.match(r"(\d+)", r[0]).group(1))
        if k > 4:
            continue
        lags.append(k)
        get = lambda c: float(c.split("/")[1].strip().rstrip("%").replace(",", "."))  # noqa: E731
        rev["NHSN nhập viện"].append(get(r[1]))
        rev["ILINet ILI%"].append(get(r[2]))
        rev["NSSP cấp cứu"].append(get(r[3]))
    N["rev"] = (lags, rev)

    # OLAP: chay truy van pivot mau cua TV2 tren cac file Parquet (khong dung file .duckdb tren may)
    import duckdb
    from fluwatch.warehouse import olap as OL
    con = duckdb.connect()
    for t in ("dim_state", "dim_time", "dim_source", "fact_flu_week", "fact_season_summary"):
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{(DATA / 'business' / f'{t}.parquet').as_posix()}')")
    con.execute(OL.VIEWS)
    sql = next(q for op, _, q in OL.EXAMPLES if op == "Pivot")
    N["olap_sql"] = re.sub(r"\n\s+", "\n", sql.strip())
    N["olap"] = con.sql(sql).df()
    con.close()

    # Dashboard: ty le bang kho hon binh thuong truoc khoi phat (trang Yeu to), cung ham voi dashboard
    os.environ.setdefault("FLUWATCH_DASHBOARD_LOCAL", "1")
    from fluwatch.dashboard import datasource as DS
    from fluwatch.dashboard import metrics as MT
    b = DS.load_bundle(DS.resolve_version())
    N["version_label"] = b.version.label
    N["dry_now"] = MT.pre_onset_dry_share(b.fw, b.milestones, sorted(b.dim_state["state"]), b.current_season)
    return N


# ============================== Ve: chu, hinh, bang ==============================

def _bullet(p, color=BLUE, indent=0.24):
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(int(I(indent))))
    pPr.set("indent", str(-int(I(indent))))
    clr = etree.SubElement(pPr, qn("a:buClr"))
    etree.SubElement(clr, qn("a:srgbClr")).set("val", str(color))
    etree.SubElement(pPr, qn("a:buFont")).set("typeface", FONT)
    etree.SubElement(pPr, qn("a:buChar")).set("char", "•")


def _run(p, txt, size, bold, color, font=FONT, italic=False):
    r = p.add_run()
    r.text = txt
    f = r.font
    f.name, f.size, f.bold, f.italic = font, Pt(size), bold, italic
    f.color.rgb = color
    return r


def text(slide, x, y, w, h, lines, size=16, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         space=6, bullets=False, font=FONT, margin=0.05, line=None, name=None):
    """lines: chuoi, hoac danh sach doan; moi doan la chuoi hoac danh sach run (chu, {bold, color, size, italic})."""
    tb = slide.shapes.add_textbox(I(x), I(y), I(w), I(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = I(margin)
    tf.margin_top = tf.margin_bottom = I(0.03)
    paras = lines if isinstance(lines, list) else [lines]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space)
        if line:
            p.line_spacing = line
        runs = para if isinstance(para, list) else [(para, {})]
        for txt, st in runs:
            _run(p, txt, st.get("size", size), st.get("bold", bold), st.get("color", color), st.get("font", font),
                 st.get("italic", False))
        if bullets:
            _bullet(p)
    return tb


def box(slide, x, y, w, h, fill=LIGHT, line=BORDER, width=0.75, shape=MSO_SHAPE.ROUNDED_RECTANGLE, dash=None,
        radius=0.06, name=None):
    s = slide.shapes.add_shape(shape, I(x), I(y), I(w), I(h))
    if name:
        s.name = name
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(width)
        if dash:
            s.line.dash_style = dash
    s.shadow.inherit = False
    s.text_frame.text = ""
    return s


def arrow(slide, x, y, w, h, color=BLUE, shape=MSO_SHAPE.RIGHT_ARROW):
    a = slide.shapes.add_shape(shape, I(x), I(y), I(w), I(h))
    a.fill.solid()
    a.fill.fore_color.rgb = color
    a.line.fill.background()
    a.shadow.inherit = False
    return a


def connector(slide, x1, y1, x2, y2, color=MUTED, width=1.25, dash=None, head=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, I(x1), I(y1), I(x2), I(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    if dash:
        c.line.dash_style = dash
    if head:
        ln = c.line._get_or_add_ln()
        etree.SubElement(ln, qn("a:tailEnd")).set("type", "triangle")
    return c


def circle_num(slide, cx, cy, n, d=0.34, fill=INK, size=12, outline=WHITE):
    """Nhan so tron: dung chung cho anh chup dashboard va chu giai ben canh."""
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, I(cx - d / 2), I(cy - d / 2), I(d), I(d))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if outline is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = outline
        s.line.width = Pt(1.5)
    s.shadow.inherit = False
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    _run(p, str(n), size, True, WHITE)
    return s


def top_bar(slide, color=BLUE):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, I(SW), Emu(91440))
    s.fill.solid()
    s.fill.fore_color.rgb = color
    s.line.fill.background()
    s.shadow.inherit = False


def footer(slide, n, part=""):
    if part:
        text(slide, M, SH - 0.46, 7.0, 0.33, part, size=10, color=MUTED)
    text(slide, M, SH - 0.46, CW, 0.33, f"{FOOTER} · {n}", size=10, color=MUTED, align=PP_ALIGN.RIGHT)


class Deck:
    def __init__(self):
        self.prs = Presentation(TEMPLATE)
        ids = self.prs.slides._sldIdLst            # xoa slide mau, giu kich thuoc, theme cua khuon
        for sid in list(ids):
            self.prs.part.drop_rel(sid.rId)
            ids.remove(sid)
        self.blank = self.prs.slide_layouts[6]
        self.n = 0
        self.part = ""
        self.tmp = Path(tempfile.mkdtemp(prefix="slide_he_thong_"))

    def new(self, title, notes="", bar=True):
        s = self.prs.slides.add_slide(self.blank)
        self.n += 1
        if bar:
            top_bar(s)
        if title:
            text(s, M, 0.22, CW, 1.0, title, size=24, bold=True, anchor=MSO_ANCHOR.MIDDLE, name="Tiêu đề")
        footer(s, self.n, self.part)
        if notes:
            s.notes_slide.notes_text_frame.text = notes
        return s

    def section(self, k, title, sub, notes=""):
        self.part = f"Phần {k} · {title}"
        s = self.prs.slides.add_slide(self.blank)
        self.n += 1
        bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, I(SW), I(SH))
        bg.fill.solid()
        bg.fill.fore_color.rgb = BLUE
        bg.line.fill.background()
        bg.shadow.inherit = False
        text(s, M, 2.55, CW, 0.5, f"Phần {k}", size=20, bold=True, color=PALE_BLUE)
        text(s, M, 3.05, CW, 0.95, title, size=36, bold=True, color=WHITE)
        text(s, M, 4.0, CW, 0.9, sub, size=18, color=WHITE)
        if k in OWNERS:
            text(s, M, 5.05, CW, 0.45, [[("Phụ trách: ", {"bold": True}), (OWNERS[k], {})]], size=16, color=PALE_BLUE)
        if notes:
            s.notes_slide.notes_text_frame.text = notes
        return s

    # ---------- hinh ----------
    def image(self, src: Path, xr=(0, 1), bands=((0, 1),), gap=40, maxw=2400) -> tuple[Path, callable]:
        """Cat anh theo cot xr va cac dai ngang `bands` (ty le), ghep doc; tra ve (file, ham doi toa do goc -> ty le)."""
        im = Image.open(src).convert("RGB")
        W0, H0 = im.size
        x0, x1 = int(xr[0] * W0), int(xr[1] * W0)
        parts = [im.crop((x0, int(a * H0), x1, int(b * H0))) for a, b in bands]
        h = sum(p.size[1] for p in parts) + gap * (len(parts) - 1)
        out = Image.new("RGB", (x1 - x0, h), "white")
        y, offs = 0, []
        for i, p in enumerate(parts):
            out.paste(p, (0, y))
            offs.append(y)
            y += p.size[1]
            if i < len(parts) - 1:
                ImageDraw.Draw(out).line([(int(0.01 * out.size[0]), y + gap // 2), (int(0.99 * out.size[0]), y + gap // 2)],
                                         fill=(201, 211, 221), width=3)
                y += gap
        if out.size[0] > maxw:
            out = out.resize((maxw, int(out.size[1] * maxw / out.size[0])), Image.LANCZOS)
        scale = out.size[0] / (x1 - x0)
        dst = self.tmp / f"{src.stem}_{len(list(self.tmp.iterdir()))}.png"
        out.save(dst, optimize=True)

        def to_frac(bx, by):
            for (a, b), off in zip(bands, offs):
                if a - 1e-9 <= by <= b + 1e-9:
                    return ((bx * W0 - x0) / (x1 - x0), (off + (by - a) * H0) * scale / out.size[1])
            raise ValueError(f"toa do {by} khong nam trong dai nao")
        return dst, to_frac

    def picture(self, slide, src: Path, x, y, w, h, xr=(0, 1), bands=((0, 1),), gap=40, frame=True, align="center"):
        """Chen anh vua khung (giu ty le); tra ve ham (bx, by) toa do tren anh goc -> (x, y) tren slide (in)."""
        path, to_frac = self.image(src, xr, bands, gap)
        iw, ih = Image.open(path).size
        sc = min(w / iw, h / ih)
        pw, ph = iw * sc, ih * sc
        px = x + (w - pw) / 2 if align == "center" else (x if align == "left" else x + w - pw)
        py = y + (h - ph) / 2
        pic = slide.shapes.add_picture(str(path), I(px), I(py), I(pw), I(ph))
        if frame:
            pic.line.color.rgb = BORDER
            pic.line.width = Pt(0.75)

        def at(bx, by):
            fx, fy = to_frac(bx, by)
            return px + fx * pw, py + fy * ph
        at.rect = (px, py, pw, ph)
        return at


def table(slide, rows, x, y, w, widths, size=13, header_fill=BLUE, row_h=None, bold_first=False, h=None,
          fills=None, aligns=None):
    nr, nc = len(rows), len(rows[0])
    gh = h if h is not None else (row_h or 0.4) * nr
    shape = slide.shapes.add_table(nr, nc, I(x), I(y), I(w), I(gh))
    t = shape.table
    tblPr = t._tbl.tblPr
    tblPr.set("bandRow", "0")
    for j, frac in enumerate(widths):
        t.columns[j].width = I(w * frac)
    if row_h:
        for i in range(nr):
            t.rows[i].height = I(row_h)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.margin_left = c.margin_right = I(0.08)
            c.margin_top = c.margin_bottom = I(0.04)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = c.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            if aligns:
                p.alignment = aligns[j]
            runs = val if isinstance(val, list) else [(val, {})]
            for txt, st in runs:
                head = i == 0
                _run(p, txt, st.get("size", size), st.get("bold", head or (bold_first and j == 0)),
                     st.get("color", WHITE if head else INK), st.get("font", FONT))
            c.fill.solid()
            fill = header_fill if i == 0 else (LIGHT if i % 2 else WHITE)
            if fills and (i, j) in fills:
                fill = fills[(i, j)]
            c.fill.fore_color.rgb = fill
    return t


def legend(slide, x, y, w, items, size=13, gap=0.14, d=0.32):
    """Chu giai danh so: [(so, ten dam, mo ta)]. Tra ve y cuoi."""
    cpl = max(10, int((w - d - 0.18) / (size * 0.0072)))          # so ky tu moi dong (uoc luong Arial)
    for n, head, desc in items:
        body = head + (" — " + desc if desc else "")
        lines = max(1, math.ceil(len(body) / cpl))
        hh = lines * size * 1.22 / 72 + 0.06
        circle_num(slide, x + d / 2, y + 0.02 + d / 2, n, d=d, size=11)
        text(slide, x + d + 0.12, y - 0.02, w - d - 0.12, hh + 0.05,
             [[(head, {"bold": True}), (" — " + desc if desc else "", {"color": INK})]], size=size, space=0)
        y += max(hh, d) + gap
    return y


def note_line(slide, x, y, w, s, size=12):
    text(slide, x, y, w, 0.6, s, size=size, color=MUTED, space=0)


# ============================== Bieu do goc (PowerPoint) ==============================

def _style_axis(ax, size=11, grid=False, line=False):
    ax.tick_labels.font.size = Pt(size)
    ax.tick_labels.font.name = FONT
    ax.tick_labels.font.color.rgb = MUTED
    ax.has_major_gridlines = grid
    if grid:
        ax.major_gridlines.format.line.color.rgb = GRID
        ax.major_gridlines.format.line.width = Pt(0.75)
    if line:
        ax.format.line.color.rgb = BORDER
    else:
        ax.format.line.fill.background()


def chart_coverage(slide, x, y, w, h, rows, lo, hi):
    """Do phu thoi gian tung nguon: thanh ngang [bat dau, ket thuc] (cot chong, doan dau trong suot)."""
    rows = rows[::-1]                                                  # bieu do thanh ve tu duoi len
    cd = CategoryChartData()
    cd.categories = [r[0] for r in rows]
    cd.add_series("start", [r[1] for r in rows])
    cd.add_series("span", [r[2] - r[1] for r in rows])
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_STACKED, I(x), I(y), I(w), I(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = False
    ch.font.name, ch.font.size = FONT, Pt(11)
    pl = ch.plots[0]
    pl.gap_width = 55
    pl.overlap = 100
    s0, s1 = pl.series
    s0.format.fill.background()
    s0.format.line.fill.background()
    for i, r in enumerate(rows):
        pt = s1.points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = r[3]
        pt.format.line.fill.background()
    va = ch.value_axis
    va.minimum_scale, va.maximum_scale, va.major_unit = lo, hi, 2
    va.tick_labels.number_format = "0"
    va.tick_labels.number_format_is_linked = False
    _style_axis(va, grid=True)
    _style_axis(ch.category_axis, size=12, line=True)
    ch.category_axis.tick_labels.font.color.rgb = INK
    return ch


def chart_revisions(slide, x, y, w, h, lags, series):
    cd = CategoryChartData()
    cd.categories = [f"{k} tuần" if k else "Bản đầu" for k in lags]
    colors = {"NHSN nhập viện": VERMILION, "NSSP cấp cứu": ORANGE, "ILINet ILI%": BLUE}
    for name, vals in series.items():
        cd.add_series(name, vals)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, I(x), I(y), I(w), I(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.font.name, ch.font.size = FONT, Pt(11)
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(12)
    ch.legend.font.color.rgb = INK
    for s in ch.plots[0].series:
        c = colors[s.name]
        s.smooth = False
        s.format.line.color.rgb = c
        s.format.line.width = Pt(2.5)
        s.marker.style = XL_MARKER_STYLE.CIRCLE
        s.marker.size = 7
        s.marker.format.fill.solid()
        s.marker.format.fill.fore_color.rgb = c
        s.marker.format.line.color.rgb = c
        vals = series[s.name]
        # nhan dau: ben trai; nhan cuoi: ILI va cap cuu gan nhau nen mot tren mot duoi
        last_pos = {"NHSN nhập viện": XL_LABEL_POSITION.RIGHT, "ILINet ILI%": XL_LABEL_POSITION.ABOVE,
                    "NSSP cấp cứu": XL_LABEL_POSITION.BELOW}[s.name]
        for k, pos in ((0, XL_LABEL_POSITION.LEFT), (len(lags) - 1, last_pos)):
            dl = s.points[k].data_label
            dl.text_frame.text = f"{vals[k]:.0f}%"
            for r_ in dl.text_frame.paragraphs[0].runs:
                r_.font.size, r_.font.bold, r_.font.color.rgb, r_.font.name = Pt(11), True, c, FONT
            dl.position = pos
    va = ch.value_axis
    va.minimum_scale, va.maximum_scale, va.major_unit = 0, 45, 10
    va.tick_labels.number_format = '0"%"'
    va.tick_labels.number_format_is_linked = False
    _style_axis(va, grid=True)
    _style_axis(ch.category_axis, size=11, line=True)
    return ch


def chart_recall(slide, x, y, w, h, rows):
    """rows: (nhan, recall %, nhan du lieu, mau) tu tren xuong."""
    rows = rows[::-1]
    cd = CategoryChartData()
    cd.categories = [r[0] for r in rows]
    cd.add_series("Recall", [r[1] for r in rows])
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, I(x), I(y), I(w), I(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = False
    ch.font.name, ch.font.size = FONT, Pt(12)
    pl = ch.plots[0]
    pl.gap_width = 45
    s = pl.series[0]
    for i, r in enumerate(rows):
        pt = s.points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = r[3]
        pt.format.line.fill.background()
        dl = pt.data_label
        tf = dl.text_frame
        tf.text = r[2]
        for rr in tf.paragraphs[0].runs:
            rr.font.size, rr.font.bold, rr.font.color.rgb, rr.font.name = Pt(12), True, INK, FONT
        dl.position = XL_LABEL_POSITION.OUTSIDE_END
    va = ch.value_axis
    va.minimum_scale, va.maximum_scale = 0, 135     # chua cho nhan "100% (19/19)" ben phai thanh
    va.has_major_gridlines = False
    va.visible = False
    _style_axis(ch.category_axis, size=12, line=True)
    ch.category_axis.tick_labels.font.color.rgb = INK
    return ch


def chart_roc(slide, x, y, w, h, curves, youden):
    """ROC goc (XY): curves = [(ten, [(fpr, tpr)], mau, net_dut, do_day)]; youden = (fpr, tpr) cua mo hinh chinh."""
    cd = XyChartData()
    for name, pts, *_ in curves:
        se = cd.add_series(name)
        for fx, fy in pts:
            se.add_data_point(fx, fy)
    cd.add_series("Ngưỡng Youden").add_data_point(*youden)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER_LINES_NO_MARKERS, I(x), I(y), I(w), I(h), cd)
    ch = gf.chart
    ch.has_title = False
    ch.has_legend = False
    ch.font.name, ch.font.size = FONT, Pt(11)
    sers = list(ch.plots[0].series)
    for se, (_, _, color, dash, width) in zip(sers, curves):
        se.smooth = False
        se.format.line.color.rgb = color
        se.format.line.width = Pt(width)
        if dash:
            se.format.line.dash_style = dash
    yd = sers[-1]
    yd.format.line.fill.background()
    yd.marker.style = XL_MARKER_STYLE.CIRCLE
    yd.marker.size = 9
    yd.marker.format.fill.solid()
    yd.marker.format.fill.fore_color.rgb = VERMILION
    yd.marker.format.line.color.rgb = WHITE
    for ax, title in ((ch.category_axis, "Báo động giả (1 − độ đặc hiệu)"), (ch.value_axis, "Độ nhạy")):
        ax.minimum_scale, ax.maximum_scale, ax.major_unit = 0, 1, 0.25
        ax.tick_labels.number_format = "0%"
        ax.tick_labels.number_format_is_linked = False
        _style_axis(ax, grid=True, line=True)
        ax.has_title = True
        ax.axis_title.text_frame.text = title
        for r_ in ax.axis_title.text_frame.paragraphs[0].runs:
            r_.font.size, r_.font.bold, r_.font.color.rgb, r_.font.name = Pt(11), False, MUTED, FONT
    return ch


def forest_plot(slide, x, y, rows, lab_w=2.45, plot_w=3.45, val_w=1.7, row_h=0.29, lo=0.84, hi=1.21,
                ticks=(0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.2)):
    """Forest plot ve bang hinh PowerPoint, truc log. rows: ("head", nhan) hoac (nhan, rr, ci_lo, ci_hi, mau, dam).
    Cham dac: khoang tin cay khong chua 1. Tra ve y duoi cung (sau nhan truc)."""
    span = math.log(hi) - math.log(lo)
    x0 = x + lab_w

    def X(v):
        return x0 + plot_w * (math.log(v) - math.log(lo)) / span
    y_end = y + len(rows) * row_h
    k = 0
    for i, r in enumerate(rows):                                        # nen xen ke cho de doc theo hang
        if r[0] == "head":
            k = 0
            continue
        if k % 2 == 0:
            box(slide, x, y + i * row_h, lab_w + plot_w + val_w, row_h, fill=LIGHT, line=None,
                shape=MSO_SHAPE.RECTANGLE)
        k += 1
    connector(slide, X(1.0), y, X(1.0), y_end + 0.05, color=MUTED, width=1, dash=MSO_LINE_DASH_STYLE.DASH)
    connector(slide, x0, y_end + 0.05, x0 + plot_w, y_end + 0.05, color=BORDER, width=1)
    for t in ticks:
        connector(slide, X(t), y_end + 0.05, X(t), y_end + 0.11, color=BORDER, width=1)
        text(slide, X(t) - 0.3, y_end + 0.1, 0.6, 0.26, f"{t:g}".replace(".", ","), size=11, color=MUTED,
             align=PP_ALIGN.CENTER, space=0)
    for i, r in enumerate(rows):
        yy = y + i * row_h
        cy = yy + row_h / 2
        if r[0] == "head":
            text(slide, x, yy, lab_w + plot_w, row_h, r[1], size=12, bold=True, anchor=MSO_ANCHOR.MIDDLE, space=0)
            continue
        lab, rr_, cl, chh, color, bold = r
        text(slide, x + (0 if bold else 0.18), yy, lab_w, row_h, lab, size=12, bold=bold, anchor=MSO_ANCHOR.MIDDLE,
             space=0)
        connector(slide, X(cl), cy, X(chh), cy, color=color, width=2)
        sig = cl > 1 or chh < 1
        d = 0.14
        dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, I(X(rr_) - d / 2), I(cy - d / 2), I(d), I(d))
        dot.fill.solid()
        dot.fill.fore_color.rgb = color if sig else WHITE
        dot.line.color.rgb = color
        dot.line.width = Pt(1.75)
        dot.shadow.inherit = False
        text(slide, x0 + plot_w + 0.1, yy, val_w - 0.1, row_h, f"{vn(rr_, 3)} ({vn(cl, 3)}–{vn(chh, 3)})", size=12,
             anchor=MSO_ANCHOR.MIDDLE, space=0, bold=sig)
    return y_end + 0.38


# ============================== Cac slide ==============================

def build(D: Deck, N: dict):
    st = N["story"]
    cur = st["current"]
    rate = cur["rate"]
    on = cur["onset"]
    fc = cur["forecast"]["by_horizon"]
    ref = st["reference"]
    bt = st["alert_backtest"]
    ev = N["ev"]
    t1, t2, to = (ev["targets"][k]["models"] for k in ("y_exceed_1w", "y_exceed_2w", "y_onset_next2w"))
    hl2 = t2["full"]["hosmer_lemeshow"]["p_df_g_minus_2"]
    ppv1 = t1["full"]["at_train_threshold"]["ppv"]
    sens1 = t1["full"]["at_train_threshold"]["sensitivity"]
    ins = N["ins"]
    sd = ins["spread_direction"]
    geo = ins["cluster"]["geography"]
    kw = {r["metric"]: r for r in ins["hhs_kruskal"]}
    sh = N["shaman"]
    rr = N["rr"]
    ah = rr[(rr["factor"] == "ah") & (rr["lag_weeks"].between(1, 4))]["rr"]
    pm = rr[(rr["factor"] == "pm25") & (rr["lag_weeks"].between(1, 4))]["rr"]
    pm_all = rr[rr["factor"] == "pm25"]["rr"]
    vax = rr[(rr["factor"] == "vax") & (rr["model"] == "nb_lag0")].iloc[0]
    hol = rr[(rr["factor"] == "holiday") & (rr["model"] == "nb_lag0")].iloc[0]
    sim = N["simchk"].set_index(["scenario", "ci_type"])
    fp_plain = sim.loc[("doi_chung", "thuong"), "share_significant"]
    fp_clu = sim.loc[("doi_chung", "cum_theo_bang"), "share_significant"]
    lead = N["lead"].set_index("signal")
    q = N["quality"]["rules"]
    q_ok = sum(1 for r in q if r["status"] == "DAT")
    q_warn = [r for r in q if r["status"] == "CANH_BAO"]
    q_fail = sum(1 for r in q if r["status"] not in ("DAT", "CANH_BAO"))
    lv = pd.Series([r["level"] for r in q]).value_counts().to_dict()
    inj = N["inj"]
    meta = N["meta"]
    T = meta["tables"]
    dic = N["dict"]
    cl = N["clean"]
    raw = N["raw"]
    last = dmy(cur["last_week"])
    last_s = dmy(cur["last_week"], False)
    n_weeks = T["fact_flu_week"]["rows"] // T["dim_state"]["rows"]
    lv_now = cur["alert_levels_now"]
    ph = cur["phase"]
    dry_n, dry_d = N["dry_now"]
    h1, h2 = fc["1"], fc["2"]
    tw1, tw2 = dmy(h1["target_week"], False), dmy(h2["target_week"], False)

    # ---------------- 1. Phan cong ----------------
    s = D.new("", "Yêu cầu môn học: slide đầu tiên ghi công việc và % đóng góp của từng thành viên. ĐIỀN họ tên và % "
                  "(tổng 100%) trong MEMBERS ở đầu reports/slides/make_slides_he_thong.py rồi chạy lại, hoặc sửa trực "
                  "tiếp trên slide.")
    text(s, M, 0.24, CW, 0.6, "Hệ thống dashboard giám sát và cảnh báo sớm mùa cúm theo bang ở Mỹ", size=24, bold=True)
    text(s, M, 0.86, CW, 0.42, "Phân công công việc và mức đóng góp của từng thành viên", size=18, bold=True, color=BLUE)
    rows = [("Thành viên", "Vai trò", "Công việc chính", "Đóng góp")] + [tuple(m) for m in MEMBERS]
    table(s, rows, M, 1.45, CW, [0.18, 0.21, 0.52, 0.09], size=13, row_h=0.68, bold_first=True)
    note_line(s, M, 6.36, CW, "Đóng góp ghi theo thỏa thuận của nhóm, tổng 100%. Mỗi phần dưới đây ghi rõ thành viên "
                              "phụ trách.", size=12)

    # ---------------- 2. Noi dung ----------------
    s = D.new("Nội dung: đi theo đường đi của dữ liệu, từ nguồn công khai đến màn hình của cán bộ y tế",
              "Bảy phần, đúng thứ tự dữ liệu đi qua hệ thống. Phần 5 (Phân tích và mô hình) là phần bổ sung để giải "
              "thích các con số trên dashboard từ đâu ra.")
    parts = [("Tổng quan", "Bài toán, người dùng, câu hỏi dashboard trả lời, thành phần và luồng hoạt động"),
             ("Nguồn dữ liệu", "9 nguồn công khai, định dạng và đặc điểm của dữ liệu gốc"),
             ("Tiền xử lý và kiểm định", "Làm sạch, chuẩn hóa, 28 quy tắc chất lượng, thử trên dữ liệu chèn lỗi"),
             ("Lưu trữ dữ liệu", "Data lake trên Hugging Face, star schema, trường và kiểu dữ liệu, OLAP"),
             ("Phân tích và mô hình (bổ sung)", "Mốc mùa, lan truyền, yếu tố ảnh hưởng, mô hình cảnh báo"),
             ("Giao diện và storytelling", "6 trang dashboard, cách đọc từng biểu đồ, câu chuyện mùa 2026-27"),
             ("Kết luận", "Trả lời 5 câu hỏi, đánh giá hệ thống, hướng phát triển")]
    y0, rh = 1.45, 0.74
    connector(s, M + 0.3, y0 + 0.3, M + 0.3, y0 + rh * 6 + 0.3, color=BORDER, width=2)
    for i, (h, d) in enumerate(parts):
        yy = y0 + i * rh
        circle_num(s, M + 0.3, yy + 0.3, i + 1, d=0.52, fill=BLUE if i != 4 else ORANGE, size=16)
        text(s, M + 0.8, yy + 0.08, 4.3, 0.45, h, size=18, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, M + 5.2, yy + 0.08, CW - 5.2, 0.45, d, size=15, color=MUTED, anchor=MSO_ANCHOR.MIDDLE)

    # ---------------- Phan 1 ----------------
    D.section(1, "Tổng quan", "Bài toán, người dùng, câu hỏi mà dashboard trả lời; thành phần và luồng hoạt động "
                              "của hệ thống")

    s = D.new("Bài toán: cán bộ y tế cần biết sớm mùa cúm đã đến chưa, nặng đến đâu, 1–2 tuần tới ra sao",
              "Nêu bối cảnh: mỗi mùa cúm đến sớm muộn, nặng nhẹ khác nhau, khác nhau giữa các bang; số liệu rải rác và "
              "còn được sửa. Người dùng chính là cán bộ y tế dự phòng và quản lý bệnh viện; trang Phương pháp dành cho "
              "người làm mô hình.")
    stats = [(f"{T['dim_state']['rows']}", "đơn vị: 50 bang + DC"),
             (vn(n_weeks), f"tuần MMWR, 02/01/2010 → {last}"),
             ("9", "nguồn dữ liệu công khai"),
             ("1 lần/tuần", "tự cập nhật mỗi thứ Bảy")]
    cw4 = (CW - 0.6) / 4
    for i, (big, small) in enumerate(stats):
        xx = M + i * (cw4 + 0.2)
        box(s, xx, 1.4, cw4, 1.25, fill=LIGHT, line=None)
        text(s, xx + 0.15, 1.45, cw4 - 0.3, 0.7, big, size=34, bold=True, color=BLUE)
        text(s, xx + 0.15, 2.12, cw4 - 0.3, 0.45, small, size=14, color=INK)
    text(s, M, 2.95, 5.6, 0.4, "Vấn đề", size=18, bold=True, color=BLUE)
    text(s, M, 3.4, 5.6, 3.3,
         ["Mỗi mùa cúm đến sớm muộn, nặng nhẹ khác nhau, và khác nhau giữa các bang",
          "Số liệu nằm rải rác ở nhiều cơ quan, công bố trễ và còn được sửa trong khoảng 4 tuần",
          "Cần một hệ thống tự cập nhật, gom về một chỗ, trả lời bằng câu kết luận dễ hiểu và cảnh báo trước "
          "1–2 tuần"], size=15, bullets=True, space=10)
    text(s, M + 6.0, 2.95, 6.3, 0.4, "Người dùng", size=18, bold=True, color=BLUE)
    users = [("Cán bộ y tế dự phòng cấp bang, quốc gia", "(tương đương CDC tỉnh): tuần này thế nào, đang ở giai đoạn "
              "nào, cần truyền thông, tiêm chủng gì"),
             ("Quản lý bệnh viện", "1–2 tuần tới có vượt ngưỡng không, cần chuẩn bị giường, thuốc kháng virus"),
             ("Người làm mô hình, quản trị dữ liệu", "mô hình và dữ liệu đáng tin đến đâu (trang Phương pháp)")]
    for i, (h, d) in enumerate(users):
        yy = 3.42 + i * 1.12
        box(s, M + 6.0, yy, 6.33, 0.98, fill=WHITE, line=BORDER)
        circle_num(s, M + 6.33, yy + 0.49, i + 1, d=0.4, fill=BLUE, outline=None, size=13)
        text(s, M + 6.7, yy + 0.07, 5.55, 0.86, [[(h, {"bold": True}), (" " + d if d.startswith("(") else ": " + d, {})]],
             size=14, anchor=MSO_ANCHOR.MIDDLE, space=0)

    s = D.new("Dashboard trả lời 5 câu hỏi nghiên cứu, mỗi trang một câu hỏi",
              "Mỗi trang ứng với một câu hỏi nghiên cứu (RQ); trang Phương pháp cho người làm mô hình và quản trị dữ "
              "liệu. Đây cũng là thứ tự đi qua các trang trong phần storytelling.")
    rows = [("Trang", "Câu hỏi của người dùng (dưới tên trang)", "RQ", "Biểu đồ chính"),
            ("1. Tình hình hiện tại", "Tuần này thế nào, mùa cúm đang ở giai đoạn nào?", "RQ1",
             "Thẻ KPI, đèn mức hiện tại và mức dự báo, giai đoạn mùa, tile map 51 bang"),
            ("2. Mùa vụ", "Năm nay đến sớm hay muộn, nhẹ hay nặng so với các mùa trước?", "RQ1, RQ2",
             "Chồng các mùa, dải mức nền, bảng mốc mùa, phân bố tuần khởi phát, độ nặng"),
            ("3. Địa lý", "Bang nào lên dịch trước, nhanh nhất; bang nào giống nhau; cúm lan từ đâu sang đâu?", "RQ3",
             "Tile map theo tuần, 10 bang tăng nhanh nhất, bản đồ khởi phát, cụm bang, heatmap"),
            ("4. Yếu tố ảnh hưởng", "Độ ẩm, bụi mịn PM2.5, vaccine, kỳ nghỉ lễ đi kèm mùa cúm sớm hơn hay nặng hơn, "
             "trễ bao nhiêu tuần?", "RQ4",
             "Small multiples độ ẩm và ILI, độ ẩm quanh khởi phát, tương quan trễ, forest plot"),
            ("5. Cảnh báo và đối ứng", "1–2 tuần tới có vượt ngưỡng báo động không, và cần chuẩn bị gì?", "RQ5",
             "Xác suất vượt mức Cao, tile map dự báo, bảng hành động, what-if vaccine"),
            ("Phương pháp", "Mô hình đáng tin đến đâu, dữ liệu đầy đủ và đúng đến đâu?", "–",
             "ROC, hiệu chỉnh, backtest; phiên bản, độ đầy đủ, quy tắc chất lượng")]
    table(s, rows, M, 1.42, CW, [0.17, 0.37, 0.08, 0.38], size=14, row_h=0.62, bold_first=True)
    note_line(s, M, 6.45, CW, "Bộ lọc chung ở thanh bên (vùng HHS, bang, mùa) áp dụng cho mọi trang: đi xuống toàn quốc → "
                              "vùng → bang, đi lên bằng nút ⬆.")

    s = D.new("Hệ thống gồm 5 thành phần, nối với nhau qua kho dữ liệu trên Hugging Face",
              "Đi từ trái sang phải: nguồn → thu thập tự động → kho dữ liệu → phân tích → dashboard. Kết quả phân tích "
              "được ghi ngược lại vào kho (business/), nên dashboard chỉ cần đọc một chỗ. Ba cơ chế bên dưới giữ cho "
              "dữ liệu đúng và truy vết được.")
    comps = [("1 · Nguồn dữ liệu", "CDC qua Delphi Epidata API và data.cdc.gov; Open-Meteo; EPA AirData",
              "REST API · CSV · JSON"),
             ("2 · Thu thập tự động", "2 workflow GitHub Actions mỗi thứ Bảy; script Python; nhật ký sha256",
              "GitHub Actions · Python"),
             ("3 · Kho dữ liệu", "Hugging Face FluDataset: raw/ → clean/ → business/; tag phiên bản",
              "Parquet · DuckDB"),
             ("4 · Phân tích", "Mốc mùa, cụm (TV3); yếu tố (TV4); cảnh báo (TV5); kết quả ghi vào business/",
              "pandas · SciPy · statsmodels · scikit-learn"),
             ("5 · Dashboard", "Streamlit: 5 trang + Phương pháp; kiểm tra bản dữ liệu mới mỗi 10 phút",
              "Streamlit · Altair (Vega-Lite)")]
    gap, bw = 0.28, (CW - 0.28 * 4) / 5
    for i, (h, b, tech) in enumerate(comps):
        xx = M + i * (bw + gap)
        box(s, xx, 1.45, bw, 2.45, fill=LIGHT, line=BLUE, width=1.25)
        text(s, xx + 0.08, 1.52, bw - 0.16, 0.45, h, size=15, bold=True, color=BLUE)
        text(s, xx + 0.08, 2.0, bw - 0.16, 1.85, b, size=13, space=2)
        box(s, xx, 4.05, bw, 0.5, fill=WHITE, line=BORDER)
        text(s, xx + 0.05, 4.07, bw - 0.1, 0.46, tech, size=11.5, color=MUTED, align=PP_ALIGN.CENTER,
             anchor=MSO_ANCHOR.MIDDLE)
        if i < 4:
            arrow(s, xx + bw + 0.03, 2.5, gap - 0.06, 0.3)
    text(s, M, 4.75, CW, 0.4, "Ba cơ chế giữ dữ liệu đúng và truy vết được", size=16, bold=True)
    guards = [("Cổng chất lượng", "Kiểm tra toàn vẹn, audit và 28 quy tắc chạy trước khi đẩy lên; không đạt thì dừng, "
               "dữ liệu cũ giữ nguyên"),
              ("Bảo toàn dữ liệu thô", "raw/ chỉ thêm, không ghi đè; sha256 từng tệp; bản sao riêng tư; khôi phục thử "
               "khớp 6/6 bảng"),
              ("Phiên bản", f"Mỗi lần cập nhật gắn tag vYYYY-MM-DD; dashboard khóa được tag; báo cáo dùng {DATA_TAG}")]
    gw = (CW - 0.4) / 3
    for i, (h, b) in enumerate(guards):
        xx = M + i * (gw + 0.2)
        box(s, xx, 5.2, gw, 1.5, fill=WHITE, line=BORDER)
        text(s, xx + 0.12, 5.27, gw - 0.24, 1.4, [[(h, {"bold": True, "color": BLUE})], b], size=13.5, space=3)

    # Luong hoat dong: hai lan chay moi thu Bay + dashboard
    s = D.new("Luồng hoạt động: mỗi thứ Bảy hệ thống tự tải, kiểm tra, dựng kho, phân tích; lỗi ở cổng nào thì dừng ở đó",
              "Hai workflow trên GitHub Actions. 02:17 sáng thứ Bảy (giờ Việt Nam) tải các nguồn CDC bị chặn từ Việt Nam; "
              "04:17 chạy pipeline chính theo thứ tự trong hình (đọc theo hình chữ S). Bốn cổng màu đỏ cam (kiểm tra "
              "toàn vẹn, audit, dựng kho với 28 quy tắc, ghép kết quả rồi kiểm tra lại): không đạt thì dừng, không đẩy "
              "gì lên. Bước nét đứt là bước mềm: lỗi thì giữ số cũ, chạy tiếp. Chủ nhật chạy dự phòng, tự bỏ qua nếu "
              "không có số mới. Dashboard hỏi Hugging Face mỗi 10 phút.")

    def chip(x, y, w, h, head, sub="", kind="normal"):
        line = {"gate": VERMILION, "soft": MUTED, "normal": BLUE, "done": GREEN}[kind]
        dash = MSO_LINE_DASH_STYLE.DASH if kind == "soft" else None
        box(s, x, y, w, h, fill=WHITE if kind != "gate" else RGBColor(0xFB, 0xEE, 0xE6), line=line,
            width=2 if kind == "gate" else 1.25, dash=dash)
        text(s, x + 0.05, y + 0.04, w - 0.1, h - 0.08,
             [[(head, {"bold": True, "size": 13})]] + ([[(sub, {"size": 11, "color": MUTED})]] if sub else []),
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, space=1)

    lab_w = 1.9
    text(s, M, 1.42, lab_w, 0.8, [[("02:17 thứ Bảy", {"bold": True, "color": BLUE})], "crawl_cdc.yml"], size=13,
         space=1)
    chip(M + lab_w, 1.45, 4.6, 0.72, "Tải nước thải, vaccine, ngưỡng CDC", "data.cdc.gov chặn IP Việt Nam → chạy ở máy chủ Mỹ")
    arrow(s, M + lab_w + 4.65, 1.69, 0.35, 0.24)
    chip(M + lab_w + 5.05, 1.45, 2.6, 0.72, "Đẩy vào raw/", "+ dòng nhật ký sha256")
    text(s, M, 2.55, lab_w, 0.8, [[("04:17 thứ Bảy", {"bold": True, "color": BLUE})], "weekly_update.yml"], size=13,
         space=1)
    row1 = [("Tải bản hiện tại", "từ Hugging Face", "normal"), ("Kiểm tra toàn vẹn", "nhật ký ↔ tệp ↔ HF", "gate"),
            ("Delphi API", "6 bộ dữ liệu CDC", "normal"),
            ("Thời tiết", f"{N['cities']['n']} đô thị, 35 ngày", "soft"), ("Dựng bảng", "ngưỡng, môi trường", "normal")]
    row2 = [("Audit", "audit_data.py --strict", "gate"), ("Kho + 28 quy tắc", "clean/, business/", "gate"),
            ("Phân tích", "TV3, TV4, TV5", "soft"), ("Ghép kết quả", "của TV3, kiểm tra lại", "gate"),
            ("Đẩy lên + tag", "vYYYY-MM-DD", "done")]
    cwid, cg = 1.8, 0.3
    x0 = M + lab_w
    for i, (h, sub, k) in enumerate(row1):
        chip(x0 + i * (cwid + cg), 2.55, cwid, 0.85, h, sub, k)
        if i < len(row1) - 1:
            arrow(s, x0 + i * (cwid + cg) + cwid + 0.03, 2.86, cg - 0.06, 0.22)
    # chu S: hang 2 di tu phai sang trai
    xr_end = x0 + (len(row1) - 1) * (cwid + cg)
    arrow(s, xr_end + cwid / 2 - 0.12, 3.43, 0.24, 0.3, shape=MSO_SHAPE.DOWN_ARROW)
    for i, (h, sub, k) in enumerate(row2):
        xx = xr_end - i * (cwid + cg)
        chip(xx, 3.78, cwid, 0.85, h, sub, k)
        if i < len(row2) - 1:
            arrow(s, xx - cg + 0.03, 4.09, cg - 0.06, 0.22, shape=MSO_SHAPE.LEFT_ARROW)
    chip(M, 3.78, lab_w - 0.25, 0.85, "Sao lưu", "repo riêng tư", "soft")
    arrow(s, M + lab_w - 0.22, 4.09, 0.19, 0.22, shape=MSO_SHAPE.LEFT_ARROW)
    text(s, M, 4.95, lab_w, 0.8, [[("Mỗi 10 phút", {"bold": True, "color": BLUE})], "dashboard"], size=13, space=1)
    dash_steps = [("Hỏi commit mới", "của kho trên Hugging Face"), ("Tải business/", "của commit mới"),
                  ("Vẽ lại 6 trang", "câu kết luận tính từ số liệu")]
    for i, (h, sub) in enumerate(dash_steps):
        chip(x0 + i * (2.6 + cg), 4.95, 2.6, 0.75, h, sub, "normal")
        if i < 2:
            arrow(s, x0 + i * (2.6 + cg) + 2.63, 5.21, cg - 0.06, 0.22)
    # chu giai
    ly = 6.05
    for i, (k, lab) in enumerate([("gate", "Cổng chặn: lỗi thì dừng, không đẩy gì lên"),
                                  ("soft", "Bước mềm: lỗi thì giữ số cũ, chạy tiếp"),
                                  ("done", "Chỉ đẩy khi mọi cổng đạt")]):
        xx = M + i * 4.15
        box(s, xx, ly + 0.07, 0.42, 0.28, fill=WHITE if k != "gate" else RGBColor(0xFB, 0xEE, 0xE6),
            line={"gate": VERMILION, "soft": MUTED, "done": GREEN}[k], width=2 if k == "gate" else 1.25,
            dash=MSO_LINE_DASH_STYLE.DASH if k == "soft" else None)
        text(s, xx + 0.5, ly, 3.6, 0.42, lab, size=12, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    note_line(s, M, 6.5, CW, "Chủ nhật chạy lại cùng giờ để dự phòng; nếu Delphi chưa có số mới thì tự bỏ qua "
                             "(--only-if-new).", size=12)

    # ---------------- Phan 2 ----------------
    D.section(2, "Nguồn dữ liệu", "9 nguồn công khai của CDC (qua Delphi và data.cdc.gov), Open-Meteo và EPA; dữ liệu "
                                  "gốc lưu nguyên trạng mỗi lần tải")

    s = D.new("9 nguồn dữ liệu công khai: từ phòng khám, bệnh viện, phòng xét nghiệm đến nước thải và thời tiết",
              "Năm nguồn cúm của CDC (ILINet, NHSN, NSSP, xét nghiệm, FluSurv-NET) lấy qua Delphi Epidata API, kèm "
              "lịch sử sửa số để backtest. Delphi còn có nước thải NWSS, được lưu vào raw/ nhưng kho dùng WVAL của "
              "data.cdc.gov. Nước thải WVAL và vaccine lấy từ data.cdc.gov bằng GitHub Actions vì bị chặn từ Việt Nam. "
              f"Môi trường: Open-Meteo ({N['cities']['n']} đô thị) và EPA. Bảng tra cứu: dân số Census, ngưỡng mức độ "
              "CDC, ngày lễ.")
    rows = [("Nguồn", "Đo cái gì", "Cấp gốc · tần suất", "Cách lấy"),
            ("ILINet (FluView)", "% lượt khám ngoại trú có hội chứng giống cúm (ILI)", "Bang · tuần", "Delphi Epidata API"),
            ("NHSN", "Ca nhập viện cúm xác nhận, tỷ lệ /100.000 dân", "Bang · tuần", "Delphi Epidata API"),
            ("NSSP", "% lượt cấp cứu do cúm, do COVID-19", "Bang · tuần", "Delphi Epidata API"),
            ("Xét nghiệm lâm sàng", "% mẫu xét nghiệm dương tính cúm", "Bang · tuần", "Delphi Epidata API"),
            ("FluSurv-NET", "Tỷ suất nhập viện cúm (18 bang tham gia)", "Bang · tuần", "Delphi Epidata API"),
            ("Nước thải NWSS (WVAL)", "Mức virus cúm A trong nước thải", "Trạm · tuần", "data.cdc.gov, GitHub Actions"),
            ("FluVaxView", "Độ phủ vaccine cúm ≥ 6 tháng tuổi", "Bang · mùa · tháng", "data.cdc.gov, GitHub Actions"),
            ("Open-Meteo", f"Nhiệt độ, độ ẩm, PM2.5 của {N['cities']['n']} đô thị", "Đô thị · ngày, giờ",
             "API thời tiết, chất lượng khí"),
            ("EPA AirData", "PM2.5 đo tại trạm (mã 88101)", "Trạm · ngày", "Tệp ZIP theo năm")]
    table(s, rows, M, 1.42, CW, [0.2, 0.39, 0.17, 0.24], size=13, row_h=0.46, bold_first=True)
    note_line(s, M, 6.25, CW, "Bảng tra cứu đi kèm: dân số 2020 (Census, Delphi); trong reference/: ngưỡng mức độ nhập viện "
                              f"của CDC theo bang, tuần nghỉ lễ 2010–2028, {N['cities']['n']} đô thị đo thời tiết (tối đa "
                              f"{N['cities']['max']} mỗi bang).")

    ex = raw["example"]
    days = raw["days"]
    s = D.new(f"Dữ liệu gốc: {vn(raw['rows'])} lần tải ({vn(raw['gb'], 1)} GB) lưu nguyên trạng theo ngày tải, "
              "mỗi lần ghi một dòng nhật ký",
              "Mỗi lần tải lưu vào raw/<nguồn>/<ngày tải>/, không sửa nội dung. manifest.jsonl ghi URL, thời điểm, mã "
              "HTTP, kích thước, sha256; lần tải lỗi cũng được ghi. Vài tệp đầu tiên của data.cdc.gov do nhóm tải tay "
              "bằng trình duyệt, ghi http_status = manual kèm ghi chú. Số liệu trên slide đọc từ manifest của tag "
              f"{DATA_TAG}. Định dạng gốc khác nhau giữa các nguồn nên bước làm sạch phải đưa về một khóa chung "
              "(bang, tuần).")
    text(s, M, 1.4, 5.7, 0.4, f"Cấu trúc thư mục raw/ (tag {DATA_TAG})", size=16, bold=True, color=BLUE)

    def short(p):
        d, f_ = p.rsplit("/", 1)
        return f"{d}/{f_[:15]}…{f_.rsplit('.', 1)[-1]}" if len(f_) > 30 else p
    tree = ["raw/"] + [f"├─ {short(p)}" for p in raw["tree"] if p] + ["└─ manifest.jsonl   (một dòng mỗi lần tải)"]
    box(s, M, 1.85, 5.75, 2.2, fill=LIGHT, line=None)
    text(s, M + 0.12, 1.92, 5.55, 2.1, tree, size=12, font=MONO, space=2)
    text(s, M, 4.2, 5.7, 0.4, "Một dòng manifest.jsonl", size=16, bold=True, color=BLUE)
    man_lines = [f'"source": "{ex["source"]}",',
                 f'"file": "…/{ex["file"].split("/")[-2]}/{ex["file"].split("/")[-1]}",',
                 '"url": "https://delphi.cmu.edu/epidata/v5/…",',
                 f'"fetched_at": "{ex["fetched_at"]}",',
                 f'"http_status": {ex["http_status"]}, "bytes": {ex["bytes"]},',
                 f'"sha256": "{ex["sha256"][:16]}…"']
    box(s, M, 4.65, 5.75, 1.75, fill=LIGHT, line=None)
    text(s, M + 0.12, 4.7, 5.55, 1.7, man_lines, size=12, font=MONO, space=1)
    text(s, M + 6.1, 1.4, 6.2, 0.4, "Định dạng gốc theo nguồn", size=16, bold=True, color=BLUE)
    rows = [("Nguồn", "Định dạng", "Trường chính"),
            ("Delphi (6 bộ)", "CSV.gz dạng dài", "signal, geo_value, reference_time, report_time, value; "
                                                       "archive__ giữ mọi lần sửa số"),
            ("Nước thải WVAL", "CSV, trạm × tuần", "State/Territory, Site, Population_Served, Site_WVAL, "
                                                  "Pathogen_Target, Week_End"),
            ("Vaccine", "CSV, bang × tháng", "Geography, Season/Survey Year, Month, Estimate (%), 95% CI (%)"),
            ("Open-Meteo", "JSON, đô thị", "daily: temperature_2m_mean, relative_humidity_2m_mean; hourly: pm2_5"),
            ("EPA AirData", "ZIP → CSV, trạm × ngày", "State Name, Date Local, Arithmetic Mean")]
    table(s, rows, M + 6.1, 1.85, CW - 6.1, [0.25, 0.22, 0.53], size=12, row_h=0.6, bold_first=True)
    codes = ", ".join("mất kết nối" if c == 0 else str(c) for c in raw["codes"][:3])
    note_line(s, M, 6.5, CW, f"{vn(raw['ok'])} lần tải thành công, {raw['manual']} tệp nhóm tải tay, {vn(raw['failed'])} "
                             f"lần lỗi ({codes}…) cũng được ghi · {raw['sources']} thư mục nguồn · {len(days)} ngày tải, "
                             f"{dmy(days[0], False)} → {dmy(days[-1])}")

    rng = {k: v["range"] for k, v in cl.items()}

    def yr(s_):
        t = pd.Timestamp(s_ if len(s_) > 7 else s_ + "-01")
        return t.year + (t.dayofyear - 1) / 365.25

    vax0 = int(rng["vaccine"][0][:4]) + 0.75
    vax1 = int(rng["vaccine"][1][:4]) + 1.4
    cov = [("ILINet (ILI)", yr(rng["ilinet"][0]), yr(rng["ilinet"][1]), BLUE),
           ("Xét nghiệm", yr(rng["lab_clinical"][0]), yr(rng["lab_clinical"][1]), BLUE),
           ("FluSurv-NET (18 bang)", yr(rng["flusurv"][0]), yr(rng["flusurv"][1]), BLUE),
           ("NHSN nhập viện", yr(rng["nhsn"][0]), yr(rng["nhsn"][1]), BLUE),
           ("NSSP cấp cứu", yr(rng["nssp"][0]), yr(rng["nssp"][1]), BLUE),
           ("Nước thải WVAL", yr(rng["wval"][0]), yr(rng["wval"][1]), BLUE),
           ("Vaccine (theo mùa)", vax0, vax1, GREEN),
           ("Thời tiết Open-Meteo", yr(rng["weather"][0]), yr(rng["weather"][1]), GREEN),
           ("PM2.5 EPA", yr(rng["epa_pm25"][0]), yr(rng["epa_pm25"][1]), GREEN)]
    cov_ = N["cover"]
    hi_ = cov_["high"]
    gap_s, gap8 = max(cov_["ili_season"].items(), key=lambda kv: len(kv[1]))
    nhsn_txt = (f"NHSN có từ {cov_['nhsn_first']:%m/%Y}, đủ 51 bang từ mùa {cov_['nhsn_full']}, nhưng trước 2022-23 gần "
                f"như không có tuần mức Cao (2020-21: {hi_.get('2020-21', 0)}, 2021-22: {hi_.get('2021-22', 0)} "
                "bang-tuần): mô hình cảnh báo chỉ có 3 mùa để học")
    s = D.new("Các nguồn bắt đầu ở những năm khác nhau, có chỗ thiếu, và số mới còn được sửa trong khoảng 4 tuần",
              "Biểu đồ: khoảng thời gian có số của từng nguồn trong clean/. NHSN đủ 51 bang từ mùa "
              f"{cov_['nhsn_full']}, nhưng số bang-tuần vượt mức Cao chỉ nhiều lên từ 2022-23 "
              f"({hi_.get('2022-23', 0)} bang-tuần), nên mô hình cảnh báo học trên 2022-23 đến 2024-25 và kiểm tra trên "
              "2025-26. Các đặc điểm bên phải quyết định các bước làm sạch ở Phần 3.")
    text(s, M, 1.38, 7.2, 0.4, [[("Khoảng thời gian có số liệu ", {"bold": True}),
                                 ("■ tín hiệu cúm  ", {"color": BLUE, "bold": True}),
                                 ("■ môi trường, vaccine", {"color": GREEN, "bold": True})]], size=14)
    chart_coverage(s, M - 0.05, 1.8, 7.3, 4.75, cov, 2003, 2027)
    text(s, M + 7.45, 1.38, CW - 7.45, 0.4, "Đặc điểm của dữ liệu gốc", size=16, bold=True, color=BLUE)
    text(s, M + 7.45, 1.85, CW - 7.45, 4.8,
         [nhsn_txt,
          f"ILINet thiếu {len(gap8)} bang ({', '.join(x.upper() for x in gap8)}) cả mùa {gap_s}; từ đầu chuỗi thiếu "
          + ", ".join(f"{st.upper()} đến mùa {b}" for st, (a, b) in cov_["ili_long"].items()),
          f"Bản công bố đầu của NHSN lệch > 5% so với bản cuối ở {vn(N['rev'][1]['NHSN nhập viện'][0])}% bang-tuần",
          "data.cdc.gov chặn truy cập từ Việt Nam (HTTP 403): tải bằng máy chủ GitHub ở Mỹ",
          "Lẫn mã ngoài phạm vi (PR, VI, GU, NYC), PM2.5 âm, nước thải WVAL > 1000"],
         size=14, bullets=True, space=9)

    # ---------------- Phan 3 ----------------
    D.section(3, "Tiền xử lý và kiểm định dữ liệu", "raw/ → clean/ → business/: làm sạch, chuẩn hóa, 28 quy tắc chất "
                                                    "lượng, thử bộ kiểm tra trên dữ liệu chèn lỗi")

    def step(src, frag):
        return next(x for x in cl[src]["steps"] if frag in x["action"])
    wv_old = step("wval", "ban tai cu")["rows"]
    wv_other = step("wval", "tac nhan khac")["rows"]
    wv_drop = step("wval", "> 1000")["rows"]
    wv_cap = step("wval", "chan tran")["rows"]
    epa_neg = step("epa_pm25", "am")
    vax_drop = step("vaccine", "khong phai vaccine")["rows"]
    s = D.new("Làm sạch từng nguồn vào clean/: lọc 51 đơn vị, bỏ trùng, giá trị sai miền thành thiếu, mọi thao tác "
              "ghi nhật ký",
              "Mỗi nguồn một bảng Parquet chuẩn hóa. Số dòng trong bảng lấy từ data/clean/_clean_log.json, nơi TV2 ghi "
              "lại từng thao tác. Nguyên tắc: không có báo cáo khác với 0%, nên mẫu số bằng 0 thì để trống.")
    rows = [("Thao tác", "Ví dụ trên dữ liệu thật", "Vì sao"),
            ("Lọc về 50 bang + DC", f"ILINet {vn(step('ilinet', 'ili_pct')['rows'])} dòng (NYC, PR, VI); NHSN "
             f"{vn(step('nhsn', 'hosp_flu')['rows'])}; EPA {vn(step('epa_pm25', 'bo ma ngoai')['rows'])} (PR)",
             "Phạm vi phân tích"),
            ("Bỏ trùng (bang, tuần), giữ bản công bố mới nhất", f"Nước thải: {vn(wv_old)} dòng của lần tải cũ",
             "CDC sửa số về sau"),
            ("Mẫu số bằng 0 → tỷ lệ để trống", f"ILINet {step('ilinet', 'num_patients = 0')['rows']} dòng, xét nghiệm "
             f"{step('lab_clinical', 'lab_specimens = 0')['rows']} dòng", "Không có báo cáo ≠ 0%"),
            ("Giá trị âm → thiếu", f"PM2.5 EPA {vn(epa_neg['rows'])} ngày-trạm ({epa_neg['detail'].replace('min=', 'thấp nhất ').replace('.', ',').replace('-', '−')})",
             "Sai miền vật lý"),
            ("Nước thải: chỉ cúm A; trạm WVAL > 1000 bỏ, 100–1000 chặn ở 100",
             f"Bỏ {vn(wv_other)} dòng SARS-CoV-2, RSV; {wv_drop} trạm-tuần bỏ, {wv_cap} chặn trần", "Sai miền đo"),
            ("Vaccine: chỉ cúm mùa, cấp bang, ≥ 6 tháng; lấy tháng 5 (cuối mùa)",
             f"Loại {vn(vax_drop)} dòng; 3 bang-mùa thiếu tháng 5 để trống", "Độ phủ là số cộng dồn"),
            (f"Thời tiết: trung bình tuần, trọng số dân số {N['cities']['min']}–{N['cities']['max']} đô thị mỗi bang",
             f"{N['cities']['full']} bang đủ {N['cities']['max']} đô thị; bỏ tuần cuối chưa đủ 7 ngày",
             "Đại diện nơi dân sống")]
    table(s, rows, M, 1.42, CW, [0.37, 0.43, 0.2], size=13, row_h=0.56, bold_first=True)
    clean_rows = sum(v["rows"] for v in cl.values())
    note_line(s, M, 6.3, CW, f"Kết quả: {len(cl)} bảng Parquet trong clean/ ({vn(clean_rows)} dòng), khóa (bang, tuần) "
                             "hoặc (bang, mùa); _clean_log.json ghi tệp đã đọc, từng thao tác và số dòng.")

    lags, rev = N["rev"]
    rv_nh = rev["NHSN nhập viện"]
    rv_last = [v[-1] for v in rev.values()]
    s = D.new("Chuẩn hóa về tuần MMWR, tính biến phái sinh, và gắn cờ 4 tuần sơ bộ vì CDC còn sửa số",
              "Bên trái: các phép biến đổi khi dựng business/. Bên phải: lý do chọn 4 tuần sơ bộ, đo từ lịch sử sửa số "
              f"của Delphi: bản công bố đầu của NHSN lệch hơn 5% ở {vn(rv_nh[0])}% bang-tuần, sau 4 tuần còn "
              f"{vn(rv_nh[-1])}%; ILINet và cấp cứu NSSP còn {vn(min(rv_last))}–{vn(sorted(rv_last)[1])}%. Dashboard vẽ 4 "
              "tuần này nét đứt; backtest dùng số đúng như lúc công bố.")
    text(s, M, 1.4, 6.0, 0.4, "clean/ → business/", size=16, bold=True, color=BLUE)
    text(s, M, 1.85, 6.0, 4.9,
         ["Khóa chung: mã bang 2 chữ thường; tuần = thứ Bảy kết thúc tuần MMWR; mùa bắt đầu từ tuần MMWR 40",
          "Độ ẩm tuyệt đối từ nhiệt độ và độ ẩm tương đối (công thức Magnus); độ chênh so với trung bình cùng bang, "
          "cùng tuần 2010–2025",
          "Mức CDC 0–4: so tỷ lệ nhập viện với ngưỡng riêng của từng bang",
          "Biến trễ 1–4 tuần; % thay đổi so với tuần trước và cùng kỳ mùa trước",
          "Cờ thiếu missing_*, cờ low_reporting (bệnh viện báo cáo < 50% mức thường), is_preliminary"],
         size=14, bullets=True, space=9)
    text(s, M + 6.35, 1.4, CW - 6.35, 0.4, f"Bản đầu bị sửa nhiều; sau 4 tuần còn {vn(min(rv_last))}–"
                                           f"{vn(max(rv_last))}%", size=16, bold=True, color=BLUE)
    chart_revisions(s, M + 6.25, 1.8, CW - 6.25, 4.25, lags, rev)
    note_line(s, M + 6.35, 6.1, CW - 6.35, "% bang-tuần lệch > 5% so với bản cuối, theo số tuần từ tuần số liệu đến "
                                           "lần công bố (lịch sử sửa số Delphi, từ 10/2023)", size=11)

    s = D.new(f"{len(q)} quy tắc chất lượng ở 4 mức chạy mỗi tuần; quy tắc mức lỗi không đạt thì dữ liệu không được "
              "đẩy lên",
              "Bốn mức từ đơn giản đến phức tạp: giá trị từng ô, từng bản ghi, quan hệ giữa các bảng, đối chiếu nhiều "
              f"bảng và nguồn ngoài. Báo cáo chất lượng trong git (chạy {dmy(N['quality']['built_at'])}): {q_ok} đạt, "
              f"{len(q_warn)} cảnh báo, {q_fail} không đạt; chạy lại các quy tắc trên dữ liệu của tag {DATA_TAG} cho "
              "cùng kết quả. Cảnh báo R09: 4 ô (hosp_flu và rate_flu của 2 tuần, MN mùa 2020-21) lệch khoảng 9% khi "
              "tính lại tỷ lệ từ số ca, ở mức rất thấp (0,3–0,6 ca /100.000 dân), nên chỉ là cảnh báo, chưa chắc sai.")
    levels = [(1, "Giá trị", ["% nằm trong 0–100", "Số đếm là số nguyên ≥ 0", "Thời tiết, PM2.5 trong miền vật lý",
                              "Tuần là thứ Bảy của tuần MMWR"]),
              (2, "Bản ghi", ["Khóa không trống, không trùng", "Đủ khung 51 bang × mọi tuần", "num_ili ≤ num_patients",
                              "Biến trễ khớp tuần trước", "Cờ sơ bộ đúng 4 tuần cuối"]),
              (3, "Quan hệ", ["Khóa ngoại fact → dim", "Thuộc tính thời gian khớp dim_time",
                              "dim_source trỏ đúng bảng, cột", "Mọi cột có trong từ điển dữ liệu"]),
              (4, "Nhiều bảng", ["Tổng 51 bang = toàn quốc (NHSN HRD), lệch ≤ 2%", "Tổng các bang = vùng HHS",
                                 "Mỗi ô business/ = ô clean/", "Bảng mùa khớp roll-up từ bảng tuần"])]
    lw = (CW - 0.6) / 4
    for i, (k, name, ex_) in enumerate(levels):
        xx = M + i * (lw + 0.2)
        box(s, xx, 1.42, lw, 3.75, fill=LIGHT, line=None)
        text(s, xx + 0.15, 1.5, lw - 0.3, 0.4, f"Mức {k} · {name}", size=16, bold=True, color=BLUE)
        text(s, xx + 0.15, 1.92, lw - 0.3, 0.55, [[(str(lv.get(k, 0)), {"size": 30, "bold": True}),
                                                   ("  quy tắc", {"size": 14, "color": MUTED})]], size=14)
        text(s, xx + 0.15, 2.55, lw - 0.3, 2.55, ex_, size=13, bullets=True, space=5)
    box(s, M, 5.35, CW, 1.35, fill=WHITE, line=BORDER)
    text(s, M + 0.2, 5.42, 3.6, 1.2, [[(f"{q_ok}/{len(q)}", {"size": 32, "bold": True, "color": GREEN})],
                                      [(f"đạt · {len(q_warn)} cảnh báo · {q_fail} không đạt", {"size": 14})]],
         size=14, space=0, anchor=MSO_ANCHOR.MIDDLE)
    w = q_warn[0] if q_warn else None
    text(s, M + 3.9, 5.45, CW - 4.1, 1.2,
         [f"Cảnh báo {w['rule']}: 2 tuần của MN mùa 2020-21 ({w['violations']} ô, trong {vn(w['checked'])} bang-tuần "
          "được kiểm tra) lệch hơn 5% khi tính lại tỷ lệ nhập viện từ số ca, ở mức rất thấp: cảnh báo, chưa chắc sai"
          if w else "Không có cảnh báo",
          "Cổng chặn: audit_data.py --strict và 02_warehouse.py --strict, chạy lại sau khi ghép kết quả phân tích; "
          "kiểm tra toàn vẹn nhật ký ↔ tệp ↔ Hugging Face đã bắt một sự cố thật ngày 10/11"], size=13, bullets=True,
         space=4)

    tp = inj["types"]
    missed = inj["missed_cols"]
    n_missed = inj["n"] - inj["caught"]
    raw_seeds = [x for x in inj["seeds"] if x[1] == "raw"]
    con_seeds = [x for x in inj["seeds"] if x[1] == "consistent"]
    s = D.new(f"Thử bộ kiểm tra trên dữ liệu chèn lỗi của TV4: bắt {inj['caught']}/{inj['n']} lỗi "
              f"({vn(inj['recall'], 1)}%), không báo động giả",
              "Kiểm định chính bộ kiểm định: TV4 dựng độc lập một bảng có chèn lỗi kèm đáp án; TV2 chạy toàn bộ quy "
              "tắc và chấm từng ô. Ba loại lỗi bị bắt hết; loại thiếu ngẫu nhiên lọt 52 ô, đều là num_ili, chỉ ra một "
              "quy tắc còn thiếu.")
    text(s, M, 1.38, 6.9, 0.4, "Tỷ lệ lỗi bị bắt theo loại lỗi (recall)", size=16, bold=True, color=BLUE)
    # bo loi cua TV4 (risk_factors/corrupt.py): so so bo NHSN thap hon 15-40%; "±10-50%" la bo tu sinh cua TV2
    lab = {"missing_block": "Mất khối nhiều tuần", "preliminary_revised": "Số sơ bộ NHSN báo thiếu 15–40%",
           "duplicate": "Trùng dòng", "missing_random": "Thiếu ngẫu nhiên (ô rải rác)"}
    rows_c = [(lab[k], v[2], f"{vn(v[2], 0)}% ({v[1]}/{v[0]})", BLUE if v[2] >= 99.9 else VERMILION)
              for k, v in tp.items()]
    chart_recall(s, M - 0.05, 1.85, 6.95, 4.2, rows_c)
    xr = M + 7.25
    box(s, xr, 1.42, CW - 7.25, 1.35, fill=LIGHT, line=None)
    text(s, xr + 0.2, 1.47, CW - 7.65, 1.25,
         [[(f"{inj['caught']}/{inj['n']}", {"size": 32, "bold": True, "color": BLUE})],
          [(f"lỗi bị bắt ({vn(inj['recall'], 1)}%), {inj['false']} báo động giả", {"size": 14})]], size=14, space=0,
         anchor=MSO_ANCHOR.MIDDLE)
    # injection_test.md chi liet ke 30 loi lot dau tien (inject.py: head(30)); Chuong 4 cua TV4 (co dap an day du)
    # xac nhan ca 52 loi lot deu la o num_ili bi xoa trong khi ili_pct van con
    if set(missed) != {"num_ili"}:
        print(f"Canh bao: loi lot khong chi o num_ili: {missed}", file=sys.stderr)
    text(s, xr, 2.95, CW - 7.25, 3.8,
         ["Bộ lỗi do TV4 dựng độc lập, có đáp án; chấm từng ô (bang, tuần, cột)",
          f"{n_missed} lỗi lọt đều là ô num_ili bị xóa trong khi ili_pct vẫn còn: chưa có quy tắc đối chiếu hai cột "
          "→ cần bổ sung",
          f"Bộ lỗi tự sinh, 3 seed: bắt {vn(min(x[4] for x in raw_seeds), 0)}–{vn(max(x[4] for x in raw_seeds), 0)}%; "
          f"khi kẻ sửa tính lại mọi cột phái sinh chỉ còn {vn(min(x[4] for x in con_seeds), 0)}–"
          f"{vn(max(x[4] for x in con_seeds), 0)}%"],
         size=14, bullets=True, space=9)

    # ---------------- Phan 4 ----------------
    D.section(4, "Phương pháp lưu trữ dữ liệu", "Data lake nhiều tầng trên Hugging Face, star schema, trường và kiểu "
                                                "dữ liệu, truy vấn OLAP bằng DuckDB")

    s = D.new("Data lake 4 tầng: raw/ chỉ thêm, clean/ và business/ dựng lại mỗi tuần trên Hugging Face; sandbox/ "
              "không đẩy lên",
              f"Cả nhóm đọc chung một kho: repo dataset {HF_REPO_ID} trên Hugging Face, gồm raw/, clean/, business/ và "
              "reference/ (bảng tra cứu: ngưỡng CDC, ngày lễ, đô thị). sandbox/ chứa dữ liệu giả lập của TV4, TV5, "
              "không đẩy lên và không bao giờ ghép vào business/. Lưu Parquet vì lưu theo cột, nén tốt, giữ kiểu dữ "
              "liệu (Int64 có ô trống, datetime, bool) và đọc thẳng qua hf://. Mỗi lần cập nhật gắn tag; báo cáo và "
              f"slide dùng tag {DATA_TAG}.")
    zones = [("raw/", "Dữ liệu gốc", [f"Nguyên trạng theo ngày tải, {raw['sources']} thư mục nguồn",
                                      "Chỉ thêm, không ghi đè", "manifest.jsonl: URL, thời điểm, sha256"],
              f"CSV.gz, JSON, ZIP · {vn(raw['gb'], 1)} GB"),
             ("clean/", "Chuẩn hóa từng nguồn", [f"{len(cl)} bảng, mỗi nguồn một bảng", "Khóa (bang, tuần) hoặc (bang, mùa)",
                                                 "_clean_log.json ghi mọi thao tác"], "Parquet"),
             ("business/", "Kho cho phân tích", ["Star schema: 2 bảng sự kiện, 3 bảng chiều",
                                                 "Kết quả TV3–TV5 ghép vào", "fluwatch.duckdb: 4 view OLAP"],
              "Parquet, DuckDB, JSON"),
             ("sandbox/", "Dữ liệu giả lập", ["Kịch bản kiểm tra phương pháp", "Bộ dữ liệu chèn lỗi có đáp án",
                                               "Luôn có is_synthetic, sim_seed", "Không ghép vào business/"],
              "Parquet · chỉ trên máy")]
    zw = (CW - 0.3 * 3) / 4
    for i, (name, sub, items, fmt) in enumerate(zones):
        xx = M + i * (zw + 0.3)
        is_sb = name == "sandbox/"
        box(s, xx, 1.42, zw, 3.3, fill=LIGHT if not is_sb else WHITE, line=BLUE if not is_sb else MUTED,
            width=1.25, dash=MSO_LINE_DASH_STYLE.DASH if is_sb else None)
        text(s, xx + 0.12, 1.5, zw - 0.24, 0.45, name, size=20, bold=True, color=BLUE if not is_sb else MUTED,
             font=MONO)
        text(s, xx + 0.12, 1.98, zw - 0.24, 0.4, sub, size=14, bold=True)
        text(s, xx + 0.12, 2.42, zw - 0.24, 1.75, items, size=13, bullets=True, space=4)
        text(s, xx + 0.12, 4.22, zw - 0.24, 0.42, fmt, size=12, color=MUTED)
        if i < 2:
            arrow(s, xx + zw + 0.04, 2.9, 0.22, 0.3)
    gov = [("Phiên bản", "Tag vYYYY-MM-DD mỗi lần cập nhật; đọc lại đúng bản bằng tham số --revision <tag>"),
           ("Sao lưu, khôi phục", "Repo riêng tư FluDataset-backup; khôi phục thử khớp 6/6 bảng, 9 phút"),
           ("Từ điển, lineage", "Mỗi cột: kiểu, đơn vị, % thiếu, nguồn, phép biến đổi; owner, steward từng nguồn"),
           ("Truy cập", "load_flu_week() của TV2 hoặc pd.read_parquet(\"hf://datasets/…\")")]
    gw = (CW - 0.2 * 3) / 4
    text(s, M, 4.9, CW, 0.4, "Quản trị kho", size=16, bold=True)
    for i, (h, b) in enumerate(gov):
        xx = M + i * (gw + 0.2)
        box(s, xx, 5.32, gw, 1.38, fill=WHITE, line=BORDER)
        text(s, xx + 0.1, 5.38, gw - 0.2, 1.3, [[(h, {"bold": True, "color": BLUE})], b], size=13, space=3)

    # Star schema
    def tbox(x, y, w, h, name, shape, lines, head=BLUE):
        box(s, x, y, w, h, fill=WHITE, line=head, width=1.5, shape=MSO_SHAPE.RECTANGLE)
        hb = box(s, x, y, w, 0.42, fill=head, line=head, width=1.5, shape=MSO_SHAPE.RECTANGLE)
        text(s, x + 0.08, y + 0.02, w - 0.16, 0.38, [[(name, {"bold": True, "color": WHITE, "font": MONO}),
                                                      (f"  {shape}", {"color": WHITE, "size": 11})]], size=14,
             anchor=MSO_ANCHOR.MIDDLE, space=0)
        text(s, x + 0.08, y + 0.48, w - 0.16, h - 0.52, lines, size=12, space=2)
        return hb

    sh_ = {k: f"{vn(v['rows'])} × {len(v['columns'])}" for k, v in T.items()}
    s = D.new("Star schema: bảng sự kiện bang × tuần ở giữa, ba bảng chiều cho phép roll-up và drill-down",
              "fact_flu_week là bảng chính: mỗi dòng một bang × một tuần. Ba bảng chiều mang phân cấp: bang → vùng HHS "
              "→ toàn quốc; tuần → tháng → năm và tuần → mùa; dim_source mô tả nguồn của từng cột. fact_season_summary "
              "là roll-up theo mùa, có mốc mùa của TV3. Kết quả phân tích của TV3–TV5 lưu cạnh kho, đúng tên file và "
              "cột đã thống nhất.")
    fx, fy, fw, fh = 4.55, 2.45, 4.25, 2.3
    tbox(fx, fy, fw, fh, "fact_flu_week", sh_["fact_flu_week"],
         [[("Khóa chính: ", {"bold": True}), ("(state, week)", {"font": MONO})],
          "Tín hiệu cúm: ILI, nhập viện, cấp cứu, xét nghiệm, nước thải",
          "Môi trường, vaccine, ngày lễ", "Biến trễ, % thay đổi, cờ thiếu, cờ sơ bộ"])
    tbox(0.5, 2.45, 3.3, 2.3, "dim_state", sh_["dim_state"],
         [[("Khóa: ", {"bold": True}), ("state", {"font": MONO})], "Phân cấp: bang → vùng HHS → toàn quốc",
          "Dân số, vĩ độ, kinh độ, 48 bang lục địa", "cluster_id (TV3)"])
    tbox(fx, 1.28, fw, 0.98, "dim_time", sh_["dim_time"],
         [[("Khóa: ", {"bold": True}), ("week", {"font": MONO}), ("  ·  tuần → tháng → năm; tuần → mùa", {})]])
    tbox(9.55, 2.45, 3.28, 2.3, "dim_source", sh_["dim_source"],
         [[("Khóa: ", {"bold": True}), ("source_id", {"font": MONO})], "Nguồn của từng cột (fact_columns)",
          "Quy tắc cập nhật, giấy phép", "owner, steward"])
    tbox(0.5, 5.05, 5.6, 1.62, "fact_season_summary", sh_["fact_season_summary"],
         [[("Khóa chính: ", {"bold": True}), ("(state, season)", {"font": MONO})],
          "Roll-up tuần → mùa: tổng nhập viện, đỉnh, số tuần mức Cao",
          "Mốc mùa TV3: mức nền, khởi phát, đỉnh, độ nặng"])
    tbox(6.4, 5.05, 6.43, 1.62, "kết quả phân tích (TV3–TV5)", "",
         [[("TV3: ", {"bold": True}), ("season_milestones, season_phase, state_cluster", {"font": MONO, "size": 11.5})],
          [("TV4: ", {"bold": True}), ("risk_rate_ratios, whatif", {"font": MONO, "size": 11.5})],
          [("TV5: ", {"bold": True}), ("alert_forecast, model_eval, roc_points", {"font": MONO, "size": 11.5})]],
         head=MUTED)
    connector(s, 3.8, 3.6, fx, 3.6, color=BLUE, width=2)
    connector(s, fx + fw / 2, 2.26, fx + fw / 2, fy, color=BLUE, width=2)
    connector(s, fx + fw, 3.6, 9.55, 3.6, color=BLUE, width=2, dash=MSO_LINE_DASH_STYLE.DASH)
    connector(s, 2.0, 4.75, 2.0, 5.05, color=BLUE, width=2)
    connector(s, fx + 0.6, fy + fh, fx + 0.6, 5.05, color=BLUE, width=2)
    text(s, 3.82, 3.25, 0.75, 0.33, "state", size=11, color=BLUE, font=MONO, align=PP_ALIGN.CENTER)
    text(s, fx + fw / 2 + 0.06, 2.24, 0.8, 0.25, "week", size=11, color=BLUE, font=MONO)
    text(s, fx + fw + 0.02, 3.25, 0.75, 0.33, "cột", size=11, color=BLUE, align=PP_ALIGN.CENTER)
    text(s, 2.06, 4.77, 0.8, 0.27, "state", size=11, color=BLUE, font=MONO)
    text(s, fx + 0.66, 4.77, 2.2, 0.27, "roll-up tuần → mùa", size=11, color=BLUE)

    # fact_flu_week: truong va kieu
    cols = T["fact_flu_week"]["columns"]
    fd = dic["fact_flu_week"]["cols"]
    groups = {
        "Khóa, thời gian": ["state", "week", "epiweek", "season", "season_week", "mmwr_year", "mmwr_week"],
        "Tín hiệu cúm": [c for c in cols if c in ("ili_pct", "num_ili", "num_patients", "num_providers", "hosp_flu",
                                                  "rate_flu", "hosp_reporting", "beds_flu_pct", "ed_pct_flu",
                                                  "ed_pct_covid", "lab_pct_pos", "lab_specimens", "flusurv_rate", "wval",
                                                  "wval_mean", "wval_sites", "wval_sites_extreme", "wval_sites_capped")],
        "Mức CDC": ["cdc_level", "cdc_level_name", "low_reporting"],
        "Môi trường, vaccine": [c for c in cols if c.startswith(("temp_mean", "abs_humidity", "ah_anomaly", "pm25",
                                                                  "epa_sites", "n_cities", "flu_vax", "vax_"))
                                and "_lag" not in c],
        "Lịch": ["holiday_week", "winter_break", "weeks_to_holiday"],
    }
    used = {c for v in groups.values() for c in v}
    groups["Phái sinh"] = [c for c in cols if c not in used]
    n_lag = sum(1 for c in cols if "_lag" in c)
    n_miss = sum(1 for c in cols if c.startswith("missing_"))
    if sum(len(v) for v in groups.values()) != len(cols):
        print("Canh bao: nhom cot fact_flu_week khong khop", file=sys.stderr)

    def ty(c):
        return fd.get(c, ("?",))[0]

    def miss(c):
        v = float(fd.get(c, (None, "nan"))[1])
        return "0%" if v == 0 else vn(v, 1) + "%"

    def fld(c, extra="", name=None, lead=""):
        """Mot truong: ten cot (Consolas), kieu va % thieu cua chinh cot do (xam)."""
        out = [(lead, {"size": 12})] if lead else []
        return out + [(name or c, {"font": MONO, "size": 12}),
                      (f" {ty(c)}{extra} ({miss(c)})", {"color": MUTED, "size": 12})]

    def join(*parts):
        out = []
        for i, p_ in enumerate(parts):
            out += ([("  ·  ", {})] if i else []) + p_
        return out
    rows = [("Nhóm (số cột)", "Trường tiêu biểu: kiểu dữ liệu (% thiếu)", "Đơn vị, ý nghĩa"),
            (f"Khóa, thời gian ({len(groups['Khóa, thời gian'])})",
             join(fld("state"), fld("week"), fld("season"), fld("season_week")),
             "Khóa (state, week); tuần = thứ Bảy cuối tuần MMWR"),
            (f"Tín hiệu cúm ({len(groups['Tín hiệu cúm'])})",
             join(fld("ili_pct"), fld("num_ili"), fld("rate_flu"), fld("ed_pct_flu")),
             "%, lượt khám, ca /100.000 dân"),
            (f"Mức CDC ({len(groups['Mức CDC'])})",
             join(fld("cdc_level", " 0–4"), fld("cdc_level_name"), fld("low_reporting")),
             "Rất thấp … Rất cao theo ngưỡng từng bang"),
            (f"Môi trường, vaccine ({len(groups['Môi trường, vaccine'])})",
             join(fld("abs_humidity"), fld("ah_anomaly"), fld("pm25_epa"), fld("flu_vax_pct")),
             "g/m³, µg/m³, % dân số"),
            (f"Lịch ({len(groups['Lịch'])})",
             join(fld("holiday_week", " 0/1"), fld("weeks_to_holiday")), "Lễ Tạ ơn, Giáng sinh, Năm mới"),
            (f"Phái sinh ({len(groups['Phái sinh'])})",
             join(fld("wow_pct"), [(f"{n_lag} biến trễ ", {"size": 12}), ("*_lag1…4", {"font": MONO, "size": 12})],
                  fld("missing_ili", name="missing_*", lead=f"{n_miss} cờ "), fld("is_preliminary")),
             "% thay đổi, giá trị tuần trước, cờ")]
    sh_f = dic["fact_flu_week"].get("shape", (T["fact_flu_week"]["rows"], len(cols)))
    s = D.new(f"fact_flu_week: {vn(sh_f[0])} dòng × {sh_f[1]} cột chia 6 nhóm, mỗi cột có kiểu dữ liệu và ý nghĩa rõ "
              "ràng",
              "Kiểu dữ liệu đọc từ từ điển dữ liệu do TV2 sinh tự động từ các file Parquet thật. Int64 (chữ I hoa) là "
              "số nguyên cho phép ô trống. Số trong ngoặc là % ô trống của chính cột đó. Tỷ lệ thiếu cao ở nhập viện "
              "và cấp cứu là do nguồn bắt đầu muộn (2020, 2022), không phải lỗi; wow_pct là % thay đổi của rate_flu "
              "nên thiếu theo NHSN, thêm các tuần trước đó bằng 0; cờ missing_* ghi rõ từng ô.")
    table(s, rows, M, 1.42, CW, [0.19, 0.57, 0.24], size=13, row_h=0.66, bold_first=True)
    note_line(s, M, 6.3, CW, "Kiểu theo từ điển dữ liệu (docs/tu_dien_du_lieu.md, sinh từ Parquet): str, string = chuỗi; "
                             "Int64 = số nguyên có ô trống; float64 = số thực; datetime64 = ngày; bool = đúng/sai.")

    # Bang chieu va bang mua
    s = D.new("Ba bảng chiều và bảng mùa: khóa, phân cấp và các trường chính",
              "Mỗi thẻ là một bảng: tên, số dòng × số cột, khóa và các trường chính kèm kiểu dữ liệu. dim_source là "
              "metadata quản trị: ai phụ trách thu thập (owner), ai làm sạch (steward), quy tắc cập nhật, giấy phép.")
    cards = [("dim_state", [("state", "mã bang (khóa)"), ("state_name", "tên bang"), ("hhs_region", "vùng HHS 1–10"),
                            ("population", "dân số 2020"), ("contiguous", "thuộc 48 bang lục địa + DC"),
                            ("lat", "vĩ độ trọng tâm dân số"), ("cluster_id", "cụm bang (TV3)")]),
             ("dim_time", [("week", "thứ Bảy cuối tuần MMWR (khóa)"), ("epiweek", "năm-tuần YYYYWW"),
                           ("season", "mùa cúm, ví dụ 2024-25"), ("season_week", "tuần trong mùa (1 = MMWR 40)"),
                           ("month", "tháng"), ("in_flu_season", "thuộc tuần MMWR 40–20"),
                           ("holiday_week", "tuần có lễ lớn (0/1)")]),
             ("dim_source", [("source_id", "mã nguồn (khóa)"), ("provider", "đơn vị cung cấp"),
                             ("access", "cách truy cập: API, Actions, tệp"), ("clean_table", "bảng trong clean/"),
                             ("fact_columns", "cột của kho lấy từ nguồn này"), ("update_rule", "quy tắc cập nhật"),
                             ("revised", "nguồn có sửa số cũ không")]),
             ("fact_season_summary", [("state", "mã bang (khóa)"), ("season", "mùa (khóa)"),
                                      ("baseline", "mức nền của bang × mùa"), ("onset_week", "tuần khởi phát"),
                                      ("peak_week", "tuần đỉnh"), ("severity", "đỉnh nhập viện /100.000"),
                                      ("hosp_total", "tổng ca nhập viện của mùa")])]
    cw2, chh = (CW - 0.3) / 2, 2.62
    for i, (tname, flds) in enumerate(cards):
        xx, yy = M + (i % 2) * (cw2 + 0.3), 1.42 + (i // 2) * (chh + 0.18)
        d_ = dic[tname]
        box(s, xx, yy, cw2, chh, fill=WHITE, line=BORDER)
        shp = d_.get("shape", (T[tname]["rows"], len(T[tname]["columns"])))
        text(s, xx + 0.15, yy + 0.08, cw2 - 0.3, 0.4,
             [[(tname, {"bold": True, "color": BLUE, "font": MONO, "size": 16}),
               (f"   {vn(shp[0])} dòng × {shp[1]} cột · khóa {d_.get('key', '')}", {"color": MUTED, "size": 12})]],
             size=14, space=0)
        lines = []
        for c, mean in flds:
            t_ = d_["cols"][c][0]
            lines.append([(c, {"font": MONO, "bold": True}), (f"  {t_}", {"color": BLUE}), (f"  {mean}", {})])
        text(s, xx + 0.15, yy + 0.55, cw2 - 0.3, chh - 0.6, lines, size=12, space=2)

    # OLAP
    pv = N["olap"]
    seasons = [c for c in pv.columns if c != "hhs_region"]
    n_top = int((pv[seasons].idxmax(axis=1) == "2024-25").sum()) if "2024-25" in seasons else 0
    s = D.new(f"DuckDB truy vấn thẳng các file Parquet: phép pivot cho thấy mùa 2024-25 có đỉnh nhập viện cao nhất ở "
              f"{n_top}/{len(pv)} vùng HHS",
              "fluwatch.duckdb có 4 view: v_flu_week (fact nối 3 chiều), v_region_week, v_nation_week, v_state_season. "
              "Khi gộp nhiều bang, tỷ lệ nhập viện = tổng ca / tổng dân số, không lấy trung bình các tỷ lệ. Bảng bên "
              "phải chạy lại truy vấn pivot mẫu của TV2 trên Parquet của tag.")
    text(s, M, 1.38, 6.0, 0.4, "Truy vấn pivot (vùng HHS × mùa)", size=16, bold=True, color=BLUE)
    box(s, M, 1.82, 6.0, 1.9, fill=LIGHT, line=None)
    text(s, M + 0.12, 1.88, 5.8, 1.8, N["olap_sql"].splitlines(), size=11.5, font=MONO, space=1)
    text(s, M, 3.92, 6.0, 0.4, "5 phép OLAP và chỗ dùng trên dashboard", size=16, bold=True, color=BLUE)
    ops = [("Roll-up", "bang → vùng → toàn quốc; tuần → mùa (gộp có trọng số dân số)"),
           ("Drill-down", "toàn quốc → vùng → bang bằng bộ lọc chung"),
           ("Slice", "một tuần: tile map; một mùa: mọi trang"),
           ("Dice", "vùng × mùa × tuần trong mùa"),
           ("Pivot", "heatmap bang × tuần, bảng mốc mùa theo mùa")]
    text(s, M, 4.35, 6.0, 2.4, [[(h + ": ", {"bold": True}), (d, {})] for h, d in ops], size=13.5, bullets=True,
         space=5)
    rows = [("Vùng HHS",) + tuple(seasons)]
    fills = {}
    for i, r in pv.iterrows():
        vals = [r[c] for c in seasons]
        mx = max(vals)
        rows.append((str(int(r["hhs_region"])),) + tuple(vn(v, 1) for v in vals))
        for j, v in enumerate(vals):
            if v == mx:
                fills[(len(rows) - 1, j + 1)] = PALE_BLUE
    text(s, M + 6.4, 1.38, CW - 6.4, 0.4, "Đỉnh tỷ lệ nhập viện của vùng (/100.000 dân)", size=16, bold=True,
         color=BLUE)
    table(s, [list(r) for r in rows], M + 6.4, 1.82, CW - 6.4, [0.2] + [0.2] * len(seasons), size=12.5,
          row_h=0.4, fills=fills, aligns=[PP_ALIGN.CENTER] * (len(seasons) + 1))
    note_line(s, M + 6.4, 6.35, CW - 6.4, "Ô tô xanh: mùa có đỉnh cao nhất của từng vùng.", size=12)

    # ---------------- Phan 5 ----------------
    D.section(5, "Phân tích và mô hình", "Phần bổ sung, giải thích các con số trên dashboard: kiểm định thống kê, độ "
                                         "phù hợp, đánh giá mô hình bằng ROC, AUC")

    s = D.new("Một định nghĩa mốc mùa dùng chung cho cả hệ thống: mức nền, khởi phát, đỉnh",
              "Hình minh họa (không phải số liệu thật). Mức nền kiểu CDC tính riêng từng bang × mùa. Khởi phát cần 3 "
              "tuần liên tiếp trên mức nền và, từ 2016-17, tuần đầu phải có xét nghiệm dương tính ≥ 2% để tránh "
              "khởi phát giả do COVID-19, RSV. TV4, TV5 và dashboard dùng lại đúng định nghĩa này.")
    gx, gy, gw2, gh = M + 0.35, 1.55, 6.3, 4.35
    base = 0.33
    box(s, gx, gy + gh * (1 - base), gw2, gh * base, fill=PALE_BLUE, line=None, shape=MSO_SHAPE.RECTANGLE)
    connector(s, gx, gy + gh, gx + gw2, gy + gh, color=MUTED, width=1)
    connector(s, gx, gy, gx, gy + gh, color=MUTED, width=1)
    connector(s, gx, gy + gh * (1 - base), gx + gw2, gy + gh * (1 - base), color=INK, width=1.5,
              dash=MSO_LINE_DASH_STYLE.DASH)
    weeks = list(range(0, 33))

    def curve(k):
        return 0.16 + 0.03 * math.sin(k * 1.3) + 0.78 * math.exp(-((k - 17) / 5.0) ** 2)
    pts = [(gx + gw2 * k / 32, gy + gh * (1 - curve(k))) for k in weeks]
    fb = s.shapes.build_freeform(I(pts[0][0]), I(pts[0][1]))
    fb.add_line_segments([(I(px_), I(py_)) for px_, py_ in pts[1:]], close=False)
    fr = fb.convert_to_shape()
    fr.fill.background()
    fr.line.color.rgb = BLUE
    fr.line.width = Pt(3)
    fr.shadow.inherit = False
    on_k = next(k for k in weeks if curve(k) >= base and curve(k + 1) >= base and curve(k + 2) >= base)
    for j in range(3):
        px_, py_ = pts[on_k + j]
        mk = s.shapes.add_shape(MSO_SHAPE.OVAL, I(px_ - 0.09), I(py_ - 0.09), I(0.18), I(0.18))
        mk.fill.solid()
        mk.fill.fore_color.rgb = ORANGE
        mk.line.color.rgb = WHITE
        mk.shadow.inherit = False
    pk = max(weeks, key=curve)
    px_, py_ = pts[pk]
    mk = s.shapes.add_shape(MSO_SHAPE.OVAL, I(px_ - 0.11), I(py_ - 0.11), I(0.22), I(0.22))
    mk.fill.solid()
    mk.fill.fore_color.rgb = VERMILION
    mk.line.color.rgb = WHITE
    mk.shadow.inherit = False
    ox, oy = pts[on_k]
    connector(s, ox, oy - 0.12, ox - 0.5, gy + 1.15, color=ORANGE, width=1.25)
    text(s, gx + 0.1, gy + 0.35, 2.4, 0.8, [[("Khởi phát", {"bold": True, "color": ORANGE})],
                                            "tuần đầu của 3 tuần", "liên tiếp ≥ mức nền"], size=12, space=0)
    text(s, px_ + 0.2, py_ - 0.36, 2.6, 0.3, [[("Đỉnh", {"bold": True, "color": VERMILION}), (": tuần cao nhất", {})]],
         size=12, space=0)
    text(s, gx + gw2 - 3.3, gy + gh * (1 - base) - 0.36, 3.25, 0.32, "Mức nền", size=12, bold=True,
         align=PP_ALIGN.RIGHT)
    text(s, gx + 0.1, gy + gh - 0.42, 3.4, 0.32, "Dưới mức nền: ngoài mùa cúm", size=12, color=BLUE)
    text(s, gx - 0.45, gy + gh / 2 - 0.2, 0.4, 0.4, "ILI", size=12, color=MUTED)
    text(s, gx, gy + gh + 0.05, gw2, 0.3, "tuần trong mùa (1 = tuần MMWR 40, đầu tháng 10) →", size=12, color=MUTED)
    text(s, gx, gy + gh + 0.38, gw2, 0.3, "Hình minh họa, không phải số liệu thật", size=11, color=MUTED)
    xr = M + 7.25
    defs = [("Mức nền", "trung bình + 2 độ lệch chuẩn ILI các tuần không có cúm (xét nghiệm dương tính < 2%) của 3 mùa "
             "trước; bỏ mùa 2020-21"),
            ("Khởi phát", "3 tuần liên tiếp ≥ mức nền; từ 2016-17 tuần đầu phải có xét nghiệm dương tính ≥ 2%"),
            ("Đỉnh, độ nặng", "tuần và giá trị cao nhất; độ nặng = đỉnh nhập viện NHSN (từ 2021-22)"),
            ("Giai đoạn mùa", "chưa bắt đầu → đang lên → đỉnh → đang giảm"),
            ("Thiếu ILINet", "8 bang thiếu ILINet mùa 2025-26 dùng cấp cứu NSSP thay thế")]
    text(s, xr, 1.45, CW - 7.25, 4.5, [[(h + ": ", {"bold": True, "color": BLUE}), (d, {})] for h, d in defs],
         size=14, space=10)
    box(s, xr, 5.65, CW - 7.25, 1.05, fill=LIGHT, line=None)
    text(s, xr + 0.15, 5.7, CW - 7.55, 0.95,
         [[(f"Áp dụng: ", {"bold": True}),
           (f"{on['n']}/51 bang đã khởi phát đến tuần {on['confirmed_by_week']} của mùa {cur['season']}, trung vị các "
            f"mùa trước ở cùng thời điểm là {vn(on['history_median'])} bang", {})]], size=13.5,
         anchor=MSO_ANCHOR.MIDDLE, space=0)

    ld_ili = lead.loc["ili_pct"]
    ld_ww = lead.loc["wval_mean"]
    s = D.new(f"Cúm lan từ Nam lên Bắc (ρ = {vn(sd['rho_lat'], 2)}, cùng chiều ở {sd['seasons_rho_lat_positive']}/"
              f"{sd['n_seasons']} mùa); ILI báo hiệu sớm hơn nhập viện",
              "Kết quả của TV3 (Chương 3), là nền cho trang Mùa vụ và Địa lý. Mỗi chấm là một bang-mùa: bang ở vĩ "
              "độ cao khởi phát muộn hơn. Phân cụm không dùng tọa độ mà vẫn ra các cụm liền nhau về địa lý.")
    D.picture(s, FIG / "tv3_onset_latitude.png", M, 1.42, 6.9, 4.9)
    xr = M + 7.2
    text(s, xr, 1.45, CW - 7.2, 5.2,
         [f"Tuần khởi phát tăng theo vĩ độ (Spearman ρ = {vn(sd['rho_lat'], 2)}, p < 0,001), không theo kinh độ "
          f"(p = {vn(sd['p_lon'], 2)})",
          f"Phân cụm Ward theo hình dạng đường cong, không dùng tọa độ: {vn(geo['same_cluster_share'] * 100)}% cặp bang "
          f"láng giềng cùng cụm (ngẫu nhiên {vn(geo['null_share'] * 100)}%, p = {vn(geo['p_value'], 4)})",
          f"Khác biệt giữa 10 vùng HHS: tuần khởi phát (Kruskal-Wallis p < 0,001) và đỉnh ILI (p < 0,001); độ nặng "
          f"thì không (p = {vn(kw['severity']['p_value'], 2)})",
          f"ILI đạt nửa đỉnh trước nhập viện trung bình {vn(ld_ili['lead_mean'], 1)} tuần ở "
          f"{vn(ld_ili['share_earlier'] * 100)}% bang-mùa; nước thải chỉ trước {vn(ld_ww['lead_mean'], 1)} tuần"],
         size=14, bullets=True, space=10)

    s = D.new("Độ ẩm thấp bất thường đi trước mùa cúm 1–4 tuần; PM2.5 cao đi kèm ILI cao; vaccine chưa đủ bằng chứng",
              "Kết quả của TV4 (Chương 4), là nền cho trang Yếu tố ảnh hưởng. Forest plot vẽ lại từ "
              "data/business/risk_rate_ratios.csv: rate ratio của mô hình Negative Binomial (số ca ILI, offset số bệnh "
              "nhân khám) có hiệu ứng cố định bang, mùa, tuần trong mùa; khoảng tin cậy cụm theo bang. Vaccine và "
              "nghỉ lễ lấy từ mô hình trễ 0. Đây là liên hệ thống kê, không phải quan hệ nhân quả.")
    text(s, M, 1.38, 7.6, 0.4, "Rate ratio của số ca ILI (KTC 95%, thang log)", size=16, bold=True, color=BLUE)

    def rrow(fac, lag, lab, color, bold=False):
        r_ = rr[(rr["factor"] == fac) & (rr["model"] == f"nb_lag{lag}")].iloc[0]
        return (lab, r_["rr"], r_["ci_low"], r_["ci_high"], color, bold)
    frows = ([("head", "Độ ẩm tuyệt đối, +1 g/m³")]
             + [rrow("ah", k, f"trễ {k} tuần", BLUE) for k in range(5)]
             + [("head", "Bụi mịn PM2.5, +10 µg/m³")]
             + [rrow("pm25", k, f"trễ {k} tuần", ORANGE) for k in range(5)]
             + [rrow("vax", 0, "Vaccine, +10 điểm %", VERMILION, True),
                rrow("holiday", 0, "Tuần nghỉ lễ", MUTED, True)])
    yb = forest_plot(s, M, 1.86, frows)
    note_line(s, M, yb, 7.6, "Vạch đứt: RR = 1 (không liên hệ). Chấm đặc, số in đậm: khoảng tin cậy không chứa 1. "
                             "Vaccine, nghỉ lễ lấy từ mô hình trễ 0.", size=11)
    xr = M + 7.95
    sw = (CW - 7.95 - 0.15) / 2
    p_lab = N["shaman_sens"].loc["c", "p_one_sided"]
    tiles = [(f"p = {vn(sh['p_one_sided'], 3)}", f"Hoán vị Shaman: độ ẩm 2–4 tuần trước khởi phát thấp hơn tuần ngẫu "
              f"nhiên, {vn(sh['n_pairs'])} bang-mùa"),
             (f"{vn((1 - ah.max()) * 100, 1)}–{vn((1 - ah.min()) * 100, 1)}%", "ILI giảm theo mỗi +1 g/m³ độ ẩm, "
              "trễ 1–4 tuần; cùng tuần thì không")]
    for i, (big, small) in enumerate(tiles):
        xx = xr + i * (sw + 0.15)
        box(s, xx, 1.42, sw, 1.62, fill=LIGHT, line=None)
        text(s, xx + 0.12, 1.47, sw - 0.24, 0.5, big, size=22, bold=True, color=BLUE)
        text(s, xx + 0.12, 1.98, sw - 0.24, 1.05, small, size=11.5, space=0)
    text(s, xr, 3.25, CW - 7.95, 3.5,
         [f"PM2.5 cao hơn 10 µg/m³: ILI cao hơn {vn((pm_all.min() - 1) * 100)}–{vn((pm.max() - 1) * 100)}%, nhưng "
          "tương quan trễ không thấy rõ → chỉ là dấu hiệu",
          f"Vaccine: KTC {vn(vax['ci_low'], 2)}–{vn(vax['ci_high'], 2)} chứa 1: chưa đủ dữ liệu để thấy, không có "
          "nghĩa vaccine không tác dụng",
          f"Tuần nghỉ lễ: RR {vn(hol['rr'], 3)}, chủ yếu do mẫu số (lượt khám thường) giảm",
          f"Giả lập biết trước đáp án: KTC thường báo nhầm {vn(fp_plain * 100)}%, KTC cụm theo bang "
          f"{vn(fp_clu * 100)}% → dùng KTC cụm",
          f"Bỏ điều kiện xét nghiệm khỏi định nghĩa khởi phát: Shaman không còn ý nghĩa (p = {vn(p_lab, 2)})"],
         size=13.5, bullets=True, space=7)

    s = D.new(f"Mô hình logistic cảnh báo vượt mức Cao: AUC {vn(t1['full']['auc'], 3)} (1 tuần), "
              f"{vn(t2['full']['auc'], 3)} (2 tuần); backtest {bt['states_alerted_by_first_high']}/"
              f"{bt['states_reached_high']} bang được báo kịp",
              "Kết quả của TV5 (Chương 5), là nền cho trang Cảnh báo. Mô hình học các mùa 2022-23 đến 2024-25, kiểm "
              "tra trên mùa 2025-26. Hai đường ROC vẽ lại từ data/business/roc_points.csv. Hai mô hình nền: tuần này đã "
              f"ở mức Cao (0/1; AUC {vn(t1['persistence']['auc'], 3)} và {vn(t2['persistence']['auc'], 3)}), và tỉ lệ "
              "nhập viện hiện tại chia ngưỡng Cao; mô hình hơn cả hai có ý nghĩa (DeLong). "
              "Chấm đỏ cam là ngưỡng Youden chọn trên dữ liệu học. Backtest dùng số liệu đúng như lúc công bố, nhờ "
              "lịch sử sửa số đã lưu trong raw/.")
    roc = N["roc"]

    def pts(target, model):
        d_ = roc[(roc["target"] == target) & (roc["model"] == model)].sort_values(["fpr", "tpr"])
        return list(zip(d_["fpr"].round(4), d_["tpr"].round(4)))
    pw2 = (7.6 - 0.2) / 2
    for i, (tg, tm, lab) in enumerate((("y_exceed_1w", t1, "1 tuần"), ("y_exceed_2w", t2, "2 tuần"))):
        xx = M + i * (pw2 + 0.2)
        dl_p = next(d_["p"] for d_ in ev["targets"][tg]["delong"] if (d_["a"], d_["b"]) == ("full", "hien_trang"))
        text(s, xx, 1.38, pw2, 0.62,
             [[(f"Vượt mức Cao sau {lab}", {"bold": True, "size": 13})],
              [(f"AUC {vn(tm['full']['auc'], 3)}", {"bold": True, "color": BLUE}),
               (f" · nền {vn(tm['hien_trang']['auc'], 3)}"
                + (" · DeLong p < 0,001" if dl_p < 0.001 else f" · DeLong p = {vn(dl_p, 3)}"), {"color": MUTED})]],
             size=12, space=0)
        thr = tm["full"]["at_train_threshold"]
        chart_roc(s, xx - 0.05, 2.02, pw2 + 0.1, 3.6,
                  [("Chéo", [(0, 0), (1, 1)], BORDER, MSO_LINE_DASH_STYLE.DASH, 1),
                   ("Nền: đã ở mức Cao", pts(tg, "persistence"), RGBColor(0x99, 0x99, 0x99), None, 1.5),
                   ("Nền: nhập viện / ngưỡng", pts(tg, "hien_trang"), INK, MSO_LINE_DASH_STYLE.DASH, 1.5),
                   ("Mô hình đầy đủ", pts(tg, "full"), BLUE, None, 2.5)],
                  (1 - thr["specificity"], thr["sensitivity"]))
    leg = [("line", BLUE, None, "Mô hình đầy đủ (nhập viện, ILI, cấp cứu, nước thải)"),
           ("dot", VERMILION, None, "Ngưỡng Youden"),
           ("line", INK, MSO_LINE_DASH_STYLE.DASH, "Nền: nhập viện hiện tại / ngưỡng Cao"),
           ("line", RGBColor(0x99, 0x99, 0x99), None, "Nền: tuần này đã ở mức Cao (0/1)")]
    for i, (kind, color, dash, lab) in enumerate(leg):
        lx_, ly_ = M + (i % 2) * 4.55, 5.7 + (i // 2) * 0.3
        if kind == "line":
            connector(s, lx_, ly_ + 0.15, lx_ + 0.4, ly_ + 0.15, color=color, width=2.25, dash=dash)
        else:
            d_ = s.shapes.add_shape(MSO_SHAPE.OVAL, I(lx_ + 0.13), I(ly_ + 0.08), I(0.14), I(0.14))
            d_.fill.solid()
            d_.fill.fore_color.rgb = color
            d_.line.fill.background()
            d_.shadow.inherit = False
        text(s, lx_ + 0.48, ly_, 4.0, 0.3, lab, size=12, anchor=MSO_ANCHOR.MIDDLE, space=0)
    note_line(s, M, 6.36, 7.6, f"Kiểm tra trên mùa 2025-26: {vn(ev['targets']['y_exceed_1w']['n'])} bang-tuần, "
                              f"{ev['targets']['y_exceed_1w']['n_pos']} lần vượt mức Cao. “nền”: AUC của mô hình nền "
                              "nhập viện hiện tại / ngưỡng Cao.", size=11)
    xr = M + 7.95
    sw = (CW - 7.95 - 0.15) / 2
    thr1 = t1["full"]["at_train_threshold"]
    tiles = [(f"{vn(sens1 * 100)}%", f"độ nhạy ở ngưỡng Youden, 1 tuần: {thr1['tp']}/{thr1['tp'] + thr1['fn']} lần "
              "vượt được báo trước"),
             (f"{vn(ppv1 * 100)}/100", "lần báo Cao trước 1 tuần là đúng; còn lại là báo động giả")]
    for i, (big, small) in enumerate(tiles):
        xx = xr + i * (sw + 0.15)
        box(s, xx, 1.42, sw, 1.62, fill=LIGHT, line=None)
        text(s, xx + 0.12, 1.47, sw - 0.24, 0.5, big, size=22, bold=True, color=BLUE)
        text(s, xx + 0.12, 1.98, sw - 0.24, 1.05, small, size=11.5, space=0)
    text(s, xr, 3.25, CW - 7.95, 3.5,
         [f"Xác suất 1 tuần khớp thực tế (Hosmer-Lemeshow p = {vn(ev['p_hosmer_lemeshow'], 2)}); tầm 2 tuần chưa "
          f"khớp tốt (p = {vn(hl2, 3)})",
          f"Backtest như lúc công bố: {bt['states_alerted_by_first_high']}/{bt['states_reached_high']} bang được cảnh "
          f"báo trước hoặc đúng tuần, sớm trung vị {vn(bt['lead_weeks_median'])} tuần; "
          f"{len(bt['states_alerted_never_high'])} bang báo nhưng không lên Cao",
          f"Báo khởi phát: logistic ({vn(to['full']['auc'], 3)}) không hơn tỷ số ILI / mức nền "
          f"({vn(to['hien_trang']['auc'], 3)}) → dashboard dùng tỷ số"],
         size=13.5, bullets=True, space=8)

    # ---------------- Phan 6 ----------------
    D.section(6, "Giao diện và storytelling", "5 trang cho cán bộ y tế và trang Phương pháp; cách đọc từng biểu đồ; "
                                              f"câu chuyện mùa {cur['season']}")

    p1 = FIG / "tv6_trang1_hien_tai.png"
    s = D.new("Nguyên tắc thiết kế: mỗi trang trả lời một câu hỏi, tiêu đề là câu kết luận, màu an toàn cho người mù màu",
              "Ảnh bên trái là thanh bên của dashboard. Các nguyên tắc bên phải áp dụng cho mọi trang. Tiêu đề biểu đồ "
              "được sinh từ số liệu đang hiển thị nên tự đổi khi dữ liệu cập nhật.")
    at = D.picture(s, p1, M, 1.42, 2.6, 5.35, xr=(0, 0.226), bands=((0.03, 0.80),), align="left")
    for n_, (bx, by) in enumerate([(0.018, 0.0556), (0.018, 0.3505), (0.002, 0.665)], 1):
        cx, cy = at(bx, by)
        circle_num(s, cx, cy, n_)
    xr = M + 2.95
    yy = legend(s, xr, 1.45, 3.75, [(1, "Menu 2 nhóm", "5 trang cho cán bộ y tế; trang Phương pháp cho người làm mô "
                                                       "hình"),
                                    (2, "Bộ lọc chung", "vùng HHS, bang, mùa; ghi lên địa chỉ trang để gửi đúng góc "
                                                        "nhìn (?bang=ga&mua=2024-25)"),
                                    (3, "Phiên bản dữ liệu", "commit, thời điểm dựng kho, tag đang hiển thị")], size=13)
    text(s, M + 7.0, 1.42, CW - 7.0, 0.4, "Nguyên tắc chung", size=16, bold=True, color=BLUE)
    text(s, M + 7.0, 1.87, CW - 7.0, 4.9,
         [[("Từ tổng quát đến chi tiết: ", {"bold": True}), ("câu trả lời → thẻ KPI → bản đồ → biểu đồ chi tiết", {})],
          [("Tile map: ", {"bold": True}), ("mỗi bang một ô bằng nhau, bang rộng không trông “nặng” hơn", {})],
          [("Mức cảnh báo: ", {"bold": True}), ("màu + biểu tượng ○ ◐ ● + chữ; bảng màu Okabe-Ito, kiểm tra 3 dạng mù "
                                                "màu (khoảng cách màu nhỏ nhất 12,5 > 10)", {})],
          [("Trung thực: ", {"bold": True}), ("số sơ bộ nét đứt, số giả lập ghi nhãn; thang màu giữ nguyên cả mùa", {})],
          [("Tự cập nhật: ", {"bold": True}), ("hỏi Hugging Face mỗi 10 phút; thiếu tệp thì báo, không hiện sai", {})]],
         size=14, bullets=True, space=9)
    text(s, xr, yy + 0.1, 3.75, 1.0, "Drill-down toàn quốc → vùng → bang bằng bộ lọc; roll-up bằng nút ⬆ Toàn quốc, "
                                     "⬆ Vùng.", size=12, color=MUTED)

    # Trang 1
    def page(title, notes, src, crop_y, badges, items, more, xr_=(0.226, 0.975), bands=None, pic_w=6.7):
        s_ = D.new(title, notes)
        at_ = D.picture(s_, src, M, 1.38, pic_w, 5.42, xr=xr_, bands=bands or ((crop_y[0], crop_y[1]),), align="left")
        for n__, (bx, by) in enumerate(badges, 1):
            cx, cy = at_(bx, by)
            circle_num(s_, cx, cy, n__)
        px, py, pw, ph_ = at_.rect
        lx = px + pw + 0.35
        lw_ = SW - M - lx
        yy_ = legend(s_, lx, 1.45, lw_, items, size=13, gap=0.16)
        if more:
            text(s_, lx, max(yy_ + 0.05, 5.9), lw_, 0.9, [[("Cuộn xuống: ", {"bold": True}), (more, {})]], size=12,
                 color=MUTED, space=0)
        return s_

    page(f"Trang 1 · Tình hình hiện tại: tuần {last_s}, {on['n']}/51 bang đã vào mùa cúm, chưa bang nào ở mức Cao",
         f"Trang trả lời RQ1. Đọc từ trên xuống: câu trả lời, 5 thẻ KPI, rồi bản đồ và hai đèn. Tuần {last}: nhập viện "
         f"{vn(rate['value'], 2)}/100.000 dân, tăng {vn(rate['wow_pct'])}% so với tuần trước, tăng "
         f"{rate['weeks_rising']} tuần liên tiếp, gấp {vn(rate['x_last_season'], 1)} lần cùng kỳ mùa trước. "
         f"{lv_now.get('trung_binh', 0)} bang mức Trung bình, {lv_now.get('thap', 0)} bang mức Thấp. Số 4 tuần gần nhất "
         "là số sơ bộ.",
         p1, (0.105, 0.975),
         [(0.2547, 0.2556), (0.2673, 0.3657), (0.2547, 0.5079), (0.641, 0.5917), (0.6443, 0.7167)],
         [(1, "Câu trả lời", "tính lại cho phạm vi đang chọn: toàn quốc, vùng hoặc bang"),
          (2, "5 thẻ KPI", f"nhập viện {vn(rate['value'], 2)}/100.000 (+{vn(rate['wow_pct'])}%), gấp "
                           f"{vn(rate['x_last_season'], 1)} lần cùng kỳ, ILI, cấp cứu, số bang mức Cao; mỗi thẻ ghi tuần "
                           "của nguồn"),
          (3, "Tile map mức cảnh báo", "màu + ○ ◐ ● + chữ; viền nét đứt là số sơ bộ"),
          (4, "Hai đèn", f"mức hiện tại theo ngưỡng CDC và mức dự báo tuần {tw1} của mô hình (Phần 5)"),
          (5, "Giai đoạn mùa", f"số bang ở mỗi giai đoạn: {ph.get('dang_len', 0)} đang lên, "
                               f"{ph.get('chua_bat_dau', 0)} chưa bắt đầu")],
         "đường nhập viện mùa này cạnh mùa trước, vạch ngưỡng mức Cao của CDC.")

    ili = cur["ili"]
    page(f"Trang 2 · Mùa vụ: ILI tuần {ili['season_week']} là {vn(ili['value'], 2)}%, cao thứ "
         f"{ili['rank_same_week'][0]}/{ili['rank_same_week'][1]} mùa ở cùng tuần; mùa {cur['season']} đến sớm",
         f"Trang trả lời RQ1, RQ2: sớm hay muộn, nhẹ hay nặng. Biểu đồ chính chồng mọi mùa theo tuần trong mùa: mùa cũ "
         f"xám, mùa đang xem xanh dương, mùa so sánh (mặc định 2024-25, mùa nặng nhất) cam. Trung vị các mùa khác ở "
         f"cùng tuần là {vn(ili['median_other_seasons'], 2)}%. Phía dưới trang: bảng mốc mùa, phân bố tuần khởi phát, "
         "độ nặng.",
         FIG / "tv6_trang2_mua_vu.png", (0.115, 0.87),
         [(0.2573, 0.275), (0.2567, 0.36), (0.868, 0.653), (0.4227, 0.614)],
         [(1, "Hàng điều khiển", "chọn chỉ số (ILI từ 2010; nhập viện, cấp cứu từ 2022-23) và mùa so sánh"),
          (2, "Chồng các mùa theo tuần trong mùa", "mùa cũ xám, mùa đang xem xanh dương, mùa so sánh cam; nhãn ghi ở "
                                                   "cuối đường thay chú giải"),
          (3, "Dải nhạt", "vùng dưới mức nền, tức ngoài mùa cúm"),
          (4, "Nét đứt", "4 tuần sơ bộ, còn có thể được sửa")],
         "bảng mốc mùa (khởi phát, đỉnh, độ nặng), phân bố tuần khởi phát theo mùa, hộp đỉnh nhập viện 51 bang.",
         pic_w=7.2)

    if P3_FILE.exists():
        top = cur["top_rising"]
        page(f"Trang 3 · Địa lý: mùa {cur['season']} khởi phát rải rác ở cả {on['hhs_regions']} vùng HHS, chưa thấy hướng "
             f"Nam → Bắc (ρ = {vn(cur['rho_lat']['rho'], 2)})",
             f"Trang trả lời RQ3. Ảnh ghép hai phần của trang Địa lý, mùa {cur['season']}, tuần {last}. Ngay tuần đầu mùa "
             f"đã có {len(on['first_week_states'])} bang khởi phát ({', '.join(on['first_week_states'])}). ρ của mùa "
             f"này tính trên {cur['rho_lat']['n']} đơn vị lục địa đã khởi phát, so với ρ gộp 14 mùa = "
             f"{vn(cur['rho_lat']['rho_pooled_tv3'], 2)}. Danh sách tăng nhanh là số sơ bộ.",
             P3_FILE, None,
             [(0.25, 0.1512), (0.893, 0.1418), (0.25, 0.2071), (0.905, 0.335), (0.25, 0.4752), (0.94, 0.62)],
             [(1, "Chỉ số tô màu", "mức cảnh báo, nhập viện, ILI / mức nền, giai đoạn mùa"),
              (2, "Chuyển tuần ◀ ▶", "thang màu giữ nguyên cả mùa nên ô đậm lên là dịch tăng thật"),
              (3, "Tile map tuần đang xem", "số trong ô đổi theo chỉ số"),
              (4, "10 bang tăng nhanh nhất", f"{top[0][0]} +{top[0][1]}%, {top[1][0]}, {top[2][0]}, {top[3][0]} "
                                             f"+{top[3][1]}–{top[1][1]}%"),
              (5, "Bản đồ tuần khởi phát", "kèm ρ Spearman vĩ độ – tuần khởi phát"),
              (6, "Bản đồ 2 cụm Ward", "nhãn ghi tuần đỉnh điển hình của cụm")],
             "heatmap bang × tuần, sắp theo tuần khởi phát, cụm, vĩ độ hoặc vùng.",
             xr_=P3_X, bands=P3_BANDS, pic_w=5.6)
    else:
        print(f"Chua co {P3_FILE.relative_to(ROOT)}: chay lai voi --chup de them slide trang Dia ly", file=sys.stderr)

    page(f"Trang 4 · Yếu tố ảnh hưởng: {dry_n}/{dry_d} bang đủ số liệu có độ ẩm thấp hơn bình thường 2–4 tuần trước "
         "khởi phát",
         f"Trang trả lời RQ4. Mùa này mới tính được cho {dry_d} bang khởi phát từ tuần 3 trở đi; quá ít để kết luận. "
         f"Ở mùa 2025-26 chỉ {ref['2025-26']['pre_onset_dry_contiguous'][0]}/"
         f"{ref['2025-26']['pre_onset_dry_contiguous'][1]} đơn vị lục địa khô hơn bình thường trước khởi phát: tín "
         "hiệu độ ẩm là xu hướng trung bình qua nhiều mùa, trang này để hiểu bối cảnh, không để đoán bang nào sắp lên.",
         FIG / "tv6_trang4_yeu_to.png", (0.2, 1.0),
         [(0.2553, 0.2396), (0.292, 0.6196), (0.2547, 0.7565), (0.5957, 0.7487)],
         [(1, "Small multiples 10 vùng HHS", "dùng chung trục; nền là độ ẩm so với bình thường, đường là ILI, vạch "
                                             "đứt là tuần khởi phát"),
          (2, "Thang phân kỳ", "cam = khô hơn bình thường, xanh = ẩm hơn, điểm giữa 0"),
          (3, "Độ ẩm quanh tuần khởi phát", f"dựng lại kiểm chứng Shaman (p = {vn(sh['p_one_sided'], 3)})"),
          (4, "Tương quan theo độ trễ 0–4 tuần", "độ ẩm, PM2.5 so với ILI, có khoảng tin cậy")],
         "forest plot rate ratio, tán xạ vaccine – đỉnh nhập viện, bảng đối chiếu với các nghiên cứu.")

    top2 = h2["top"]
    page(f"Trang 5 · Cảnh báo: {h2['levels'].get('cao', 0)}/51 bang được báo mức Cao cho tuần {tw2}, nhưng kỳ vọng chỉ "
         f"khoảng {vn(h2['expected_high'])} bang thật sự vượt",
         f"Trang trả lời RQ5. Mức cảnh báo dùng ngưỡng Youden, chọn để gần như không bỏ sót, nên số bang báo Cao lớn hơn "
         f"nhiều số bang kỳ vọng (tổng xác suất). Tầm 1 tuần (tuần {tw1}): {h1['levels'].get('cao', 0)} bang báo Cao, "
         f"kỳ vọng khoảng {vn(h1['expected_high'])}. Số liệu tuần {last_s} công bố trễ khoảng một tuần, nên chỉ dự báo "
         f"cho tuần {tw2} mới thực sự là báo trước.",
         FIG / "tv6_trang5_canh_bao.png", (0.115, 0.99),
         [(0.254, 0.255), (0.2587, 0.425), (0.2587, 0.5091), (0.2547, 0.595), (0.9187, 0.67)],
         [(1, "Câu trả lời", "luôn ghi tuần đích, không chỉ ghi “tuần tới”"),
          (2, "Chọn tầm dự báo", f"1 tuần (tuần {tw1}) hoặc 2 tuần (tuần {tw2})"),
          (3, "4 thẻ KPI", f"báo Cao {h2['levels'].get('cao', 0)}/51, kỳ vọng ≈ {vn(h2['expected_high'])}, đã khởi phát "
                           f"{on['n']}/51, sắp khởi phát {on['ili_above_baseline_not_onset']} bang"),
          (4, "Tile map mức dự báo", "số trong ô là xác suất vượt mức Cao"),
          (5, "12 bang xác suất cao nhất", ", ".join(f"{st_}{chr(0xA0)}{vn(pr_ * 100)}%" for st_, pr_ in top2[:4]))],
         "bảng hành động theo mức cảnh báo, lịch sử dự báo so với thực tế, kịch bản what-if vaccine (giả lập).")

    # Trang Phuong phap: 2 tab
    s = D.new("Trang Phương pháp: người làm mô hình kiểm tra được mô hình và dữ liệu đáng tin đến đâu",
              "Trang cho người làm mô hình và quản trị dữ liệu, 3 tab. Tab Mô hình cảnh báo: ROC của các mô hình và mô "
              "hình nền kèm điểm ngưỡng Youden, biểu đồ hiệu chỉnh, bảng AUC, backtest. Tab Sức khỏe dữ liệu: phiên bản "
              "đang hiển thị, số bang có số liệu 8 tuần gần nhất theo nguồn, bảng quy tắc chất lượng, kết quả trên dữ "
              "liệu chèn lỗi. Tab thứ ba: định nghĩa và danh mục nguồn.")
    pw6 = (CW - 0.35) / 2
    at1 = D.picture(s, FIG / "tv6_trang6_phuong_phap.png", M, 1.38, pw6, 4.25, xr=(0.226, 0.975),
                    bands=((0.22, 0.95),))
    for n_, (bx, by) in enumerate([(0.2527, 0.2546), (0.252, 0.3296), (0.2563, 0.4449), (0.592, 0.4718)], 1):
        cx, cy = at1(bx, by)
        circle_num(s, cx, cy, n_)
    at2 = D.picture(s, FIG / "tv6_trang6_suc_khoe_du_lieu.png", M + pw6 + 0.35, 1.38, pw6, 4.25,
                    xr=(0.226, 0.975), bands=((0.235, 0.86),))
    for n_, (bx, by) in enumerate([(0.2533, 0.2644), (0.2527, 0.3244), (0.2527, 0.7396)], 5):
        cx, cy = at2(bx, by)
        circle_num(s, cx, cy, n_)
    legend(s, M, 5.78, pw6, [(1, "3 tab", "mô hình, sức khỏe dữ liệu, định nghĩa"),
                             (2, "Chọn nhãn", "vượt mức Cao 1, 2 tuần; khởi phát"),
                             (3, "ROC", "kèm điểm ngưỡng Youden"), (4, "Hiệu chỉnh", "Hosmer-Lemeshow, Brier")],
           size=12, gap=0.02, d=0.28)
    legend(s, M + pw6 + 0.35, 5.78, pw6, [(5, "Phiên bản đang hiển thị", "tuần số liệu, giờ dựng kho, commit"),
                                          (6, "Độ đầy đủ", "số bang có số liệu theo nguồn, 8 tuần gần nhất"),
                                          (7, "Bảng quy tắc", f"{q_ok}/{len(q)} đạt, theo 4 mức")],
           size=12, gap=0.02, d=0.28)

    # Cau chuyen
    s = D.new(f"Câu chuyện mùa {cur['season']}: một cán bộ y tế đi qua 5 trang vào tuần {last}",
              f"Đọc mùa đang diễn ra theo trình tự một cán bộ y tế đi qua các trang, tuần {last} (tuần "
              f"{cur['season_week']} của mùa, tag {DATA_TAG}). Mùa chưa qua đỉnh nên câu chuyện trả lời 'đang thế nào, "
              "cần chuẩn bị gì', chưa trả lời được mùa này nặng hay nhẹ. Hình bên trái tóm tắt câu chuyện.")
    D.picture(s, FIG / "tv6_cau_chuyen_2026_27.png", M, 1.38, 6.55, 5.4, align="left")
    steps = [("Hiện tại", "đang lên, chưa bang nào mức Cao",
              f"nhập viện {vn(rate['value'], 2)}/100.000, +{vn(rate['wow_pct'])}%, tăng {rate['weeks_rising']} tuần liên "
              f"tiếp, gấp {vn(rate['x_last_season'], 1)} lần cùng kỳ"),
             ("Mùa vụ", f"sớm thứ {on['rank']}/{on['n_seasons']} mùa",
              f"{on['n']} bang khởi phát đến tuần {on['confirmed_by_week']}, trung vị các mùa trước "
              f"{vn(on['history_median'])} bang"),
             ("Địa lý", f"rải rác ở cả {on['hhs_regions']} vùng",
              f"chưa thấy hướng Nam → Bắc (ρ = {vn(cur['rho_lat']['rho'], 2)}, so với {vn(sd['rho_lat'], 2)} của 14 mùa)"),
             ("Yếu tố", "để hiểu bối cảnh, chưa để dự báo",
              f"{dry_n}/{dry_d} bang khô hơn bình thường trước khởi phát; quá ít để kết luận"),
             ("Cảnh báo", "nhiều bang báo Cao, cần đọc đúng",
              f"{h2['levels'].get('cao', 0)} bang báo Cao cho tuần {tw2}, kỳ vọng khoảng {vn(h2['expected_high'])} bang "
              "thật sự vượt")]
    xr = M + 6.85
    for i, (pg, head, body) in enumerate(steps):
        yy = 1.42 + i * 1.07
        circle_num(s, xr + 0.2, yy + 0.22, i + 1, d=0.4, fill=BLUE, outline=None, size=13)
        text(s, xr + 0.5, yy, CW - 7.35, 1.05,
             [[(f"{pg}: ", {"bold": True, "color": BLUE}), (head, {"bold": True})], body], size=13.5, space=1)

    p25, p23 = ref["2024-25"], ref["2022-23"]
    p26 = ref["2025-26"]
    s = D.new("Ba thông điệp cho người dùng: đến sớm chưa chắc nặng, đừng chờ mức Cao, đọc cảnh báo như tín hiệu để "
              "chuẩn bị",
              "Ba bài học rút ra từ dashboard và các mùa trước. Phần dưới là gợi ý hành động theo bảng hành động cuối "
              "trang Cảnh báo (gợi ý tham khảo, không phải khuyến cáo chính thức của CDC).")
    msgs = [("Đến sớm chưa chắc nặng", vn(p25["peak_rate"], 1), "đỉnh nhập viện /100.000 của mùa 2024-25",
             f"Mùa 2024-25 khởi phát muộn (trung vị tuần {vn(p25['onset_median_week'])}) nhưng nặng nhất: "
             f"{vn(p25['hosp_total'])} ca nhập viện. Mùa 2022-23 khởi phát sớm nhất, độ nặng trung vị chỉ "
             f"{vn(p23['severity_median'], 1)}"),
            ("Đừng chờ nhiều bang lên mức Cao", f"{p26['weeks_onset_to_peak']} tuần",
             "từ khởi phát trung vị đến đỉnh, mùa 2025-26",
             "Theo dõi tốc độ tăng (thẻ KPI, 10 bang tăng nhanh nhất) cùng đèn cảnh báo, chuẩn bị trước"),
            ("Cảnh báo là tín hiệu chuẩn bị", f"{vn(ppv1 * 100)}/100", "lần báo Cao trước 1 tuần là đúng",
             f"Ngưỡng chọn để gần như không bỏ sót; luôn xem kèm số bang kỳ vọng, nhất là ở tầm 2 tuần")]
    mw = (CW - 0.5) / 3
    for i, (h, big, cap, body) in enumerate(msgs):
        xx = M + i * (mw + 0.25)
        box(s, xx, 1.42, mw, 3.7, fill=LIGHT, line=None)
        circle_num(s, xx + 0.38, 1.82, i + 1, d=0.48, fill=BLUE, outline=None, size=16)
        text(s, xx + 0.75, 1.55, mw - 0.9, 0.6, h, size=16, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, xx + 0.2, 2.3, mw - 0.4, 0.65, big, size=32, bold=True, color=BLUE)
        text(s, xx + 0.2, 2.95, mw - 0.4, 0.4, cap, size=12, color=MUTED)
        text(s, xx + 0.2, 3.45, mw - 0.4, 1.6, body, size=13.5, space=0)
    box(s, M, 5.3, CW, 1.42, fill=WHITE, line=BORDER)
    text(s, M + 0.2, 5.36, CW - 0.4, 1.32,
         [[("Cần chuẩn bị gì (tuần ", {"bold": True}), (last_s, {"bold": True}), (")", {"bold": True})],
          [("Bang mức Trung bình: ", {"bold": True, "color": ORANGE}),
           ("truyền thông cho nhóm nguy cơ, đẩy mạnh tiêm, rà soát giường, thuốc kháng virus; theo dõi 2 lần/tuần", {})],
          [(f"Bang xác suất cao nhất ({', '.join(x[0] for x in top2[:4])}): ", {"bold": True, "color": VERMILION}),
           ("chuẩn bị sẵn các bước của mức Cao để kích hoạt ngay khi số liệu xác nhận", {})]], size=13.5, space=4)

    # ---------------- Phan 7 ----------------
    D.section(7, "Kết luận", "Trả lời 5 câu hỏi nghiên cứu, đánh giá hệ thống, hướng phát triển")

    s = D.new("Kết luận: hệ thống trả lời được cả 5 câu hỏi nghiên cứu, mỗi câu trả lời kèm số liệu kiểm chứng được",
              f"Số liệu từ tag {DATA_TAG} (đến tuần {last}), cùng bản với Chương 3–7.")
    rows = [("RQ", "Câu trả lời", "Bằng chứng chính"),
            ("RQ1", "Đã bắt đầu ở gần một nửa số bang, đang lên",
             f"{on['n']}/51 bang khởi phát; nhập viện {vn(rate['value'], 2)}/100.000, tăng {rate['weeks_rising']} tuần "
             f"liên tiếp; {lv_now.get('trung_binh', 0)} bang mức Trung bình, 0 bang mức Cao"),
            ("RQ2", "Đến sớm; độ nặng chưa kết luận được",
             f"Sớm thứ {on['rank']}/{on['n_seasons']} mùa; mùa 2024-25 khởi phát muộn vẫn nặng nhất "
             f"({vn(p25['peak_rate'], 1)}/100.000)"),
            ("RQ3", "Lan từ Nam lên Bắc; bang phía Nam lên trước",
             f"ρ = {vn(sd['rho_lat'], 2)}, cùng chiều {sd['seasons_rho_lat_positive']}/{sd['n_seasons']} mùa; "
             f"{vn(geo['same_cluster_share'] * 100)}% cặp láng giềng cùng cụm"),
            ("RQ4", "Độ ẩm thấp bất thường trước 1–4 tuần; PM2.5 cao",
             f"Shaman p = {vn(sh['p_one_sided'], 3)}; RR độ ẩm {vn(ah.min(), 3)}–{vn(ah.max(), 3)}; vaccine chưa đủ "
             "bằng chứng"),
            ("RQ5", "Dự báo khá chính xác, chủ yếu sớm 1 tuần",
             f"AUC {vn(t1['full']['auc'], 3)} và {vn(t2['full']['auc'], 3)}; backtest "
             f"{bt['states_alerted_by_first_high']}/{bt['states_reached_high']} bang được báo kịp")]
    table(s, rows, M, 1.42, CW, [0.08, 0.32, 0.6], size=14, row_h=0.8, bold_first=True)

    s = D.new("Hệ thống chạy trọn từ thu thập đến dashboard; hạn chế lớn nhất là ít mùa số liệu nhập viện và tầm báo "
              "trước chỉ khoảng 1 tuần",
              "Ba cột: đã làm được, hạn chế, hướng phát triển (theo Chương 7).")
    cols3 = [("Đã làm được", GREEN,
              ["Tự cập nhật mỗi thứ Bảy, có cổng chất lượng chặn dữ liệu hỏng",
               "Dữ liệu thô bảo toàn, có phiên bản, sao lưu, khôi phục thử được",
               "Star schema có từ điển dữ liệu, lineage, 28 quy tắc chất lượng",
               "Dashboard tự cập nhật, khóa được phiên bản, câu kết luận tính từ số liệu"]),
             ("Hạn chế", VERMILION,
              ["Trước 2022-23 NHSN gần như không có tuần mức Cao: mô hình chỉ có 3 mùa để học",
               "4 tuần cuối là số sơ bộ; xác suất tầm 2 tuần chưa hiệu chỉnh tốt",
               f"Nhiều báo động giả: trung bình {vn(cur['forecast_history']['2']['mean_n_cao'])} bang/tuần báo Cao trước "
               "2 tuần, chưa bang nào lên Cao",
               f"Quy tắc chất lượng bỏ sót {n_missed}/{inj['n']} lỗi num_ili"]),
             ("Hướng phát triển", BLUE,
              ["Dự báo dạng quạt 1–4 tuần, hiệu chỉnh số sơ bộ (nowcasting)",
               "Chọn ngưỡng cảnh báo theo chi phí báo động giả và bỏ sót",
               "Thêm RSV, COVID-19, số giường để cảnh báo áp lực bệnh viện",
               "Tự gắn tag khóa số liệu; thêm quy tắc num_ili ↔ ili_pct"])]
    cw3 = (CW - 0.5) / 3
    for i, (h, c, items) in enumerate(cols3):
        xx = M + i * (cw3 + 0.25)
        box(s, xx, 1.42, cw3, 5.3, fill=LIGHT, line=None)
        text(s, xx + 0.2, 1.52, cw3 - 0.4, 0.45, h, size=18, bold=True, color=c)
        text(s, xx + 0.2, 2.05, cw3 - 0.4, 4.6, items, size=14, bullets=True, space=10)

    s = D.new("Áp dụng cho Việt Nam: chuyển được phương pháp và hạ tầng, không chép được hệ số",
              "Thai và cộng sự (2015): ở Việt Nam độ ẩm cao mới đi kèm ILI tăng, ngược vùng ôn đới; nên phải ước lượng "
              "lại hệ số cho từng vùng. Phần hạ tầng (thu thập tự động, kho, cổng chất lượng, tile map) dùng lại gần "
              "như nguyên vẹn.")
    two = [("Khác biệt cần tính đến", VERMILION,
            ["Ở Việt Nam độ ẩm cao đi kèm ILI tăng (Thai et al. 2015); ở Mỹ ngược lại",
             "Miền Bắc có mùa đông lạnh, miền Nam nhiệt đới: ước lượng lại theo vùng",
             "Tết làm lượt khám thường giảm, ILI% tăng giả: đánh dấu tuần Tết, đọc kèm xét nghiệm",
             "Chưa có số nhập viện theo tỉnh, theo tuần công khai như NHSN"]),
           ("Dùng lại được", GREEN,
            ["Thu thập tự động, lưu dữ liệu thô kèm nhật ký, cổng chất lượng",
             "Khởi phát có điều kiện xét nghiệm khi COVID-19, RSV cùng lưu hành",
             "Tile map 34 tỉnh, thành (Nghị quyết 202/2025/QH15); thời tiết Open-Meteo phủ toàn cầu",
             "Bước đầu: thí điểm vài tỉnh với ILI, xét nghiệm, thời tiết; backtest trước khi dùng"])]
    cw2 = (CW - 0.3) / 2
    for i, (h, c, items) in enumerate(two):
        xx = M + i * (cw2 + 0.3)
        box(s, xx, 1.42, cw2, 5.3, fill=LIGHT, line=None)
        text(s, xx + 0.25, 1.55, cw2 - 0.5, 0.45, h, size=18, bold=True, color=c)
        text(s, xx + 0.25, 2.1, cw2 - 0.5, 4.5, items, size=15, bullets=True, space=12)

    s = D.new("", "Cảm ơn. Nếu có mạng, mở dashboard và đi lại câu chuyện trên trang thật.")
    text(s, M, 2.0, CW, 0.9, "Cảm ơn thầy và các bạn đã lắng nghe", size=34, bold=True, align=PP_ALIGN.CENTER)
    text(s, M, 3.0, CW, 0.5, "Câu hỏi và thảo luận", size=20, color=BLUE, align=PP_ALIGN.CENTER)
    text(s, M + 2.0, 3.9, CW - 4.0, 2.2,
         [[("Dashboard: ", {"bold": True}), (DASHBOARD_URL, {})],
          [("Dữ liệu: ", {"bold": True}), (f"{HF_DATASET} (tag {DATA_TAG})", {})],
          [("Mã nguồn: ", {"bold": True}), (REPO, {})],
          [("Chạy lại: ", {"bold": True}), ("python pipelines/01_ingest.py … 06_dashboard.py", {"font": MONO})]],
         size=16, color=INK, space=8)


# ============================== Chup trang Dia ly ==============================

def capture_page3(dst: Path) -> Path:
    """Chup trang Dia ly cua mua hien tai (du lieu tren may), viewport cao de lay du ban do khoi phat va cum."""
    from playwright.sync_api import sync_playwright

    from fluwatch.dashboard import screenshots as SS
    port = 8597
    env = {**os.environ, "FLUWATCH_DASHBOARD_LOCAL": "1", "PYTHONIOENCODING": "utf-8",
           "PYTHONPATH": os.pathsep.join(filter(None, [str(ROOT / "src"), os.environ.get("PYTHONPATH")]))}
    srv = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(SS.APP), "--server.port", str(port),
                            "--server.headless", "true"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
    base = f"http://localhost:{port}"
    try:
        SS._wait_up(base)
        with sync_playwright() as p:
            br = SS._browser(p)
            ctx = br.new_context(viewport={"width": 1500, "height": 2100}, device_scale_factor=2)
            page = ctx.new_page()
            page.goto(f"{base}/dia_ly", wait_until="networkidle")
            page.wait_for_selector("[data-testid='stMain']", timeout=120000)
            time.sleep(8)
            dst.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(dst))
            br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()
    return dst


# ============================== Xuat PDF ==============================

def export_pdf(pptx: Path) -> Path | None:
    """PDF qua PowerPoint (Windows). Mo an, chi dong tep nay; khong tat PowerPoint neu nguoi dung dang mo no."""
    if os.name != "nt":
        return None
    pdf = pptx.with_suffix(".pdf")
    ps = ("$ErrorActionPreference = 'Stop'; "
          "$was = [bool](Get-Process POWERPNT -ErrorAction SilentlyContinue); "
          "$app = New-Object -ComObject PowerPoint.Application; $d = $null; "
          f"try {{ $d = $app.Presentations.Open('{pptx}', -1, 0, 0); $d.SaveAs('{pdf}', 32) }} "
          "finally { if ($d) { $d.Close() }; if (-not $was) { $app.Quit() } }")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr.strip()[-400:], file=sys.stderr)
    return pdf if r.returncode == 0 and pdf.exists() else None


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--chup", action="store_true", help="chup lai trang Dia ly mua hien tai (Playwright, du lieu tren may)")
    ap.add_argument("--no-pdf", action="store_true", help="khong xuat PDF")
    ap.add_argument("--out", type=Path, default=OUT, help="tep .pptx dau ra")
    a = ap.parse_args()
    if a.chup:
        print("Chup", capture_page3(P3_FILE).relative_to(ROOT).as_posix())
    deck = Deck()
    build(deck, numbers())
    try:
        deck.prs.save(a.out)
    except PermissionError:
        sys.exit(f"Không ghi được {a.out}: tệp đang mở trong PowerPoint, đóng lại rồi chạy lại.")
    print("Ghi", a.out.resolve().relative_to(ROOT).as_posix() if a.out.resolve().is_relative_to(ROOT) else a.out,
          f"({len(deck.prs.slides)} slide)")
    if not a.no_pdf:
        pdf = export_pdf(a.out.resolve())
        print("Ghi", pdf.name if pdf else "PDF: không có PowerPoint, mở .pptx rồi Save As PDF")
