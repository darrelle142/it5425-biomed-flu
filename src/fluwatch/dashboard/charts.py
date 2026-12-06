"""Bieu do Altair (Vega-Lite) cua dashboard. Moi ham nhan DataFrame da tinh san (metrics.py), tra alt.Chart.

Quy tac: tile map thay choropleth; Okabe-Ito cho nhom, mot tong mau cho cuong do, diverging cam - xam - xanh cho
ah_anomaly; so lieu so bo va gia lap ve net dut CO NHAN; cot bat dau tu 0; ty so (rate ratio) ve tren truc log; nhan
truc tiep thay chu giai khi duoc; luoi nen nhat; khong 3D. Tieu de (cau ket luan) dat ngoai bieu do (ui.conclusion).

Nen sang/toi: Streamlit dat nen bieu do = mau nen cua theme va to truc, chu giai, tieu de o theo theme. Cac mau con lai
chon theo nen bang bieu thuc Vega `luminance(background)` (on_bg): chu, vach, o "khong co so lieu", diem giua thang
diverging; thang lien tuc dao dau o nen toi (gia tri nho chim vao nen); mau chu trong o tinh san cho ca hai nen.
"""
from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd

from fluwatch.dashboard import style as S
from fluwatch.dashboard import tiles as T

alt.data_transformers.disable_max_rows()

DASH_PRELIM = [5, 3]
LBL = {"fontSize": 12}

DARK = "luminance(background) < 0.5"      # bieu thuc Vega: nen bieu do la nen toi


def on_bg(light: str, dark: str) -> alt.ExprRef:
    """Mau doi theo nen bieu do: `light` tren nen sang, `dark` tren nen toi."""
    return alt.ExprRef(f"{DARK} ? '{dark}' : '{light}'")


FG = on_bg(S.INK, S.INK_DARK)                     # chu, vach chinh
FG_MUTED = on_bg(S.MUTED, S.MUTED_DARK)           # chu phu
NO_DATA_FILL = on_bg(S.NO_DATA_COLOR, S.NO_DATA_DARK)
GAP = alt.ExprRef("background")                   # khe giua cac o = mau nen
PICK_TEXT = f"{DARK} ? datum.txt_d : datum.txt_l"  # mau chu trong o: cot txt_l (nen sang), txt_d (nen toi)


def finish(ch, stretch: bool = True):
    """Cau hinh chung: so, ngay kieu Viet Nam; chu truc du lon; chu va vach mac dinh theo nen.

    Khong dat mau truc, luoi, chu giai: de theme cua Streamlit (sang/toi) to.
    autosize khai bao ro: Streamlit mac dinh 'fit' ca hai chieu, tru chu giai vao chieu cao lam o tile map bep.
    Bieu do gian theo be ngang: fit-x; bieu do kich thuoc co dinh (tile map, small multiples): pad."""
    ch = ch.properties(autosize=alt.AutoSizeParams(type="fit-x" if stretch else "pad", contains="padding"))
    return (ch.configure(locale=S.VEGA_LOCALE)
              .configure_axis(labelFontSize=12, titleFontSize=12)
              .configure_legend(labelFontSize=12, titleFontSize=12, orient="bottom", labelLimit=320, titleLimit=420)
              .configure_text(color=FG)
              .configure_rule(color=FG)
              .configure_view(stroke=None))


def season_week_axis(title="Tuần trong mùa (tuần 1 = đầu tháng 10)") -> alt.Axis:
    """Truc tuan trong mua kem goi y thang (tuan 1 ~ dau T10, 14 ~ dau T1...)."""
    marks = {1: "T10", 5: "T11", 9: "T12", 14: "T1", 18: "T2", 22: "T3", 27: "T4", 31: "T5", 35: "T6", 40: "T7",
             44: "T8", 48: "T9"}
    expr = "".join(f"datum.value == {k} ? '{k} · {v}' : " for k, v in marks.items()) + "datum.value"
    return alt.Axis(title=title, values=list(marks), labelExpr=expr, grid=True)


def split_prelim(df: pd.DataFrame, x: str, group: str | None = None, flag: str = "is_preliminary") -> pd.DataFrame:
    """Tach chuoi thanh doan 'chính thức' (net lien) va 'sơ bộ' (net dut); chep diem chinh thuc cuoi sang doan so bo
    de hai doan noi lien."""
    parts = []
    groups = [(None, df)] if group is None else df.groupby(group, sort=False)
    for _, g in groups:
        g = g.sort_values(x)
        pre = S.as_bool(g[flag]) if flag in g else pd.Series(False, index=g.index)
        off, on = g[~pre].assign(kind="chính thức"), g[pre].assign(kind="sơ bộ")
        if len(on) and len(off):
            on = pd.concat([off.tail(1).assign(kind="sơ bộ"), on])
        parts += [off, on]
    return pd.concat(parts, ignore_index=True) if parts else df.assign(kind=[])


PRELIM_DASH = alt.StrokeDash("kind:N", scale=alt.Scale(domain=["chính thức", "sơ bộ"], range=[[1, 0], DASH_PRELIM]),
                             legend=alt.Legend(title="Số liệu", orient="bottom", symbolType="stroke",
                                               symbolStrokeWidth=2.5, symbolSize=300, symbolStrokeColor=FG))


# ============================== Tile map ==============================

def tile_frame(values: pd.DataFrame, in_scope: list[str] | None = None) -> pd.DataFrame:
    """Ghep luoi o voi gia tri; them in_scope (bang ngoai pham vi bi lam mo)."""
    d = T.with_grid(values)
    d["in_scope"] = True if in_scope is None else d["state"].isin(in_scope)
    if "prelim" not in d:
        d["prelim"] = False
    d["prelim"] = S.as_bool(d["prelim"])
    return d


