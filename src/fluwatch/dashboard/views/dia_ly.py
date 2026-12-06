"""Trang 3 - Dia ly: bang nao len truoc, bang nao giong nhau, cum lan di dau?

Tile map chuyen tuan bang nut lui / tien 1 tuan (thang mau co dinh giua cac tuan: chong change blindness); ban do
tuan khoi phat; cum bang; heatmap bang x tuan sap theo tuan khoi phat / cum / vi do; 10 bang tang nhanh nhat.
"""
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from fluwatch.dashboard import charts as C
from fluwatch.dashboard import metrics as M
from fluwatch.dashboard import style as S
from fluwatch.dashboard import ui



def onset_list(d: pd.DataFrame, n: int = 3, latest: bool = False) -> str:
    """'LA (tuần 4), NJ (tuần 5), AZ, FL (tuần 6)': n bang khởi phát sớm (muộn) nhất, giữ cả các bang đồng hạng."""
    d = (d.nlargest if latest else d.nsmallest)(n, "onset_week", keep="all")
    parts = []
    for w, g in d.groupby("onset_week", sort=False):
        st_ = sorted(s.upper() for s in g["state"])
        more = f" và {len(st_) - 4} bang khác" if len(st_) > 4 else ""
        parts.append(f"{', '.join(st_[:4])}{more} (tuần {int(w)})")
    return ", ".join(parts)


c = ui.ctx()
b = c.b
ui.header("Địa lý", "Bang nào lên dịch trước, nhanh nhất; bang nào giống nhau; cúm lan từ đâu sang đâu?", c)
season = c.season
names = c.names
fw_s = b.fw[b.fw["season"] == season]
weeks = sorted(fw_s["week"].unique())
if not weeks:
    st.info(f"Mùa {season} chưa có số liệu.")
    st.stop()
has_nhsn = fw_s["rate_flu"].notna().mean() > 0.5

# ---- du lieu theo tuan cua mua dang xem (tinh mot lan, dung cho cac nut chuyen tuan)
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

TM = {"alert": "Mức cảnh báo", "rate": "Nhập viện /100k", "ratio": "ILI / mức nền", "phase": "Giai đoạn mùa"}
TM_NOTE = {
    "alert": "Mức theo tỷ lệ nhập viện vì cúm so với ngưỡng riêng từng bang của CDC.",
    "rate": "Số trong ô: ca nhập viện vì cúm mới trong tuần trên 100.000 dân.",
    "ratio": "Số trong ô: ILI của tuần chia mức nền của bang (≥ 1×: trên mức nền; bang thiếu ILINet dùng cấp cứu NSSP).",
    "phase": "Khởi phát: 3 tuần liên tiếp ILI ≥ mức nền, kèm xét nghiệm dương tính cúm ≥ 2%.",
}
opts = list(TM) if has_nhsn else ["ratio", "phase"]
c1, c2, _ = st.columns([1.8, 1.25, 0.4], vertical_alignment="bottom")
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
    wlist = [pd.Timestamp(w) for w in weeks]
    key = f"dl_week_{season}"
    if st.session_state.get(key) not in wlist:
        st.session_state[key] = pd.Timestamp(w_default)

    def step(k: int):
        """Nut lui / tien: doi tuan dang xem k tuan, dung o tuan dau / cuoi co so lieu cua mua."""
        i = wlist.index(st.session_state[key]) + k
        st.session_state[key] = wlist[min(max(i, 0), len(wlist) - 1)]

    wk = st.session_state[key]
    i_wk = wlist.index(wk)
    bp, bw, bn = st.columns([1, 3.4, 1], gap="small", vertical_alignment="center")
    bp.button("", icon=":material/chevron_left:", key="dl_prev", on_click=step, args=(-1,), disabled=i_wk == 0,
              use_container_width=True, help="Lùi 1 tuần")
    bw.markdown(f"<div class='fw-week' title='Tuần thứ {i_wk + 1} trong {len(wlist)} tuần có số liệu của mùa'>"
                f"Tuần <b>{S.date(wk)}</b><span class='n'>{i_wk + 1}/{len(wlist)}</span></div>",
                unsafe_allow_html=True)
    bn.button("", icon=":material/chevron_right:", key="dl_next", on_click=step, args=(1,),
              disabled=i_wk == len(wlist) - 1, use_container_width=True, help="Tiến 1 tuần")


