"""Trang 1 - Tinh hinh hien tai: tuan nay the nao, mua cum dang o giai doan nao?

The KPI (ty le /100k, % so tuan truoc, so cung ky mua truoc), giai doan mua, den canh bao (mau + bieu tuong + chu),
tile map 51 bang theo muc canh bao; dien bien mua nay so voi mua truoc.
"""
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from fluwatch.dashboard import charts as C
from fluwatch.dashboard import metrics as M
from fluwatch.dashboard import style as S
from fluwatch.dashboard import ui

c = ui.ctx()
b = c.b
ui.header("Tình hình hiện tại", "Tuần này thế nào, mùa cúm đang ở giai đoạn nào?", c)

r = c.series()
k_rate, k_ili, k_ed = (M.kpi(r, col) for col in ("rate_flu", "ili_pct", "ed_pct_flu"))
week = k_rate.week or b.last_week
cur = str(r.loc[r["week"] == week, "season"].iloc[0]) if (r["week"] == week).any() else b.current_season
prev = M.prev_season(cur)
lv = M.current_levels(b.fw, week)
lv_sc = lv[lv["state"].isin(c.states)]
pop = b.dim_state.set_index("state")["population"].astype(float)
phase_wk, ph = M.latest_phase(b.phase, c.states)
fc = M.live_forecast(b.forecast)
fc1 = fc[fc["horizon"] == 1] if len(fc) else fc


def pop_median_alert(alerts: pd.Series) -> str | None:
    """Muc canh bao 'trung vi theo dan so' cua nhieu bang (vung khong co nguong CDC chinh thuc)."""
    a = alerts.dropna()
    if a.empty:
        return None
    order = {k: i for i, k in enumerate(S.ALERT_ORDER)}
    d = pd.DataFrame({"o": a.map(order), "w": pop.reindex(a.index).to_numpy()}).sort_values("o")
    cum = d["w"].cumsum() / d["w"].sum()
    return S.ALERT_ORDER[int(d.loc[cum >= 0.5, "o"].iloc[0])]


# ---- muc hien tai cua pham vi
if c.scope.kind == "state":
    alert_now = S.alert_of_level(lv_sc["cdc_level"].iloc[0]) if len(lv_sc) else None
    now_cap = f"Mức CDC: {S.CDC_LEVEL_LABEL.get(int(lv_sc['cdc_level'].iloc[0]), '–')}" if len(lv_sc) and pd.notna(
        lv_sc["cdc_level"].iloc[0]) else "chưa có số NHSN"
elif c.scope.kind == "us":
    lvl_us = r.loc[r["week"] == week, "cdc_level"]
    alert_now = S.alert_of_level(lvl_us.iloc[0]) if len(lvl_us) else None
    now_cap = "tính từ tổng 51 bang và ngưỡng toàn quốc của CDC"
else:
    alert_now = pop_median_alert(lv_sc.set_index("state")["alert"])
    now_cap = "trung vị theo dân số các bang trong vùng (CDC không có ngưỡng cấp vùng)"
n = len(c.states)
cnt = lv_sc["alert"].value_counts()
n_cao, n_tb, n_thap = (int(cnt.get(k, 0)) for k in ("cao", "trung_binh", "thap"))
n_started = int(ph.isin(["dang_len", "dinh", "dang_giam"]).sum()) if len(ph) else 0

# ---- cau ket luan dau trang
if c.scope.kind == "state":
    phase_txt = S.PHASE.get(ph.iloc[0], {}).get("label", "chưa xác định") if len(ph) else "chưa xác định"
    head = (f"{c.scope.short(b.dim_state)}: mùa cúm {phase_txt.lower()}, mức {S.ALERT.get(alert_now, S.NO_DATA)['label'].lower()}; "
            f"nhập viện {S.num(k_rate.value, 1)}/100.000 dân, {S.trend_word(k_rate.wow)} so với tuần trước")
else:
    head = (f"{n_started}/{n} bang đã vào mùa cúm; {n_cao} bang ở mức Cao, {n_tb} bang mức Trung bình; nhập viện "
            f"{S.trend_word(k_rate.wow)} so với tuần trước")
st.subheader(head)
st.caption(f"Tuần kết thúc {S.date(week)} (tuần {int(r.loc[r['week'] == week, 'season_week'].iloc[0])} của mùa {cur}). "
           "Số liệu 4 tuần gần nhất là **sơ bộ**: CDC còn sửa khi bệnh viện báo cáo bổ sung.")