class Fill:
    """Thang mau o (tile map, heatmap): kenh mau Altair va mau o tren ca hai nen de chon mau chu trong o.

    cats: {nhan: (mau nen sang, mau nen toi)} cho thang nhom/thu tu; seq: (min, max) cho thang lien tuc "blues"
    (mien co dinh, giu nguyen giua cac tuan: chong change blindness; nen toi dao dau)."""

    def __init__(self, field: str, title: str, *, cats: dict | None = None, seq: tuple | None = None,
                 reverse: bool = False, fmt: str = ".1f"):
        self.field, self.title, self.cats, self.seq, self.reverse, self.fmt = field, title, cats, seq, reverse, fmt

    def channel(self, legend: bool = True) -> alt.Color:
        if self.seq:
            lg = alt.Legend(title=self.title, format=self.fmt, gradientLength=260) if legend else None
            sc = alt.Scale(scheme=S.SEQ_SCHEME, domain=list(self.seq), clamp=True,
                           reverse=alt.ExprRef(f"!({DARK})" if self.reverse else DARK))
            return alt.Color(f"{self.field}:Q", scale=sc, legend=lg)
        rng = [lt if lt == dk else on_bg(lt, dk) for lt, dk in self.cats.values()]
        return alt.Color(f"{self.field}:N", scale=alt.Scale(domain=list(self.cats), range=rng),
                         legend=alt.Legend(title=self.title) if legend else None)

    def fills(self, values: pd.Series) -> tuple[pd.Series, pd.Series]:
        """Mau o (nen sang, nen toi) cua tung gia tri; None neu khong co so lieu."""
        if self.seq:
            lo, hi = self.seq
            t = ((pd.to_numeric(values, errors="coerce") - lo) / (hi - lo)).clip(0, 1)
            t = 1 - t if self.reverse else t
            return (t.map(lambda x: S.blues(x) if pd.notna(x) else None),
                    t.map(lambda x: S.blues(1 - x) if pd.notna(x) else None))
        return (values.map(lambda v: self.cats.get(v, (None, None))[0]),
                values.map(lambda v: self.cats.get(v, (None, None))[1]))

    def text_cols(self, d: pd.DataFrame, in_scope=None) -> pd.DataFrame:
        """Them cot txt_l, txt_d: chu trang hay muc theo do tuong phan voi mau o; o ngoai pham vi (bi lam mo) va o
        khong co so lieu dung mau chu cua nen."""
        light, dark = self.fills(d[self.field])
        ins = np.ones(len(d), bool) if in_scope is None else S.as_bool(in_scope).to_numpy()
        d["txt_l"] = [S.text_on(f) if isinstance(f, str) and i else S.INK for f, i in zip(light, ins)]
        d["txt_d"] = [S.text_on(f) if isinstance(f, str) and i else S.INK_DARK for f, i in zip(dark, ins)]
        return d


def tile_map(d: pd.DataFrame, fill: Fill, tooltip: list, sub: str | None = None, size: int = 46) -> alt.LayerChart:
    """Tile map 51 o. `d` tu tile_frame(); `fill` la thang mau o; `sub` la cot chu dong 2 (bieu tuong, so).
    (Streamlit 1.45 chua cho chon tren bieu do nhieu lop, nen drill-down lam qua bo loc vung -> bang o thanh ben.)"""
    d = fill.text_cols(d.copy(), d["in_scope"])
    xs = alt.X("col:O", axis=None, scale=alt.Scale(domain=list(range(T.N_COLS)), paddingInner=0.08, paddingOuter=0))
    ys = alt.Y("row:O", axis=None, scale=alt.Scale(domain=list(range(T.N_ROWS)), paddingInner=0.08, paddingOuter=0))
    base = alt.Chart(d).encode(x=xs, y=ys)
    op = alt.condition("datum.in_scope", alt.value(1.0), alt.value(0.25))
    op_t = alt.condition("datum.in_scope", alt.value(1.0), alt.value(0.5))
    bg = base.mark_rect(cornerRadius=4, color=NO_DATA_FILL, stroke=GAP, strokeWidth=1.6).encode(opacity=op,
                                                                                              tooltip=tooltip)
    rect = base.mark_rect(cornerRadius=4, stroke=GAP, strokeWidth=1.6).encode(color=fill.channel(), opacity=op,
                                                                              tooltip=tooltip)
    # vien net dut cho o so lieu so bo: lop rieng (Vega-Lite khong nhan kenh strokeDash tren rect)
    prelim = base.transform_filter("datum.prelim").mark_rect(
        cornerRadius=4, fillOpacity=0, stroke=FG, strokeWidth=1.5, strokeDash=[3, 2]).encode(tooltip=tooltip)
    txt = base.transform_calculate(txt=PICK_TEXT)
    layers = [bg, rect, prelim,
              txt.mark_text(fontSize=12, fontWeight="bold", dy=-7 if sub else 0).encode(
                  text="abbr:N", color=alt.Color("txt:N", scale=None), opacity=op_t, tooltip=tooltip)]
    if sub:
        layers.append(txt.mark_text(fontSize=11, dy=8).encode(
            text=f"{sub}:N", color=alt.Color("txt:N", scale=None), opacity=op_t, tooltip=tooltip))
    # mau o (thang dinh luong/nhom) va mau chu (gia tri truc tiep) la hai thang rieng
    return (alt.layer(*layers).resolve_scale(color="independent")
            .properties(width=T.N_COLS * size, height=T.N_ROWS * size))


def alert_fill(field: str = "alert_lbl", title: str = "Mức cảnh báo") -> Fill:
    cats = {S.alert_badge(a): (S.ALERT[a]["color"],) * 2 for a in S.ALERT_ORDER}
    cats[S.alert_badge(None)] = (S.NO_DATA_COLOR, S.NO_DATA_DARK)
    return Fill(field, title, cats=cats)


def phase_fill(field: str = "phase_lbl", title: str = "Giai đoạn mùa") -> Fill:
    cats = {S.PHASE[p]["label"]: (S.PHASE[p]["color"], S.PHASE[p]["dark"]) for p in S.PHASE_ORDER}
    cats[S.NO_DATA["label"]] = (S.NO_DATA_COLOR, S.NO_DATA_DARK)
    return Fill(field, title, cats=cats)


def seq_fill(field: str, title: str, domain, reverse=False, fmt=".1f") -> Fill:
    return Fill(field, title, seq=tuple(domain), reverse=reverse, fmt=fmt)


def alert_color(field: str = "alert_lbl", title: str = "Mức cảnh báo") -> alt.Color:
    return alert_fill(field, title).channel()


def seq_color(field: str, title: str, domain, reverse=False, fmt=".1f") -> alt.Color:
    return seq_fill(field, title, domain, reverse, fmt).channel()


# ============================== Duong theo thoi gian ==============================

def trend_lines(df: pd.DataFrame, y: str, title_y: str, color_by: str = "season",
                palette: dict | None = None, threshold: float | None = None, thr_label: str = "Ngưỡng mức Cao",
                x: str = "season_week", nd: int = 1) -> alt.LayerChart:
    """Vai mua chong nhau theo tuan trong mua; tuan so bo net dut co nhan; nhan truc tiep cuoi duong."""
    d = split_prelim(df, x, group=color_by)
    dom = list(palette) if palette else sorted(d[color_by].unique())
    rng = [palette[k] for k in dom] if palette else None
    col = alt.Color(f"{color_by}:N", scale=alt.Scale(domain=dom, range=rng) if rng else alt.Undefined, legend=None)
    xa = season_week_axis() if x == "season_week" else alt.Axis(title=None, format="%d/%m")
    xt = "Q" if x == "season_week" else "T"
    line = alt.Chart(d).mark_line(strokeWidth=2.6).encode(
        x=alt.X(f"{x}:{xt}", axis=xa), y=alt.Y(f"{y}:Q", title=title_y, scale=alt.Scale(zero=True)),
        color=col, strokeDash=PRELIM_DASH, detail=f"{color_by}:N",
        tooltip=[alt.Tooltip(f"{color_by}:N", title="Mùa"), alt.Tooltip("week:T", title="Tuần kết thúc", format="%d/%m/%Y"),
                 alt.Tooltip(f"{y}:Q", title=title_y, format=f".{nd}f"), alt.Tooltip("kind:N", title="Số liệu")])
    last = df.sort_values(x).groupby(color_by).tail(1)
    lab = alt.Chart(last).mark_text(align="left", dx=6, fontSize=12, fontWeight="bold").encode(
        x=f"{x}:{xt}", y=f"{y}:Q", text=f"{color_by}:N", color=col)
    layers = [line, lab]
    pre = df[S.as_bool(df["is_preliminary"])] if "is_preliminary" in df else df.iloc[0:0]
    if len(pre):
        p = pre.sort_values(x).tail(1)
        layers.append(alt.Chart(p).mark_text(align="left", dx=6, dy=14, fontSize=11, color=FG_MUTED).encode(
            x=f"{x}:{xt}", y=f"{y}:Q", text=alt.value("(sơ bộ)")))
    if threshold is not None and np.isfinite(threshold):
        t = pd.DataFrame({"y": [threshold], "lbl": [f"{thr_label} {S.num(threshold, nd)}"]})
        layers.append(alt.Chart(t).mark_rule(color=S.OKABE["vermillion"], strokeDash=[2, 2]).encode(y="y:Q"))
        layers.append(alt.Chart(t).mark_text(align="left", dy=-6, x=4, color=S.OKABE["vermillion"], fontSize=11)
                      .encode(y="y:Q", text="lbl:N"))
    return alt.layer(*layers).properties(height=300)


