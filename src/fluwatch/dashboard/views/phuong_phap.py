"""Trang Phuong phap (cho nguoi lam mo hinh): mo hinh dang tin den dau, du lieu khoe den dau?

Mo hinh: ROC kem diem nguong Youden, calibration (Hosmer-Lemeshow), AUC/KTC bootstrap, DeLong, backtest mua 2025-26
dung so lieu luc cong bo; kiem tra phuong phap bang du lieu gia lap.
Suc khoe du lieu: phien ban, do day du tuan gan nhat, quy tac chat luong, du lieu chen loi, do phu bang x nam, nhat ky
nguon goc du lieu tho. Dinh nghia va nguon du lieu (dim_source).
"""
import pandas as pd
import streamlit as st

from fluwatch.dashboard import charts as C
from fluwatch.dashboard import datasource as DS
from fluwatch.dashboard import metrics as M
from fluwatch.dashboard import style as S
from fluwatch.dashboard import ui


def _inj_label(s) -> str:
    """Ten bo du lieu chen loi trong injection_test.md -> nhan nghiep vu (bo duong dan, seed, ten che do)."""
    t = str(s)
    if "corrupted" in t or t.startswith("TV"):
        return "Bộ lỗi chuẩn bị độc lập"
    if "consistent" in t:
        return "Lỗi tự sinh · sửa cả cột tính từ ô"
    if "raw" in t:
        return "Lỗi tự sinh · chỉ sửa ô"
    return t.replace("`", "")


# Danh muc nguon (dim_source) ghi tieng Viet khong dau: hien thi lai co dau; gia tri la thi giu nguyen.
_VI = {
    "NHSN nhap vien cum": "NHSN nhập viện vì cúm", "NSSP cap cuu": "NSSP cấp cứu",
    "Xet nghiem lam sang (FluView)": "Xét nghiệm lâm sàng (FluView)", "Nuoc thai WVAL cum A": "Nước thải WVAL cúm A",
    "Do phu vaccine cum (FluVaxView)": "Độ phủ vaccine cúm (FluVaxView)",
    "Thoi tiet + PM2.5 Open-Meteo": "Thời tiết + PM2.5 Open-Meteo", "Dan so 2020": "Dân số 2020",
    "Ngay le va ky nghi dong": "Ngày lễ và kỳ nghỉ đông", "Nguong muc do nhap vien CDC": "Ngưỡng mức độ nhập viện CDC",
    "CDC qua Delphi Epidata V5": "CDC qua Delphi Epidata", "Nhom tu lap": "Tự tổng hợp",
    "CDC (trang phuong phap HRD)": "CDC (trang phương pháp HRD)",
    "tuan": "tuần", "thang (lay thang 5 = cuoi mua; mua dung som de trong)": "tháng (lấy tháng 5 = cuối mùa)",
    "ngay/gio -> tuan": "ngày, giờ → tuần", "ngay -> tuan": "ngày → tuần", "co dinh": "cố định",
    "thu Bay; tai lai ca lich su, 4 tuan gan nhat la so bo": "thứ Bảy; tải lại cả lịch sử, 4 tuần gần nhất là số sơ bộ",
    "thu Bay; tai lai ca lich su": "thứ Bảy; tải lại cả lịch sử",
    "thu Bay (crawl_cdc.yml); moi lan tai la ca lich su, moi tuan dung ban moi nhat":
        "thứ Bảy; mỗi lần tải là cả lịch sử, mỗi tuần dùng bản mới nhất",
    "hang thang; gan cho moi tuan cua mua": "hằng tháng; gán cho mọi tuần của mùa",
    "thu Bay; tai lai 35 ngay gan nhat": "thứ Bảy; tải lại 35 ngày gần nhất",
    "tai lai file nam hien tai khi EPA cap nhat (tre vai thang)": "tải lại năm hiện tại khi EPA cập nhật (trễ vài tháng)",
    "khong doi": "không đổi", "khi CDC doi nguong": "khi CDC đổi ngưỡng",
    "Cong cong (CDC); trich dan Delphi": "Công cộng (CDC); trích dẫn Delphi", "Cong cong (CDC)": "Công cộng (CDC)",
    "Cong cong (EPA)": "Công cộng (EPA)", "Cong cong (Census)": "Công cộng (Census)", "Nhom": "Tự tổng hợp",
}


def _pct_vn(x) -> str:
    """'81.8%' -> '81,8%'."""
    try:
        return S.num(float(str(x).strip().rstrip("%")), 1) + "%"
    except ValueError:
        return str(x)


