"""Tinh toan cho dashboard (khong import streamlit, kiem thu duoc): roll-up toan quoc -> vung -> bang, KPI,
cac bang tong hop cho tung trang va cau ket luan sinh tu so lieu.

Tieu de bieu do la cau ket luan (ke hoach v2 muc 9.2). Vi dashboard tu cap nhat moi tuan, cau ket luan duoc tinh tu
so lieu, khong viet cung, de luon dung voi phien ban du lieu dang hien.

Roll-up: ty le nhap vien = tong ca nhap vien / tong dan so cac bang co so lieu x 100.000; ILI, cap cuu, xet nghiem,
nuoc thai, do am = trung binh gia quyen dan so 2020 tren cac bang co so lieu tuan do. Muc CDC toan quoc tinh tu nguong
'USA' cua CDC; cap vung khong co nguong chinh thuc nen chi dem so bang o moi muc.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from fluwatch.dashboard import style as S

EXCLUDED_SEASONS = ("2009-10", "2020-21")   # 2009-10 chi tu 01/2010; 2020-21 khong co mua cum (COVID)
ROLL_MEAN_COLS = ["ili_pct", "ed_pct_flu", "lab_pct_pos", "wval_mean", "ah_anomaly", "abs_humidity"]


# ============================== Pham vi (bo loc chung) ==============================

@dataclass(frozen=True)
class Scope:
    """Toan quoc (region=None, state=None) -> vung HHS (region) -> bang (state)."""
    region: int | None = None
    state: str | None = None

    @property
    def kind(self) -> str:
        return "state" if self.state else ("region" if self.region else "us")

    def states(self, dim_state: pd.DataFrame) -> list[str]:
        if self.state:
            return [self.state]
        if self.region:
            return sorted(dim_state.loc[dim_state["hhs_region"] == self.region, "state"].astype(str))
        return sorted(dim_state["state"].astype(str))

    def label(self, dim_state: pd.DataFrame) -> str:
        if self.state:
            name = dim_state.set_index("state").loc[self.state, "state_name"]
            return f"{name} ({self.state.upper()})"
        if self.region:
            return S.region_label(self.region)
        return "Toàn quốc (50 bang + DC)"

    def short(self, dim_state: pd.DataFrame) -> str:
        if self.state:
            return str(dim_state.set_index("state").loc[self.state, "state_name"])
        if self.region:
            return f"Vùng {self.region}"
        return "Toàn quốc"


def plain(df: pd.DataFrame) -> pd.DataFrame:
    """Doi kieu nullable (Int64, boolean, string) sang kieu thuong de ve bieu do (Vega-Lite khong hieu pd.NA)."""
    out = df.copy()
    for c in out.columns:
        dt = out[c].dtype
        if isinstance(dt, pd.BooleanDtype):
            out[c] = out[c].astype("object").where(out[c].notna(), None)
        elif pd.api.types.is_extension_array_dtype(dt) and pd.api.types.is_numeric_dtype(dt):
            out[c] = out[c].astype("float64")
        elif isinstance(dt, pd.StringDtype):
            out[c] = out[c].astype("object").where(out[c].notna(), None)
    return out


# ============================== Roll-up ==============================

def level_from_rate(rate: pd.Series, thr: dict) -> pd.Series:
    """Muc CDC 0-4 tu ty le nhap vien va nguong ('Up to x' nghia la <= x, giong business.py cua TV2)."""
    cuts = [thr["very_low_max"], thr["low_max"], thr["moderate_max"], thr["high_max"]]
    r = pd.to_numeric(rate, errors="coerce")
    lvl = pd.Series(np.searchsorted(cuts, r.fillna(0).to_numpy(), side="left"), index=r.index, dtype="float64")
    return lvl.where(r.notna())


def us_thresholds(thresholds: pd.DataFrame | None) -> dict | None:
    if thresholds is None:
        return None
    t = thresholds[(thresholds["virus"] == "Influenza") & (thresholds["jurisdiction"].str.upper() == "USA")]
    return t.iloc[0][["very_low_max", "low_max", "moderate_max", "high_max"]].astype(float).to_dict() if len(t) else None


def rollup(fw: pd.DataFrame, dim_state: pd.DataFrame, states: list[str], us_thr: dict | None = None) -> pd.DataFrame:
    """Chuoi tuan cua mot pham vi. Mot bang: dung so cua bang (khop so CDC cong bo); nhieu bang: gop co trong so."""
    d = fw[fw["state"].isin(states)]
    lvl = pd.to_numeric(d["cdc_level"], errors="coerce").astype("float64")
    wk = d["week"]
    if len(states) == 1:
        keep = ["week", "season", "season_week", "rate_flu", "hosp_flu", "cdc_level", "is_preliminary",
                "wow_pct", "yoy_pct"] + ROLL_MEAN_COLS
        out = d[[c for c in keep if c in d]].copy()
        out["n_rate"] = out["rate_flu"].notna().astype(int)
        out["n_ili"] = out["ili_pct"].notna().astype(int)
        out["n_high"] = (lvl >= 3).astype(int).where(lvl.notna())
        out["n_mod"] = (lvl == 2).astype(int).where(lvl.notna())
        out["n_level"] = lvl.notna().astype(int)
        out["n_states"] = 1
        return plain(out.sort_values("week").reset_index(drop=True))

    pop = d["state"].map(dim_state.set_index("state")["population"]).astype("float64")
    res = {}
    for c in ROLL_MEAN_COLS:
        if c not in d:
            continue
        v = pd.to_numeric(d[c], errors="coerce")
        w = pop.where(v.notna())
        res[c] = (v * w).groupby(wk).sum(min_count=1) / w.groupby(wk).sum(min_count=1)
    hosp = pd.to_numeric(d["hosp_flu"], errors="coerce")
    res["hosp_flu"] = hosp.groupby(wk).sum(min_count=1)
    res["rate_flu"] = res["hosp_flu"] / pop.where(hosp.notna()).groupby(wk).sum(min_count=1) * 1e5
    res["n_high"] = (lvl >= 3).groupby(wk).sum()
    res["n_mod"] = (lvl == 2).groupby(wk).sum()
    res["n_level"] = lvl.notna().groupby(wk).sum()
    res["n_rate"] = d["rate_flu"].notna().groupby(wk).sum()
    res["n_ili"] = d["ili_pct"].notna().groupby(wk).sum()
    res["is_preliminary"] = S.as_bool(d["is_preliminary"]).groupby(wk).any()
    first = d.groupby("week")[["season", "season_week"]].first()
    out = pd.DataFrame(res).join(first).reset_index()
    out["n_states"] = len(states)
    out["cdc_level"] = level_from_rate(out["rate_flu"], us_thr) if us_thr else np.nan
    out = out.sort_values("week").reset_index(drop=True)
    out["wow_pct"] = out["rate_flu"].pct_change(fill_method=None) * 100
    out.loc[out["week"].diff() != pd.Timedelta(weeks=1), "wow_pct"] = np.nan
    return plain(out)


def same_week_last_season(series: pd.DataFrame, week: pd.Timestamp, col: str):
    """Gia tri cung tuan trong mua (season_week) cua mua truoc."""
    row = series[series["week"] == week]
    if row.empty:
        return np.nan
    season, sw = row["season"].iloc[0], row["season_week"].iloc[0]
    prev = prev_season(season)
    m = series[(series["season"] == prev) & (series["season_week"] == sw)]
    return float(m[col].iloc[0]) if len(m) and pd.notna(m[col].iloc[0]) else np.nan


def prev_season(season: str) -> str:
    y = int(str(season)[:4]) - 1
    return f"{y}-{str(y + 1)[2:]}"


@dataclass
class Kpi:
    col: str
    week: pd.Timestamp | None
    value: float
    prev: float
    last_season: float
    preliminary: bool

    @property
    def wow(self) -> float:
        """% thay doi so voi tuan truoc."""
        return (self.value / self.prev - 1) * 100 if self.prev and pd.notna(self.prev) and pd.notna(self.value) else np.nan

    @property
    def diff(self) -> float:
        return self.value - self.prev if pd.notna(self.prev) and pd.notna(self.value) else np.nan

    @property
    def yoy(self) -> float:
        ls = self.last_season
        return (self.value / ls - 1) * 100 if ls and pd.notna(ls) and pd.notna(self.value) else np.nan


def kpi(series: pd.DataFrame, col: str) -> Kpi:
    """Gia tri moi nhat co so lieu cua `col` (moi nguon co do tre rieng: NHSN co truoc ILINet 1 tuan)."""
    s = series.dropna(subset=[col])
    if s.empty:
        return Kpi(col, None, np.nan, np.nan, np.nan, False)
    last = s.iloc[-1]
    prev = series[series["week"] == last["week"] - pd.Timedelta(weeks=1)]
    prev_v = float(prev[col].iloc[0]) if len(prev) and pd.notna(prev[col].iloc[0]) else np.nan
    return Kpi(col, pd.Timestamp(last["week"]), float(last[col]), prev_v,
               same_week_last_season(series, last["week"], col), bool(last.get("is_preliminary") or False))


def weeks_rising(series: pd.DataFrame, col: str = "rate_flu") -> int:
    """So tuan tang lien tiep tinh den tuan moi nhat co so lieu."""
    v = series.dropna(subset=[col])[col].to_numpy()
    n = 0
    for i in range(len(v) - 1, 0, -1):
        if v[i] > v[i - 1]:
            n += 1
        else:
            break
    return n


# ============================== Giai doan mua, canh bao ==============================

def latest_phase(phase: pd.DataFrame | None, states: list[str]) -> tuple[pd.Timestamp | None, pd.Series]:
    """Giai doan mua o tuan moi nhat cua season_phase (TV3) cho cac bang trong pham vi."""
    if phase is None or phase.empty:
        return None, pd.Series(dtype="object")
    wk = phase["week"].max()
    p = phase[(phase["week"] == wk) & phase["state"].isin(states)]
    return pd.Timestamp(wk), p.set_index("state")["season_phase"]


def current_levels(fw: pd.DataFrame, week: pd.Timestamp) -> pd.DataFrame:
    """Muc CDC va muc canh bao 3 bac cua moi bang o mot tuan."""
    d = fw.loc[fw["week"] == week, ["state", "cdc_level", "rate_flu", "wow_pct", "is_preliminary", "ili_pct"]].copy()
    d["cdc_level"] = pd.to_numeric(d["cdc_level"], errors="coerce")
    d["alert"] = d["cdc_level"].map(lambda v: S.alert_of_level(v))
    return plain(d)


def live_forecast(forecast: pd.DataFrame | None) -> pd.DataFrame:
    """Du bao 'live' (mo hinh van hanh cua TV5) o tuan phat hanh moi nhat: bang x tam (1, 2)."""
    if forecast is None or forecast.empty:
        return pd.DataFrame()
    live = forecast[forecast["split"] == "live"] if "split" in forecast else forecast
    if live.empty:
        return pd.DataFrame()
    wk = live["week"].max()
    return plain(live[live["week"] == wk].copy())


def infer_thresholds(forecast: pd.DataFrame | None, split: str = "live") -> dict:
    """Nguong muc Cao cua tung (mo hinh, tam), suy tu chinh alert_forecast.parquet: TV5 gan 'cao' khi p >= t,
    'trung_binh' khi p >= t/2 (alerting/models.py). File khong luu t, va mo hinh van hanh tren Hugging Face co the
    khac models/*.joblib trong git, nen suy tu file du bao cho khop muc canh bao dang hien. Tra trung diem khoang."""
    out = {}
    if forecast is None or forecast.empty:
        return out
    a = forecast[forecast["split"] == split] if "split" in forecast else forecast
    for (m, h), g in a.dropna(subset=["prob_exceed"]).groupby(["model", "horizon"]):
        p, lv = g["prob_exceed"], g["alert_level"]
        lo = max([0.0] + [float(p[lv != "cao"].max())] * bool((lv != "cao").any())
                 + [2 * float(p[lv == "thap"].max())] * bool((lv == "thap").any()))
        hi = min([1.0] + [float(p[lv == "cao"].min())] * bool((lv == "cao").any())
                 + [2 * float(p[lv == "trung_binh"].min())] * bool((lv == "trung_binh").any()))
        out[(str(m), int(h))] = (lo + hi) / 2 if hi >= lo else hi
    return out


def evidence_sentence(fr: pd.DataFrame) -> str:
    """So ket qua cua nhom (forest_rows) voi chieu tac dong trong bai bao (bang bang chung TV4)."""
    expect = {"ah": -1, "pm25": 1, "vax": -1, "holiday": -1}    # Shaman; Croft 2019; medRxiv 2025; Uc 2019
    name = {"ah": "độ ẩm", "pm25": "PM2.5", "vax": "vaccine", "holiday": "nghỉ lễ"}
    match, opposite, unclear = [], [], []
    for f, e in expect.items():
        g = fr[fr["factor"] == f]
        if g.empty:
            continue
        sig = g[g["sig"].str.startswith("KTC 95% không")]
        if (np.sign(np.log(sig["rr"])) == e).any():
            match.append(name[f])
        elif len(sig):
            opposite.append(name[f])
        else:
            unclear.append(name[f])
    parts = []
    if match:
        parts.append("khớp bài báo ở " + ", ".join(match))
    if opposite:
        parts.append("ngược chiều ở " + ", ".join(opposite)
                     + (" (tuần lễ ít lượt khám bệnh khác nên ILI% tăng)" if "nghỉ lễ" in opposite else ""))
    if unclear:
        parts.append("chưa đủ bằng chứng ở " + ", ".join(unclear))
    return ("So với nghiên cứu đã công bố, kết quả trên số liệu Mỹ " + "; ".join(parts) if parts
            else "Đối chiếu với nghiên cứu đã công bố")


def latest_onset_prob(forecast: pd.DataFrame | None) -> pd.DataFrame:
    """Xac suat khoi phat 2 tuan toi o tuan gan nhat co so (can ILI, nen tre hon du bao vuot nguong 1 tuan)."""
    if forecast is None or forecast.empty or "prob_onset" not in forecast:
        return pd.DataFrame()
    is_live = forecast["split"] == "live" if "split" in forecast else pd.Series(True, index=forecast.index)
    live = forecast[is_live & (forecast["horizon"] == 1) & forecast["prob_onset"].notna()]
    if live.empty:
        return pd.DataFrame()
    wk = live["week"].max()
    return plain(live[live["week"] == wk][["state", "week", "prob_onset"]].copy())


# ============================== Mua vu (TV3) ==============================

def season_curves(fw, dim_state, states, col, us_thr=None) -> pd.DataFrame:
    """Chuoi theo season_week cua moi mua cho pham vi (de chong cac mua)."""
    r = rollup(fw, dim_state, states, us_thr)
    r = r[~r["season"].isin(EXCLUDED_SEASONS[:1])]   # bo 2009-10 (chi tu 01/2010)
    return r[["week", "season", "season_week", col, "is_preliminary"]].dropna(subset=[col])


def baseline_for(milestones: pd.DataFrame | None, dim_state, states, season) -> float:
    """Muc nen ILI cua mua (TV3); nhieu bang thi trung binh gia quyen dan so cac bang co muc nen tu ILI."""
    if milestones is None:
        return np.nan
    m = milestones[(milestones["season"] == season) & milestones["state"].isin(states) & (milestones["source"] == "ili")]
    m = m.dropna(subset=["baseline"])
    if m.empty:
        return np.nan
    if len(states) == 1:
        return float(m["baseline"].iloc[0])
    w = m["state"].map(dim_state.set_index("state")["population"]).astype(float)
    return float(np.average(m["baseline"], weights=w))


def rank_at_week(curves: pd.DataFrame, col: str, season: str, season_week: int) -> tuple[int, int]:
    """Hang (1 = cao nhat) cua mua `season` tai tuan `season_week` so voi cac mua co so lieu cung tuan."""
    at = curves[(curves["season_week"] == season_week) & ~curves["season"].isin(EXCLUDED_SEASONS)]
    at = at.dropna(subset=[col]).drop_duplicates("season")
    if season not in set(at["season"]):
        return 0, len(at)
    order = at.sort_values(col, ascending=False)["season"].tolist()
    return order.index(season) + 1, len(order)


def onset_table(milestones: pd.DataFrame | None, states: list[str]) -> pd.DataFrame:
    """Moc mua theo mua cho pham vi. Mot bang: so cua bang; nhieu bang: trung vi va so bang da khoi phat."""
    if milestones is None:
        return pd.DataFrame()
    m = milestones[milestones["state"].isin(states) & ~milestones["season"].isin(EXCLUDED_SEASONS)]
    if len(states) == 1:
        cols = ["season", "source", "baseline", "onset_week", "onset_date", "peak_week", "peak_date", "peak_value",
                "severity"]
        return m[[c for c in cols if c in m]].sort_values("season", ascending=False).reset_index(drop=True)
    g = m.groupby("season")
    out = pd.DataFrame({
        "n_states": g["state"].nunique(),
        "n_onset": g["onset_week"].count(),
        "onset_week": g["onset_week"].median(),
        "onset_first": g["onset_week"].min(),
        "peak_week": g["peak_week"].median(),
        "peak_value": g["peak_value"].median(),
        "severity": g["severity"].median(),
    }).reset_index()
    return out.sort_values("season", ascending=False).reset_index(drop=True)


def onset_progress(milestones: pd.DataFrame | None, states: list[str], season: str, by_week: int):
    """So sanh cong bang cho mua dang dien ra (giong season_progress cua TV3): so bang da khoi phat den tuan `by_week`
    cua mua, so voi cung thoi diem cac mua truoc (tu 2016-17, co dieu kien xet nghiem). Tra (so bang mua nay, trung vi
    cac mua truoc, hang som (1 = nhieu bang nhat), so mua so sanh ke ca mua nay)."""
    if milestones is None:
        return 0, np.nan, 0, 0
    m = milestones[milestones["state"].isin(states) & (milestones["season"] >= "2016-17")
                   & ~milestones["season"].isin(EXCLUDED_SEASONS)]
    cnt = (m["onset_week"] <= by_week).groupby(m["season"]).sum()
    now = int(cnt.get(season, 0))
    hist = cnt.drop(index=season, errors="ignore")
    hist = hist[hist.index < season]
    rank = int((hist > now).sum()) + 1
    return now, float(hist.median()) if len(hist) else np.nan, rank, len(hist) + 1


def confirmed_by_week(fw: pd.DataFrame, season: str) -> int:
    """Tuan trong mua da xac nhan duoc khoi phat: moc khoi phat tinh tu ILI va can 3 tuan lien tiep tren muc nen, nen
    = tuan moi nhat CO ILI - 2 (ILINet cong bo cham hon NHSN mot tuan)."""
    s = fw[fw["season"] == season]
    if "ili_pct" in s:
        s = s[s["ili_pct"].notna()]
    sw = pd.to_numeric(s["season_week"], errors="coerce").max()
    return int(sw) - 2 if pd.notna(sw) else 0


def cluster_peaks(milestones: pd.DataFrame | None, cluster: pd.DataFrame | None, current: str) -> pd.Series:
    """Tuan dinh dien hinh moi cum: trung vi (theo bang) cua trung vi tuan dinh ILI cac mua da xong."""
    if milestones is None or cluster is None:
        return pd.Series(dtype=float)
    m = milestones[(milestones["source"] == "ili") & ~milestones["season"].isin(EXCLUDED_SEASONS + (current,))]
    per_state = m.groupby("state")["peak_week"].median()
    cl = cluster.set_index("state")["cluster_id"]
    return per_state.groupby(cl.reindex(per_state.index)).median()


CLUSTER_PALETTE = ["orange", "blue", "green", "purple", "sky"]    # Okabe-Ito, theo thu tu len dinh


def cluster_info(cluster: pd.DataFrame | None, milestones: pd.DataFrame | None, dim_state: pd.DataFrame,
                 current: str) -> pd.DataFrame:
    """Moi cum mot dong, xep theo tuan dinh dien hinh (som truoc): so bang, tuan dinh, vi do trung binh, nhan va mau.
    Nhan tinh tu so lieu (thu tu cum co the doi khi phan cum lai)."""
    if cluster is None or cluster.empty:
        return pd.DataFrame()
    pk = cluster_peaks(milestones, cluster, current)
    lat = dim_state.set_index("state")["lat"].astype(float)
    g = cluster.dropna(subset=["cluster_id"]).assign(cluster_id=lambda x: x["cluster_id"].astype(int))
    out = g.groupby("cluster_id").agg(n=("state", "nunique"), lat=("state", lambda s: lat.reindex(s).mean()))
    out["peak"] = [pk.get(k, np.nan) for k in out.index]
    out = out.sort_values(["peak", "lat"], na_position="last")
    out["color"] = [S.OKABE[CLUSTER_PALETTE[i % len(CLUSTER_PALETTE)]] for i in range(len(out))]
    out["label"] = [f"Cụm {k} · đỉnh khoảng tuần {S.num(p, 0)}" if pd.notna(p) else f"Cụm {k}"
                    for k, p in zip(out.index, out["peak"])]
    return out


def ili_vs_baseline(fw: pd.DataFrame, milestones: pd.DataFrame | None, season: str) -> pd.DataFrame:
    """Moi bang: tin hieu / muc nen o tuan moi nhat co tin hieu (ILI; NSSP voi bang thieu ILI) va tuan khoi phat cua
    mua (NaN = chua khoi phat). Day la chi bao khoi phat dung tren dashboard: >= 1 la tren muc nen, khoi phat khi
    tren muc nen 3 tuan lien tiep."""
    hv = heat_values(fw, milestones, season, "ratio")
    if hv.empty:
        return pd.DataFrame(columns=["state", "week", "ratio", "onset_week"])
    last = hv.sort_values("week").groupby("state").tail(1)[["state", "week", "value"]].rename(columns={"value": "ratio"})
    m = milestones[milestones["season"] == season][["state", "onset_week"]]
    return plain(last.merge(m, on="state", how="left").reset_index(drop=True))


def season_week_date(season: str, season_week) -> pd.Timestamp | None:
    """Ngay thu Bay ket thuc tuan `season_week` cua mua (tuan 1 = tuan MMWR 40 cua nam dau mua)."""
    if pd.isna(season_week):
        return None
    y = int(str(season)[:4])
    jan4 = pd.Timestamp(y, 1, 4)
    w1_end = jan4 + pd.Timedelta(days=(5 - jan4.weekday()) % 7)      # thu Bay ket thuc tuan MMWR 1
    return w1_end + pd.Timedelta(weeks=39 + int(season_week) - 1)


# ============================== Dia ly ==============================

def top_rising(fw: pd.DataFrame, week: pd.Timestamp, states: list[str], n: int = 10, min_prev: float = 1.0):
    """Bang tang nhanh nhat (% nhap vien so voi tuan truoc). Bo bang co rate tuan truoc < min_prev vi mau so nho
    lam % rat lon (tinh_hinh_tv2.md muc 3)."""
    d = fw[(fw["week"] == week) & fw["state"].isin(states)][["state", "rate_flu", "rate_flu_lag1", "wow_pct"]]
    d = d.dropna(subset=["wow_pct", "rate_flu_lag1"])
    d = d[d["rate_flu_lag1"] >= min_prev]
    return plain(d.sort_values("wow_pct", ascending=False).head(n).reset_index(drop=True))


def heat_values(fw: pd.DataFrame, milestones: pd.DataFrame | None, season: str, metric: str) -> pd.DataFrame:
    """Bang x tuan cua mot mua: 'ratio' = tin hieu / muc nen cua TV3 (ILI, hoac NSSP voi bang thieu ILI);
    'rate' = nhap vien /100k."""
    d = fw[fw["season"] == season][["state", "week", "season_week", "ili_pct", "ed_pct_flu", "rate_flu",
                                     "is_preliminary"]].copy()
    if metric == "rate":
        d["value"] = d["rate_flu"]
    else:
        if milestones is None:
            return pd.DataFrame()
        m = milestones[milestones["season"] == season][["state", "baseline", "source"]]
        d = d.merge(m, on="state", how="left")
        is_nssp = d["source"].eq("nssp").fillna(False).astype(bool).to_numpy()    # bang khong co moc: source = NA
        sig = np.where(is_nssp, d["ed_pct_flu"], d["ili_pct"])
        d["value"] = pd.to_numeric(pd.Series(sig, index=d.index), errors="coerce") / d["baseline"]
    return plain(d.dropna(subset=["value"]))


def state_order(dim_state, milestones, cluster, season, how: str) -> list[str]:
    """Thu tu bang cho heatmap: 'onset' (khoi phat som len tren), 'cluster', 'lat' (Nam -> Bac), 'hhs'."""
    ds = dim_state.set_index("state")
    states = list(ds.index)
    onset = {}
    if milestones is not None:
        onset = milestones[milestones["season"] == season].set_index("state")["onset_week"].to_dict()
    key_onset = lambda s: (onset.get(s) if pd.notna(onset.get(s, np.nan)) else 99, s)  # noqa: E731
    if how == "lat":
        return sorted(states, key=lambda s: ds.loc[s, "lat"])
    if how == "hhs":
        return sorted(states, key=lambda s: (ds.loc[s, "hhs_region"], key_onset(s)))
    if how == "cluster" and cluster is not None:
        cl = cluster.set_index("state")["cluster_id"].to_dict()
        return sorted(states, key=lambda s: (cl.get(s, 9), key_onset(s)))
    return sorted(states, key=key_onset)


def spearman(x, y) -> float:
    """He so Spearman (hang roi Pearson), khong can scipy."""
    d = pd.DataFrame({"x": x, "y": y}).dropna()
    if len(d) < 3:
        return np.nan
    return float(np.corrcoef(d["x"].rank(), d["y"].rank())[0, 1])


# ============================== Yeu to anh huong (TV4) ==============================

SHAMAN_WINDOW = (2, 4)       # nhu shaman.py cua TV4: 2-4 tuan truoc khoi phat
SHAMAN_ONSET = (5, 30)       # tuan khoi phat duoc xet


def humidity_event_study(fw, milestones, states, rel=range(-10, 7), n_boot=400, seed=2026) -> pd.DataFrame:
    """Trung binh ah_anomaly theo so tuan so voi tuan khoi phat (moc ILI cua TV3), cung dieu kien voi kiem chung
    Shaman cua TV4. KTC 95% bootstrap theo bang (cac mua cua mot bang khong doc lap)."""
    if milestones is None:
        return pd.DataFrame()
    m = milestones[milestones["state"].isin(states) & (milestones["source"] == "ili")
                   & ~milestones["season"].isin(EXCLUDED_SEASONS)].dropna(subset=["onset_week"])
    m = m[m["onset_week"].between(*SHAMAN_ONSET)]
    cur = fw["season"].max()
    m = m[m["season"] != cur]
    ah = fw[["state", "season", "season_week", "ah_anomaly"]].dropna()
    ah = ah.merge(m[["state", "season", "onset_week"]], on=["state", "season"])
    ah["rel"] = ah["season_week"] - ah["onset_week"]
    ah = ah[ah["rel"].between(min(rel), max(rel))]
    if ah.empty:
        return pd.DataFrame()
    piv = ah.pivot_table(index=["state", "season"], columns="rel", values="ah_anomaly")
    by_state = piv.groupby(level="state")
    sums = by_state.sum(min_count=1)
    cnts = by_state.count()
    mean = sums.sum() / cnts.sum()
    rng = np.random.default_rng(seed)
    st_idx = np.arange(len(sums))
    boots = []
    for _ in range(n_boot):
        pick = rng.choice(st_idx, size=len(st_idx), replace=True)
        boots.append(sums.iloc[pick].sum() / cnts.iloc[pick].sum())
    b = pd.DataFrame(boots)
    out = pd.DataFrame({"rel": mean.index.astype(int), "mean": mean.values,
                        "lo": b.quantile(0.025).values, "hi": b.quantile(0.975).values,
                        "n": cnts.sum().values})
    out.attrs["n_pairs"] = len(piv)
    out.attrs["n_states"] = piv.index.get_level_values("state").nunique()
    lo, hi = -SHAMAN_WINDOW[1], -SHAMAN_WINDOW[0]
    win = piv.loc[:, [c for c in piv.columns if lo <= c <= hi]]
    out.attrs["window_mean"] = float(win.mean(axis=1).mean())
    return out


def pre_onset_dry_share(fw, milestones, states, season) -> tuple[int, int]:
    """So bang (trong pham vi, mua `season`) co ah_anomaly trung binh 2-4 tuan truoc khoi phat < 0."""
    if milestones is None:
        return 0, 0
    m = milestones[(milestones["season"] == season) & milestones["state"].isin(states)].dropna(subset=["onset_week"])
    n_dry = n = 0
    for r in m.itertuples():
        a = fw[(fw["state"] == r.state) & (fw["season"] == season)
               & fw["season_week"].between(r.onset_week - SHAMAN_WINDOW[1], r.onset_week - SHAMAN_WINDOW[0])]
        v = pd.to_numeric(a["ah_anomaly"], errors="coerce").dropna()
        if len(v):
            n += 1
            n_dry += int(v.mean() < 0)
    return n_dry, n


def forest_rows(rr: pd.DataFrame | None) -> pd.DataFrame:
    """Hang cho forest plot (giong plots.forest cua TV4): do am, PM2.5 tre 0-4; vaccine, nghi le tu mo hinh tre 0."""
    if rr is None or rr.empty:
        return pd.DataFrame()
    # cung nhan voi LABELS trong risk_factors/nb_model.py (chep lai: dashboard khong can statsmodels)
    names = {"ah": "Độ ẩm tuyệt đối, độ chênh (+1 g/m³)", "pm25": "PM2.5 EPA, độ chênh (+10 µg/m³)",
             "vax": "Độ phủ vaccine mùa trước (+10 điểm %)", "holiday": "Tuần nghỉ lễ (có/không)"}
    rows = []
    for fac in ("ah", "pm25", "vax", "holiday"):
        g = rr[rr["factor"] == fac]
        if fac in ("vax", "holiday"):
            g = g[g["model"] == "nb_lag0"]
        for r in g.sort_values("lag_weeks").itertuples():
            lab = names[fac] + (f", trễ {r.lag_weeks} tuần" if fac in ("ah", "pm25") else "")
            sig = (r.ci_low > 1) or (r.ci_high < 1)
            rows.append({"factor": fac, "label": lab, "rr": r.rr, "ci_low": r.ci_low, "ci_high": r.ci_high,
                         "p_lr": r.p_lr, "sig": "KTC 95% không chứa 1" if sig else "KTC 95% chứa 1",
                         "group": {"ah": "Độ ẩm", "pm25": "PM2.5", "vax": "Vaccine", "holiday": "Nghỉ lễ"}[fac]})
    out = pd.DataFrame(rows)
    out["order"] = range(len(out))
    return out


def forest_sentence(fr: pd.DataFrame) -> str:
    """Giong tieu de forest plot cua TV4."""
    short = {"ah": "độ ẩm cao hơn", "pm25": "PM2.5 cao hơn", "vax": "độ phủ vaccine cao hơn", "holiday": "tuần nghỉ lễ"}
    sig = {}
    for r in fr.itertuples():
        if r.sig.startswith("KTC 95% không"):
            sig.setdefault(r.factor, "ILI thấp hơn" if r.rr < 1 else "ILI cao hơn")
    if not sig:
        return "Không yếu tố nào có liên hệ rõ với ILI sau khi kiểm soát bang, mùa và tuần trong mùa"
    parts = "; ".join(f"{short[k]} → {v}" for k, v in sig.items())
    nonsig = [short[k] for k in ("ah", "pm25", "vax", "holiday") if k not in sig and k in set(fr["factor"])]
    tail = f"; chưa thấy liên hệ rõ với {', '.join(nonsig)}" if nonsig else ""
    return f"Sau khi kiểm soát bang, mùa, tuần trong mùa: {parts}{tail}"


def whatif_series(whatif: pd.DataFrame | None, dim_state, states) -> pd.DataFrame:
    """Kich ban vaccine +10 diem % (TV4, gia lap): mot bang hoac gop gia quyen dan so."""
    if whatif is None or whatif.empty:
        return pd.DataFrame()
    w = whatif[whatif["state"].isin(states)]
    cols = ["value_base", "value_scenario", "value_scenario_lo", "value_scenario_hi"]
    if w.empty:
        return pd.DataFrame()
    if len(states) == 1:
        return plain(w[["week"] + cols].sort_values("week"))
    pop = w["state"].map(dim_state.set_index("state")["population"]).astype(float)
    g = {c: (w[c] * pop).groupby(w["week"]).sum() / pop.groupby(w["week"]).sum() for c in cols}
    return plain(pd.DataFrame(g).reset_index().sort_values("week"))


# ============================== Phuong phap (TV5) ==============================

def eval_table(model_eval: dict, target: str) -> pd.DataFrame:
    t = (model_eval.get("targets") or {}).get(target, {})
    rows = []
    for m, v in (t.get("models") or {}).items():
        hl = v.get("hosmer_lemeshow") or {}
        rows.append({"model": m, "auc": v.get("auc"), "auc_ci_low": v.get("auc_ci_low"),
                     "auc_ci_high": v.get("auc_ci_high"), "ap": v.get("average_precision"),
                     "brier": v.get("brier"), "hl_p": hl.get("p_df_g_minus_2")})
    out = pd.DataFrame(rows)
    for c in out.columns.drop("model", errors="ignore"):
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def calibration_points(model_eval: dict, target: str, model: str) -> pd.DataFrame:
    """Diem hieu chinh tu bang Hosmer-Lemeshow (10 nhom theo xac suat du bao) cua TV5."""
    try:
        tab = model_eval["targets"][target]["models"][model]["hosmer_lemeshow"]["table"]
    except (KeyError, TypeError):
        return pd.DataFrame()
    d = pd.DataFrame(tab)
    d["pred"] = d["exp"] / d["n"]
    d["obs_rate"] = d["obs"] / d["n"]
    # khoang Wilson 95% cho ty le quan sat
    z = 1.96
    p, n = d["obs_rate"], d["n"]
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    d["lo"], d["hi"] = (centre - half).clip(lower=0), (centre + half).clip(upper=1)
    return d


def youden_point(model_eval: dict, target: str, model: str) -> dict | None:
    try:
        a = model_eval["targets"][target]["models"][model]["at_train_threshold"]
    except (KeyError, TypeError):
        return None
    return {"fpr": 1 - a["specificity"], "tpr": a["sensitivity"], "threshold": a["threshold"],
            "ppv": a.get("ppv")}


def latest_completeness(fw: pd.DataFrame, n_weeks: int = 8) -> pd.DataFrame:
    """So bang co so lieu moi nguon o n tuan gan nhat (suc khoe du lieu: nguon nao tre, thieu)."""
    cols = {"rate_flu": "NHSN nhập viện", "ed_pct_flu": "NSSP cấp cứu", "ili_pct": "ILINet ILI",
            "lab_pct_pos": "Xét nghiệm (FluView)", "wval_mean": "Nước thải WVAL", "abs_humidity": "Thời tiết",
            "pm25_mean": "PM2.5"}
    wks = sorted(fw["week"].unique())[-n_weeks:]
    d = fw[fw["week"].isin(wks)]
    rows = []
    for c, lab in cols.items():
        if c not in d:
            continue
        cnt = d.groupby("week")[c].count()
        for w in wks:
            rows.append({"source": lab, "week": pd.Timestamp(w), "n_states": int(cnt.get(w, 0))})
    return pd.DataFrame(rows)


def injection_missed_columns(md: str) -> dict:
    """Dem cot cua cac loi KHONG bat duoc trong bang dau tien 'Lỗi **không** bắt được' (bo du lieu cua TV4)."""
    out: dict = {}
    lines = md.splitlines()
    try:
        i = next(k for k, line in enumerate(lines) if "không** bắt được" in line)
    except StopIteration:
        return out
    for line in lines[i + 1:]:
        if line.startswith("## ") or (out and not line.startswith("|")):
            break
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(cells) >= 5 and cells[0].isdigit():
            out[cells[4]] = out.get(cells[4], 0) + 1
    return out


def parse_injection_summary(md: str) -> pd.DataFrame:
    """Bang 'Tong hop' cua reports/data_quality/injection_test.md (TV2 sinh tu dong)."""
    rows = []
    take = False
    for line in md.splitlines():
        if line.startswith("## Tổng hợp"):
            take = True
            continue
        if take and line.startswith("## "):
            break
        if take and line.startswith("|") and not line.startswith("| ---") and "Bộ dữ liệu" not in line:
            cells = [c.strip().replace("**", "") for c in line.strip("|").split("|")]
            if len(cells) >= 7:
                rows.append({"bo_du_lieu": cells[0], "so_loi": cells[1], "bat_duoc": cells[2], "recall": cells[3],
                             "bao_dong_gia": cells[6]})
    return pd.DataFrame(rows)
