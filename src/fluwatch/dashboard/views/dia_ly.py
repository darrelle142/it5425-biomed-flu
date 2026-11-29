"""Trang 3 - Dia ly (RQ3): bang nao len truoc, bang nao giong nhau, cum lan di dau?

Tile map co thanh truot tuan va nut phat (thang mau co dinh giua cac tuan: chong change blindness); ban do tuan
khoi phat; cum bang (TV3); heatmap bang x tuan sap theo tuan khoi phat / cum / vi do; 10 bang tang nhanh nhat.
"""
import time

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
ui.header("Địa lý", "Bang nào lên dịch trước, nhanh nhất; bang nào giống nhau; cúm lan từ đâu sang đâu?", "RQ3", c)
season = c.season
names = c.names
fw_s = b.fw[b.fw["season"] == season]
weeks = sorted(fw_s["week"].unique())
if not weeks:
    st.info(f"Mùa {season} chưa có số liệu.")
    st.stop()
has_nhsn = fw_s["rate_flu"].notna().mean() > 0.5

# ---- du lieu theo tuan cua mua dang xem (tinh mot lan, dung cho thanh truot va nut phat)
ratio = M.heat_values(b.fw, b.milestones, season, "ratio")[["state", "week", "value"]].rename(columns={"value": "ratio"})
ph = b.phase[b.phase["season"] == season][["state", "week", "season_phase"]] if b.phase is not None else None
frame_all = fw_s[["state", "week", "season_week", "rate_flu", "cdc_level", "is_preliminary", "wow_pct"]].merge(
    ratio, on=["state", "week"], how="left")
if ph is not None:
    frame_all = frame_all.merge(ph, on=["state", "week"], how="left")
else:
    frame_all["season_phase"] = None
frame_all = M.plain(frame_all)
frame_all["alert"] = frame_all["cdc_level"].map(S.alert_of_level)
rate_max = float(max(5.0, np.nanquantile(frame_all["rate_flu"], 0.98))) if has_nhsn else 10.0

TM = {"alert": "Mức cảnh báo (CDC)", "rate": "Nhập viện /100.000", "ratio": "ILI so với mức nền", "phase": "Giai đoạn mùa"}
opts = list(TM) if has_nhsn else ["ratio", "phase"]
c1, c2 = st.columns([1.5, 2])
with c1:
    if st.session_state.get("dl_metric") not in opts:
        st.session_state["dl_metric"] = opts[0]
    metric = st.segmented_control("Tô màu theo", opts, format_func=TM.get, key="dl_metric") or opts[0]
with c2:
    if season == b.current_season:
        w_default = weeks[-1]
    else:      # mua da xong: mac dinh tuan dinh toan quoc
        nat = M.rollup(b.fw, b.dim_state, sorted(b.dim_state["state"]))
        nat = nat[nat["season"] == season]
        col = "rate_flu" if has_nhsn else "ili_pct"
        w_default = nat.loc[nat[col].idxmax(), "week"] if nat[col].notna().any() else weeks[-1]
    key = f"dl_week_{season}"
    if st.session_state.get(key) not in weeks:
        st.session_state[key] = pd.Timestamp(w_default)
    wk = st.select_slider("Tuần (kéo để xem cúm lan theo thời gian)", options=[pd.Timestamp(w) for w in weeks],
                          format_func=S.date, key=key)


