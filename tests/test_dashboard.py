"""Test nho cho phan TV6 (dashboard): ham tinh toan thuan, khong can du lieu that, mang hay Streamlit.

Chay: python -m pytest tests -q
"""
import numpy as np
import pandas as pd
import pytest

from fluwatch.dashboard import metrics as M
from fluwatch.dashboard import style as S
from fluwatch.dashboard import tiles as T
from fluwatch.warehouse.common import STATES


def test_tile_grid_covers_51_states_without_overlap():
    g = T.grid_frame()
    assert sorted(g["state"]) == sorted(STATES)
    assert not g.duplicated(["col", "row"]).any()
    assert g["col"].between(0, T.N_COLS - 1).all() and g["row"].between(0, T.N_ROWS - 1).all()


def test_number_formatting_is_vietnamese():
    assert S.num(1234.5, 1) == "1.234,5"
    assert S.pct(43.2) == "+43%" and S.pct(-5) == "−5%"
    assert S.delta(-5.4, 0, "%") == "-5%"            # dau tru ASCII cho st.metric
    assert S.pval(0.0004) == "p < 0,001" and S.pval(0.0347) == "p = 0,035"
    assert S.alert_badge("cao") == "● Cao" and S.alert_badge(None).endswith("Chưa có số liệu")


def test_level_from_rate_uses_up_to_inclusive():
    thr = {"very_low_max": 1.0, "low_max": 2.0, "moderate_max": 4.0, "high_max": 8.0}
    lv = M.level_from_rate(pd.Series([0.5, 1.0, 1.01, 4.0, 4.01, 9.0, np.nan]), thr)
    assert lv.tolist()[:6] == [0, 0, 1, 2, 3, 4]
    assert np.isnan(lv.iloc[6])


def _toy_fact():
    """2 bang x 2 mua, 3 tuan dau moi mua; ga dan so gap 3 ny."""
    rows = []
    for season, start in (("2024-25", "2024-10-05"), ("2025-26", "2025-10-04")):
        for k, w in enumerate(pd.date_range(start, periods=3, freq="7D")):
            for s, hosp, ili in (("ga", 30.0 * (k + 1), 2.0), ("ny", 10.0 * (k + 1), 4.0)):
                rows.append({"state": s, "week": w, "season": season, "season_week": k + 1, "hosp_flu": hosp,
                             "rate_flu": hosp / (300 if s == "ga" else 100) * 1e5 / 1e3, "ili_pct": ili,
                             "ed_pct_flu": np.nan, "lab_pct_pos": np.nan, "wval_mean": np.nan, "ah_anomaly": 0.0,
                             "abs_humidity": 5.0, "cdc_level": 3 if s == "ga" else 1, "is_preliminary": k == 2})
    fw = pd.DataFrame(rows)
    ds = pd.DataFrame({"state": ["ga", "ny"], "population": [300_000, 100_000], "hhs_region": [4, 2],
                       "state_name": ["Georgia", "New York"]})
    return fw, ds


def test_rollup_weights_by_population():
    fw, ds = _toy_fact()
    r = M.rollup(fw, ds, ["ga", "ny"])
    first = r.iloc[0]
    assert first["hosp_flu"] == 40
    assert first["rate_flu"] == pytest.approx(40 / 400_000 * 1e5)          # tong ca / tong dan so
    assert first["ili_pct"] == pytest.approx((2.0 * 3 + 4.0 * 1) / 4)       # gia quyen dan so
    assert first["n_high"] == 1 and bool(r["is_preliminary"].iloc[2])


def test_kpi_week_over_week_and_same_week_last_season():
    fw, ds = _toy_fact()
    r = M.rollup(fw, ds, ["ga", "ny"])
    k = M.kpi(r, "hosp_flu")
    assert k.week == pd.Timestamp("2025-10-18") and k.value == 120 and k.prev == 80
    assert k.wow == pytest.approx(50.0)
    assert k.last_season == 120 and k.yoy == pytest.approx(0.0)              # cung season_week mua truoc
    assert M.prev_season("2025-26") == "2024-25"