def season_overlay(curves: pd.DataFrame, col: str, title_y: str, season: str, compare: str | None,
                   baseline: float | None, nd: int = 2) -> alt.LayerChart:
    """Chong cac mua theo season_week: mua cu mau xam, mua dang xem xanh duong, mua so sanh cam; dai muc nen."""
    past = curves[~curves["season"].isin([season, compare])]
    hi = curves[curves["season"].isin([s for s in (compare, season) if s])]
    xa = alt.X("season_week:Q", axis=season_week_axis(), scale=alt.Scale(domain=[1, 53], nice=False))
    layers = []
    if baseline is not None and np.isfinite(baseline):
        band = pd.DataFrame({"y0": [0.0], "y1": [baseline], "x0": [1], "x1": [53],
                             "lbl": [f"Dưới mức nền ({S.num(baseline, nd)}): ngoài mùa cúm"]})
        layers.append(alt.Chart(band).mark_rect(color=S.OKABE["blue"], opacity=0.1).encode(
            x="x0:Q", x2="x1:Q", y="y0:Q", y2="y1:Q"))
        layers.append(alt.Chart(band).mark_rule(color=S.OKABE["blue"], strokeDash=[4, 3]).encode(y="y1:Q"))
        layers.append(alt.Chart(band).mark_text(align="right", x="width", dx=-4, dy=-6, color=S.OKABE["blue"],
                                                fontSize=11).encode(y="y1:Q", text="lbl:N"))
    layers.append(alt.Chart(past).mark_line(strokeWidth=1.1, color=on_bg(S.PAST, S.PAST_DARK)).encode(
        x=xa, y=alt.Y(f"{col}:Q", title=title_y), detail="season:N",
        tooltip=[alt.Tooltip("season:N", title="Mùa"), alt.Tooltip("week:T", title="Tuần", format="%d/%m/%Y"),
                 alt.Tooltip(f"{col}:Q", title=title_y, format=f".{nd}f")]))
    pal = {s: c for s, c in ((compare, S.OKABE["orange"]), (season, S.OKABE["blue"])) if s}
    if len(hi):
        d = split_prelim(hi, "season_week", group="season")
        color = alt.Color("season:N", scale=alt.Scale(domain=list(pal), range=list(pal.values())), legend=None)
        layers.append(alt.Chart(d).mark_line(strokeWidth=3).encode(
            x=xa, y=f"{col}:Q", color=color, strokeDash=PRELIM_DASH, detail="season:N",
            tooltip=[alt.Tooltip("season:N", title="Mùa"), alt.Tooltip("week:T", title="Tuần", format="%d/%m/%Y"),
                     alt.Tooltip(f"{col}:Q", title=title_y, format=f".{nd}f"), alt.Tooltip("kind:N", title="Số liệu")]))
        last = hi.sort_values("season_week").groupby("season").tail(1)
        layers.append(alt.Chart(last).mark_text(align="left", dx=6, fontSize=13, fontWeight="bold").encode(
            x=xa, y=f"{col}:Q", text="season:N", color=color))
        pre = hi[S.as_bool(hi["is_preliminary"])]
        if len(pre):
            layers.append(alt.Chart(pre.sort_values("season_week").tail(1)).mark_text(
                align="left", dx=6, dy=15, fontSize=11, color=FG_MUTED).encode(x=xa, y=f"{col}:Q", text=alt.value("(sơ bộ)")))
    return alt.layer(*layers).properties(height=360)


def onset_strip(m: pd.DataFrame, season: str, highlight: list[str] | None = None) -> alt.LayerChart:
    """Phan bo tuan khoi phat theo mua: moi cham mot bang; vach den = trung vi; mua dang xem mau xanh."""
    d = m.dropna(subset=["onset_week"]).copy()
    d["is_sel"] = d["season"] == season
    d["is_hl"] = d["state"].isin(highlight or [])
    order = sorted(d["season"].unique(), reverse=True)
    y = alt.Y("season:N", sort=order, title=None)
    pts = alt.Chart(d).mark_circle(size=40).encode(
        x=alt.X("onset_week:Q", title="Tuần khởi phát (tuần trong mùa)", scale=alt.Scale(domain=[0, 34], nice=False),
                axis=season_week_axis("Tuần khởi phát (tuần 1 = đầu tháng 10)")),
        y=y, yOffset=alt.YOffset("jit:Q"),
        color=alt.condition("datum.is_sel", alt.value(S.OKABE["blue"]), alt.value("#AAAAAA")),
        opacity=alt.condition("datum.is_hl", alt.value(1.0), alt.value(0.55)),
        tooltip=[alt.Tooltip("state:N", title="Bang"), alt.Tooltip("season:N", title="Mùa"),
                 alt.Tooltip("onset_week:Q", title="Tuần khởi phát"),
                 alt.Tooltip("onset_date:T", title="Ngày", format="%d/%m/%Y")]
    ).transform_calculate(jit="(random() - 0.5) * 14")
    med = d.groupby("season", as_index=False)["onset_week"].median()
    ticks = alt.Chart(med).mark_tick(color=FG, thickness=3, size=22).encode(
        x="onset_week:Q", y=y, tooltip=[alt.Tooltip("season:N", title="Mùa"),
                                        alt.Tooltip("onset_week:Q", title="Trung vị tuần khởi phát")])
    layers = [pts, ticks]
    hl = d[d["is_hl"]]
    if 0 < len(hl) <= 1 or (0 < len(hl) and hl["state"].nunique() == 1):
        layers.append(alt.Chart(hl).mark_point(shape="diamond", size=110, filled=True, color=S.OKABE["vermillion"])
                      .encode(x="onset_week:Q", y=y, tooltip=[alt.Tooltip("season:N"), alt.Tooltip("onset_week:Q")]))
    return alt.layer(*layers).properties(height=max(220, 24 * len(order)))