def tile_for(w, metric):
    """Tile map mot tuan; mien mau co dinh ca mua de nguoi xem so sanh duoc giua cac tuan."""
    d = frame_all[frame_all["week"] == w].copy()
    d["name"] = d["state"].map(names)
    d["prelim"] = d["is_preliminary"]
    if metric == "alert":
        d["alert_lbl"] = d["alert"].map(lambda a: S.alert_badge(a))
        d["sub"] = d["alert"].map(lambda a: S.alert_badge(a, short=True))
        d["dark"] = d["alert"].isin(["cao", "trung_binh"])
        color = C.alert_color()
    elif metric == "rate":
        d["sub"] = d["rate_flu"].map(lambda v: S.num(v, 1))
        d["dark"] = d["rate_flu"] > rate_max * 0.55
        color = C.seq_color("rate_flu", "Nhập viện / 100.000", [0, round(rate_max)], fmt=".0f")
    elif metric == "ratio":
        d["sub"] = d["ratio"].map(lambda v: S.num(v, 1) + "×" if pd.notna(v) else "–")
        d["dark"] = d["ratio"] > 1.9
        color = C.seq_color("ratio", "ILI / mức nền (lần)", [0.5, 3])
    else:
        d["phase_lbl"] = d["season_phase"].map(lambda p: S.PHASE.get(p, S.NO_DATA)["label"])
        d["sub"] = ""
        d["dark"] = d["season_phase"].isin(["dang_len", "dinh"])
        color = C.phase_color()
    t = C.tile_frame(d, in_scope=c.states)
    if metric == "alert":
        t["alert_lbl"] = t["alert_lbl"].fillna(S.alert_badge(None))
    if metric == "phase":
        t["phase_lbl"] = t["phase_lbl"].fillna(S.NO_DATA["label"])
    t["sub"] = t["sub"].fillna("–")
    tip = [alt.Tooltip("name:N", title="Bang"), alt.Tooltip("rate_flu:Q", title="Nhập viện /100k", format=".2f"),
           alt.Tooltip("ratio:Q", title="ILI / mức nền", format=".2f"), alt.Tooltip("wow_pct:Q", title="% so tuần trước",
                                                                                   format="+.0f")]
    return d, C.tile_map(t, color, tip, sub="sub", text_dark="dark")


def tile_sentence(d, w, metric):
    pre = " (sơ bộ)" if S.as_bool(d["is_preliminary"]).any() else ""
    if metric == "alert":
        return (f"Tuần {S.date(w)}{pre}: {int((d['alert'] == 'cao').sum())} bang mức Cao, "
                f"{int((d['alert'] == 'trung_binh').sum())} bang mức Trung bình")
    if metric == "rate":
        top = d.dropna(subset=["rate_flu"]).nlargest(3, "rate_flu")
        lst = ", ".join(f"{s.upper()} {S.num(v, 1)}" for s, v in zip(top["state"], top["rate_flu"]))
        return f"Tuần {S.date(w)}{pre}: nhập viện cao nhất ở {lst} /100.000"
    if metric == "ratio":
        return (f"Tuần {S.date(w)}{pre}: {int((d['ratio'] >= 1).sum())}/{int(d['ratio'].notna().sum())} bang có "
                "ILI vượt mức nền")
    n_on = int(d["season_phase"].isin(["dang_len", "dinh", "dang_giam"]).sum())
    return f"Tuần {S.date(w)}{pre}: {n_on} bang đã khởi phát"


left, right = st.columns([1.3, 1])
with left:
    d_wk, ch = tile_for(wk, metric)
    head = st.empty()
    holder = st.empty()
    head.markdown(f"<div class='fw-concl'>{tile_sentence(d_wk, wk, metric)}</div>", unsafe_allow_html=True)
    holder.altair_chart(C.finish(ch, False), use_container_width=False)
    if st.button("▶ Phát từ đầu mùa đến tuần đang chọn", help="Chuyển động qua từng tuần, thang màu giữ nguyên"):
        for w in [x for x in weeks if x <= wk]:
            dd, chw = tile_for(w, metric)
            head.markdown(f"<div class='fw-concl'>{tile_sentence(dd, w, metric)}</div>", unsafe_allow_html=True)
            holder.altair_chart(C.finish(chw, False), use_container_width=False)
            time.sleep(0.35)
    st.caption("Thang màu cố định cho cả mùa để thấy được thay đổi giữa các tuần. Viền nét đứt: số liệu sơ bộ.")

# ---- 10 bang tang nhanh nhat o tuan dang chon
with right:
    pool = c.states if c.scope.kind == "region" else sorted(b.dim_state["state"])
    top = M.top_rising(b.fw, pd.Timestamp(wk), pool)
    if len(top):
        r0 = top.iloc[0]
        ui.conclusion(f"{names[r0['state']]} tăng nhanh nhất tuần {S.date_short(wk)}: nhập viện "
                      f"{S.pct(r0['wow_pct'])} so với tuần trước",
                      "Chỉ xét bang có nhập viện tuần trước ≥ 1/100.000 (mẫu số nhỏ làm % rất lớn). "
                      + ("Trong vùng đang chọn." if c.scope.kind == "region" else "Toàn quốc."))
        ui.show(C.rising_bars(top, names, highlight=c.scope.state))
    else:
        ui.conclusion(f"Tuần {S.date_short(wk)}: không bang nào đủ điều kiện xếp hạng tăng nhanh",
                      "Cần số nhập viện NHSN tuần trước ≥ 1/100.000.")

