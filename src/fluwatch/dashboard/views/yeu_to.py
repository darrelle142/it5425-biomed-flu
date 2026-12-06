"""Trang 4 - Yeu to anh huong: cai gi di kem mua cum som hon, nang hon?

Small multiples do am tuyet doi (nen mau diverging) va ILI theo bang, chung truc; do am truoc khoi phat (kiem chung
Shaman 2010); tuong quan theo do tre; forest plot rate ratio (truc log); do phu vaccine va do nang mua; bang doi
chieu voi nghien cuu da cong bo.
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
ui.header("Yếu tố ảnh hưởng",
          "Độ ẩm, bụi mịn PM2.5, vaccine, kỳ nghỉ lễ đi kèm mùa cúm sớm hơn hay nặng hơn, trễ bao nhiêu tuần?", c)
season = c.season
names = c.names
ds = b.dim_state.set_index("state")


@st.cache_data(show_spinner=False)
def _event_study(key: str, _b):
    contig = sorted(_b.dim_state.loc[S.as_bool(_b.dim_state["contiguous"]).to_numpy(), "state"])
    return M.humidity_event_study(_b.fw, _b.milestones, contig)


# ---- 1. small multiples: do am va ILI
if c.scope.kind == "us":
    panel_states = sorted(b.dim_state["state"])
    rows = []
    for r in range(1, 11):
        sts = M.Scope(region=r).states(b.dim_state)
        rr = M.rollup(b.fw, b.dim_state, sts)
        rr = rr[rr["season"] == season][["week", "ili_pct", "ah_anomaly"]].assign(panel=f"Vùng {r} · {S.HHS_CITY[r]}",
                                                                                 is_onset=False)
        rows.append(rr)
    sm = pd.concat(rows, ignore_index=True)
    order = [f"Vùng {r} · {S.HHS_CITY[r]}" for r in range(1, 11)]
    unit = "vùng HHS (gộp gia quyền dân số)"
else:
    reg = c.scope.region or int(ds.loc[c.scope.state, "hhs_region"])
    panel_states = M.Scope(region=reg).states(b.dim_state)
    sm = b.fw[(b.fw["season"] == season) & b.fw["state"].isin(panel_states)][["state", "week", "ili_pct", "ah_anomaly"]]
    sm = M.plain(sm.copy())
    sm["panel"] = sm["state"].map(lambda s: f"{names[s]} ({s.upper()})" + (" ◆" if s == c.scope.state else ""))
    on = {}
    if b.milestones is not None:
        mm = b.milestones[(b.milestones["season"] == season) & b.milestones["state"].isin(panel_states)]
        on = dict(zip(mm["state"], mm["onset_date"]))
    sm["is_onset"] = [pd.notna(on.get(s)) and w == on.get(s) for s, w in zip(sm["state"], sm["week"])]
    order = [f"{names[s]} ({s.upper()})" + (" ◆" if s == c.scope.state else "") for s in panel_states]
    unit = f"bang của {S.region_label(reg)}"
sm["week_a"] = sm["week"] - pd.Timedelta(hours=84)
sm["week_b"] = sm["week"] + pd.Timedelta(hours=84)
ili_max = float(np.nanmax(sm["ili_pct"])) * 1.05 if sm["ili_pct"].notna().any() else 5.0   # truc chung, khong cat duong
n_dry, n_on = M.pre_onset_dry_share(b.fw, b.milestones, panel_states, season)
if n_on:
    txt = (f"Mùa {season}: {n_dry}/{n_on} bang ({'trong vùng' if c.scope.kind != 'us' else 'cả nước'}, có đủ số liệu) có "
           f"độ ẩm thấp hơn bình thường 2–4 tuần trước khi khởi phát")
else:
    txt = f"Mùa {season}: độ ẩm tuyệt đối và ILI theo {unit}"
ui.conclusion(txt, f"Mỗi ô một {unit}. Nền: độ ẩm tuyệt đối so với trung bình cùng tuần 2010–2025 của bang "
                   "(cam = khô hơn bình thường, xanh = ẩm hơn); đường = ILI %; vạch đứt = tuần khởi phát.")
n_pan = len(order)
cols = n_pan if n_pan <= 5 else min((5, 4, 3), key=lambda k: ((-n_pan) % k, -k))    # it o trong nhat, roi nhieu cot
if sm["ili_pct"].notna().any():
    ui.show(C.humidity_small_multiples(M.plain(sm), order, ili_max, columns=cols, width=int(900 / max(cols, 4))),
            stretch=False)
else:
    st.info(f"Mùa {season} chưa có ILI cho phạm vi này.")

st.divider()
left, right = st.columns(2)

# ---- 2. do am truoc khoi phat (Shaman)
with left:
    es = _event_study(b.version.key, b)
    if len(es):
        wm = es.attrs.get("window_mean", np.nan)
        null = (b.shaman or {}).get("t_null_mean")
        p = (b.shaman or {}).get("p_one_sided")
        txt = (f"2–4 tuần trước khởi phát, độ ẩm tuyệt đối thấp hơn bình thường {S.num(abs(wm), 3)} g/m³ "
               f"(tuần chọn ngẫu nhiên: trung bình {S.signed(null, 3)}; kiểm định hoán vị {S.pval(p)})" if wm < 0 else
               f"2–4 tuần trước khởi phát, độ ẩm tuyệt đối lệch {S.num(wm, 3)} g/m³ so với bình thường")
        ui.conclusion(txt, f"Độ chênh độ ẩm tuyệt đối trung bình quanh tuần khởi phát (tuần 0), theo cách kiểm chứng "
                           f"của Shaman và cộng sự (2010): {es.attrs.get('n_pairs')} cặp bang-mùa, "
                           f"{es.attrs.get('n_states')} bang lục địa + DC, các mùa đã kết thúc (bỏ 2009-10, 2020-21), "
                           "khởi phát tuần 5–30 theo ILI. Dải: KTC 95% bootstrap theo bang.")
        ui.show(C.event_study(es, null))

# ---- 3. tuong quan tre
with right:
    lc = b.lag_corr
    if ui.need(lc, "tương quan theo độ trễ"):
        ah = lc[lc["factor"] == "ah_anomaly"]
        neg = ah[ah["ci_high"] < 0]
        pm = lc[lc["factor"] == "pm25_epa_anomaly"]
        pm_clear = ((pm["ci_low"] > 0) | (pm["ci_high"] < 0)).any()
        if len(neg):
            txt = (f"Độ ẩm thấp bất thường đi trước ILI {int(neg['lag_weeks'].min())}–{int(neg['lag_weeks'].max())} tuần "
                   f"(ρ trung vị đến {S.num(neg['rho_median'].min(), 3)})"
                   + ("; PM2.5 không có liên hệ rõ" if not pm_clear else "; PM2.5 cũng có liên hệ"))
        else:
            txt = "Chưa thấy độ ẩm đi trước ILI rõ ràng"
        ui.conclusion(txt, "Tương quan Spearman giữa độ chênh (đã loại mùa vụ) của yếu tố ở tuần t−k và ILI tuần t, "
                           "trung vị 51 bang; thanh lỗi: KTC 95%. ρ < 0: yếu tố thấp đi kèm ILI cao về sau.")
        ui.show(C.lag_bars(lc))

st.divider()
f1, f2 = st.columns([1.15, 1])

# ---- 4. forest plot
with f1:
    fr = M.forest_rows(b.rr)
    if ui.need(fr, "rate ratio của các yếu tố"):
        ui.conclusion(M.forest_sentence(fr),
                      "Rate ratio (RR): ILI nhân lên bao nhiêu lần khi yếu tố tăng một đơn vị (RR > 1: ILI cao hơn, "
                      "RR < 1: thấp hơn). Negative Binomial trên ILINet: offset log(số bệnh nhân), hiệu ứng cố định bang, "
                      "mùa, tuần trong mùa; mỗi độ trễ một mô hình; KTC 95% từ sai số chuẩn cụm theo bang. Tuần nghỉ lễ: "
                      "ILI% tăng một phần vì ít lượt khám bệnh khác (mẫu số giảm).")
        ui.show(C.forest(fr))

# ---- 5. vaccine va do nang
with f2:
    ss = b.season_summary
    if ui.need(ss, "độ phủ vaccine theo mùa"):
        sv = M.plain(ss[["state", "season", "flu_vax_pct"]]).merge(
            b.milestones[["state", "season", "severity"]], on=["state", "season"], how="inner") \
            if b.milestones is not None else pd.DataFrame()
        sv = sv[(sv["season"] >= "2021-22") & (sv["season"] != b.current_season)].dropna(subset=["flu_vax_pct", "severity"])
        if len(sv):
            rho = M.spearman(sv["flu_vax_pct"], sv["severity"])
            within = np.nanmean([M.spearman(g["flu_vax_pct"], g["severity"]) for _, g in sv.groupby("season")])
            vax = b.rr[(b.rr["factor"] == "vax") & (b.rr["model"] == "nb_lag0")] if b.rr is not None else pd.DataFrame()
            rr_txt = (f" Mô hình Negative Binomial (kiểm soát bang, mùa): RR {S.num(vax['rr'].iloc[0], 3)} "
                      f"(KTC {S.num(vax['ci_low'].iloc[0], 2)}–{S.num(vax['ci_high'].iloc[0], 2)}).") if len(vax) else ""
            if abs(within) < 0.2:
                txt = f"Trong cùng một mùa, bang tiêm vaccine nhiều hơn không có mùa nhẹ hơn rõ rệt (ρ = {S.num(within, 2)})"
            else:
                txt = (f"Trong cùng một mùa, bang tiêm vaccine nhiều hơn có mùa {'nhẹ' if within < 0 else 'nặng'} hơn "
                       f"(ρ = {S.num(within, 2)})")
            ui.conclusion(txt, f"Mỗi chấm một bang-mùa (2021-22 đến mùa gần nhất đã kết thúc): độ phủ vaccine cúm "
                               f"cuối mùa và đỉnh nhập viện vì cúm /100.000 dân. ρ gộp mọi mùa = "
                               f"{S.num(rho, 2)}, trung bình trong từng mùa = {S.num(within, 2)}. Tương quan giữa các bang "
                               "(sinh thái), không phải nhân quả." + rr_txt)
            ui.show(C.vax_scatter(sv, highlight=c.states if c.scope.kind != "us" else None))

# ---- 6. doi chieu voi nghien cuu da cong bo
st.divider()
ev = b.evidence
if ev is not None and "loai" in ev:      # trang nay chi xet yeu to nguy co/bao ve; chi bao som nam o trang Canh bao
    ev = ev[~ev["loai"].astype(str).str.startswith("Chỉ báo")]
if ui.need(ev, "đối chiếu với nghiên cứu đã công bố"):
    ui.conclusion(M.evidence_sentence(M.forest_rows(b.rr)) if b.rr is not None else "Đối chiếu với nghiên cứu đã công bố",
                  "Chiều tác động mà các nghiên cứu đã công bố ghi nhận, so với kết quả trên số liệu Mỹ ở trên.")
    st.dataframe(ev.rename(columns={"yeu_to": "Yếu tố", "loai": "Loại", "nguon": "Nghiên cứu", "bang_chung": "Bằng chứng",
                                    "chieu_du_kien": "Chiều dự kiến", "do_tre_thu": "Độ trễ thử",
                                    "ket_qua_nhom": "Kết quả trên số liệu Mỹ"}),
                 hide_index=True, use_container_width=True)
ui.source_note("ILI ILINet (CDC, qua Delphi Epidata); thời tiết Open-Meteo (trung bình 3–5 thành phố mỗi bang); PM2.5 "
               "EPA AirData; độ phủ vaccine CDC FluVaxView; đỉnh nhập viện NHSN.")