def test_season_week_date_matches_mmwr():
    assert M.season_week_date("2026-27", 1) == pd.Timestamp("2026-10-10")   # tuan MMWR 40 nam 2026
    assert M.season_week_date("2024-25", 19) == pd.Timestamp("2025-02-08")  # dinh mua 2024-25


def test_onset_progress_compares_same_week():
    ms = pd.DataFrame({
        "state": ["a", "b", "c"] * 3,
        "season": ["2023-24"] * 3 + ["2024-25"] * 3 + ["2025-26"] * 3,
        "onset_week": [3, 9, np.nan, 2, 4, 6, 1, 2, np.nan]})
    now, med, rank, n = M.onset_progress(ms, ["a", "b", "c"], "2025-26", by_week=4)
    assert now == 2 and med == pytest.approx(1.5) and rank == 1 and n == 3


def test_infer_thresholds_recovers_rule():
    rng = np.random.default_rng(0)
    p = rng.uniform(0, 0.2, 400)
    t = 0.07
    level = np.where(p >= t, "cao", np.where(p >= t / 2, "trung_binh", "thap"))
    fc = pd.DataFrame({"model": "full", "horizon": 1, "prob_exceed": p, "alert_level": level, "split": "live"})
    est = M.infer_thresholds(fc)[("full", 1)]
    assert abs(est - t) < 0.002


def test_split_prelim_keeps_dashed_segment_connected():
    pytest.importorskip("altair")
    from fluwatch.dashboard import charts as C
    df = pd.DataFrame({"season_week": [1, 2, 3, 4], "v": [1.0, 2, 3, 4], "season": "x",
                       "is_preliminary": [False, False, True, True]})
    out = C.split_prelim(df, "season_week", group="season")
    off, on = out[out["kind"] == "chính thức"], out[out["kind"] == "sơ bộ"]
    assert off["season_week"].tolist() == [1, 2]
    assert on["season_week"].tolist() == [2, 3, 4]                         # bat dau tu diem chinh thuc cuoi


def test_humidity_event_study_finds_planted_dip():
    rng = np.random.default_rng(1)
    rows, ms = [], []
    for i in range(30):
        s, onset = f"s{i}", int(rng.integers(10, 20))
        ms.append({"state": s, "season": "2018-19", "source": "ili", "onset_week": onset})
        for w in range(1, 34):
            dip = -0.5 if onset - 4 <= w <= onset - 2 else 0.0
            rows.append({"state": s, "season": "2018-19", "season_week": w, "ah_anomaly": dip + rng.normal(0, 0.05)})
    fw = pd.DataFrame(rows)
    fw.loc[len(fw)] = {"state": "s0", "season": "2019-20", "season_week": 1, "ah_anomaly": 0.0}  # mua hien tai
    es = M.humidity_event_study(fw, pd.DataFrame(ms), [f"s{i}" for i in range(30)], n_boot=50)
    assert es.attrs["window_mean"] == pytest.approx(-0.5, abs=0.05)
    assert es.loc[es["rel"] == 0, "mean"].abs().iloc[0] < 0.1


def test_parse_injection_report():
    md = "\n".join([
        "## Tổng hợp", "", "| Bộ dữ liệu | Số lỗi chèn | Bắt được | Recall | Nội bộ | Vi phạm mới | Báo động giả |",
        "| --- | --- | --- | --- | --- | --- | --- |", "| TV4 (`x`) | 285 | 233 | **81.8%** | 233 | 727 | 0 |", "",
        "## TV4", "Lỗi **không** bắt được:", "", "| error_id | error_type | state | week | column |",
        "| --- | --- | --- | --- | --- |", "| 22 | missing_random | ca | 2021-04-10 | num_ili |",
        "| 23 | missing_random | wy | 2017-08-05 | num_ili |", "", "## khac"])
    s = M.parse_injection_summary(md)
    assert s.iloc[0]["bat_duoc"] == "233" and s.iloc[0]["recall"] == "81.8%"
    assert M.injection_missed_columns(md) == {"num_ili": 2}