# ---- the KPI
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric(f"Nhập viện · {S.date_short(k_rate.week)}", f"{S.num(k_rate.value, 2)}/100k",
          S.delta(k_rate.wow, 0, "%", " tuần trước"), delta_color="inverse", border=True,
          help="NHSN: số ca nhập viện vì cúm mới trong tuần trên 100.000 dân, so với tuần trước. "
               "Nhiều bang: tổng ca / tổng dân số.")
ratio_ly = k_rate.value / k_rate.last_season if k_rate.last_season and pd.notna(k_rate.last_season) else np.nan
k2.metric(f"So với cùng kỳ {prev}", f"×{S.num(ratio_ly, 1)}" if pd.notna(ratio_ly) else "–",
          f"cùng kỳ: {S.num(k_rate.last_season, 2)}" if pd.notna(k_rate.last_season) else None, delta_color="off",
          border=True, help="Tỷ lệ nhập viện tuần này chia cho cùng tuần trong mùa (season_week) của mùa trước.")
k3.metric(f"ILI · {S.date_short(k_ili.week)}", f"{S.num(k_ili.value, 2)}%",
          S.delta(k_ili.diff, 2, " điểm %"), delta_color="inverse", border=True,
          help="ILINet: % lượt khám ngoại trú có sốt kèm ho hoặc đau họng, thay đổi so với tuần trước (điểm %). "
               "ILINet công bố chậm hơn NHSN 1 tuần.")
k4.metric(f"Cấp cứu · {S.date_short(k_ed.week)}", f"{S.num(k_ed.value, 2)}%",
          S.delta(k_ed.diff, 2, " điểm %"), delta_color="inverse", border=True,
          help="NSSP: % lượt khám cấp cứu được chẩn đoán cúm, thay đổi so với tuần trước (điểm %).")
if c.scope.kind == "state":
    k5.metric("Giai đoạn mùa", S.PHASE.get(ph.iloc[0], {}).get("label", "–") if len(ph) else "–", border=True,
              help="Chưa bắt đầu / Đang lên / Đỉnh / Đang giảm. Khởi phát: 3 tuần liên tiếp ILI ≥ mức nền, "
                   "kèm xét nghiệm dương tính cúm ≥ 2%.")
else:
    k5.metric("Bang mức Cao", f"{n_cao}/{n}", border=True,
              help="Số bang ở mức Cao hoặc Rất cao của CDC (tỷ lệ nhập viện so với ngưỡng riêng từng bang).")

left, right = st.columns([1.35, 1])

# ---- tile map muc canh bao
with left:
    pre_txt = " (sơ bộ)" if bool(S.as_bool(lv["is_preliminary"]).any()) else ""
    ui.conclusion(f"Tuần {S.date_short(week)}{pre_txt}: {int((lv['alert'] == 'cao').sum())} bang mức Cao, "
                  f"{int((lv['alert'] == 'trung_binh').sum())} bang Trung bình, {int((lv['alert'] == 'thap').sum())} bang Thấp",
                  "Mức theo tỷ lệ nhập viện vì cúm so với ngưỡng riêng từng bang của CDC (Thấp = rất thấp/thấp, "
                  "Cao = cao/rất cao). Viền nét đứt: số liệu sơ bộ; ô mờ: ngoài phạm vi đang chọn.")
    d = lv.copy()
    d["alert_lbl"] = d["alert"].map(lambda a: S.alert_badge(a))
    d["sub"] = d["alert"].map(lambda a: S.alert_badge(a, short=True))
    d["prelim"] = d["is_preliminary"]
    d["name"] = d["state"].map(c.names)
    d["level_lbl"] = d["cdc_level"].map(lambda v: S.CDC_LEVEL_LABEL.get(int(v), "–") if pd.notna(v) else "–")
    t = C.tile_frame(d, in_scope=c.states)
    t["alert_lbl"] = t["alert_lbl"].fillna(S.alert_badge(None))
    t["sub"] = t["sub"].fillna("–")
    tip = [alt.Tooltip("name:N", title="Bang"), alt.Tooltip("alert_lbl:N", title="Mức cảnh báo"),
           alt.Tooltip("level_lbl:N", title="Mức CDC"), alt.Tooltip("rate_flu:Q", title="Nhập viện /100k", format=".2f"),
           alt.Tooltip("wow_pct:Q", title="% so với tuần trước", format="+.0f")]
    ui.show(C.tile_map(t, C.alert_fill(), tip, sub="sub"), stretch=False)

