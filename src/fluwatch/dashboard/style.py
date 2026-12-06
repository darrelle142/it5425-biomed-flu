"""Bang mau, nhan chu va dinh dang so cua dashboard.

- Qualitative: Okabe-Ito (than thien voi nguoi mu mau), toi da 5 mau mot bieu do.
- Sequential: mot tong mau (xanh duong) cho ty le nhap vien, ILI; diverging cam - xam - xanh cho ah_anomaly.
- Muc canh bao: mau + bieu tuong + chu (ma hoa trung lap), khong chi dua vao mau.
- Nen toi: mau chu, mau "khong co so lieu", thang thu tu va diverging co bac rieng cho nen toi (chon, khong tu dao);
  thang lien tuc dao dau (gia tri nho chim vao nen). Bieu do chon mau theo nen qua charts.on_bg().
- So lieu kieu Viet Nam: dau phay thap phan, dau cham hang nghin; ngay dd/mm/yyyy.
"""
import math

import pandas as pd

OKABE = {
    "black": "#000000", "orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73",
    "yellow": "#F0E442", "blue": "#0072B2", "vermillion": "#D55E00", "purple": "#CC79A7", "grey": "#999999",
}
INK = "#222222"            # chu, vach chinh tren nen sang
INK_DARK = "#E6E6E6"       # ... tren nen toi
MUTED = "#666666"
MUTED_DARK = "#A3A8B4"
PAST = "#C8C8C8"           # cac mua cu (xam), mua dang xem co mau
PAST_DARK = "#4A4E58"
NO_DATA_COLOR = "#E0E0E0"
NO_DATA_DARK = "#3A3D45"

# Muc canh bao 3 bac (ke hoach v2 muc 6: Thap = rat thap/thap; Trung binh; Cao = cao/rat cao)
ALERT = {
    "thap": {"label": "Thấp", "icon": "○", "color": OKABE["green"]},
    "trung_binh": {"label": "Trung bình", "icon": "◐", "color": OKABE["orange"]},
    "cao": {"label": "Cao", "icon": "●", "color": OKABE["vermillion"]},
}
ALERT_ORDER = ["thap", "trung_binh", "cao"]
NO_DATA = {"label": "Chưa có số liệu", "icon": "–", "color": NO_DATA_COLOR}
LEVEL_TO_ALERT = {0: "thap", 1: "thap", 2: "trung_binh", 3: "cao", 4: "cao"}
CDC_LEVEL_LABEL = {0: "Rất thấp", 1: "Thấp", 2: "Trung bình", 3: "Cao", 4: "Rất cao"}

# Giai doan mua: thang thu tu 4 bac theo muc hoat dong, kem nhan chu. Nen toi: dao bac (it hoat dong = chim vao nen).
PHASE = {
    "chua_bat_dau": {"label": "Chưa bắt đầu", "color": "#DEEBF7", "dark": "#08519C"},
    "dang_giam": {"label": "Đang giảm", "color": "#9ECAE1", "dark": "#4292C6"},
    "dang_len": {"label": "Đang lên", "color": "#4292C6", "dark": "#9ECAE1"},
    "dinh": {"label": "Đỉnh", "color": "#08519C", "dark": "#DEEBF7"},
}
PHASE_ORDER = ["chua_bat_dau", "dang_len", "dinh", "dang_giam"]

# Cum bang: qualitative Okabe-Ito theo thoi diem len dinh (nhan tinh tu so lieu: metrics.cluster_labels)
CLUSTER_COLOR = {"som": OKABE["orange"], "muon": OKABE["blue"]}

# Diverging cho do chenh do am (am = kho hon binh thuong = cam): hai dau + diem giua xam, moi nen mot bo
DIVERGING = {"light": ("#B35806", "#EFEFEF", "#2166AC"), "dark": ("#E69F00", "#383838", "#56B4E9")}

SEQ_SCHEME = "blues"            # Vega scheme, mot tong mau
# Diem dung cua scheme "blues" trong Vega (noi suy tuyen tinh RGB): de tinh mau o va chon mau chu trong Python
BLUES = ["#cfe1f2", "#bed8ec", "#a8cee5", "#8fc1de", "#74b2d7", "#5ba3cf", "#4592c6", "#3181bd", "#206fb2",
         "#125ca4", "#0a4a90"]