def tile_for(w, metric):
    """Tile map mot tuan; mien mau co dinh ca mua de nguoi xem so sanh duoc giua cac tuan."""
    d = frame_all[frame_all["week"] == w].copy()
    d["name"] = d["state"].map(names)
    d["prelim"] = d["is_preliminary"]
    if metric == "alert":
        d["alert_lbl"] = d["alert"].map(lambda a: S.alert_badge(a))
        d["sub"] = d["alert"].map(lambda a: S.alert_badge(a, short=True))
        fill = C.alert_fill()
    elif metric == "rate":
        d["sub"] = d["rate_flu"].map(lambda v: S.num(v, 1))
        fill = C.seq_fill("rate_flu", "Nhập viện / 100.000", [0, round(rate_max)], fmt=".0f")
    elif metric == "ratio":
        d["sub"] = d["ratio"].map(lambda v: S.num(v, 1) + "×" if pd.notna(v) else "–")
        fill = C.seq_fill("ratio", "ILI / mức nền (lần)", [0.5, 3])
    else:
        d["phase_lbl"] = d["season_phase"].map(lambda p: S.PHASE.get(p, S.NO_DATA)["label"])
        d["sub"] = ""
        fill = C.phase_fill()
    t = C.tile_frame(d, in_scope=c.states)
    if metric == "alert":
        t["alert_lbl"] = t["alert_lbl"].fillna(S.alert_badge(None))
    if metric == "phase":
        t["phase_lbl"] = t["phase_lbl"].fillna(S.NO_DATA["label"])
    t["sub"] = t["sub"].fillna("–")
    tip = [alt.Tooltip("name:N", title="Bang"), alt.Tooltip("rate_flu:Q", title="Nhập viện /100k", format=".2f"),
           alt.Tooltip("ratio:Q", title="ILI / mức nền", format=".2f"), alt.Tooltip("wow_pct:Q", title="% so tuần trước",
                                                                                   format="+.0f")]
    return d, C.tile_map(t, fill, tip, sub="sub")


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
    st.markdown(f"<div class='fw-concl'>{tile_sentence(d_wk, wk, metric)}</div>", unsafe_allow_html=True)
    st.altair_chart(C.finish(ch, False), use_container_width=False)
    st.caption(TM_NOTE[metric] + " Viền nét đứt: số liệu sơ bộ. Thang màu giữ nguyên cả mùa.")

# ---- 10 bang tang nhanh nhat o tuan dang chon
with right:
    pool = c.states if c.scope.kind == "region" else sorted(b.dim_state["state"])
    top = M.top_rising(b.fw, pd.Timestamp(wk), pool)
    if len(top):
        r0 = top.iloc[0]
        ui.conclusion(f"{names[r0['state']]} tăng nhanh nhất tuần {S.date_short(wk)}: nhập viện "
                      f"{S.pct(r0['wow_pct'])} so với tuần trước",
                      "% thay đổi số ca nhập viện vì cúm /100.000 dân so với tuần trước. Chỉ xét bang có nhập viện tuần "
                      "trước ≥ 1/100.000 (mẫu số nhỏ làm % rất lớn). "
                      + ("Trong vùng đang chọn." if c.scope.kind == "region" else "Toàn quốc."))
        ui.show(C.rising_bars(top, names, highlight=c.scope.state))
    else:
        ui.conclusion(f"Tuần {S.date_short(wk)}: không bang nào đủ điều kiện xếp hạng tăng nhanh",
                      "Cần số nhập viện vì cúm tuần trước ≥ 1/100.000 dân.")

