"""Trang 5 - Canh bao va doi ung (RQ5): sap toi can chuan bi gi?

Xac suat vuot muc Cao 1-2 tuan toi (mo hinh van hanh cua TV5, chi lay split == 'live'; hien tuan dich target_week),
xac suat khoi phat 2 tuan toi, bang hanh dong theo muc canh bao, what-if do phu vaccine (TV4, gia lap, net dut).
Du bao dang quat pred_1w..4w la phan mo rong chua lam (ke_hoach.md muc 2).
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
ui.header("Cảnh báo và đối ứng", "1–2 tuần tới có vượt ngưỡng báo động không, và cần chuẩn bị gì?", "RQ5", c)
names = c.names

fc = M.live_forecast(b.forecast)
if not ui.need(fc, "alert_forecast.parquet (TV5, dòng split = live)"):
    st.stop()
thr = M.infer_thresholds(b.forecast)
fc["thr"] = [thr.get((str(m), int(h))) for m, h in zip(fc["model"], fc["horizon"])]
issue = pd.Timestamp(fc["week"].max())
onset = M.latest_onset_prob(b.forecast)
fc_sc = fc[fc["state"].isin(c.states)]

# ---- cau ket luan dau trang
t1, t2 = issue + pd.Timedelta(weeks=1), issue + pd.Timedelta(weeks=2)
if c.scope.kind == "state":
    r1 = fc_sc[fc_sc["horizon"] == 1]
    r2 = fc_sc[fc_sc["horizon"] == 2]
    p1 = float(r1["prob_exceed"].iloc[0]) if len(r1) else np.nan
    p2 = float(r2["prob_exceed"].iloc[0]) if len(r2) else np.nan
    lv = r2["alert_level"].iloc[0] if len(r2) else (r1["alert_level"].iloc[0] if len(r1) else None)
    head = (f"{c.scope.short(b.dim_state)}: xác suất vượt mức Cao tuần {S.date_short(t1)} là {S.num(p1 * 100, 1)}%, "
            f"tuần {S.date_short(t2)} là {S.num(p2 * 100, 1)}%: mức cảnh báo {S.ALERT.get(lv, S.NO_DATA)['label']}")
else:
    g2 = fc_sc[fc_sc["horizon"] == 2]
    g1 = fc_sc[fc_sc["horizon"] == 1]
    head = (f"Tuần {S.date_short(t2)}: {int((g2['alert_level'] == 'cao').sum())}/{len(g2)} bang được cảnh báo mức Cao "
            f"(tuần {S.date_short(t1)}: {int((g1['alert_level'] == 'cao').sum())}); kỳ vọng khoảng "
            f"{S.num(g2['prob_exceed'].sum(), 0)} bang thực sự vượt mức Cao")
st.subheader(head)
st.caption(f"Dự báo phát hành tuần {S.date(issue)} (số liệu sơ bộ đến tuần này), mô hình vận hành của TV5 học mọi mùa "
           f"đã kết thúc (đến {fc['trained_through'].dropna().iloc[0] if fc['trained_through'].notna().any() else '–'}). "
           "Mức Cao khi xác suất ≥ ngưỡng Youden của mô hình (vài %, vì tuần vượt ngưỡng hiếm), Trung bình khi ≥ nửa ngưỡng: "
           "ngưỡng chọn để bắt được khoảng 95% tuần vượt ngưỡng, chấp nhận báo động giả.")

hc, _ = st.columns([1, 2])
with hc:
    h = st.segmented_control("Tầm dự báo", [1, 2], default=2, key="cb_h",
                             format_func=lambda k: f"{k} tuần tới (tuần {S.date_short(issue + pd.Timedelta(weeks=k))})") or 2
left, right = st.columns([1.25, 1])

# ---- tile map muc canh bao du bao
with left:
    f_h = fc[fc["horizon"] == h].copy()
    tw = issue + pd.Timedelta(weeks=h)
    ui.conclusion(f"Dự báo cho tuần {S.date(tw)}: {int((f_h['alert_level'] == 'cao').sum())} bang mức Cao, "
                  f"{int((f_h['alert_level'] == 'trung_binh').sum())} bang Trung bình, "
                  f"{int((f_h['alert_level'] == 'thap').sum())} bang Thấp",
                  "Số trong ô: xác suất vượt mức Cao. Viền nét đứt: dự báo dựa trên số liệu sơ bộ.")
    f_h["alert_lbl"] = f_h["alert_level"].map(lambda a: S.alert_badge(a))
    f_h["sub"] = f_h["prob_exceed"].map(lambda p: f"{S.num(p * 100, 0)}%")
    f_h["dark"] = f_h["alert_level"].isin(["cao", "trung_binh"])
    f_h["prelim"] = f_h["is_preliminary"]
    f_h["name"] = f_h["state"].map(names)
    t = C.tile_frame(f_h, in_scope=c.states)
    t["alert_lbl"] = t["alert_lbl"].fillna(S.alert_badge(None))
    t["sub"] = t["sub"].fillna("–")
    tip = [alt.Tooltip("name:N", title="Bang"), alt.Tooltip("alert_lbl:N", title="Mức dự báo"),
           alt.Tooltip("prob_exceed:Q", title="Xác suất vượt mức Cao", format=".1%"),
           alt.Tooltip("thr:Q", title="Ngưỡng Cao (≈)", format=".1%"), alt.Tooltip("model:N", title="Mô hình")]
    ui.show(C.tile_map(t, C.alert_color(title="Mức cảnh báo dự báo"), tip, sub="sub", text_dark="dark"), stretch=False)

# ---- chi tiet: mot bang (thanh xac suat) hoac nhieu bang (bang xep hang)
with right:
    if c.scope.kind == "state":
        d = fc_sc.copy()
        if len(d):
            ui.conclusion("Xác suất vượt mức Cao so với ngưỡng cảnh báo")
            ui.show(C.prob_bars(d))
            st.caption(f"Mô hình dùng: {', '.join(S.MODEL_LABEL.get(m, m) for m in d['model'].unique())} "
                       "(bản đủ biến nhất có số liệu tuần này; tuần chưa có ILI thì dùng bản chỉ nhập viện).")
        o = onset[onset["state"] == c.scope.state]
        if len(o):
            st.metric(f"Xác suất khởi phát trong 2 tuần tới (phát hành {S.date_short(o['week'].iloc[0])})",
                      f"{S.num(o['prob_onset'].iloc[0] * 100, 0)}%", border=True,
                      help="Mô hình khởi phát của TV5; chỉ tính cho bang chưa khởi phát (cần ILI nên trễ 1 tuần).")
        else:
            st.caption("Xác suất khởi phát: không áp dụng (bang đã khởi phát) hoặc chưa có ILI tuần này.")
    else:
        w = fc_sc.pivot_table(index="state", columns="horizon", values="prob_exceed")
        lv = fc_sc[fc_sc["horizon"] == h].set_index("state")["alert_level"]
        tab = pd.DataFrame({"Bang": [f"{S.alert_badge(lv.get(s), short=True)} {s.upper()} · {names[s]}" for s in w.index],
                            "P 1 tuần": w.get(1, pd.Series(index=w.index, dtype=float)).to_numpy() * 100,
                            "P 2 tuần": w.get(2, pd.Series(index=w.index, dtype=float)).to_numpy() * 100})
        on = onset.set_index("state")["prob_onset"] if len(onset) else pd.Series(dtype=float)
        tab["P khởi phát 2 tuần"] = [on.get(s, np.nan) * 100 for s in w.index]
        tab = tab.sort_values(f"P {h} tuần", ascending=False)
        ui.conclusion(f"Xếp hạng theo xác suất vượt mức Cao {h} tuần tới")
        st.dataframe(tab, hide_index=True, use_container_width=True, height=420, column_config={
            "Bang": st.column_config.TextColumn("Mức · bang", width="medium",
                                                help="○ Thấp, ◐ Trung bình, ● Cao (tầm đang chọn)"),
            "P 1 tuần": st.column_config.ProgressColumn("Vượt Cao · 1 tuần", format="%.0f%%", min_value=0, max_value=100,
                                                         width="small"),
            "P 2 tuần": st.column_config.ProgressColumn("Vượt Cao · 2 tuần", format="%.0f%%", min_value=0, max_value=100,
                                                         width="small"),
            "P khởi phát 2 tuần": st.column_config.ProgressColumn(
                "Khởi phát · 2 tuần", format="%.0f%%", min_value=0, max_value=100, width="small",
                help="Chỉ cho bang chưa khởi phát; trống = đã khởi phát hoặc chưa có ILI.")})

# ---- bang hanh dong theo muc canh bao
st.divider()
ACTIONS = {
    "thap": ["Nhắc tiêm vaccine trước mùa; thông điệp rửa tay, che miệng khi ho",
             "Tiêm thường quy; rà soát tồn kho vaccine và lịch tiêm cho nhóm nguy cơ",
             "Kế hoạch giường, nhân lực mùa đông sẵn sàng; tập huấn chẩn đoán, điều trị sớm",
             "Theo dõi hằng tuần nhập viện, ILI, xét nghiệm dương tính, nước thải"],
    "trung_binh": ["Truyền thông nguy cơ cho người cao tuổi, bệnh nền, phụ nữ mang thai, trẻ nhỏ; ốm thì ở nhà",
                   "Đẩy mạnh tiêm cho nhóm nguy cơ, mở thêm điểm tiêm lưu động",
                   "Rà soát giường, thuốc kháng virus, vật tư; chuẩn bị phương án chuyển tuyến",
                   "Theo dõi 2 lần/tuần; nhắc bệnh viện báo cáo NHSN đầy đủ, đúng hạn"],
    "cao": ["Thông báo khẩn; khuyến cáo khẩu trang ở cơ sở y tế và nơi đông người",
            "Tiếp tục tiêm (vẫn có ích trong mùa); ưu tiên nhân viên y tế",
            "Kích hoạt kế hoạch tăng giường; giãn mổ phiên nếu cần; hạn chế thăm bệnh; dùng thuốc kháng virus sớm",
            "Theo dõi hằng ngày; phối hợp với bang lân cận trong vùng HHS"],
}
if c.scope.kind == "state":
    lv_now = fc_sc[fc_sc["horizon"] == h]["alert_level"]
    focus = lv_now.iloc[0] if len(lv_now) else None
else:
    lvh = fc_sc[fc_sc["horizon"] == h]["alert_level"].value_counts()
    focus = next((k for k in ("cao", "trung_binh", "thap") if lvh.get(k, 0) > 0), None)
ui.conclusion(f"Cần chuẩn bị gì: hàng được tô là mức {S.ALERT.get(focus, S.NO_DATA)['label']} "
              f"({'của ' + c.scope.short(b.dim_state) if c.scope.kind == 'state' else 'cao nhất trong phạm vi'}, "
              f"{h} tuần tới)",
              "Gợi ý của nhóm dựa trên hướng dẫn chung về chuẩn bị mùa cúm; không phải khuyến cáo chính thức của CDC.")
rows = "".join(
    f"<tr class='{'on' if k == focus else ''}'><td><span style='color:{S.ALERT[k]['color']};font-size:1.2rem'>"
    f"{S.ALERT[k]['icon']}</span> <b>{S.ALERT[k]['label']}</b></td>" + "".join(f"<td>{x}</td>" for x in v) + "</tr>"
    for k, v in ACTIONS.items())
st.markdown("<table class='fw-act'><tr><th>Mức</th><th>Truyền thông</th><th>Tiêm chủng</th><th>Bệnh viện, giường</th>"
            f"<th>Giám sát</th></tr>{rows}</table>", unsafe_allow_html=True)

# ---- lich su du bao trong mua dang xem
st.divider()
season = c.season
af = b.forecast
if af is not None and len(af):
    hist = af[(af["state"].isin(c.states)) & (af["target_week"].isin(b.fw.loc[b.fw["season"] == season, "week"]))]
    split_txt = {"train": "trong mẫu (mô hình đã học mùa này)", "test": "ngoài mẫu (mùa kiểm tra)",
                 "live": "vận hành (thời gian thực)"}
    sp = ", ".join(sorted({split_txt.get(s, s) for s in hist["split"].dropna().unique()}))
    if c.scope.kind == "state" and len(hist):
        lvl = b.fw[(b.fw["state"] == c.scope.state) & (b.fw["season"] == season)][["week", "cdc_level"]]
        hw = M.plain(lvl[pd.to_numeric(lvl["cdc_level"], errors="coerce") >= 3][["week"]])
        hist = hist[hist["model"].notna()]
        n_hi = len(hw)
        first_alert = hist[(hist["horizon"] == 1) & (hist["alert_level"] == "cao")]["target_week"].min()
        first_high = hw["week"].min() if n_hi else pd.NaT
        if pd.notna(first_high) and pd.notna(first_alert):
            lead = int((first_high - first_alert).days // 7)
            when = ("cảnh báo đúng tuần đích" if lead == 0 else f"cảnh báo sớm {lead} tuần" if lead > 0
                    else f"cảnh báo muộn {-lead} tuần")
            txt = (f"Mùa {season}: lần đầu cảnh báo Cao (dự báo trước 1 tuần) cho tuần {S.date_short(first_alert)}; "
                   f"thực tế lên mức Cao tuần {S.date_short(first_high)}: {when}")
        elif n_hi == 0:
            txt = f"Mùa {season}: {c.scope.short(b.dim_state)} chưa lên mức Cao; xác suất dự báo theo tuần"
        else:
            txt = f"Mùa {season}: xác suất dự báo theo tuần"
        ui.conclusion(txt, f"Nền đỏ nhạt: tuần thực tế ở mức Cao hoặc Rất cao. Đường liền: dự báo trước 1 tuần; nét đứt: "
                           f"trước 2 tuần. Loại dự báo: {sp}.")
        ui.show(C.prob_history(M.plain(hist[["week", "target_week", "horizon", "prob_exceed", "split", "model"]]), hw, None))
    elif len(hist):
        pred = hist[hist["horizon"] == h].groupby("target_week")["alert_level"].apply(
            lambda s: int((s == "cao").sum())).rename("pred")
        fws = b.fw[b.fw["state"].isin(c.states) & (b.fw["season"] == season)]
        act = (pd.to_numeric(fws["cdc_level"], errors="coerce") >= 3).groupby(fws["week"]).sum().rename("act")
        pred.index.name = act.index.name = "target_week"
        g = pd.concat([pred, act], axis=1).reset_index()
        long = g.melt("target_week", ["pred", "act"], var_name="kind", value_name="n").dropna()
        long["Loại"] = long["kind"].map({"pred": f"Dự báo mức Cao ({h} tuần trước)", "act": "Thực tế mức Cao/Rất cao"})
        if long["n"].sum() > 0:
            mp = g.loc[g["pred"].idxmax()] if g["pred"].notna().any() else None
            ma = g.loc[g["act"].idxmax()] if g["act"].notna().any() else None
            if mp is not None and (ma is None or ma["act"] == 0):
                txt = (f"Mùa {season}: mỗi tuần trung bình {S.num(g['pred'].mean(), 0)} bang bị dự báo mức Cao trước {h} "
                       f"tuần (nhiều nhất {int(mp['pred'])}), nhưng chưa bang nào thực tế lên mức Cao")
            elif mp is not None:
                txt = (f"Mùa {season}: số bang dự báo Cao đạt đỉnh {int(mp['pred'])} (tuần {S.date_short(mp['target_week'])}); "
                       f"thực tế đỉnh {int(ma['act'])} bang (tuần {S.date_short(ma['target_week'])})")
            else:
                txt = f"Mùa {season}: số bang dự báo và thực tế ở mức Cao"
            try:
                ppv = b.model_eval["targets"][f"y_exceed_{h}w"]["models"]["full"]["at_train_threshold"]["ppv"]
                ppv_txt = (f" Ngưỡng cảnh báo thấp để bắt được hầu hết tuần vượt ngưỡng, đổi lại có báo động giả: ở mùa "
                           f"kiểm tra 2025-26, cứ 100 lần báo Cao thì khoảng {S.num(ppv * 100, 0)} lần đúng (Chương 5).")
            except (KeyError, TypeError):
                ppv_txt = ""
            ui.conclusion(txt, f"Loại dự báo: {sp}." + ppv_txt)
            ch = alt.Chart(long).mark_line(point=True, strokeWidth=2.2).encode(
                x=alt.X("target_week:T", title="Tuần", axis=alt.Axis(format="%d/%m/%y")),
                y=alt.Y("n:Q", title="Số bang", scale=alt.Scale(zero=True)),
                color=alt.Color("Loại:N", scale=alt.Scale(range=[S.OKABE["blue"], S.OKABE["vermillion"]]),
                                legend=alt.Legend(title=None, symbolType="stroke", symbolStrokeWidth=2.5)),
                strokeDash=alt.StrokeDash("Loại:N", scale=alt.Scale(range=[[5, 3], [1, 0]]), legend=None),
                tooltip=[alt.Tooltip("target_week:T", title="Tuần", format="%d/%m/%Y"), "Loại:N", alt.Tooltip("n:Q", title="Số bang")]
            ).properties(height=260)
            ui.show(ch)

# ---- what-if vaccine (TV4, gia lap)
st.divider()
wi = M.whatif_series(b.whatif, b.dim_state, c.states)
if ui.need(wi, "whatif.parquet (TV4)"):
    rr = float(b.whatif["rr_used"].iloc[0])
    vax = b.rr[(b.rr["factor"] == "vax") & (b.rr["model"] == "nb_lag0")] if b.rr is not None else pd.DataFrame()
    lo, hi = (float(vax["ci_low"].iloc[0]), float(vax["ci_high"].iloc[0])) if len(vax) else (np.nan, np.nan)
    if pd.notna(lo) and lo < 1 < hi:
        txt = (f"Nếu độ phủ vaccine tăng 10 điểm %: ILI dự kiến {S.pct((rr - 1) * 100, 1)}, nhưng KTC 95% từ "
               f"{S.pct((lo - 1) * 100, 0)} đến {S.pct((hi - 1) * 100, 0)}: chưa đủ bằng chứng để kỳ vọng ILI giảm")
    else:
        txt = f"Nếu độ phủ vaccine tăng 10 điểm %: ILI dự kiến {S.pct((rr - 1) * 100, 1)} (KTC {S.num(lo, 2)}–{S.num(hi, 2)})"
    ui.conclusion(txt, "GIẢ LẬP (is_synthetic = 1, TV4): ILI thật mùa 2025-26 nhân với rate ratio vaccine của mô hình "
                       "Negative Binomial; nét đứt cam và dải = kịch bản và KTC 95%. Minh họa, không phải kết luận nhân quả.")
    ui.show(C.whatif_chart(wi))
ui.source_note("dự báo: TV5 (alert_forecast.parquet, mô hình logistic; Chương 5); what-if: TV4 (whatif.parquet). Dự báo "
               "dạng quạt 1–4 tuần là phần mở rộng chưa làm.")