c = ui.ctx()
b = c.b
ui.header("Phương pháp và sức khỏe dữ liệu", "Mô hình đáng tin đến đâu, dữ liệu đầy đủ và đúng đến đâu?", c)
names = c.names
ev = b.model_eval or {}
tab_m, tab_d, tab_def = st.tabs(["Mô hình cảnh báo", "Sức khỏe dữ liệu", "Định nghĩa và nguồn dữ liệu"])

# ============================== Mo hinh ==============================
with tab_m:
    if ui.need(ev.get("targets"), "đánh giá mô hình"):
        targets = [t for t in ("y_exceed_1w", "y_exceed_2w", "y_onset_next2w") if t in ev["targets"]]
        target = st.segmented_control("Nhãn dự báo", targets, default=targets[0], format_func=S.TARGET_LABEL.get,
                                      key="pp_target") or targets[0]
        et = M.eval_table(ev, target)
        tg = ev["targets"][target]
        prim = "full" if "full" in set(et["model"]) else et.loc[et["auc"].idxmax(), "model"]
        e = et.set_index("model")
        dl = {(d["a"], d["b"]): d for d in tg.get("delong", [])}
        ht = e["auc"].get("hien_trang")
        p_ht = (dl.get((prim, "hien_trang")) or dl.get(("hien_trang", prim)) or {}).get("p")
        if ht is not None and pd.notna(ht):
            better = e.loc[prim, "auc"] > ht
            txt = (f"{S.TARGET_LABEL[target]}: AUC {S.num(e.loc[prim, 'auc'], 3)} (KTC 95% {S.num(e.loc[prim, 'auc_ci_low'], 3)}–"
                   f"{S.num(e.loc[prim, 'auc_ci_high'], 3)}), {'cao hơn' if better else 'THẤP hơn'} mô hình nền hiện trạng "
                   f"{S.num(ht, 3)} (DeLong {S.pval(p_ht)})")
        else:
            txt = f"{S.TARGET_LABEL[target]}: AUC {S.num(e.loc[prim, 'auc'], 3)}"
        ts = ev.get("test_season", "2025-26")
        ui.conclusion(txt, f"Mùa kiểm tra {ts} (mô hình học đến {M.prev_season(ts)}), n = {tg.get('n')} "
                           f"tuần-bang, {tg.get('n_pos')} lần dương tính (tỷ lệ nền {S.num(tg.get('base_rate', 0) * 100, 1)}%). "
                           f"KTC bootstrap {ev.get('n_boot', 1000)} lần theo bang. AUC: xác suất một tuần-bang dương "
                           "được chấm điểm cao hơn một tuần-bang âm (0,5 = đoán mò, 1 = hoàn hảo).")
        l, r = st.columns(2)
        with l:
            models = [m for m in ("full", "base", "nhsn", "hien_trang", "persistence") if m in set(et["model"])]
            if ui.need(b.roc, "đường ROC"):
                ui.show(C.roc_chart(b.roc, target, models, M.youden_point(ev, target, prim)), stretch=False)
        with r:
            cp = M.calibration_points(ev, target, prim)
            if len(cp):
                hl = e.loc[prim, "hl_p"]
                ok = pd.notna(hl) and hl > 0.05
                ui.conclusion(f"Xác suất dự báo {'khớp' if ok else 'lệch khỏi'} tần suất thực tế (Hosmer-Lemeshow "
                              f"{S.pval(hl)}, Brier {S.num(e.loc[prim, 'brier'], 3)})",
                              "10 nhóm theo xác suất dự báo; điểm trên đường chéo là hiệu chỉnh tốt; thanh: KTC Wilson "
                              "95%. Brier: sai số bình phương trung bình của xác suất (càng nhỏ càng tốt).")
                ui.show(C.calibration_chart(cp), stretch=False)
        show = et.copy()
        show["Mô hình"] = show["model"].map(S.MODEL_LABEL)
        show["AUC (KTC 95%)"] = [f"{S.num(a, 3)} ({S.num(lo, 3)}–{S.num(hi, 3)})" for a, lo, hi in
                                 zip(show["auc"], show["auc_ci_low"], show["auc_ci_high"])]
        show = show.rename(columns={"ap": "Average precision", "brier": "Brier", "hl_p": "p Hosmer-Lemeshow"})
        for c_ in ("Average precision", "Brier", "p Hosmer-Lemeshow"):      # None -> o trong
            show[c_] = pd.to_numeric(show[c_], errors="coerce")
        st.dataframe(show[["Mô hình", "AUC (KTC 95%)", "Average precision", "Brier", "p Hosmer-Lemeshow"]],
                     hide_index=True, use_container_width=True,
                     column_config={c_: st.column_config.NumberColumn(format="%.3f")
                                    for c_ in ("Average precision", "Brier", "p Hosmer-Lemeshow")})
        if tg.get("delong"):
            dd = pd.DataFrame(tg["delong"])
            dd["So sánh"] = dd["a"].map(S.MODEL_LABEL) + " vs " + dd["b"].map(S.MODEL_LABEL)
            dd["Chênh AUC"] = dd["diff"] if "diff" in dd else dd["auc_a"] - dd["auc_b"]
            dd["p DeLong"] = dd["p"].map(S.pval)
            with st.expander("Kiểm định DeLong (so sánh AUC từng cặp mô hình)"):
                st.dataframe(dd[["So sánh", "Chênh AUC", "p DeLong"]], hide_index=True, use_container_width=True,
                             column_config={"Chênh AUC": st.column_config.NumberColumn(format="%+.4f")})

        # ---- backtest
        st.divider()
        bt, lead = b.backtest, b.backtest_lead
        at = (ev.get("backtest") or {}).get("alert_timing") or {}
        if ui.need(bt, "backtest mùa 2025-26") and at:
            tb = ((ev.get("backtest") or {}).get("targets") or {}).get("y_exceed_1w", {}).get("base", {})
            ui.conclusion(f"Backtest mùa 2025-26 với số liệu đúng như lúc công bố: {at['states_alerted_by_first_high']}/"
                          f"{at['states_reached_high']} bang được cảnh báo trước hoặc đúng tuần lên mức Cao (sớm trung vị "
                          f"{S.num(at['lead_weeks_median'], 0)} tuần); {at['states_alerted_but_never_high']} bang báo động "
                          "nhưng không lên Cao",
                          (f"AUC lúc công bố {S.num(tb.get('auc_asof'), 3)} so với dùng số đã sửa {S.num(tb.get('auc_retro'), 3)} "
                           "(mô hình cơ bản, 1 tuần). " if tb else "") +
                          f"Công bố trễ {(ev.get('backtest') or {}).get('publish_lag_days', 7)} ngày so với tuần số liệu.")
            pool = c.states if c.scope.kind != "us" else sorted(bt["state"].unique())
            default = c.scope.state if c.scope.state in pool else pool[0]
            if st.session_state.get("pp_bt_state") not in pool:
                st.session_state["pp_bt_state"] = default
            s = st.selectbox("Bang", pool, key="pp_bt_state", format_func=lambda k: f"{names[k]} ({k.upper()})")
            g = M.plain(bt[bt["state"] == s].sort_values("week"))
            fa = lead.set_index("state")["first_alert"].get(s) if lead is not None and len(lead) else None
            fh = lead.set_index("state")["first_high"].get(s) if lead is not None and len(lead) else None
            st.caption(f"{names[s]}: cảnh báo đầu tiên {S.date(fa)}, lên mức Cao lần đầu {S.date(fh)}. Nền đỏ mờ: tuần thực "
                       "tế ở mức Cao; vạch đứt: ngưỡng Youden.")
            ui.show(C.backtest_chart(g, fa))

        # ---- kiem tra phuong phap bang gia lap
        st.divider()
        sc = b.sim_check
        if ui.need(sc, "kiểm tra phương pháp bằng giả lập"):
            nul = sc[sc["scenario"] == "doi_chung"].set_index("ci_type")["share_significant"]
            eff = sc[sc["scenario"] == "cai_hieu_ung"].set_index("ci_type")
            txt = "Kiểm tra phương pháp trên dữ liệu giả lập biết trước đáp án"
            if {"thuong", "cum_theo_bang"} <= set(nul.index):
                txt = (f"Giả lập biết trước đáp án: khi không có hiệu ứng, khoảng tin cậy thường báo nhầm "
                       f"{S.num(nul['thuong'] * 100, 0)}%, khoảng tin cậy theo cụm bang {S.num(nul['cum_theo_bang'] * 100, 0)}% "
                       "(danh nghĩa 5%)")
            if len(eff):
                txt += f"; khi cài hiệu ứng RR {S.num(eff['rr_true'].iloc[0], 3)}, mô hình tìm lại {S.num(eff['rr_hat_mean'].iloc[0], 3)}"
            ui.conclusion(txt, "Vì vậy khoảng tin cậy của các rate ratio (trang Yếu tố ảnh hưởng) dùng sai số chuẩn cụm "
                               "theo bang. Độ phủ KTC: tỷ lệ lần giả lập mà KTC 95% chứa giá trị thật (lý tưởng 95%).")
            sc = sc.assign(scenario=sc["scenario"].replace({"doi_chung": "Không có hiệu ứng", "cai_hieu_ung": "Cài hiệu ứng"}),
                           ci_type=sc["ci_type"].replace({"thuong": "KTC thường", "cum_theo_bang": "KTC theo cụm bang"}))
            st.dataframe(sc.rename(columns={"scenario": "Kịch bản", "rr_true": "RR thật", "ci_type": "Loại KTC", "n": "Số lần",
                                            "rr_hat_mean": "RR ước lượng TB", "rr_hat_sd": "SD", "coverage": "Độ phủ KTC",
                                            "share_significant": "Tỷ lệ có ý nghĩa"}),
                         hide_index=True, use_container_width=True)