def severity_chart(m: pd.DataFrame, highlight: list[str] | None = None) -> alt.LayerChart:
    """Do nang (dinh nhap vien NHSN /100k) theo mua: hop boxplot cac bang; bang dang chon to mau."""
    d = m.dropna(subset=["severity"]).copy()
    order = sorted(d["season"].unique())
    x = alt.X("season:N", sort=order, title=None, axis=alt.Axis(labelAngle=0))
    box = alt.Chart(d).mark_boxplot(size=34, color="#9ECAE1", median={"color": S.INK}, outliers={"color": "#888"}).encode(
        x=x, y=alt.Y("severity:Q", title="Đỉnh nhập viện vì cúm / 100.000 dân", scale=alt.Scale(zero=True)))
    layers = [box]
    hl = d[d["state"].isin(highlight or [])]
    if len(hl) and hl["state"].nunique() <= 8:
        layers.append(alt.Chart(hl).mark_point(filled=True, size=70, color=S.OKABE["vermillion"]).encode(
            x=x, y="severity:Q", tooltip=[alt.Tooltip("state:N", title="Bang"), alt.Tooltip("season:N", title="Mùa"),
                                          alt.Tooltip("severity:Q", title="Đỉnh /100k", format=".1f")]))
    return alt.layer(*layers).properties(height=300)


# ============================== Dia ly ==============================

def heatmap(d: pd.DataFrame, order: list[str], metric: str, onset: pd.DataFrame | None = None) -> alt.LayerChart:
    """Heatmap bang x tuan: sap bang theo `order` (khoi phat, cum, vi do); cham = tuan khoi phat."""
    d = d.copy()
    d["abbr"] = d["state"].str.upper()
    abbr_order = [s.upper() for s in order]
    if metric == "rate":
        color = seq_color("value", "Nhập viện / 100.000", [0, 15], fmt=".0f")
        tip = alt.Tooltip("value:Q", title="Nhập viện /100k", format=".1f")
    else:
        color = seq_color("value", "Tín hiệu / mức nền (lần)", [0.5, 3], fmt=".1f")
        tip = alt.Tooltip("value:Q", title="ILI / mức nền", format=".2f")
    y = alt.Y("abbr:N", sort=abbr_order, title=None, axis=alt.Axis(labelFontSize=9, labelOverlap=False))
    x = alt.X("season_week:O", title="Tuần trong mùa", axis=alt.Axis(values=[1, 5, 9, 14, 18, 22, 27, 31, 35, 40, 44, 48],
                                                                      labelAngle=0))
    rect = alt.Chart(d).mark_rect().encode(
        x=x, y=y, color=color,
        tooltip=[alt.Tooltip("abbr:N", title="Bang"), alt.Tooltip("week:T", title="Tuần", format="%d/%m/%Y"), tip])
    layers = [rect]
    if onset is not None and len(onset):
        o = onset.copy()
        o["abbr"] = o["state"].str.upper()
        layers.append(alt.Chart(o).mark_point(shape="circle", filled=True, size=30, color=FG, stroke=GAP,
                                              strokeWidth=1, strokeOpacity=1).encode(
            x=alt.X("onset_week:O"), y=y,
            tooltip=[alt.Tooltip("abbr:N", title="Bang"), alt.Tooltip("onset_week:Q", title="Tuần khởi phát")]))
    pre = d[S.as_bool(d["is_preliminary"])]
    if len(pre):
        w0 = int(pre["season_week"].min())
        lab = pd.DataFrame({"season_week": [w0], "abbr": [abbr_order[0]], "t": ["sơ bộ →"]})
        layers.append(alt.Chart(lab).mark_text(align="left", dy=-12, fontSize=11, color=FG_MUTED).encode(
            x="season_week:O", y=y, text="t:N"))
    return alt.layer(*layers).properties(height=13 * len(order))


def rising_bars(d: pd.DataFrame, names: dict, highlight: str | None = None) -> alt.LayerChart:
    """10 bang tang nhanh nhat: cot ngang bat dau tu 0, nhan so o dau cot."""
    d = d.copy()
    d["name"] = d["state"].map(names)
    d["is_hl"] = d["state"] == (highlight or "")
    y = alt.Y("name:N", sort=list(d.sort_values("wow_pct", ascending=False)["name"]), title=None)
    bars = alt.Chart(d).mark_bar(color=S.OKABE["vermillion"], height=16).encode(
        x=alt.X("wow_pct:Q", title="% thay đổi nhập viện so với tuần trước", scale=alt.Scale(zero=True)),
        y=y, opacity=alt.condition("datum.is_hl", alt.value(1.0), alt.value(0.75)),
        tooltip=[alt.Tooltip("name:N", title="Bang"), alt.Tooltip("wow_pct:Q", title="% so với tuần trước", format="+.0f"),
                 alt.Tooltip("rate_flu:Q", title="Nhập viện /100k", format=".2f"),
                 alt.Tooltip("rate_flu_lag1:Q", title="Tuần trước", format=".2f")])
    txt = alt.Chart(d).mark_text(align="left", dx=4, fontSize=11).encode(x="wow_pct:Q", y=y, text="lbl:N").transform_calculate(
        lbl="format(datum.wow_pct, '+.0f') + '%'")
    return alt.layer(bars, txt).properties(height=max(120, 26 * len(d)))


# ============================== Yeu to anh huong ==============================

def humidity_small_multiples(d: pd.DataFrame, panels: list[str], ili_max: float, columns: int = 5,
                             width: int = 180) -> alt.FacetChart:
    """Moi o mot bang (hoac vung): nen soc mau = ah_anomaly (cam: kho hon binh thuong, xanh: am hon, xam: binh
    thuong); duong = ILI (vien mau nen de noi tren soc mau); vach doc = tuan khoi phat. Chung truc y."""
    lo, mid, hi = (on_bg(a, b) for a, b in zip(S.DIVERGING["light"], S.DIVERGING["dark"]))
    ah = alt.Color("ah_anomaly:Q", scale=alt.Scale(domain=[-2, 0, 2], range=[lo, mid, hi], clamp=True),
                   legend=alt.Legend(title="Độ ẩm tuyệt đối so với bình thường (g/m³)", format=".1f", gradientLength=240))
    x = alt.X("week:T", title=None, axis=alt.Axis(format="%m/%y", labelAngle=0, tickCount=4))
    y = alt.Y("ili_pct:Q", title="ILI %", scale=alt.Scale(domain=[0, ili_max], nice=False))
    # soc mau phu dung tuan (thu Bay ket thuc tuan +/- 3,5 ngay): week_a, week_b tinh o trang Yeu to
    stripes = alt.Chart().mark_rect(opacity=0.9).encode(x=alt.X("week_a:T", title=None), x2="week_b:T", color=ah)
    halo = alt.Chart().mark_line(color=GAP, strokeWidth=4.2, opacity=0.85).encode(x=x, y=y)
    line = alt.Chart().mark_line(color=FG, strokeWidth=1.8).encode(
        x=x, y=y,
        tooltip=[alt.Tooltip("panel:N", title=""), alt.Tooltip("week:T", title="Tuần", format="%d/%m/%Y"),
                 alt.Tooltip("ili_pct:Q", title="ILI %", format=".2f"),
                 alt.Tooltip("ah_anomaly:Q", title="Độ ẩm so với bình thường", format="+.2f")])
    rule = alt.Chart().transform_filter("datum.is_onset").mark_rule(color=FG, strokeWidth=2, strokeDash=[4, 2]).encode(x=x)
    return (alt.layer(stripes, halo, line, rule, data=d).properties(width=width, height=110)
            .facet(facet=alt.Facet("panel:N", sort=panels, title=None, header=alt.Header(labelFontSize=12,
                                                                                       labelFontWeight="bold")),
                   columns=columns)
            .resolve_scale(x="shared", y="shared"))


