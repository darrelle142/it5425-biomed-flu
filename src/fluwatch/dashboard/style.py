"""Bang mau, nhan chu va dinh dang so cua dashboard (ke hoach v2 muc 9.3).

- Qualitative: Okabe-Ito (than thien voi nguoi mu mau), toi da 5 mau mot bieu do.
- Sequential: mot tong mau (xanh duong) cho ty le nhap vien, ILI; diverging xanh duong - cam cho ah_anomaly.
- Muc canh bao: mau + bieu tuong + chu (ma hoa trung lap), khong chi dua vao mau.
- So lieu kieu Viet Nam: dau phay thap phan, dau cham hang nghin; ngay dd/mm/yyyy.
"""
import math

import pandas as pd

OKABE = {
    "black": "#000000", "orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73",
    "yellow": "#F0E442", "blue": "#0072B2", "vermillion": "#D55E00", "purple": "#CC79A7", "grey": "#999999",
}
INK = "#222222"
MUTED = "#666666"
LIGHT = "#F2F5F8"
PAST = "#C8C8C8"           # cac mua cu (xam), mua dang xem co mau
NO_DATA_COLOR = "#E0E0E0"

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

# Giai doan mua (TV3): sequential 4 bac theo muc hoat dong, kem nhan chu
PHASE = {
    "chua_bat_dau": {"label": "Chưa bắt đầu", "color": "#DEEBF7"},
    "dang_giam": {"label": "Đang giảm", "color": "#9ECAE1"},
    "dang_len": {"label": "Đang lên", "color": "#4292C6"},
    "dinh": {"label": "Đỉnh", "color": "#08519C"},
}
PHASE_ORDER = ["chua_bat_dau", "dang_len", "dinh", "dang_giam"]

# Cum bang (TV3): qualitative Okabe-Ito
CLUSTER = {1: {"label": "Cụm 1 · Đông Nam (lên sớm)", "color": OKABE["orange"]},
           2: {"label": "Cụm 2 · còn lại", "color": OKABE["blue"]}}

SEQ_SCHEME = "blues"            # Vega scheme, mot tong mau
DIVERGING_SCHEME = "blueorange"  # dao chieu: am (kho hon binh thuong) = cam, duong = xanh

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


CSS = """
<style>
/* the KPI va den canh bao */
div[data-testid="stMetric"] {background: #FFFFFF;}
.fw-light {display:flex; align-items:center; gap:0.8rem; border:1px solid #DDD;
           border-radius:6px; padding:0.6rem 0.9rem; margin-bottom:0.5rem; background:#FFF;}
.fw-light .ic {font-size:2.1rem; line-height:1;}
.fw-light .lv {font-size:1.25rem; font-weight:700; color:#222;}
.fw-light .cap {font-size:0.85rem; color:#555;}
.fw-tag {display:inline-block; font-size:0.78rem; padding:0.05rem 0.45rem; border-radius:4px; background:#E8F1F8;
         color:#0B4F7C; margin-right:0.3rem;}
.fw-tag.warn {background:#FDEBD9; color:#8A3B00;}
.fw-crumb {font-size:0.95rem; color:#444; margin-bottom:0.2rem;}
.fw-q {font-size:1.02rem; color:#444; margin-top:-0.6rem; margin-bottom:0.6rem;}
.fw-concl {font-size:1.12rem; font-weight:650; color:#1B1B1B; margin:0.4rem 0 0.1rem 0;}
.fw-note {font-size:0.8rem; color:#666;}
table.fw-act {border-collapse:collapse; width:100%; font-size:0.9rem;}
table.fw-act th, table.fw-act td {border:1px solid #DDD; padding:0.4rem 0.5rem; vertical-align:top; text-align:left;}
table.fw-act th {background:#F2F5F8;}
table.fw-act tr.on td {background:#FFF4E5; font-weight:600;}
</style>
"""