st.divider()
a, bcol = st.columns(2)

# ---- ban do tuan khoi phat cua mua
with a:
    m = b.milestones
    if ui.need(m, "mốc mùa"):
        ms = m[m["season"] == season][["state", "onset_week", "onset_date", "source"]].copy()
        ds_ = b.dim_state.set_index("state")
        # nhu huong lan cua TV3 (Chuong 3): chi 48 bang luc dia + DC, AK va HI nam ngoai truc Nam - Bac cua luc dia
        lc = ms[ms["state"].map(S.as_bool(ds_["contiguous"])).fillna(False).astype(bool)]
        rho = M.spearman(lc["state"].map(ds_["lat"]), lc["onset_week"])
        spread = (b.insights or {}).get("spread_direction", {})
        if pd.notna(rho) and rho >= 0.3:
            txt = f"Mùa {season}: bang phía Nam khởi phát trước, phía Bắc sau (ρ vĩ độ – tuần khởi phát = {S.num(rho, 2)})"
        elif pd.notna(rho) and rho > 0.1:
            txt = f"Mùa {season}: xu hướng nhẹ phía Nam khởi phát trước phía Bắc (ρ vĩ độ – tuần khởi phát = {S.num(rho, 2)})"
        elif pd.notna(rho) and rho < -0.1:
            txt = f"Mùa {season}: khác thường, bang phía Bắc khởi phát trước (ρ = {S.num(rho, 2)})"
        else:
            txt = f"Mùa {season}: chưa thấy hướng lan Nam → Bắc rõ ràng (ρ = {S.num(rho, 2)})"
        note = ("Số trong ô: tuần khởi phát trong mùa (t1 = tuần đầu tháng 10); ô xám: chưa khởi phát hoặc thiếu số "
                "liệu. ρ: tương quan Spearman giữa vĩ độ và tuần khởi phát của 48 bang lục địa và DC (ρ > 0: phía Nam "
                "khởi phát trước).")
        if spread:
            note += (f" Qua {spread.get('n_seasons')} mùa: ρ = {S.num(spread.get('rho_lat'), 2)} "
                     f"({S.pval(spread.get('p_lat'))}), ρ > 0 ở {spread.get('seasons_rho_lat_positive')}/"
                     f"{spread.get('n_seasons')} mùa; theo kinh độ không rõ ({S.pval(spread.get('p_lon'))}).")
        ui.conclusion(txt, note)
        ms["name"] = ms["state"].map(names)
        ms["sub"] = ms["onset_week"].map(lambda v: f"t{int(v)}" if pd.notna(v) else "–")
        t = C.tile_frame(ms, in_scope=c.states)
        t["sub"] = t["sub"].fillna("–")
        tip = [alt.Tooltip("name:N", title="Bang"), alt.Tooltip("onset_week:Q", title="Tuần khởi phát"),
               alt.Tooltip("onset_date:T", title="Ngày", format="%d/%m/%Y"), alt.Tooltip("source:N", title="Nguồn")]
        ui.show(C.tile_map(t, C.seq_fill("onset_week", "Tuần khởi phát", [1, 20], reverse=True, fmt=".0f"), tip,
                           sub="sub", size=40), stretch=False)