def event_study(es: pd.DataFrame, null_mean: float | None = None) -> alt.LayerChart:
    """Do am truoc/sau khoi phat (tuan 0): duong = trung binh, dai = KTC 95% bootstrap theo bang; vung xam = cua so
    2-4 tuan truoc khoi phat (kiem chung Shaman 2010)."""
    x = alt.X("rel:Q", title="Số tuần so với tuần khởi phát (0 = tuần khởi phát)", scale=alt.Scale(nice=False))
    win = pd.DataFrame({"a": [-4.5], "b": [-1.5], "t": ["2–4 tuần trước khởi phát"]})
    layers = [
        alt.Chart(win).mark_rect(color=on_bg("#EEEEEE", "#252A34")).encode(x="a:Q", x2="b:Q"),
        alt.Chart(win).mark_text(align="left", baseline="top", dx=3, dy=4, y=0, fontSize=11, color=FG_MUTED)
        .encode(x="a:Q", text="t:N"),
        alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#888").encode(y="y:Q"),
        alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=FG, strokeDash=[4, 2]).encode(x="x:Q"),
        alt.Chart(es).mark_area(color=S.OKABE["orange"], opacity=0.25).encode(x=x, y="lo:Q", y2="hi:Q"),
        alt.Chart(es).mark_line(color=S.OKABE["vermillion"], strokeWidth=2.6, point=True).encode(
            x=x, y=alt.Y("mean:Q", title="Độ ẩm tuyệt đối so với bình thường (g/m³)"),
            tooltip=[alt.Tooltip("rel:Q", title="Tuần so với khởi phát"),
                     alt.Tooltip("mean:Q", title="Trung bình", format="+.3f"),
                     alt.Tooltip("lo:Q", title="KTC dưới", format="+.3f"), alt.Tooltip("hi:Q", title="KTC trên", format="+.3f"),
                     alt.Tooltip("n:Q", title="Số bang-mùa")]),
    ]
    if null_mean is not None and np.isfinite(null_mean):
        nm = pd.DataFrame({"y": [null_mean], "t": [f"Tuần ngẫu nhiên (giả thuyết H0): {S.num(null_mean, 3)}"]})
        layers += [alt.Chart(nm).mark_rule(color=S.OKABE["blue"], strokeDash=[2, 3]).encode(y="y:Q"),
                   alt.Chart(nm).mark_text(align="right", x="width", dx=-4, dy=-6, fontSize=11, color=S.OKABE["blue"])
                   .encode(y="y:Q", text="t:N")]
    return alt.layer(*layers).properties(height=300)


def lag_bars(lc: pd.DataFrame) -> alt.LayerChart:
    """Tuong quan Spearman (trung vi 51 bang, KTC 95%) giua yeu to da loai mua vu va ILI theo do tre 0-4 tuan."""
    d = lc.copy()
    d["yeu_to"] = d["factor"].map({"ah_anomaly": "Độ ẩm tuyệt đối (độ chênh)", "pm25_epa_anomaly": "PM2.5 EPA (độ chênh)"})
    col = alt.Color("yeu_to:N", scale=alt.Scale(domain=["Độ ẩm tuyệt đối (độ chênh)", "PM2.5 EPA (độ chênh)"],
                                                range=[S.OKABE["blue"], S.OKABE["orange"]]), legend=alt.Legend(title=None))
    x = alt.X("lag_weeks:O", title="Độ trễ (tuần): yếu tố đi trước ILI", axis=alt.Axis(labelAngle=0))
    bars = alt.Chart(d).mark_bar(size=22).encode(
        x=x, xOffset="yeu_to:N", y=alt.Y("rho_median:Q", title="Tương quan Spearman (trung vị các bang)",
                                         scale=alt.Scale(zero=True)), color=col,
        tooltip=[alt.Tooltip("yeu_to:N", title="Yếu tố"), alt.Tooltip("lag_weeks:Q", title="Trễ (tuần)"),
                 alt.Tooltip("rho_median:Q", title="ρ trung vị", format="+.3f"),
                 alt.Tooltip("ci_low:Q", title="KTC dưới", format="+.3f"), alt.Tooltip("ci_high:Q", title="KTC trên", format="+.3f"),
                 alt.Tooltip("share_negative:Q", title="Tỷ lệ bang ρ < 0", format=".0%")])
    err = alt.Chart(d).mark_errorbar(ticks=True, color=FG).encode(
        x=x, xOffset="yeu_to:N", y=alt.Y("ci_low:Q", title="Tương quan Spearman (trung vị các bang)"), y2="ci_high:Q")
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=FG_MUTED).encode(y="y:Q")
    return alt.layer(bars, err, zero).properties(height=280)


def forest(fr: pd.DataFrame) -> alt.LayerChart:
    """Forest plot rate ratio (truc log; 1 = khong lien he). Mau theo nhom yeu to."""
    col = alt.Color("group:N", scale=alt.Scale(domain=["Độ ẩm", "PM2.5", "Vaccine", "Nghỉ lễ"],
                                               range=[S.OKABE["blue"], S.OKABE["orange"], S.OKABE["vermillion"], "#7F7F7F"]),
                    legend=None)
    lo = float(min(0.84, fr["ci_low"].min() * 0.98))
    hi = float(max(1.45, fr["ci_high"].max() * 1.22))      # cho cho nhan 'RR (KTC)' ben phai
    xs = alt.Scale(type="log", domain=[lo, hi], nice=False)
    x = alt.X("rr:Q", scale=xs,
              axis=alt.Axis(values=[0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.2], format=".2f",
                            title="Rate ratio của ILI (trục log; 1 = không liên hệ)"))
    y = alt.Y("label:N", sort=list(fr.sort_values("order")["label"]), title=None, axis=alt.Axis(labelLimit=320))
    tip = [alt.Tooltip("label:N", title="Yếu tố"), alt.Tooltip("rr:Q", title="RR", format=".3f"),
           alt.Tooltip("ci_low:Q", title="KTC dưới", format=".3f"), alt.Tooltip("ci_high:Q", title="KTC trên", format=".3f"),
           alt.Tooltip("p_lr:Q", title="p (LR test)", format=".2e"), alt.Tooltip("sig:N", title="")]
    ci = alt.Chart(fr).mark_rule(strokeWidth=2.4).encode(x=alt.X("ci_low:Q", scale=xs), x2="ci_high:Q", y=y,
                                                          color=col, tooltip=tip)
    pt = alt.Chart(fr).mark_point(filled=True, size=70, opacity=1).encode(x=x, y=y, color=col, tooltip=tip)
    txt = alt.Chart(fr).mark_text(align="left", dx=8, fontSize=11, color=FG_MUTED).encode(
        x=alt.X("ci_high:Q", scale=xs), y=y,
        text=alt.Text("txt:N")).transform_calculate(
        txt="format(datum.rr, '.3f') + ' (' + format(datum.ci_low, '.3f') + '–' + format(datum.ci_high, '.3f') + ')'")
    one = alt.Chart(pd.DataFrame({"x": [1.0]})).mark_rule(color=FG).encode(x=alt.X("x:Q", scale=xs))
    return alt.layer(one, ci, pt, txt).properties(height=30 * len(fr) + 20)


