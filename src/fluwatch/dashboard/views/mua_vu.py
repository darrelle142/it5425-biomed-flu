"""Trang 2 - Mua vu (RQ1, RQ2): nam nay den som hay muon, nhe hay nang?

Chong cac mua theo season_week (mua cu mau xam, mua dang xem xanh duong, mua so sanh cam), dai muc nen (TV3);
bang tuan khoi phat va dinh (TV3); phan bo tuan khoi phat theo mua; do nang theo mua (dinh nhap vien NHSN).
"""
import numpy as np
import pandas as pd
import streamlit as st

from fluwatch.dashboard import charts as C
from fluwatch.dashboard import metrics as M
from fluwatch.dashboard import style as S
from fluwatch.dashboard import ui

c = ui.ctx()
b = c.b
ui.header("Mùa vụ", "Năm nay đến sớm hay muộn, nhẹ hay nặng so với các mùa trước?", "RQ1 · RQ2", c)

OPTS = {"ili_pct": "ILI % (ILINet, có từ 2010)", "rate_flu": "Nhập viện /100.000 (NHSN, đủ từ 2022-23)",
        "ed_pct_flu": "Cấp cứu % (NSSP, từ 2022-23)"}
c1, c2 = st.columns([2.2, 1])
with c1:
    col = st.segmented_control("Chỉ số", list(OPTS), default="ili_pct", format_func=OPTS.get, key="mv_metric") or "ili_pct"
season = c.season
us_thr = M.us_thresholds(b.thresholds) if c.scope.kind == "us" else None
curves = M.season_curves(b.fw, b.dim_state, c.states, col, us_thr)
if col != "ili_pct":                       # NHSN 2020-21, 2021-22 chua du bang, NSSP tu 10/2022
    curves = curves[curves["season"] >= "2022-23"]
seasons = sorted(curves["season"].unique())
with c2:
    cmp_opts = ["(không)"] + [s for s in reversed(seasons) if s != season and s not in M.EXCLUDED_SEASONS]
    default_cmp = "2024-25" if "2024-25" in cmp_opts and season != "2024-25" else cmp_opts[min(1, len(cmp_opts) - 1)]
    if st.session_state.get("mv_cmp") not in cmp_opts:
        st.session_state["mv_cmp"] = default_cmp
    compare = st.selectbox("So sánh với mùa", cmp_opts, key="mv_cmp",
                           help="Mặc định 2024-25: mùa nặng nhất kể từ khi có số liệu nhập viện NHSN.")
compare = None if compare == "(không)" else compare
meta = S.METRICS[col]
nd = meta["nd"]

# ---- cau ket luan: mua dang xem so voi cac mua khac
sel = curves[curves["season"] == season]
done = curves[~curves["season"].isin(M.EXCLUDED_SEASONS) & (curves["season"] != b.current_season)]
if sel.empty:
    head = f"Mùa {season} chưa có số liệu {meta['short']} cho phạm vi này"
elif season == b.current_season:
    sw = int(sel["season_week"].max())
    val = float(sel.loc[sel["season_week"] == sw, col].iloc[0])
    rank, n = M.rank_at_week(curves, col, season, sw)
    head = (f"Tuần {sw} của mùa {season}: {meta['short']} {S.num(val, nd)}, cao thứ {rank}/{n} mùa ở cùng tuần"
            if rank else f"Tuần {sw} của mùa {season}: {meta['short']} {S.num(val, nd)}")
else:
    pk = curves.loc[curves.groupby("season")[col].idxmax()].set_index("season")
    pk_done = pk.loc[pk.index.isin(done["season"].unique())]
    if season in pk.index:
        p = pk.loc[season]
        others = pk_done.drop(index=season, errors="ignore")
        lag = int(p["season_week"] - others["season_week"].median()) if len(others) else 0
        when = (f"sớm hơn trung vị các mùa khác {abs(lag)} tuần" if lag < 0 else
                f"muộn hơn trung vị các mùa khác {lag} tuần" if lag > 0 else "đúng tuần trung vị các mùa khác")
        rank = int((pk_done[col] > p[col]).sum()) + 1
        head = (f"Mùa {season} lên đỉnh tuần {int(p['season_week'])} ({S.date(p['week'])}), {when}; đỉnh "
                f"{S.num(p[col], nd)} cao thứ {rank}/{len(pk_done)} mùa")
    else:
        head = f"Mùa {season}"