# ============================== Suc khoe du lieu ==============================
with tab_d:
    v = b.version
    meta = b.meta or {}
    ui.conclusion(f"Phiên bản đang hiển thị: số liệu đến tuần {S.date(b.last_week)}, kho dựng lúc "
                  f"{str(meta.get('built_at', '–')).replace('T', ' ')}",
                  v.label + (f" · cập nhật trên Hugging Face lúc {v.last_modified[:16].replace('T', ' ')} UTC"
                             if v.last_modified else ""))
    comp = M.latest_completeness(b.fw)
    lw = comp[comp["week"] == comp["week"].max()].set_index("source")["n_states"]
    full = [s for s, n in lw.items() if n == 51]
    late = [s for s, n in lw.items() if n == 0]
    ui.conclusion(f"Tuần {S.date(b.last_week)}: {', '.join(full) if full else 'chưa nguồn nào'} đủ 51 bang"
                  + (f"; {', '.join(late)} chưa công bố (trễ hơn)" if late else ""),
                  "Số bang có số liệu ở 8 tuần gần nhất. Mỗi nguồn có độ trễ công bố riêng; 4 tuần cuối là số sơ bộ.")
    ui.show(C.completeness_chart(comp))

    q = b.quality or {}
    rules = pd.DataFrame(q.get("rules", []))
    if len(rules):
        st_cnt = rules["status"].value_counts()
        ui.conclusion(f"{int(st_cnt.get('DAT', 0))}/{len(rules)} quy tắc chất lượng đạt, {int(st_cnt.get('CANH_BAO', 0))} cảnh báo, "
                      f"{int(st_cnt.get('KHONG_DAT', 0) + st_cnt.get('LOI_CHAY', 0))} không đạt",
                      f"Quy tắc kiểm tra 4 mức: giá trị, bản ghi, quan hệ giữa các bảng, nhiều bảng; chạy lúc "
                      f"{str(q.get('built_at', '–')).replace('T', ' ')}. Lần cập nhật hằng tuần chạy lại bộ quy tắc và "
                      "không đẩy dữ liệu mới nếu quy tắc mức lỗi không đạt.")
        rules["Kết quả"] = rules["status"].map({"DAT": "✓ Đạt", "CANH_BAO": "! Cảnh báo", "KHONG_DAT": "✗ Không đạt",
                                                "LOI_CHAY": "✗ Lỗi chạy"}).fillna(rules["status"])
        lvl = {1: "1 · giá trị", 2: "2 · bản ghi", 3: "3 · quan hệ", 4: "4 · nhiều bảng"}
        rules["Mức"] = rules["level"].map(lambda x: lvl.get(int(x), x) if pd.notna(x) else x)
        rules["name"] = rules["name"].astype(str).str.replace(r"\s*\([^()]*\.py\)", "", regex=True)
        st.dataframe(rules[["rule", "Mức", "Kết quả", "violations", "name"]].rename(
            columns={"rule": "Mã", "violations": "Vi phạm", "name": "Quy tắc"}), hide_index=True, use_container_width=True,
            height=300)
    inj = M.parse_injection_summary(b.injection_md)
    if len(inj):
        r0 = inj.iloc[0]
        missed = M.injection_missed_columns(b.injection_md)
        try:
            n_miss = int(r0["so_loi"]) - int(r0["bat_duoc"])
        except ValueError:
            n_miss = sum(missed.values())
        listed = sum(missed.values())
        if missed and set(missed) == {"num_ili"}:
            note = (f"{n_miss} lỗi bị lọt; {listed} lỗi được liệt kê đều là số ca ILI bị xóa trong khi tỷ lệ ILI vẫn còn: "
                    "bộ quy tắc chưa đối chiếu hai số này.")
        elif missed:
            note = f"{n_miss} lỗi bị lọt; theo cột: " + ", ".join(f"{k} ({v})" for k, v in missed.items()) + "."
        else:
            note = "Không có lỗi nào bị lọt."
        inj["bo_du_lieu"] = inj["bo_du_lieu"].map(_inj_label)
        inj["recall"] = inj["recall"].map(_pct_vn)
        ui.conclusion(f"Kiểm tra bộ kiểm tra: trên bộ dữ liệu cố ý chèn lỗi, bắt được {r0['bat_duoc']}/{r0['so_loi']} lỗi "
                      f"({_pct_vn(r0['recall'])}), {r0['bao_dong_gia']} báo động giả",
                      note + " Recall: tỷ lệ lỗi đã chèn bị phát hiện; báo động giả: vi phạm mới không ứng với lỗi nào "
                      "đã chèn. Lỗi tự sinh có hai dạng: chỉ sửa ô số liệu, hoặc sửa cả các cột tính từ ô đó cho khớp "
                      "(khó phát hiện hơn nhiều).")
        st.dataframe(inj.rename(columns={"bo_du_lieu": "Bộ dữ liệu", "so_loi": "Số lỗi", "bat_duoc": "Bắt được",
                                         "recall": "Recall", "bao_dong_gia": "Báo động giả"}),
                     hide_index=True, use_container_width=True)

    cov = b.coverage
    if ui.need(cov, "độ phủ theo bang × năm"):
        sigs = list(dict.fromkeys(cov["signal"]))
        lab = dict(zip(cov["signal"], cov["label"]))
        sg = st.selectbox("Độ phủ theo bang × năm của nguồn", sigs, format_func=lambda k: lab.get(k, k), key="pp_cov")
        cv = cov[cov["signal"] == sg]
        cv = cv[cv["year"] >= pd.to_datetime(cv["active_from"]).dt.year.min()]
        nf = int(cv["flag"].sum())
        worst = cv[cv["flag"]].groupby("state").size().sort_values(ascending=False).head(5)
        ui.conclusion(f"{lab.get(sg, sg)}: {nf}/{len(cv)} ô bang × năm thiếu quá 30% số tuần"
                      + (f", nhiều nhất ở {', '.join(s.upper() for s in worst.index)}" if len(worst) else ""),
                      "Màu: % số tuần thiếu số liệu trong năm; dấu × = thiếu > 30%. Chỉ tính trong khoảng thời gian "
                      "nguồn có hoạt động.")
        ui.show(C.coverage_heatmap(cv))

    st.markdown("**Nhật ký nguồn gốc dữ liệu thô**")
    if st.button("Tải và tóm tắt raw/manifest.jsonl (khoảng 7 MB)", key="pp_manifest"):
        st.session_state["pp_show_manifest"] = True
    if st.session_state.get("pp_show_manifest"):
        @st.cache_data(show_spinner="Đang đọc nhật ký nguồn gốc…")
        def _manifest(key: str, _v):
            return DS.manifest_summary(_v)
        try:
            ms = _manifest(b.version.key, b.version)
            last = ms["lan_gan_nhat"].max()
            gh = int((ms["may_tai_gan_nhat"] == "github-actions").sum())
            ui.conclusion(f"{int(ms['so_lan_tai'].sum())} lần tải từ {len(ms)} nguồn, lần gần nhất "
                          f"{last.strftime('%d/%m/%Y %H:%M')} UTC; {gh} nguồn được tải gần nhất bởi server tự động",
                          "Mỗi lần tải ghi URL, thời điểm, mã băm sha256, máy tải; nhật ký chỉ thêm dòng, không ghi đè.")
            st.dataframe(ms.rename(columns={"source": "Nguồn", "so_lan_tai": "Số lần tải", "lan_dau": "Lần đầu",
                                            "lan_gan_nhat": "Gần nhất", "may_tai_gan_nhat": "Máy tải",
                                            "http_gan_nhat": "HTTP", "dung_luong_mb": "MB"}),
                         hide_index=True, use_container_width=True, height=320,
                         column_config={"MB": st.column_config.NumberColumn(format="%.1f")})
        except Exception as e:  # mang loi: khong lam hong trang
            st.warning(f"Không đọc được manifest: {e}")