def vax_scatter(d: pd.DataFrame, highlight: list[str] | None = None) -> alt.LayerChart:
    """Do phu vaccine (cuoi mua) va do nang mua (dinh nhap vien) theo bang-mua; mau = mua (Okabe-Ito)."""
    d = d.copy()
    d["is_hl"] = d["state"].isin(highlight or d["state"].unique())
    seasons = sorted(d["season"].unique())
    pal = [S.OKABE[k] for k in ("sky", "green", "purple", "vermillion", "blue", "orange", "grey")][:len(seasons)]
    col = alt.Color("season:N", scale=alt.Scale(domain=seasons, range=pal), legend=alt.Legend(title="Mùa"))
    pts = alt.Chart(d).mark_circle(size=55).encode(
        x=alt.X("flu_vax_pct:Q", title="Độ phủ vaccine cúm cuối mùa (%)", scale=alt.Scale(zero=False)),
        y=alt.Y("severity:Q", title="Đỉnh nhập viện vì cúm / 100.000 dân"),
        color=col, opacity=alt.condition("datum.is_hl", alt.value(0.9), alt.value(0.15)),
        tooltip=[alt.Tooltip("state:N", title="Bang"), alt.Tooltip("season:N", title="Mùa"),
                 alt.Tooltip("flu_vax_pct:Q", title="Vaccine %", format=".1f"),
                 alt.Tooltip("severity:Q", title="Đỉnh /100k", format=".1f")])
    return pts.properties(height=320)


# ============================== Canh bao ==============================

def prob_bars(d: pd.DataFrame) -> alt.LayerChart:
    """Xac suat vuot muc Cao o tuan dich (1, 2 tuan toi): cot tu 0; vach den = nguong muc Cao (cot `thr`) cua mo hinh
    dung cho dong do. Truc toi da = max(20%, 1,3 x gia tri lon nhat) de nhin ro xac suat nho."""
    d = d.copy()
    d["tam"] = d["horizon"].map({1: "1 tuần tới", 2: "2 tuần tới"}) + " (" + d["target_week"].dt.strftime("%d/%m") + ")"
    d["alert_lbl"] = d["alert_level"].map(lambda a: S.alert_badge(a))
    approx = d["thr_approx"] if "thr_approx" in d else pd.Series(False, index=d.index)   # nguong suy ra: ghi "≈"
    d["thr_txt"] = [f"ngưỡng Cao {'≈ ' if a else ''}{S.num(t * 100, 1)}%" if pd.notna(t) else ""
                    for t, a in zip(d["thr"], approx)]
    xmax = float(min(1.0, max(0.2, 1.3 * float(np.nanmax(d[["prob_exceed", "thr"]].to_numpy())))))
    xs = alt.Scale(domain=[0, xmax])
    x = alt.X("prob_exceed:Q", title="Xác suất vượt mức Cao", scale=xs, axis=alt.Axis(format=".0%"))
    y = alt.Y("tam:N", title=None)
    bars = alt.Chart(d).mark_bar(height=26).encode(
        x=x, y=y, color=alert_color(),
        tooltip=[alt.Tooltip("tam:N", title="Tầm"), alt.Tooltip("prob_exceed:Q", title="Xác suất", format=".1%"),
                 alt.Tooltip("alert_lbl:N", title="Mức"), alt.Tooltip("thr_txt:N", title=""),
                 alt.Tooltip("model:N", title="Mô hình")])
    txt = alt.Chart(d).mark_text(align="left", dx=5, fontSize=12, fontWeight="bold").encode(
        x="prob_exceed:Q", y=y, text=alt.Text("prob_exceed:Q", format=".1%"))
    tick = alt.Chart(d).mark_tick(color=FG, thickness=2.5, size=34).encode(x=alt.X("thr:Q", scale=xs), y=y)
    ttxt = alt.Chart(d).mark_text(align="left", dx=4, dy=-19, fontSize=10, color=FG_MUTED).encode(
        x=alt.X("thr:Q", scale=xs), y=y, text="thr_txt:N")
    return alt.layer(bars, tick, txt, ttxt).properties(height=130)


def top_prob_bars(d: pd.DataFrame, n: int = 12) -> alt.LayerChart:
    """Cac bang co xac suat vuot muc Cao cao nhat (tam dang chon): cot ngang tu 0, mau = muc canh bao du bao (nhan
    bang da kem bieu tuong nen khong can chu giai), so % o dau cot. `d` co cot lbl, prob_exceed, alert_level, thr."""
    d = d.nlargest(n, "prob_exceed").copy()
    d["alert_lbl"] = d["alert_level"].map(lambda a: S.alert_badge(a))
    y = alt.Y("lbl:N", sort=list(d["lbl"]), title=None, axis=alt.Axis(labelLimit=220))
    x = alt.X("prob_exceed:Q", title="Xác suất vượt mức Cao", scale=alt.Scale(domain=[0, 1]),
              axis=alt.Axis(format=".0%"))
    tip = [alt.Tooltip("lbl:N", title="Bang"), alt.Tooltip("prob_exceed:Q", title="Xác suất", format=".1%"),
           alt.Tooltip("alert_lbl:N", title="Mức dự báo"), alt.Tooltip("thr:Q", title="Ngưỡng Cao", format=".1%")]
    bars = alt.Chart(d).mark_bar(height=16, cornerRadiusEnd=3).encode(
        x=x, y=y, color=alert_fill().channel(legend=False), tooltip=tip)
    txt = alt.Chart(d).mark_text(align="left", dx=4, fontSize=11).encode(
        x="prob_exceed:Q", y=y, text=alt.Text("prob_exceed:Q", format=".0%"))
    return alt.layer(bars, txt).properties(height=max(140, 26 * len(d)))