HHS_CITY = {1: "Boston", 2: "New York", 3: "Philadelphia", 4: "Atlanta", 5: "Chicago", 6: "Dallas",
            7: "Kansas City", 8: "Denver", 9: "San Francisco", 10: "Seattle"}

METRICS = {
    "rate_flu": {"label": "Nhập viện vì cúm / 100.000 dân", "short": "Nhập viện /100k", "unit": "/100.000", "nd": 1,
                 "source": "NHSN"},
    "ili_pct": {"label": "ILI (% lượt khám có triệu chứng cúm)", "short": "ILI %", "unit": "%", "nd": 2,
                "source": "ILINet"},
    "ed_pct_flu": {"label": "Cấp cứu vì cúm (% lượt cấp cứu)", "short": "Cấp cứu %", "unit": "%", "nd": 2,
                   "source": "NSSP"},
    "lab_pct_pos": {"label": "Xét nghiệm dương tính cúm (%)", "short": "Xét nghiệm %", "unit": "%", "nd": 1,
                    "source": "FluView"},
}

MODEL_LABEL = {
    "full": "Logistic đầy đủ (+ nước thải, cấp cứu)", "base": "Logistic cơ bản (nhập viện + ILI)",
    "nhsn": "Logistic chỉ nhập viện", "hien_trang": "Mô hình nền: hiện trạng (nhập viện / ngưỡng)",
    "persistence": "Mô hình nền: giữ nguyên mức tuần này",
}
MODEL_COLOR = {"full": OKABE["blue"], "base": OKABE["orange"], "nhsn": OKABE["green"],
               "hien_trang": OKABE["vermillion"], "persistence": OKABE["grey"]}
TARGET_LABEL = {"y_exceed_1w": "Vượt mức Cao sau 1 tuần", "y_exceed_2w": "Vượt mức Cao sau 2 tuần",
                "y_onset_next2w": "Khởi phát trong 2 tuần tới"}

# Locale cho Vega-Lite: so va ngay kieu Viet Nam trong bieu do
VEGA_LOCALE = {
    "number": {"decimal": ",", "thousands": ".", "grouping": [3], "currency": ["", ""]},
    "time": {
        "dateTime": "%A, %d/%m/%Y, %X", "date": "%d/%m/%Y", "time": "%H:%M:%S", "periods": ["SA", "CH"],
        "days": ["Chủ nhật", "Thứ hai", "Thứ ba", "Thứ tư", "Thứ năm", "Thứ sáu", "Thứ bảy"],
        "shortDays": ["CN", "T2", "T3", "T4", "T5", "T6", "T7"],
        "months": [f"tháng {i}" for i in range(1, 13)],
        "shortMonths": [f"Th{i}" for i in range(1, 13)],
    },
}


# ============================== Mau ==============================

def _rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def luminance(h: str) -> float:
    """Do sang tuong doi WCAG 2 cua mau hex."""
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in _rgb(h)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def text_on(fill: str) -> str:
    """Mau chu tren o mau `fill`: trang hoac muc, chon ben tuong phan cao hon."""
    return "#FFFFFF" if contrast("#FFFFFF", fill) > contrast(INK, fill) else INK


def blues(t: float) -> str:
    """Mau cua scheme 'blues' tai vi tri t (0-1), giong Vega."""
    t = min(max(float(t), 0.0), 1.0) * (len(BLUES) - 1)
    i = min(int(t), len(BLUES) - 2)
    a, b, f = _rgb(BLUES[i]), _rgb(BLUES[i + 1]), t - i
    return "#" + "".join(f"{round((x + (y - x) * f) * 255):02x}" for x, y in zip(a, b))


# ============================== Dinh dang ==============================

def _isnum(x):
    return x is not None and not (isinstance(x, float) and math.isnan(x)) and not pd.isna(x)


def as_bool(s) -> pd.Series:
    """Cot co (bool, boolean co NA, object True/None) -> bool thuan, thieu = False."""
    return pd.Series(s).astype("boolean").fillna(False).astype(bool)


def num(x, nd=1, dash="–"):
    """1234.5 -> '1.234,5' (kieu Viet Nam)."""
    if not _isnum(x):
        return dash
    s = f"{float(x):,.{nd}f}"
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def signed(x, nd=1, dash="–"):
    """0.03 -> '+0,030' (nd=3); -0.05 -> '−0,050'."""
    if not _isnum(x):
        return dash
    return ("+" if x > 0 else "−" if x < 0 else "") + num(abs(x), nd)