# ---- den canh bao, giai doan mua
with right:
    ui.light(alert_now, f"Mức hiện tại · {c.scope.short(b.dim_state)} · tuần {S.date_short(week)}", now_cap)
    if len(fc1):
        f_sc = fc1[fc1["state"].isin(c.states)].set_index("state")
        tw = S.date_short(fc1["target_week"].iloc[0])
        if c.scope.kind == "state" and len(f_sc):
            row = f_sc.iloc[0]
            ui.light(row["alert_level"], f"Dự báo tuần {tw}",
                     f"xác suất vượt mức Cao {S.num(row['prob_exceed'] * 100, 0)}%")
        elif len(f_sc):
            exp_n = f_sc["prob_exceed"].sum()
            ui.light(pop_median_alert(f_sc["alert_level"]), f"Dự báo tuần {tw}",
                     f"{int((f_sc['alert_level'] == 'cao').sum())}/{len(f_sc)} bang dự báo mức Cao; "
                     f"kỳ vọng khoảng {S.num(exp_n, 0)} bang vượt ngưỡng")
    if c.scope.kind == "state":
        lbl = S.PHASE.get(ph.iloc[0], {}).get("label", "–") if len(ph) else "–"
        ui.conclusion(f"Giai đoạn mùa: {lbl}")
        m = b.milestones
        if m is not None:
            row = m[(m["state"] == c.scope.state) & (m["season"] == b.current_season)]
            if len(row) and pd.notna(row["onset_week"].iloc[0]):
                st.markdown(f"Khởi phát tuần **{int(row['onset_week'].iloc[0])}** của mùa "
                            f"(tuần kết thúc {S.date(row['onset_date'].iloc[0])}), nguồn {row['source'].iloc[0].upper()}.")
            elif len(row):
                st.markdown(f"Chưa khởi phát: tín hiệu chưa vượt mức nền ({S.num(row['baseline'].iloc[0], 2)}) "
                            "3 tuần liên tiếp kèm xét nghiệm dương tính ≥ 2%.")
    elif len(ph):
        cnts = ph.map(lambda p: S.PHASE.get(p, S.NO_DATA)["label"]).value_counts().rename_axis("phase_lbl")
        cnts = cnts.reset_index(name="n")
        ui.conclusion(f"Giai đoạn mùa: {n_started}/{n} bang đã khởi phát")
        ui.show(C.phase_bar(cnts))

# ---- dien bien mua nay so voi mua truoc
st.divider()
cur_s = r[r["season"] == cur]
nr = M.weeks_rising(cur_s)
ratio = ratio_ly
if nr >= 2:
    trend = f"Nhập viện vì cúm tăng {nr} tuần liên tiếp"
elif pd.notna(k_rate.wow) and k_rate.wow < -2:
    trend = "Nhập viện vì cúm đã giảm so với tuần trước"
else:
    trend = "Nhập viện vì cúm gần như đi ngang"
if pd.notna(ratio) and ratio >= 1.25:
    comp = f"cao gấp {S.num(ratio, 1)} lần cùng kỳ mùa {prev}"
elif pd.notna(ratio) and ratio <= 0.8:
    comp = f"thấp hơn cùng kỳ mùa {prev} ({S.pct(k_rate.yoy)})"
elif pd.notna(ratio):
    comp = f"tương đương cùng kỳ mùa {prev}"
else:
    comp = "chưa có số cùng kỳ mùa trước"
ui.conclusion(f"{trend}; tuần này {comp}",
              "Số ca nhập viện vì cúm mới trong tuần trên 100.000 dân, theo tuần trong mùa (tuần 1 = đầu tháng 10). "
              "Vạch đứt đỏ cam: ngưỡng mức Cao của CDC.")
curves = r[r["season"].isin([prev, cur])].dropna(subset=["rate_flu"])
thr = b.high_threshold(c.jurisdiction) if c.jurisdiction else None
ui.show(C.trend_lines(curves, "rate_flu", "Nhập viện vì cúm / 100.000 dân", palette={prev: "#9A9A9A", cur: S.OKABE["blue"]},
                      threshold=thr, nd=2))
ui.source_note("nhập viện NHSN, ILI ILINet, cấp cứu NSSP, xét nghiệm FluView (CDC, qua Delphi Epidata); ngưỡng mức "
               "nhập viện của CDC. Giai đoạn mùa và dự báo tính từ các nguồn trên.")