def prob_history(d: pd.DataFrame, high_weeks: pd.DataFrame, thr: float | None) -> alt.LayerChart:
    """Xac suat du bao theo tuan phat hanh (1 tuan: lien, 2 tuan: dut); nen do nhat = tuan thuc te o muc Cao."""
    d = d.copy()
    d["tam"] = d["horizon"].map({1: "1 tuần tới", 2: "2 tuần tới"})
    x = alt.X("target_week:T", title="Tuần đích (tuần được dự báo)", axis=alt.Axis(format="%d/%m"))
    layers = []
    if len(high_weeks):
        hw = high_weeks.assign(a=high_weeks["week"] - pd.Timedelta(days=3), b=high_weeks["week"] + pd.Timedelta(days=3))
        layers.append(alt.Chart(hw).mark_rect(color=S.OKABE["vermillion"], opacity=0.15).encode(x="a:T", x2="b:T"))
    layers.append(alt.Chart(d).mark_line(strokeWidth=2.4, color=S.OKABE["blue"]).encode(
        x=x, y=alt.Y("prob_exceed:Q", title="Xác suất vượt mức Cao", scale=alt.Scale(domain=[0, 1]),
                     axis=alt.Axis(format=".0%")),
        strokeDash=alt.StrokeDash("tam:N", scale=alt.Scale(domain=["1 tuần tới", "2 tuần tới"], range=[[1, 0], [5, 3]]),
                                  legend=alt.Legend(title="Tầm dự báo", symbolType="stroke", symbolStrokeWidth=2.5,
                                                    symbolSize=300, symbolStrokeColor=S.OKABE["blue"])),
        tooltip=[alt.Tooltip("week:T", title="Phát hành", format="%d/%m/%Y"),
                 alt.Tooltip("target_week:T", title="Tuần đích", format="%d/%m/%Y"),
                 alt.Tooltip("tam:N", title="Tầm"), alt.Tooltip("prob_exceed:Q", title="Xác suất", format=".1%"),
                 alt.Tooltip("split:N", title="Tập"), alt.Tooltip("model:N", title="Mô hình")]))
    if thr is not None:
        layers.append(alt.Chart(pd.DataFrame({"y": [thr]})).mark_rule(color=FG, strokeDash=[3, 2]).encode(y="y:Q"))
    return alt.layer(*layers).properties(height=260)


def whatif_chart(d: pd.DataFrame) -> alt.LayerChart:
    """What-if vaccine +10 diem %: ILI that (lien) va kich ban gia lap (dut, dai = KTC 95%), nhan 'Giả lập'."""
    x = alt.X("week:T", title=None, axis=alt.Axis(format="%d/%m/%y"))
    band = alt.Chart(d).mark_area(color=S.OKABE["orange"], opacity=0.18).encode(x=x, y="value_scenario_lo:Q",
                                                                                y2="value_scenario_hi:Q")
    base = alt.Chart(d).mark_line(color=S.OKABE["blue"], strokeWidth=2.4).encode(
        x=x, y=alt.Y("value_base:Q", title="ILI %"),
        tooltip=[alt.Tooltip("week:T", title="Tuần", format="%d/%m/%Y"), alt.Tooltip("value_base:Q", title="ILI thật", format=".2f"),
                 alt.Tooltip("value_scenario:Q", title="Giả lập", format=".2f"),
                 alt.Tooltip("value_scenario_lo:Q", title="Giả lập (KTC dưới)", format=".2f"),
                 alt.Tooltip("value_scenario_hi:Q", title="Giả lập (KTC trên)", format=".2f")])
    scen = alt.Chart(d).mark_line(color=S.OKABE["orange"], strokeWidth=2.2, strokeDash=[6, 3]).encode(x=x, y="value_scenario:Q")
    i = d["value_base"].idxmax() if len(d) else None
    layers = [band, base, scen]
    if i is not None:
        pk = d.loc[[i]]
        layers.append(alt.Chart(pk).mark_text(align="left", dx=8, dy=-4, fontSize=12, fontWeight="bold",
                                              color=S.OKABE["blue"]).encode(x=x, y="value_base:Q", text=alt.value("Thực tế 2025-26")))
        layers.append(alt.Chart(pk).mark_text(align="left", dx=8, dy=14, fontSize=12, fontWeight="bold",
                                              color=S.OKABE["vermillion"]).encode(
            x=x, y="value_scenario_hi:Q", text=alt.value("Giả lập: vaccine +10 điểm % (dải = KTC 95%)")))
    return alt.layer(*layers).properties(height=300)


# ============================== Phuong phap ==============================