def pct(x, nd=0, sign=True, dash="–"):
    """43.2 -> '+43%'."""
    if not _isnum(x):
        return dash
    s = num(abs(x), nd)
    if sign:
        return ("+" if x > 0 else "−" if x < 0 else "±") + s + "%"
    return s + "%"


def delta(x, nd=0, unit="%", suffix=""):
    """Chuoi delta cho st.metric: dau tru ASCII (Streamlit dua vao '-' de chon mui ten len/xuong)."""
    if not _isnum(x):
        return None
    return ("-" if x < 0 else "+") + num(abs(x), nd) + unit + suffix


def pval(p):
    """p-value gon: 'p < 0,001', 'p = 0,035'."""
    if not _isnum(p):
        return "p = –"
    if p < 0.001:
        return "p < 0,001"
    return "p = " + num(p, 3)


def date(d, dash="–"):
    if d is None or pd.isna(d):
        return dash
    return pd.Timestamp(d).strftime("%d/%m/%Y")


def date_short(d, dash="–"):
    if d is None or pd.isna(d):
        return dash
    return pd.Timestamp(d).strftime("%d/%m")


def trend_word(change, up="tăng", down="giảm", flat="gần như không đổi", tol=2.0):
    """Tu chi chieu thay doi (%), dung trong cau ket luan."""
    if not _isnum(change):
        return "chưa so sánh được"
    if abs(change) < tol:
        return flat
    return f"{up if change > 0 else down} {num(abs(change), 0)}%"


def alert_of_level(level):
    """cdc_level 0-4 -> 'thap' / 'trung_binh' / 'cao' (None neu thieu)."""
    if not _isnum(level):
        return None
    return LEVEL_TO_ALERT.get(int(level))


def alert_badge(alert, short=False):
    """'● Cao' ; alert None -> '– Chưa có số liệu'."""
    a = ALERT.get(alert, NO_DATA)
    return a["icon"] if short else f"{a['icon']} {a['label']}"


def region_label(r):
    if not _isnum(r):
        return "–"
    r = int(r)
    return f"Vùng {r} · {HHS_CITY.get(r, '')}".rstrip(" ·")


# CSS khong co dinh mau chu/nen: ke thua mau chu cua theme (sang/toi), mo bang opacity, nen va vien trong suot.
CSS = """
<style>
.fw-light {display:flex; align-items:center; gap:0.8rem; border:1px solid rgba(128,128,128,0.35);
           border-radius:8px; padding:0.55rem 0.9rem; margin-bottom:0.6rem; background:rgba(128,128,128,0.06);}
.fw-light .ic {font-size:2.1rem; line-height:1;}
.fw-light .lv {font-size:1.25rem; font-weight:700;}
.fw-light .cap {font-size:0.85rem; opacity:0.75;}
.fw-crumb {font-size:0.95rem; opacity:0.85; margin-bottom:0.2rem;}
.fw-q {font-size:1.02rem; opacity:0.8; margin-top:-0.6rem; margin-bottom:0.6rem;}
.fw-concl {font-size:1.12rem; font-weight:650; margin:0.4rem 0 0.1rem 0;}
.fw-note {font-size:0.8rem; opacity:0.7; margin-top:0.6rem;}
/* o tuan giua hai nut lui/tien (trang Dia ly): margin-bottom bu margin -1rem cua khung markdown de cao dung bang nut */
.fw-week {display:flex; flex-wrap:wrap; align-items:center; justify-content:center; column-gap:0.35rem;
          min-height:2rem; margin-bottom:1rem; padding:0.1rem 0.4rem; line-height:1.25; text-align:center;
          border:1px solid rgba(128,128,128,0.35); border-radius:0.5rem; background:rgba(128,128,128,0.06);}
.fw-week b {white-space:nowrap;}
.fw-week .n {font-size:0.8rem; opacity:0.6; margin-left:0.35rem;}
.st-key-dl_prev button, .st-key-dl_next button {min-height:2rem; padding-top:0; padding-bottom:0;}
table.fw-act {border-collapse:collapse; width:100%; font-size:0.9rem;}
table.fw-act th, table.fw-act td {border:1px solid rgba(128,128,128,0.35); padding:0.4rem 0.5rem; vertical-align:top;
                                  text-align:left;}
table.fw-act th {background:rgba(128,128,128,0.12);}
table.fw-act tr.on td {background:rgba(230,159,0,0.16); font-weight:600;}
</style>
"""