ui.conclusion(head, "Xám: các mùa khác · xanh: mùa đang xem · cam: mùa so sánh. Nét đứt: 4 tuần sơ bộ. "
              + ("Dải xanh nhạt: dưới mức nền ILI của mùa (TV3), tức ngoài mùa cúm." if col == "ili_pct" else ""))
base = M.baseline_for(b.milestones, b.dim_state, c.states, season) if col == "ili_pct" else None
ui.show(C.season_overlay(curves, col, meta["label"], season, compare, base, nd=nd))
ui.source_note(f"{meta['source']} qua Delphi Epidata; nhiều bang: trung bình gia quyền dân số "
               f"(nhập viện: tổng ca / tổng dân số). Bỏ mùa 2009-10 (chỉ có từ 01/2010).")

st.divider()
left, right = st.columns([1.05, 1])

# ---- bang moc mua (TV3)
with left:
    tab = M.onset_table(b.milestones, c.states)
    if ui.need(tab, "season_milestones.parquet (TV3)"):
        hist = tab[(tab["season"] < season) & tab["onset_week"].notna()]
        row = tab[tab["season"] == season]
        by = M.confirmed_by_week(b.fw, season)
        if season == b.current_season and c.scope.kind != "state":
            # mua dang dien ra: trung vi chi tinh bang DA khoi phat nen luon 'som'; so so bang khoi phat den cung tuan
            now, med_h, rk, n_s = M.onset_progress(b.milestones, c.states, season, by)
            txt = (f"{c.scope.short(b.dim_state)}: {now}/{len(c.states)} bang đã khởi phát đến tuần {by} của mùa "
                   f"{season}; cùng thời điểm các mùa trước trung vị {S.num(med_h, 0)} bang, mùa này sớm thứ {rk}/{n_s}")
        elif len(row) and pd.notna(row["onset_week"].iloc[0]):
            ow = float(row["onset_week"].iloc[0])
            med = float(hist["onset_week"].median()) if len(hist) else np.nan
            dlt = ow - med if pd.notna(med) else np.nan
            when = ("đúng trung vị các mùa trước" if pd.isna(dlt) or abs(dlt) < 1 else
                    f"sớm hơn trung vị các mùa trước {S.num(abs(dlt), 0)} tuần" if dlt < 0 else
                    f"muộn hơn trung vị các mùa trước {S.num(dlt, 0)} tuần")
            who = c.scope.short(b.dim_state)
            if c.scope.kind == "state":
                txt = f"{who}: mùa {season} khởi phát tuần {int(ow)} ({S.date(row['onset_date'].iloc[0])}), {when}"
            else:
                part = (f" (mới {int(row['n_onset'].iloc[0])}/{int(row['n_states'].iloc[0])} bang khởi phát)"
                        if season == b.current_season else "")
                txt = f"{who}: trung vị khởi phát mùa {season} là tuần {int(ow)}{part}, {when}"
        else:
            med = float(hist["onset_week"].median()) if len(hist) else np.nan
            txt = (f"Mùa {season}: {c.scope.short(b.dim_state)} chưa khởi phát (các mùa trước khởi phát trung vị tuần "
                   f"{S.num(med, 0)})")
        ui.conclusion(txt, "Khởi phát: tuần đầu của 3 tuần liên tiếp tín hiệu ≥ mức nền, từ 2016-17 kèm xét nghiệm "
                           "dương tính ≥ 2% (TV3). Độ nặng: đỉnh nhập viện NHSN /100.000 (từ 2021-22).")
        show = tab.copy()
        if c.scope.kind == "state":
            show["Khởi phát"] = [f"tuần {int(w)} · {S.date_short(d)}" if pd.notna(w) else "–"
                                 for w, d in zip(show["onset_week"], show["onset_date"])]
            show["Đỉnh"] = [f"tuần {int(w)} · {S.date_short(d)}" if pd.notna(w) else "–"
                            for w, d in zip(show["peak_week"], show["peak_date"])]
            show = show.rename(columns={"season": "Mùa", "source": "Nguồn", "baseline": "Mức nền",
                                        "peak_value": "Giá trị đỉnh", "severity": "Độ nặng"})
            cols = ["Mùa", "Nguồn", "Mức nền", "Khởi phát", "Đỉnh", "Giá trị đỉnh", "Độ nặng"]
        else:
            show["Đã khởi phát"] = show["n_onset"].astype(int).astype(str) + "/" + show["n_states"].astype(int).astype(str)
            show["Khởi phát (trung vị)"] = [
                f"tuần {int(w)} · ~{S.date_short(M.season_week_date(s, w))}" if pd.notna(w) else "–"
                for s, w in zip(show["season"], show["onset_week"])]
            show["Sớm nhất"] = show["onset_first"].map(lambda w: f"tuần {int(w)}" if pd.notna(w) else "–")
            show["Đỉnh (trung vị)"] = [f"tuần {int(w)} · ~{S.date_short(M.season_week_date(s, w))}" if pd.notna(w) else "–"
                                       for s, w in zip(show["season"], show["peak_week"])]
            show = show.rename(columns={"season": "Mùa", "peak_value": "Giá trị đỉnh", "severity": "Độ nặng"})
            cols = ["Mùa", "Đã khởi phát", "Khởi phát (trung vị)", "Sớm nhất", "Đỉnh (trung vị)", "Giá trị đỉnh", "Độ nặng"]
        st.dataframe(show[cols], hide_index=True, use_container_width=True, height=380,
                     column_config={"Mức nền": st.column_config.NumberColumn(format="%.2f"),
                                    "Giá trị đỉnh": st.column_config.NumberColumn(format="%.2f",
                                                                                  help="ILI % (hoặc NSSP %) ở tuần đỉnh"),
                                    "Độ nặng": st.column_config.NumberColumn(format="%.1f",
                                                                             help="Đỉnh nhập viện vì cúm /100.000 dân")})