st.divider()
a, bcol = st.columns(2)

# ---- ban do tuan khoi phat cua mua
with a:
    m = b.milestones
    if ui.need(m, "season_milestones.parquet (TV3)"):
        ms = m[m["season"] == season][["state", "onset_week", "onset_date", "source"]].copy()
        lat = b.dim_state.set_index("state")["lat"]
        rho = M.spearman(ms["state"].map(lat), ms["onset_week"])
        spread = (b.insights or {}).get("spread_direction", {})
        if pd.notna(rho) and rho >= 0.3:
            txt = f"Mùa {season}: bang phía Nam khởi phát trước, phía Bắc sau (ρ vĩ độ – tuần khởi phát = {S.num(rho, 2)})"
        elif pd.notna(rho) and rho > 0.1:
            txt = f"Mùa {season}: xu hướng nhẹ phía Nam khởi phát trước phía Bắc (ρ vĩ độ – tuần khởi phát = {S.num(rho, 2)})"
        elif pd.notna(rho) and rho < -0.1:
            txt = f"Mùa {season}: khác thường, bang phía Bắc khởi phát trước (ρ = {S.num(rho, 2)})"
        else:
            txt = f"Mùa {season}: chưa thấy hướng lan Nam → Bắc rõ ràng (ρ = {S.num(rho, 2)})"
        note = "Số trong ô: tuần khởi phát trong mùa; màu đậm = khởi phát sớm; ô xám: chưa khởi phát hoặc thiếu số."
        if spread:
            note += (f" Qua {spread.get('n_seasons')} mùa (TV3): ρ = {S.num(spread.get('rho_lat'), 2)} "
                     f"({S.pval(spread.get('p_lat'))}), ρ > 0 ở {spread.get('seasons_rho_lat_positive')}/"
                     f"{spread.get('n_seasons')} mùa; theo kinh độ không rõ ({S.pval(spread.get('p_lon'))}).")
        ui.conclusion(txt, note)
        ms["name"] = ms["state"].map(names)
        ms["sub"] = ms["onset_week"].map(lambda v: f"t{int(v)}" if pd.notna(v) else "–")
        ms["dark"] = ms["onset_week"] <= 8
        t = C.tile_frame(ms, in_scope=c.states)
        t["sub"] = t["sub"].fillna("–")
        tip = [alt.Tooltip("name:N", title="Bang"), alt.Tooltip("onset_week:Q", title="Tuần khởi phát"),
               alt.Tooltip("onset_date:T", title="Ngày", format="%d/%m/%Y"), alt.Tooltip("source:N", title="Nguồn")]
        ui.show(C.tile_map(t, C.seq_color("onset_week", "Tuần khởi phát", [1, 20], reverse=True, fmt=".0f"), tip,
                           sub="sub", size=40, text_dark="dark"), stretch=False)