# ============================== Dinh nghia va nguon ==============================
with tab_def:
    st.markdown("""
**Đơn vị thời gian.** Tuần MMWR (Chủ nhật – thứ Bảy), ghi bằng ngày thứ Bảy kết thúc tuần. Mùa cúm từ tuần MMWR 40
(đầu tháng 10) đến tuần 39 năm sau; *tuần trong mùa* = 1 ở tuần 40.

**Mức nền.** Trung bình + 2 độ lệch chuẩn của ILI ở các tuần không có cúm (xét nghiệm dương tính < 2%) của tối đa 3
mùa trước, bỏ 2009-10 và 2020-21. Bang thiếu ILINet ở mùa đang xét dùng cấp cứu NSSP.

**Khởi phát.** Tuần đầu của 3 tuần liên tiếp tín hiệu ≥ mức nền; từ mùa 2016-17 tuần đó phải có xét nghiệm dương
tính cúm ≥ 2% (thiếu thì lấy trung vị các bang cùng vùng HHS). **Đỉnh**: tuần ILI cao nhất của mùa đã kết thúc.
**Độ nặng**: đỉnh tỷ lệ nhập viện NHSN /100.000 dân (từ 2021-22). **Giai đoạn mùa**: chưa bắt đầu, đang lên, đỉnh,
đang giảm (mùa đang diễn ra chưa có đỉnh nên sau khởi phát là *đang lên*).

**Mức CDC và mức cảnh báo.** Mức CDC 0–4 (rất thấp … rất cao) tính từ tỷ lệ nhập viện và ngưỡng riêng từng bang của CDC.
Mức cảnh báo 3 bậc: Thấp = rất thấp/thấp, Trung bình = trung bình, Cao = cao/rất cao. Dự báo: Cao khi xác suất
vượt mức Cao ≥ ngưỡng Youden của mô hình, Trung bình khi ≥ nửa ngưỡng (mức của mô hình, không phải mức CDC).

**Roll-up.** Toàn quốc và vùng: tỷ lệ nhập viện = tổng ca / tổng dân số 2020 × 100.000; ILI, cấp cứu, xét nghiệm, độ
ẩm = trung bình gia quyền dân số trên các bang có số liệu. Mức CDC toàn quốc dùng ngưỡng 'USA' của CDC; cấp vùng không có
ngưỡng chính thức.

**Số liệu sơ bộ.** 4 tuần gần nhất, CDC còn sửa khi bệnh viện báo cáo bổ sung: vẽ nét đứt, có nhãn "sơ bộ".
**Giả lập.** Kịch bản what-if về độ phủ vaccine là số giả lập, vẽ nét đứt có nhãn "Giả lập".

**Cách đọc.** Bản đồ ô: mỗi bang một ô bằng nhau, xếp gần đúng vị trí địa lý. Mức cảnh báo luôn kèm biểu tượng và chữ
(○ Thấp, ◐ Trung bình, ● Cao). Rate ratio vẽ trên trục log (1 = không liên hệ). Tiêu đề mỗi biểu đồ là câu kết luận,
tính lại từ số liệu mỗi lần cập nhật.
""")
    dsrc = b.dim_source
    if ui.need(dsrc, "danh mục nguồn dữ liệu"):
        cols = [x for x in ("source_name", "provider", "dataset_id", "frequency", "update_rule", "first_period",
                            "last_period", "license") if x in dsrc]
        ui.conclusion(f"{len(dsrc)} nguồn dữ liệu: đơn vị cung cấp, tần suất, quy tắc cập nhật và khoảng thời gian có số liệu")
        dsrc = dsrc[cols].copy()
        for col in ("source_name", "provider", "frequency", "update_rule", "license"):
            if col in dsrc:
                dsrc[col] = dsrc[col].map(lambda v: _VI.get(v, v))
        st.dataframe(dsrc.rename(columns={"source_name": "Nguồn", "provider": "Cung cấp", "dataset_id": "Mã bộ dữ liệu",
                                                "frequency": "Tần suất", "update_rule": "Quy tắc cập nhật",
                                                "first_period": "Từ", "last_period": "Đến", "license": "Giấy phép"}),
                     hide_index=True, use_container_width=True)