# ---- phan bo tuan khoi phat (moi cham mot bang)
with right:
    m = b.milestones
    if m is not None:
        scope_states = c.states if c.scope.kind == "region" else sorted(b.dim_state["state"])
        mm = m[m["state"].isin(scope_states) & ~m["season"].isin(M.EXCLUDED_SEASONS) & (m["season"] >= "2016-17")]
        if season == b.current_season:
            by = M.confirmed_by_week(b.fw, season)
            now, med_h, rk, n_s = M.onset_progress(b.milestones, scope_states, season, by)
            txt = (f"Mùa {season}: {now} bang đã khởi phát đến tuần {by} của mùa (các mùa trước trung vị "
                   f"{S.num(med_h, 0)} bang), sớm thứ {rk}/{n_s} mùa")
        else:
            g = mm.groupby("season")["onset_week"].median()
            if season in g.index and len(g) > 1:
                rk = int((g.drop(index=season) < g[season]).sum()) + 1
                txt = f"Mùa {season}: trung vị khởi phát tuần {S.num(g[season], 0)}, sớm thứ {rk}/{len(g)} mùa"
            else:
                txt = "Phân bố tuần khởi phát theo mùa"
        ui.conclusion(txt, "Mỗi chấm một bang; vạch đen = trung vị; xanh = mùa đang xem"
                           + ("; hình thoi = bang đang chọn" if c.scope.kind == "state" else "")
                           + ". Từ 2016-17 (có điều kiện xét nghiệm).")
        ui.show(C.onset_strip(mm, season, highlight=[c.scope.state] if c.scope.state else None))

# ---- do nang
st.divider()
m = b.milestones
if m is not None:
    sev = m[(m["season"] >= "2021-22") & m["severity"].notna()]
    if len(sev):
        med = sev.groupby("season")["severity"].median()
        worst = med.idxmax()
        light = med.idxmin()
        txt = (f"Mùa {worst} nặng nhất kể từ khi có số liệu nhập viện NHSN: đỉnh trung vị {S.num(med[worst], 1)}/100.000 "
               f"dân, gấp {S.num(med[worst] / med[light], 1)} lần mùa nhẹ nhất ({light})")
        ui.conclusion(txt, "Hộp: phân bố đỉnh nhập viện của 51 bang trong mỗi mùa; chấm đỏ cam: bang trong phạm vi đang chọn "
                           "(khi chọn vùng hoặc bang).")
        ui.show(C.severity_chart(sev, highlight=c.states if c.scope.kind != "us" else None))
    if b.kruskal is not None and len(b.kruskal):
        kw = b.kruskal.set_index("metric")
        parts = []
        if "onset_week" in kw.index:
            parts.append(f"tuần khởi phát ({S.pval(kw.loc['onset_week', 'p_value'])})")
        if "peak_value" in kw.index:
            parts.append(f"giá trị đỉnh ({S.pval(kw.loc['peak_value', 'p_value'])})")
        st.caption("Kiểm định Kruskal-Wallis giữa 10 vùng HHS (TV3): khác biệt có ý nghĩa ở " + " và ".join(parts)
                   + "; hậu kiểm Dunn ở Chương 3.")