# ---- cum bang (TV3)
with bcol:
    cl = b.cluster
    if ui.need(cl, "state_cluster.parquet (TV3)"):
        cl = cl.copy()
        ins = (b.insights or {}).get("cluster", {})
        geo = ins.get("geography", {})
        pk = M.cluster_peaks(b.milestones, cl, b.current_season)   # trung vi tuan dinh ILI cac mua da xong
        n1 = int((cl["cluster_id"] == 1).sum())
        if 1 in pk.index and 2 in pk.index:
            txt = (f"Phân cụm theo hình dạng đường cong: cụm Đông Nam ({n1} bang) lên đỉnh sớm hơn "
                   f"{S.num(pk[2] - pk[1], 0)} tuần (tuần {S.num(pk[1], 0)} so với {S.num(pk[2], 0)})")
        else:
            txt = "Phân cụm các bang theo hình dạng đường cong mùa cúm (TV3)"
        note = ("Phân cụm Ward trên ILI chuẩn hóa từng bang-mùa, không dùng tọa độ. Tuần đỉnh: trung vị tuần đỉnh ILI "
                "các mùa đã xong của các bang trong cụm.")
        if geo:
            note += (f" Vậy mà {S.num(geo.get('same_cluster_share', 0) * 100, 0)}% bang cùng cụm với 3 láng giềng gần "
                     f"nhất (ngẫu nhiên {S.num(geo.get('null_share', 0) * 100, 0)}%, {S.pval(geo.get('p_value'))}).")
        if ins.get("excluded_states"):
            note += f" Không xếp cụm: {', '.join(s.upper() for s in ins['excluded_states'])} (thiếu mùa ILINet)."
        ui.conclusion(txt, note)
        cl["name"] = cl["state"].map(names)
        cl["cl_lbl"] = cl["cluster_id"].map(lambda k: S.CLUSTER.get(int(k), {"label": f"Cụm {k}"})["label"])
        cl["sub"] = "c" + cl["cluster_id"].astype(int).astype(str)
        cl["dark"] = True
        t = C.tile_frame(cl, in_scope=c.states)
        t["cl_lbl"] = t["cl_lbl"].fillna(S.NO_DATA["label"])
        t["sub"] = t["sub"].fillna("–")
        dom = [S.CLUSTER[k]["label"] for k in S.CLUSTER] + [S.NO_DATA["label"]]
        rng = [S.CLUSTER[k]["color"] for k in S.CLUSTER] + [S.NO_DATA["color"]]
        color = alt.Color("cl_lbl:N", scale=alt.Scale(domain=dom, range=rng), legend=alt.Legend(title="Cụm"))
        tip = [alt.Tooltip("name:N", title="Bang"), alt.Tooltip("cl_lbl:N", title="Cụm")]
        ui.show(C.tile_map(t, color, tip, sub="sub", size=40, text_dark="dark"), stretch=False)

# ---- heatmap bang x tuan
st.divider()
h1, h2 = st.columns([1.2, 1])
with h1:
    SORT = {"onset": "Tuần khởi phát", "cluster": "Cụm (TV3)", "lat": "Vĩ độ (Nam → Bắc)", "hhs": "Vùng HHS"}
    how = st.segmented_control("Sắp xếp bang theo", list(SORT), default="onset", format_func=SORT.get, key="dl_sort") or "onset"
with h2:
    HM = {"ratio": "ILI so với mức nền", "rate": "Nhập viện /100.000"}
    hm_opts = list(HM) if has_nhsn else ["ratio"]
    hm = st.segmented_control("Giá trị", hm_opts, default="ratio", format_func=HM.get, key="dl_hm") or "ratio"
hv = M.heat_values(b.fw, b.milestones, season, hm)
if len(hv):
    order = M.state_order(b.dim_state, b.milestones, b.cluster, season, how)
    ons = b.milestones[(b.milestones["season"] == season)].dropna(subset=["onset_week"])[["state", "onset_week"]] \
        if b.milestones is not None else None
    if ons is not None and len(ons):
        first = ons.nsmallest(3, "onset_week")
        last = ons.nlargest(3, "onset_week")
        txt = (f"Mùa {season}: {', '.join(s.upper() for s in first['state'])} vào mùa sớm nhất (tuần "
               f"{int(first['onset_week'].min())}), {', '.join(s.upper() for s in last['state'])} muộn nhất "
               f"(tuần {int(last['onset_week'].max())})")
    else:
        txt = f"Mùa {season}: diễn biến từng bang theo tuần"
    ui.conclusion(txt, "Mỗi hàng một bang, mỗi cột một tuần; chấm đen = tuần khởi phát (TV3). Sắp theo tuần khởi phát "
                       "để thấy hướng lan; theo cụm để thấy nhóm bang giống nhau (Gestalt: gần nhau thì cùng nhóm).")
    ui.show(C.heatmap(hv, order, hm, onset=ons))
ui.source_note("NHSN, ILINet, NSSP qua Delphi; mốc mùa, giai đoạn mùa, cụm: TV3 (season_milestones, season_phase, "
               "state_cluster).")
