"""Cau chuyen mua 2024-25 cho Chuong 6 va slide (TV6): mua nang nhat ke tu khi co NHSN, va neu he thong da chay
luc do thi can bo y te duoc canh bao truoc bao lau.

- So lieu mo ta: doc qua load_flu_week() cua TV2, moc mua cua TV3 (season_milestones.parquet).
- Canh bao hoi cuu: dung NGUYEN thu vien mo hinh cua TV5 (fluwatch.alerting, khong sua), nhung chi cho hoc cac mua
  TRUOC mua ke chuyen (2022-23, 2023-24), roi du bao cho 2024-25. Cach tinh som/muon giong backtest Chuong 5: canh bao
  o tuan so lieu t khi xac suat vuot muc Cao tuan sau >= nguong Youden. Khac Chuong 5: dung so lieu DA SUA (khong co
  so luc cong bo cho 2024-25 truoc 10/2024), nen la can tren cua thuc te.

    python -m fluwatch.dashboard.story      # ghi reports/tv6/cau_chuyen_2024_25.json, reports/figures/tv6_cau_chuyen_2024_25.png
Can scikit-learn (requirements.txt goc) va data/business/ (python scripts/download_data.py --samples).
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from fluwatch.dashboard import metrics as M
from fluwatch.dashboard import style as S

ROOT = Path(__file__).resolve().parents[3]
SEASON = "2024-25"


def retro_alerts(season: str = SEASON) -> tuple[pd.DataFrame, dict]:
    """Canh bao hoi cuu cho `season` bang mo hinh TV5 chi hoc cac mua truoc. Tra (bang x tuan, tom tat)."""
    from fluwatch.alerting.labels import build_labels
    from fluwatch.alerting.models import add_features, fit_all, predict_best
    from fluwatch.warehouse.load import load_flu_week

    ms = pd.read_parquet(ROOT / "data" / "business" / "season_milestones.parquet")
    df = add_features(build_labels(load_flu_week(), ms))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fitted = fit_all(df, train_last=M.prev_season(season))
    s = df[df["season"] == season].copy()
    p = predict_best(s, fitted, "y_exceed_1w")
    s["p1"], s["thr"], s["model_used"] = p["prob"], p["thr"], p["model"]
    s["high"] = pd.to_numeric(s["cdc_level"], errors="coerce") >= 3
    s["alert"] = s["p1"] >= s["thr"]
    rows = []
    for st, g in s.sort_values("week").groupby("state"):
        fh = g.loc[g["high"], "week"].min()
        fa = g.loc[g["alert"], "week"].min()
        rows.append({"state": st, "first_high": fh, "first_alert": fa,
                     "lead_weeks": (fh - fa).days / 7 if pd.notna(fh) and pd.notna(fa) else np.nan})
    ld = pd.DataFrame(rows)
    reached = ld[ld["first_high"].notna()]
    f1 = fitted[("y_exceed_1w", "base")]
    summary = {
        "season": season, "trained_through": M.prev_season(season),
        "train_seasons": sorted(df.loc[df["season"].between("2022-23", M.prev_season(season)), "season"].unique().tolist()),
        "n_train_base": int(f1["n_train"]), "threshold_base": float(f1["threshold"]),
        "states_reached_high": int(len(reached)),
        "states_alerted_by_first_high": int((reached["lead_weeks"] >= 0).sum()),
        "states_alerted_after_first_high": int((reached["lead_weeks"] < 0).sum()),
        "states_never_alerted": int(reached["first_alert"].isna().sum()),
        "lead_weeks_median": float(reached["lead_weeks"].median()),
        "lead_weeks_q25_q75": [float(reached["lead_weeks"].quantile(q)) for q in (0.25, 0.75)],
        "lead_counts": {str(int(k)): int(v) for k, v in reached["lead_weeks"].value_counts().sort_index().items()},
        "states_alerted_never_high": int((ld["first_high"].isna() & ld["first_alert"].notna()).sum()),
    }
    return s[["state", "week", "season_week", "p1", "thr", "model_used", "high", "alert"]], summary | {"_lead": ld}


def describe(b, season: str = SEASON) -> dict:
    """So lieu mo ta mua `season` (toan quoc) va so voi cac mua khac."""
    us = M.us_thresholds(b.thresholds)
    nat = M.rollup(b.fw, b.dim_state, sorted(b.dim_state["state"]), us)
    s = nat[nat["season"] == season]
    pk = s.loc[s["rate_flu"].idxmax()]
    others = nat[(nat["season"] >= "2022-23") & (nat["season"] != b.current_season)]
    peaks = others.groupby("season")["rate_flu"].max().sort_values(ascending=False)
    hosp = others.groupby("season")["hosp_flu"].sum()
    m = b.milestones[b.milestones["season"] == season]
    onset_med = float(m["onset_week"].median())
    hist = b.milestones[(b.milestones["season"] >= "2016-17") & (b.milestones["season"] < season)
                        & ~b.milestones["season"].isin(M.EXCLUDED_SEASONS)].groupby("season")["onset_week"].median()
    sev = b.milestones[(b.milestones["season"] >= "2021-22") & (b.milestones["season"] != b.current_season)]
    sev = sev.groupby("season")["severity"].median()
    # dot dau (dinh phu): cuc dai dia phuong truoc dinh chinh, sau do giam it nhat 10% truoc khi len lai
    v = s.set_index("week")["rate_flu"]
    w1 = None
    for i in range(2, len(v) - 2):
        wk = v.index[i]
        if wk >= pk["week"] or v.iloc[i] < v.iloc[i - 2:i + 3].max():
            continue
        trough = v[(v.index > wk) & (v.index < pk["week"])].min()
        if pd.notna(trough) and trough <= 0.9 * v.iloc[i] and (w1 is None or v.iloc[i] > w1["rate_flu"]):
            w1 = {"rate_flu": float(v.iloc[i]), "week": wk}
    return {
        "season": season,
        "peak_rate": float(pk["rate_flu"]), "peak_week": str(pk["week"].date()), "peak_season_week": int(pk["season_week"]),
        "peak_n_high": int(pk["n_high"]), "max_n_high": int(s["n_high"].max()),
        "first_wave_rate": w1["rate_flu"] if w1 is not None else None,
        "first_wave_week": str(w1["week"].date()) if w1 is not None else None,
        "peak_rank_nhsn": int(list(peaks.index).index(season) + 1), "n_seasons_nhsn": int(len(peaks)),
        "peak_rates_by_season": {k: round(float(v), 2) for k, v in peaks.items()},
        "hosp_total": int(hosp.get(season, 0)), "hosp_by_season": {k: int(v) for k, v in hosp.items()},
        "onset_median_week": onset_med, "onset_median_date": str(M.season_week_date(season, onset_med).date()),
        "onset_median_history": float(hist.median()), "onset_history_seasons": int(len(hist)),
        "severity_median": float(sev.get(season, np.nan)), "severity_by_season": {k: round(float(v), 2) for k, v in sev.items()},
        "us_high_threshold": float(us["moderate_max"]) if us else None,
        "weeks_us_high": int((s["cdc_level"] >= 3).sum()),
    }


def figure(b, desc: dict, alerts: pd.DataFrame, summ: dict, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    us = M.us_thresholds(b.thresholds)
    nat = M.rollup(b.fw, b.dim_state, sorted(b.dim_state["state"]), us)
    s = nat[nat["season"] == SEASON]
    x0 = s["week"].min()
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 7.6), sharex=True, gridspec_kw={"height_ratios": [1.35, 1]})
    for season, g in nat[(nat["season"] >= "2022-23") & (nat["season"] != b.current_season)].groupby("season"):
        if season == SEASON:
            continue
        xs = x0 + pd.to_timedelta((g["season_week"] - 1) * 7, unit="D")
        a1.plot(xs, g["rate_flu"], color="#BBBBBB", lw=1.4)
        top = g.loc[g["rate_flu"].idxmax()]
        a1.text(x0 + pd.Timedelta(days=7 * (int(top["season_week"]) - 1)), top["rate_flu"] + 0.3, season, fontsize=8,
                color="#888888", ha="center")
    a1.plot(s["week"], s["rate_flu"], color=S.OKABE["vermillion"], lw=2.8, label=SEASON)
    x1 = pd.Timestamp(f"{int(SEASON[:4]) + 1}-05-01")
    a1.axhline(desc["us_high_threshold"], color=S.INK, ls=(0, (3, 2)), lw=1)
    a1.text(x1 - pd.Timedelta(days=3), desc["us_high_threshold"] + 0.3,
            f"ngưỡng mức Cao toàn quốc {S.num(desc['us_high_threshold'], 2)}", ha="right", fontsize=8)
    pk = pd.Timestamp(desc["peak_week"])
    a1.annotate(f"đỉnh {S.date(pk)}: {S.num(desc['peak_rate'], 1)}/100.000\n{desc['peak_n_high']}/51 bang mức Cao",
                xy=(pk, desc["peak_rate"]), xytext=(pk + pd.Timedelta(days=24), desc["peak_rate"] - 1.5), fontsize=9,
                arrowprops={"arrowstyle": "-", "color": S.INK, "lw": 0.8})
    on = pd.Timestamp(desc["onset_median_date"])
    a1.axvline(on, color=S.OKABE["blue"], lw=1, ls=":")
    a1.text(on - pd.Timedelta(days=3), desc["peak_rate"] * 0.80, f"khởi phát\n(trung vị 51 bang)\ntuần {int(desc['onset_median_week'])}"
            f" · {S.date_short(on)}", ha="right", fontsize=8.5, color=S.OKABE["blue"])
    if desc.get("first_wave_week"):
        fw1 = pd.Timestamp(desc["first_wave_week"])
        a1.annotate(f"đợt 1: {S.date(fw1)}", xy=(fw1, desc["first_wave_rate"]),
                    xytext=(fw1 + pd.Timedelta(days=12), desc["first_wave_rate"] + 3.0), fontsize=8.5,
                    arrowprops={"arrowstyle": "-", "color": S.INK, "lw": 0.8})
    a1.set_ylabel("Nhập viện vì cúm / 100.000 dân\n(toàn quốc, mỗi tuần)")
    a1.set_ylim(0, desc["peak_rate"] * 1.12)

    hi = alerts.groupby("week")["high"].sum()
    led = summ["_lead"]
    weeks = sorted(alerts["week"].unique())
    cum_alert = [int((led["first_alert"] <= w).sum()) for w in weeks]
    cum_high = [int((led["first_high"] <= w).sum()) for w in weeks]
    a2.bar(hi.index, hi.values, width=5, color=S.OKABE["vermillion"], alpha=0.25, label="Số bang đang ở mức Cao")
    a2.step(weeks, cum_alert, where="post", color=S.OKABE["blue"], lw=2.4, label="Đã nhận cảnh báo (cộng dồn)")
    a2.step(weeks, cum_high, where="post", color=S.OKABE["vermillion"], lw=2.4, ls=(0, (5, 2)),
            label="Đã lên mức Cao (cộng dồn)")
    a2.set_ylabel("Số bang")
    a2.set_ylim(0, 54)
    a2.legend(loc="upper left", fontsize=8.5, frameon=False, title="Số bang", title_fontsize=8.5)
    a2.set_xlim(x0, x1)
    a2.xaxis.set_major_locator(mdates.MonthLocator())
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%m/%y"))
    title = (f"Mùa {SEASON} nặng nhất kể từ khi có NHSN (đỏ cam; các mùa khác: xám); mô hình chỉ học 2 mùa trước\n"
             f"vẫn cảnh báo {summ['states_alerted_by_first_high']}/{summ['states_reached_high']} bang trước hoặc đúng tuần "
             f"lên mức Cao (sớm trung vị {S.num(summ['lead_weeks_median'], 0)} tuần)")
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.text(0.01, 0.005, "Nguồn: NHSN qua Delphi (TV2 load_flu_week); khởi phát: TV3; mô hình: thư viện TV5 huấn luyện lại đến "
             f"{summ['trained_through']}. Số liệu đã sửa (không phải số lúc công bố) nên là cận trên của thực tế.",
             fontsize=7.5, color="#555555")
    fig.tight_layout(rect=(0, 0.025, 1, 0.93))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import os
    os.environ.setdefault("FLUWATCH_DASHBOARD_LOCAL", "1")
    from fluwatch.dashboard import datasource as DS
    b = DS.load_bundle(DS.resolve_version())
    desc = describe(b)
    alerts, summ = retro_alerts()
    out = {"data_version": b.version.label, "last_week": str(b.last_week.date()), "describe": desc,
           "retro_alert": {k: v for k, v in summ.items() if not k.startswith("_")}}
    (ROOT / "reports" / "tv6").mkdir(parents=True, exist_ok=True)
    p = ROOT / "reports" / "tv6" / "cau_chuyen_2024_25.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    summ["_lead"].to_csv(ROOT / "reports" / "tv6" / "canh_bao_hoi_cuu_2024_25.csv", index=False)
    figure(b, desc, alerts, summ, ROOT / "reports" / "figures" / "tv6_cau_chuyen_2024_25.png")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
