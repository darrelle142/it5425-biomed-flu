"""Cau chuyen mua dang dien ra cho Chuong 6 va slide (TV6): can bo y te doc dashboard o tuan moi nhat cua ban du lieu
(tag v2026-11-30-2: tuan 21/11/2026, tuan 7 cua mua 2026-27) theo thu tu cac trang, va nen doc canh bao the nao.

- Hien trang: cung cac ham cua cac trang dashboard (metrics.py, pham vi toan quoc): KPI, muc CDC, giai doan mua va
  khoi phat cua TV3, bang tang nhanh, du bao van hanh cua TV5 (alert_forecast.parquet) va lich su du bao trong mua.
- So sanh: describe() cho cac mua da xong (2022-23 khoi phat som nhat, 2024-25 nang nhat, 2025-26 mua truoc).
- Do tin cay cua canh bao: backtest Chuong 5 cua TV5 (mua kiem tra 2025-26, so lieu dung nhu luc cong bo; khong
  tinh lai): backtest_2025_26.parquet, backtest_alert_lead.csv.

    python -m fluwatch.dashboard.story      # ghi reports/tv6/cau_chuyen_<mua>.json, reports/figures/tv6_cau_chuyen_<mua>.png
Can matplotlib va data/business/ (python scripts/download_data.py --samples).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from fluwatch.dashboard import metrics as M
from fluwatch.dashboard import style as S

ROOT = Path(__file__).resolve().parents[3]
REFERENCE = ("2022-23", "2024-25", "2025-26")   # khoi phat som nhat, nang nhat (NHSN du 51 bang), mua truoc
LAST_WEEK_SHOWN = 21                              # hinh: tuan 1-21 cua mua (den cuoi thang 2)


def forecast_history(b, season: str) -> pd.DataFrame:
    """Moi tuan dich cua mua (ke ca tuan chua den), theo tam 1 va 2 tuan: so bang du bao muc Cao va tong xac suat
    (ky vong so bang that su vuot muc Cao), nhu bieu do lich su du bao cua trang Canh bao."""
    af = b.forecast
    a = af[(af["target_week"] >= M.season_week_date(season, 1)) & af["prob_exceed"].notna()]
    return (a.groupby(["horizon", "target_week"])
             .agg(n_cao=("alert_level", lambda x: int((x == "cao").sum())), expected=("prob_exceed", "sum"))
             .reset_index())


def current(b) -> dict:
    """Mua dang dien ra o tuan moi nhat: dung cac so ma trang dashboard hien thi (pham vi toan quoc)."""
    season, last = b.current_season, b.last_week
    us = M.us_thresholds(b.thresholds)
    states = sorted(b.dim_state["state"])
    nat = M.rollup(b.fw, b.dim_state, states, us)
    s = nat[nat["season"] == season]
    kr, ki = M.kpi(nat, "rate_flu"), M.kpi(nat, "ili_pct")
    sw = int(s.loc[s["week"] == last, "season_week"].iloc[0])
    cr = M.season_curves(b.fw, b.dim_state, states, "rate_flu", us)
    same = cr[(cr["season_week"] == sw) & (cr["season"] >= "2022-23")].set_index("season")["rate_flu"]   # NHSN du 51 bang
    ci = M.season_curves(b.fw, b.dim_state, states, "ili_pct", us)
    swi = int(ci.loc[ci["season"] == season, "season_week"].max())
    ili_other = ci[(ci["season_week"] == swi) & (ci["season"] != season) & ~ci["season"].isin(M.EXCLUDED_SEASONS)]
    lv = M.current_levels(b.fw, last)
    _, ph = M.latest_phase(b.phase, states)
    conf = M.confirmed_by_week(b.fw, season)
    n_on, hist_med, rank, n_cmp = M.onset_progress(b.milestones, states, season, conf)
    iv = M.ili_vs_baseline(b.fw, b.milestones, season)
    soon = iv[iv["onset_week"].isna() & (iv["ratio"] >= 1)]
    m = b.milestones[b.milestones["season"] == season].dropna(subset=["onset_week"])
    ds_ = b.dim_state.set_index("state")
    lc = m[m["state"].map(S.as_bool(ds_["contiguous"])).fillna(False).astype(bool)]
    tr = M.top_rising(b.fw, last, states)
    fc = M.live_forecast(b.forecast)
    issue = pd.Timestamp(fc["week"].max())
    by_h = {}
    for h, g in fc.groupby("horizon"):
        by_h[str(int(h))] = {
            "target_week": str((issue + pd.Timedelta(weeks=int(h))).date()),
            "levels": {k: int(v) for k, v in g["alert_level"].value_counts().items()},
            "expected_high": round(float(g["prob_exceed"].sum()), 1),
            "models": {k: int(v) for k, v in g["model"].value_counts().items()},
            "top": [[r.state.upper(), round(float(r.prob_exceed), 3)] for r in g.nlargest(4, "prob_exceed").itertuples()]}
    past = forecast_history(b, season)
    past = past[past["target_week"] <= last]
    first = int(m["onset_week"].min())
    return {
        "season": season, "last_week": str(last.date()), "season_week": sw,
        "preliminary_from": str(b.prelim_from.date()) if b.prelim_from is not None else None,
        "rate": {"week": str(kr.week.date()), "value": round(kr.value, 2), "prev": round(kr.prev, 2),
                 "wow_pct": round(kr.wow, 1), "last_season_same_week": round(kr.last_season, 2),
                 "x_last_season": round(kr.value / kr.last_season, 1), "weeks_rising": M.weeks_rising(s),
                 "us_cdc_level": int(s.loc[s["week"] == last, "cdc_level"].iloc[0]),
                 "same_week_nhsn_seasons": {k: round(float(v), 2) for k, v in same.sort_values(ascending=False).items()}},
        "ili": {"week": str(ki.week.date()), "value": round(ki.value, 2), "season_week": swi,
                "rank_same_week": list(M.rank_at_week(ci, "ili_pct", season, swi)),
                "median_other_seasons": round(float(ili_other["ili_pct"].median()), 2)},
        "cdc_levels": {str(int(k)): int(v) for k, v in lv["cdc_level"].value_counts().sort_index().items()},
        "alert_levels_now": {k: int(v) for k, v in lv["alert"].value_counts().items()},
        "highest_rate_now": [[r.state.upper(), round(float(r.rate_flu), 2)] for r in lv.nlargest(3, "rate_flu").itertuples()],
        "phase": {k: int(v) for k, v in ph.value_counts().items()},
        "onset": {"confirmed_by_week": conf, "n": n_on, "history_median": hist_med, "rank": rank, "n_seasons": n_cmp,
                  "first_week": first, "first_week_states": sorted(m.loc[m["onset_week"] == first, "state"].str.upper()),
                  "hhs_regions": int(m["state"].map(ds_["hhs_region"]).nunique()),
                  "ili_week": str(iv["week"].max().date()), "ili_above_baseline_not_onset": int(len(soon))},
        "rho_lat": {"n": int(len(lc)), "rho": round(float(M.spearman(lc["state"].map(ds_["lat"]), lc["onset_week"])), 3),
                    "rho_pooled_tv3": (b.insights or {}).get("spread_direction", {}).get("rho_lat")},
        "top_rising": [[r.state.upper(), round(float(r.wow_pct))] for r in tr.head(4).itertuples()],
        "forecast": {"issue_week": str(issue.date()), "trained_through": sorted(fc["trained_through"].dropna().unique()),
                     "by_horizon": by_h},
        "forecast_history": {str(int(h)): {"n_target_weeks": int(len(g)), "mean_n_cao": round(float(g["n_cao"].mean()), 1),
                                           "max_n_cao": int(g["n_cao"].max())} for h, g in past.groupby("horizon")},
        "actual_high_max": int(s["n_high"].max()),
    }


def backtest_alerts(b, season: str | None = None) -> tuple[pd.DataFrame, dict]:
    """Canh bao cua backtest Chuong 5 (TV5, so lieu dung nhu luc cong bo). Tra (bang x tuan, tom tat)."""
    test = b.model_eval.get("test_season")
    season = season or test
    if b.backtest is None or b.backtest_lead is None or test != season:
        raise SystemExit(f"Can backtest_2025_26.parquet va backtest_alert_lead.csv cua mua {season} "
                         f"(model_eval.json: test_season = {test}).")
    s = b.backtest[["state", "week", "season_week", "cdc_level", "p1_best_asof", "thr_best", "model_best"]].copy()
    s["high"] = pd.to_numeric(s["cdc_level"], errors="coerce") >= 3
    s["alert"] = s["p1_best_asof"] >= s["thr_best"]
    ld = b.backtest_lead
    reached = ld[ld["first_high"].notna()]
    summary = {
        "season": season, "trained_through": M.prev_season(season),
        "source": "backtest Chuong 5 (backtest_2025_26.parquet, backtest_alert_lead.csv), so lieu dung nhu luc cong bo",
        "states_reached_high": int(len(reached)),
        "states_alerted_by_first_high": int((reached["lead_weeks"] >= 0).sum()),
        "states_alerted_after_first_high": int((reached["lead_weeks"] < 0).sum()),
        "states_never_alerted": int(reached["first_alert"].isna().sum()),
        "lead_weeks_median": float(reached["lead_weeks"].median()),
        "lead_counts": {str(int(k)): int(v) for k, v in reached["lead_weeks"].value_counts().sort_index().items()},
        "states_alerted_never_high": sorted(ld.loc[ld["first_high"].isna() & ld["first_alert"].notna(), "state"].str.upper()),
    }
    return s, summary | {"_lead": ld}


def describe(b, season: str) -> dict:
    """So lieu mo ta mot mua da xong (toan quoc) va so voi cac mua khac."""
    us = M.us_thresholds(b.thresholds)
    nat = M.rollup(b.fw, b.dim_state, sorted(b.dim_state["state"]), us)
    s = nat[nat["season"] == season]
    pk = s.loc[s["rate_flu"].idxmax()]
    others = nat[(nat["season"] >= "2022-23") & (nat["season"] != b.current_season)]
    peaks = others.groupby("season")["rate_flu"].max().sort_values(ascending=False)
    hosp = others.groupby("season")["hosp_flu"].sum()
    m = b.milestones[b.milestones["season"] == season]
    mo = m.dropna(subset=["onset_week"])
    onset_med = float(mo["onset_week"].median())
    sev = b.milestones[(b.milestones["season"] >= "2021-22") & (b.milestones["season"] != b.current_season)]
    sev = sev.groupby("season")["severity"].median()
    hi = s[s["cdc_level"] >= 3]
    ds_ = b.dim_state.set_index("state")
    cont = S.as_bool(ds_["contiguous"]).astype(bool)
    n_dry, n_dry_of = M.pre_onset_dry_share(b.fw, b.milestones, sorted(ds_.index[cont]), season)
    return {
        "season": season,
        "peak_rate": round(float(pk["rate_flu"]), 2), "peak_week": str(pk["week"].date()),
        "peak_season_week": int(pk["season_week"]), "peak_n_high": int(pk["n_high"]),
        "peak_rank_nhsn": int(list(peaks.index).index(season) + 1), "n_seasons_nhsn": int(len(peaks)),
        "hosp_total": int(hosp.get(season, 0)),
        "onset_median_week": onset_med, "onset_median_date": str(M.season_week_date(season, onset_med).date()),
        "weeks_onset_to_peak": int(pk["season_week"] - onset_med),
        "severity_median": round(float(sev.get(season, np.nan)), 2),
        "weeks_us_high": int(len(hi)),
        "pre_onset_dry_contiguous": [int(n_dry), int(n_dry_of)],
    }


def figure(b, cur: dict, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    season, last = cur["season"], pd.Timestamp(cur["last_week"])
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    us = M.us_thresholds(b.thresholds)
    nat = M.rollup(b.fw, b.dim_state, sorted(b.dim_state["state"]), us)
    s = nat[nat["season"] == season]
    w1 = M.season_week_date(season, 1)
    x0, x1 = w1 - pd.Timedelta(days=4), M.season_week_date(season, LAST_WEEK_SHOWN) + pd.Timedelta(days=4)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 7.6), sharex=True, gridspec_kw={"height_ratios": [1.35, 1]})

    # tren: nhap vien toan quoc, chong cac mua co NHSN du 51 bang theo tuan trong mua
    ymax = float(s["rate_flu"].max())
    for other, g in nat[(nat["season"] >= "2022-23") & (nat["season"] != season)].groupby("season"):
        g = g[g["season_week"] <= LAST_WEEK_SHOWN]
        a1.plot(w1 + pd.to_timedelta((g["season_week"] - 1) * 7, unit="D"), g["rate_flu"], color="#BBBBBB", lw=1.4)
        top = g.loc[g["rate_flu"].idxmax()]
        ymax = max(ymax, float(top["rate_flu"]))
        a1.text(w1 + pd.Timedelta(days=7 * (int(top["season_week"]) - 1)), top["rate_flu"] + 0.3, other, fontsize=8,
                color="#888888", ha="center")
    fin = s[~S.as_bool(s["is_preliminary"]).to_numpy()]
    tail = s[s["week"] >= fin["week"].max()]
    a1.plot(fin["week"], fin["rate_flu"], color=S.OKABE["vermillion"], lw=2.8)
    a1.plot(tail["week"], tail["rate_flu"], color=S.OKABE["vermillion"], lw=2.8, ls=(0, (2, 1.2)))
    r = cur["rate"]
    a1.annotate(f"{S.date(last)} (sơ bộ): {S.num(r['value'], 2)}/100.000\n"
                f"gấp {S.num(r['x_last_season'], 1)} lần cùng kỳ mùa trước",
                xy=(last, r["value"]), xytext=(last - pd.Timedelta(days=3), r["value"] + 5.2), fontsize=9,
                ha="center", va="bottom", arrowprops={"arrowstyle": "-", "color": S.INK, "lw": 0.8})
    thr = float(us["moderate_max"])
    a1.axhline(thr, color=S.INK, ls=(0, (3, 2)), lw=1)
    a1.text(x1 - pd.Timedelta(days=3), thr + 0.3, f"ngưỡng mức Cao toàn quốc {S.num(thr, 2)}", ha="right", fontsize=8)
    a1.set_ylabel("Nhập viện vì cúm / 100.000 dân\n(toàn quốc, mỗi tuần)")
    a1.set_ylim(0, ymax * 1.12)

    # duoi: so bang thuc te o muc Trung binh / Cao, so bang du bao muc Cao va ky vong so bang that su vuot
    d = b.fw[b.fw["season"] == season]
    lvl = pd.to_numeric(d["cdc_level"], errors="coerce")
    n_mod, n_high = (lvl == 2).groupby(d["week"]).sum(), (lvl >= 3).groupby(d["week"]).sum()
    a2.bar(n_mod.index, n_mod.values, width=5, color=S.OKABE["orange"], alpha=0.3,
           label="Thực tế: số bang mức Trung bình")
    a2.plot(n_high.index, n_high.values, color=S.OKABE["vermillion"], lw=2.4, marker="o", ms=3.5, zorder=4,
            clip_on=False, label="Thực tế: số bang mức Cao")
    fh = forecast_history(b, season)
    for h, ls in ((1, "-"), (2, (0, (4, 2)))):
        g = fh[fh["horizon"] == h]
        a2.plot(g["target_week"], g["n_cao"], color=S.OKABE["blue"], lw=1.8, ls=ls, marker="o", ms=3.5,
                label=f"Dự báo mức Cao trước {h} tuần")
    fut = cur["forecast"]["by_horizon"]
    xs = [pd.Timestamp(v["target_week"]) for v in fut.values()]
    ys = [v["expected_high"] for v in fut.values()]
    a2.scatter(xs, ys, marker="D", color=S.INK, s=24, zorder=5, label="Kỳ vọng số bang thật sự vượt mức Cao")
    for x, y in zip(xs, ys):
        a2.text(x + pd.Timedelta(days=3), y + 1.2, f"≈ {S.num(y, 0)}", fontsize=8.5)
    a2.axvline(last, color="#888888", lw=0.8, ls=":")
    a2.text(last - pd.Timedelta(days=2), 50, "số liệu\nmới nhất", ha="right", va="top", fontsize=8, color="#555555")
    a2.set_ylabel("Số bang")
    a2.set_ylim(0, 54)
    a2.legend(loc="upper right", fontsize=8.5, frameon=False)
    a2.set_xlim(x0, x1)
    a2.xaxis.set_major_locator(mdates.MonthLocator())
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%m/%y"))
    f2 = fut["2"]
    title = (f"Mùa {season} (đỏ cam) đến sớm: nhập viện tuần {S.date_short(last)} gấp {S.num(r['x_last_season'], 1)} "
             f"lần cùng kỳ mùa trước;\nmô hình báo {f2['levels'].get('cao', 0)}/51 bang mức Cao cho tuần "
             f"{S.date_short(pd.Timestamp(f2['target_week']))}, nhưng kỳ vọng chỉ khoảng {S.num(f2['expected_high'], 0)} "
             "bang thật sự vượt ngưỡng")
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.text(0.01, 0.005, "Nguồn: nhập viện NHSN (CDC, qua Delphi Epidata), mức CDC; dự báo vận hành của Chương 5 (mô hình "
             f"học đến {', '.join(cur['forecast']['trained_through'])}). Nét đứt: số sơ bộ (đỏ cam), dự báo trước 2 tuần "
             "(xanh); các mùa khác: xám.", fontsize=7.5, color="#555555")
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
    cur = current(b)
    _, bt = backtest_alerts(b)
    out = {"data_version": b.version.label, "last_week": str(b.last_week.date()), "current": cur,
           "reference": {s: describe(b, s) for s in REFERENCE},
           "alert_backtest": {k: v for k, v in bt.items() if not k.startswith("_")}}
    tag = cur["season"].replace("-", "_")
    (ROOT / "reports" / "tv6").mkdir(parents=True, exist_ok=True)
    p = ROOT / "reports" / "tv6" / f"cau_chuyen_{tag}.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    figure(b, cur, ROOT / "reports" / "figures" / f"tv6_cau_chuyen_{tag}.png")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