# ---- cum bang
with bcol:
    cl = b.cluster
    if ui.need(cl, "phân cụm bang"):
        cl = cl.copy()
        ins = (b.insights or {}).get("cluster", {})
        geo = ins.get("geography", {})
        info = M.cluster_info(cl, b.milestones, b.dim_state, b.current_season)
        if len(info) >= 2 and info["peak"].iloc[:2].notna().all():
            e, la = info.index[0], info.index[1]
            side = "nghiêng về phía Nam" if info.loc[e, "lat"] < info.loc[la, "lat"] else "nghiêng về phía Bắc"
            txt = (f"Phân cụm theo hình dạng đường cong: cụm {e} ({int(info.loc[e, 'n'])} bang, {side}) lên đỉnh sớm "
                   f"hơn cụm {la} khoảng {S.num(info.loc[la, 'peak'] - info.loc[e, 'peak'], 0)} tuần (tuần "
                   f"{S.num(info.loc[e, 'peak'], 0)} so với {S.num(info.loc[la, 'peak'], 0)})")
        else:
            txt = "Phân cụm các bang theo hình dạng đường cong mùa cúm"
        note = ("Phân cụm Ward trên đường cong ILI chuẩn hóa của từng bang-mùa, không dùng tọa độ. Tuần đỉnh: trung vị "
                "tuần đỉnh ILI các mùa đã kết thúc của các bang trong cụm.")
        if geo:
            note += (f" Dù vậy, {S.num(geo.get('same_cluster_share', 0) * 100, 0)}% cặp bang – láng giềng gần nhất "
                     f"cùng cụm (ngẫu nhiên {S.num(geo.get('null_share', 0) * 100, 0)}%, {S.pval(geo.get('p_value'))}).")
        if ins.get("excluded_states"):
            note += f" Không xếp cụm: {', '.join(s.upper() for s in ins['excluded_states'])} (thiếu mùa ILINet)."
        ui.conclusion(txt, note)
        lab = info["label"].to_dict()
        cl["name"] = cl["state"].map(names)
        cl["cl_lbl"] = cl["cluster_id"].map(lambda k: lab.get(int(k), f"Cụm {k}") if pd.notna(k) else None)
        cl["sub"] = cl["cluster_id"].map(lambda k: f"c{int(k)}" if pd.notna(k) else "–")
        t = C.tile_frame(cl, in_scope=c.states)
        t["cl_lbl"] = t["cl_lbl"].fillna(S.NO_DATA["label"])
        t["sub"] = t["sub"].fillna("–")
        cats = {lb: (col, col) for lb, col in zip(info["label"], info["color"])}
        cats[S.NO_DATA["label"]] = (S.NO_DATA_COLOR, S.NO_DATA_DARK)
        tip = [alt.Tooltip("name:N", title="Bang"), alt.Tooltip("cl_lbl:N", title="Cụm")]
        ui.show(C.tile_map(t, C.Fill("cl_lbl", "Cụm (xếp theo tuần đỉnh)", cats=cats), tip, sub="sub", size=40),
                stretch=False)

# ---- heatmap bang x tuan
st.divider()
h1, h2 = st.columns([1.2, 1])
with h1:
    SORT = {"onset": "Tuần khởi phát", "cluster": "Cụm", "lat": "Vĩ độ (Nam → Bắc)", "hhs": "Vùng HHS"}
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
    if ons is not None and len(ons) and season == b.current_season:     # mua dang dien ra: chua co "muon nhat"
        txt = f"Mùa {season}: {len(ons)} bang đã khởi phát; sớm nhất {onset_list(ons)}"
    elif ons is not None and len(ons):
        txt = f"Mùa {season}: khởi phát sớm nhất ở {onset_list(ons)}; muộn nhất ở {onset_list(ons, latest=True)}"
    else:
        txt = f"Mùa {season}: diễn biến từng bang theo tuần"
    ui.conclusion(txt, "Mỗi hàng một bang, mỗi cột một tuần trong mùa; chấm = tuần khởi phát. Màu: "
                  + ("ILI chia mức nền của bang (≥ 1: trên mức nền; bang thiếu ILINet dùng cấp cứu NSSP)."
                     if hm == "ratio" else "số ca nhập viện vì cúm /100.000 dân."))
    ui.show(C.heatmap(hv, order, hm, onset=ons))
ui.source_note("nhập viện NHSN, ILI ILINet, cấp cứu NSSP, xét nghiệm FluView (CDC, qua Delphi Epidata). Mốc mùa, "
               "giai đoạn mùa và cụm bang tính từ ILI và xét nghiệm.")