def roc_chart(roc: pd.DataFrame, target: str, models: list[str], youden: dict | None,
              labels: dict | None = None) -> alt.LayerChart:
    d = roc.assign(i=np.arange(len(roc)))
    d = d[(d["target"] == target) & d["model"].isin(models)].copy()
    labels = labels or S.MODEL_LABEL
    d["mo_hinh"] = d["model"].map(labels)
    dom = [labels[m] for m in models if m in set(d["model"])]
    rng = [S.MODEL_COLOR[m] for m in models if m in set(d["model"])]
    col = alt.Color("mo_hinh:N", scale=alt.Scale(domain=dom, range=rng), legend=alt.Legend(title=None, columns=1))
    diag = alt.Chart(pd.DataFrame({"x": [0, 1], "y": [0, 1]})).mark_line(color="#AAA", strokeDash=[4, 4]).encode(
        x=alt.X("x:Q", title="1 − độ đặc hiệu (tỷ lệ báo động giả)", scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("y:Q", title="Độ nhạy", scale=alt.Scale(domain=[0, 1])))
    lines = alt.Chart(d).mark_line(strokeWidth=2.2).encode(
        x="fpr:Q", y="tpr:Q", color=col, order="i:Q",
        tooltip=[alt.Tooltip("mo_hinh:N", title="Mô hình"), alt.Tooltip("fpr:Q", format=".3f"), alt.Tooltip("tpr:Q", format=".3f")])
    layers = [diag, lines]
    if youden:
        y = pd.DataFrame([youden]).assign(t=f"ngưỡng Youden {S.num(youden['threshold'] * 100, 1)}%: độ nhạy "
                                            f"{S.num(youden['tpr'] * 100, 0)}%, đặc hiệu {S.num((1 - youden['fpr']) * 100, 0)}%")
        layers += [alt.Chart(y).mark_point(shape="circle", size=140, filled=False, strokeWidth=2.5, color=FG).encode(
            x="fpr:Q", y="tpr:Q"),
            alt.Chart(y).mark_text(align="left", dx=16, dy=30, fontSize=11).encode(x="fpr:Q", y="tpr:Q", text="t:N")]
    return alt.layer(*layers).properties(height=360, width=380)


def calibration_chart(cp: pd.DataFrame) -> alt.LayerChart:
    """Duong hieu chinh: xac suat du bao trung binh moi nhom (10 nhom) va ty le thuc te (KTC Wilson 95%)."""
    diag = alt.Chart(pd.DataFrame({"x": [0, 1], "y": [0, 1]})).mark_line(color="#AAA", strokeDash=[4, 4]).encode(
        x=alt.X("x:Q", title="Xác suất dự báo trung bình của nhóm", scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("y:Q", title="Tỷ lệ thực tế vượt mức Cao", scale=alt.Scale(domain=[0, 1])))
    err = alt.Chart(cp).mark_rule(color=S.OKABE["blue"], strokeWidth=1.6).encode(x="pred:Q", y="lo:Q", y2="hi:Q")
    pts = alt.Chart(cp).mark_circle(color=S.OKABE["blue"], opacity=0.9).encode(
        x="pred:Q", y="obs_rate:Q", size=alt.Size("n:Q", legend=None, scale=alt.Scale(range=[40, 160])),
        tooltip=[alt.Tooltip("g:Q", title="Nhóm"), alt.Tooltip("n:Q", title="Số tuần-bang"),
                 alt.Tooltip("pred:Q", title="Dự báo TB", format=".3f"), alt.Tooltip("obs_rate:Q", title="Thực tế", format=".3f"),
                 alt.Tooltip("obs:Q", title="Số lần vượt"), alt.Tooltip("exp:Q", title="Kỳ vọng", format=".1f")])
    return alt.layer(diag, err, pts).properties(height=360, width=380)


def backtest_chart(g: pd.DataFrame, first_alert=None) -> alt.LayerChart:
    """Backtest mua 2025-26 voi so lieu luc cong bo: xac suat 1 tuan toi; nen do = tuan bang o muc Cao (that)."""
    x = alt.X("week:T", title=None, axis=alt.Axis(format="%d/%m/%y"))
    layers = []
    hw = g[g["cdc_level"] >= 3]
    if len(hw):
        hw = hw.assign(a=hw["week"] - pd.Timedelta(days=3), b=hw["week"] + pd.Timedelta(days=3))
        layers.append(alt.Chart(hw).mark_rect(color=S.OKABE["vermillion"], opacity=0.18).encode(x="a:T", x2="b:T"))
    layers.append(alt.Chart(g).mark_line(color=S.OKABE["blue"], strokeWidth=2.2, point=True).encode(
        x=x, y=alt.Y("p1_best_asof:Q", title="Xác suất vượt mức Cao tuần sau (lúc công bố)",
                     scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format=".0%")),
        tooltip=[alt.Tooltip("week:T", title="Tuần", format="%d/%m/%Y"),
                 alt.Tooltip("p1_best_asof:Q", title="Xác suất", format=".1%"),
                 alt.Tooltip("cdc_level:Q", title="Mức CDC thực tế"), alt.Tooltip("model_best:N", title="Mô hình")]))
    thr = g["thr_best"].dropna()
    if len(thr):
        layers.append(alt.Chart(g.dropna(subset=["thr_best"])).mark_line(color=FG, strokeDash=[3, 2], interpolate="step")
                      .encode(x=x, y="thr_best:Q"))
    if first_alert is not None and pd.notna(first_alert):
        fa = pd.DataFrame({"week": [pd.Timestamp(first_alert)], "t": [f"cảnh báo đầu tiên {S.date_short(first_alert)}"]})
        layers += [alt.Chart(fa).mark_rule(color=S.OKABE["green"], strokeWidth=2).encode(x="week:T"),
                   alt.Chart(fa).mark_text(align="left", dx=4, y=10, fontSize=11, color=S.OKABE["green"])
                   .encode(x="week:T", text="t:N")]
    return alt.layer(*layers).properties(height=260)


def coverage_heatmap(cov: pd.DataFrame) -> alt.LayerChart:
    d = cov.copy()
    d["abbr"] = d["state"].str.upper()
    d["flag_txt"] = np.where(d["flag"], "×", "")
    y = alt.Y("abbr:N", title=None, axis=alt.Axis(labelFontSize=9, labelOverlap=False))
    x = alt.X("year:O", title=None, axis=alt.Axis(labelAngle=0))
    rect = alt.Chart(d).mark_rect(stroke=GAP, strokeWidth=0.5).encode(
        x=x, y=y, color=alt.Color("missing_pct:Q", scale=alt.Scale(domain=[0, 100], range=[on_bg("#F7F7F7", "#1C1F26"),
                                                                                         S.OKABE["vermillion"]]),
                                  legend=alt.Legend(title="% tuần thiếu", format=".0f")),
        tooltip=[alt.Tooltip("abbr:N", title="Bang"), alt.Tooltip("year:O", title="Năm"),
                 alt.Tooltip("missing_pct:Q", title="% thiếu", format=".1f"), alt.Tooltip("weeks:Q", title="Số tuần")])
    txt = alt.Chart(d).mark_text(fontSize=9, color=FG).encode(x=x, y=y, text="flag_txt:N")
    return alt.layer(rect, txt).properties(height=13 * d["abbr"].nunique())


def completeness_chart(d: pd.DataFrame) -> alt.LayerChart:
    d = d.copy()
    d["wk"] = d["week"].dt.strftime("%d/%m")
    x = alt.X("wk:O", title="Tuần kết thúc", sort=list(dict.fromkeys(d.sort_values("week")["wk"])),
              axis=alt.Axis(labelAngle=0))
    y = alt.Y("source:N", title=None, axis=alt.Axis(labelLimit=220))
    fill = seq_fill("n_states", "Số bang có số liệu", (0, 51), fmt=".0f")
    d = fill.text_cols(d)
    rect = alt.Chart(d).mark_rect(stroke=GAP, strokeWidth=1).encode(
        x=x, y=y, color=fill.channel(),
        tooltip=[alt.Tooltip("source:N", title="Nguồn"), alt.Tooltip("week:T", title="Tuần", format="%d/%m/%Y"),
                 alt.Tooltip("n_states:Q", title="Số bang")])
    txt = alt.Chart(d).transform_calculate(txt=PICK_TEXT).mark_text(fontSize=11).encode(
        x=x, y=y, text="n_states:Q", color=alt.Color("txt:N", scale=None))
    # mau chu (scale=None) va thang mau o phai tach rieng, neu khong Vega-Lite gop hai thang va loi khi bien dich
    return alt.layer(rect, txt).resolve_scale(color="independent").properties(height=34 * d["source"].nunique())


def phase_bar(counts: pd.DataFrame) -> alt.LayerChart:
    """So bang o moi giai doan mua (cot tu 0, mau sequential 4 bac kem nhan chu)."""
    y = alt.Y("phase_lbl:N", sort=[S.PHASE[p]["label"] for p in S.PHASE_ORDER] + [S.NO_DATA["label"]], title=None)
    xmax = float(counts["n"].max()) * 1.15 + 1
    col = phase_fill().channel(legend=False)
    bars = alt.Chart(counts).mark_bar(height=20, stroke="#888", strokeWidth=0.5).encode(
        x=alt.X("n:Q", title="Số bang", scale=alt.Scale(domain=[0, xmax], nice=False)), y=y, color=col,
        tooltip=[alt.Tooltip("phase_lbl:N", title="Giai đoạn"), alt.Tooltip("n:Q", title="Số bang")])
    txt = alt.Chart(counts).mark_text(align="left", dx=4, fontSize=12).encode(x="n:Q", y=y, text="n:Q")
    return alt.layer(bars, txt).properties(height=34 * len(counts) + 10)
