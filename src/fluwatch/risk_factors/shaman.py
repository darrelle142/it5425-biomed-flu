"""Kiem chung Shaman et al. 2010 bang permutation test (ke hoach v2 muc 8; nhat ky Q14).

Voi moi bang (48 bang luc dia + DC) va moi mua co tuan khoi phat w (tu season_milestones cua TV3):
  quan sat = trung binh ah_anomaly cac tuan mua w-4 .. w-2 (2-4 tuan truoc khoi phat).
Gia thuyet 0: tuan khoi phat khong lien quan do am -> thay w bang tuan ngau nhien trong khoang tuan mua 5-30 cua
cung bang-mua. Thong ke T = trung binh quan sat tren moi bang-mua; p mot phia = P(T_null <= T_obs).

Luu y: Shaman 2010 xac dinh khoi phat tu tu vong do viem phoi va cum, nhom dung ILI, nen day la kiem chung gia thuyet
voi dinh nghia khoi phat khac. Moc cua TV3 da ap dung dieu kien xet nghiem duong tinh >= 2% (tu 2016-17), nen
khong con phai bo mua 2021-22 (ban tam truoc day bo mua nay vi 22 bang 'khoi phat' gia o tuan 40).
"""
import numpy as np
import pandas as pd

WINDOW = (2, 4)          # 2-4 tuan truoc khoi phat
NULL_WEEKS = (5, 30)     # tuan mua co the la khoi phat
N_PERM = 10000
SKIP_SEASONS = ()  # truoc day ("2021-22",) khi TV3 chua co dieu kien xet nghiem


def onset_pairs(milestones, weekly, states, excluded_seasons):
    m = milestones.copy()
    m["state"] = m["state"].astype(str)
    m["season"] = m["season"].astype(str)
    m = m[m["state"].isin(states) & ~m["season"].isin(tuple(excluded_seasons) + SKIP_SEASONS)]
    m = m[m["source"] == "ili"].dropna(subset=["onset_week"])
    m = m[m["onset_week"].between(NULL_WEEKS[0], NULL_WEEKS[1])]
    w = weekly[["state", "season", "season_week", "ah_anomaly"]].dropna()
    ah = {key: g.set_index("season_week")["ah_anomaly"] for key, g in w.groupby(["state", "season"])}
    return m[["state", "season", "onset_week"]].reset_index(drop=True), ah


def _window_mean(series, wk):
    idx = np.arange(wk - WINDOW[1], wk - WINDOW[0] + 1)
    v = series.reindex(idx)
    return v.mean() if v.notna().sum() == len(idx) else np.nan


def run(milestones, weekly, states, excluded_seasons, seed=2026):
    pairs, ah = onset_pairs(milestones, weekly, states, excluded_seasons)
    cand = np.arange(NULL_WEEKS[0], NULL_WEEKS[1] + 1)
    obs, table = [], []
    for r in pairs.itertuples():
        s = ah.get((r.state, r.season))
        if s is None:
            continue
        o = _window_mean(s, int(r.onset_week))
        null = np.array([_window_mean(s, c) for c in cand])
        if np.isnan(o) or np.isnan(null).any():
            continue
        obs.append(o)
        table.append(null)
    obs = np.array(obs)
    table = np.vstack(table)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, table.shape[1], size=(N_PERM, table.shape[0]))
    t_null = table[np.arange(table.shape[0]), pick].mean(axis=1)
    t_obs = obs.mean()
    p = (np.sum(t_null <= t_obs) + 1) / (N_PERM + 1)
    summary = dict(n_pairs=len(obs), n_states=pairs["state"].nunique(), t_obs=t_obs,
                   t_null_mean=t_null.mean(), t_null_q025=np.quantile(t_null, 0.025),
                   t_null_q975=np.quantile(t_null, 0.975), p_one_sided=p, share_obs_negative=(obs < 0).mean(),
                   skipped_seasons=",".join(SKIP_SEASONS))
    return summary, t_null, obs


# ---------------- Do nhay theo dinh nghia moc khoi phat (nhat ky Q17, chot truoc khi tinh) ----------------
# Cung du lieu tuan, cung phep kiem (run), chi doi bang moc khoi phat. Ket qua chinh la dinh nghia (a).
SENS_OLD_TAG = "v2026-11-28"   # file moc ban 24/11: muc nen theo lich (tuan mua >= 34 hoac <= 3) + dieu kien xet nghiem


def sensitivity(ms_official, weekly, states, excluded_seasons, seed=2026):
    """Bang do nhay Shaman theo 3 dinh nghia moc khoi phat:
      (a) chinh thuc: season_milestones hien hanh cua TV3 (muc nen theo tuan khong co cum + dieu kien xet nghiem);
      (b) ban 24/11: season_milestones.parquet trong tag SENS_OLD_TAG (muc nen theo lich + dieu kien xet nghiem);
      (c) muc nen nhu (a) nhung bo dieu kien xet nghiem (chi ILI): chay lai code TV3 voi LAB_FIRST_SEASON tat.
    (b) va (c) chi de xem ket luan co phu thuoc dinh nghia khong; khong dung de chon dinh nghia."""
    from huggingface_hub import hf_hub_download

    from fluwatch.seasonality import milestones as M
    from fluwatch.warehouse.load import HF_REPO, load_dim_state, load_flu_week

    old = pd.read_parquet(hf_hub_download(HF_REPO, "business/season_milestones.parquet",
                                          repo_type="dataset", revision=SENS_OLD_TAG))
    saved = M.LAB_FIRST_SEASON
    try:
        M.LAB_FIRST_SEASON = "9999-99"      # need_lab luon False -> khoi phat chi theo ILI (hoac NSSP)
        nolab, _ = M.detect_season_milestones(M.mask_sparse_ili(load_flu_week()), load_dim_state())
    finally:
        M.LAB_FIRST_SEASON = saved
    variants = [
        ("a", "Chính thức: mức nền theo tuần không có cúm + điều kiện xét nghiệm", ms_official),
        ("b", f"Bản 24/11 (tag {SENS_OLD_TAG}): mức nền theo lịch + điều kiện xét nghiệm", old),
        ("c", "Mức nền như (a), bỏ điều kiện xét nghiệm (chỉ ILI)", nolab),
    ]
    # Xet nghiem duong tinh o tuan khoi phat (bu trung vi vung HHS nhu TV3), de dem khoi phat "khong phai cum"
    f = load_flu_week()
    lab = M.lab_with_region_fill(f, load_dim_state())
    lab.index = pd.MultiIndex.from_arrays([f["state"].astype(str), f["season"].astype(str), f["season_week"]])
    rows = []
    for key, desc, ms in variants:
        s, _, _ = run(ms, weekly, states, excluded_seasons, seed=seed)
        pairs, _ = onset_pairs(ms, weekly, states, excluded_seasons)
        pairs = pairs[pairs["season"] >= M.LAB_FIRST_SEASON]
        lab_on = pd.Series([lab.get((r.state, r.season, int(r.onset_week)), np.nan) for r in pairs.itertuples()],
                           dtype=float)
        rows.append({"dinh_nghia": key, "mo_ta": desc, **{k: v for k, v in s.items() if k != "skipped_seasons"},
                     "n_tu_2016": len(pairs), "n_tu_2016_lab_duoi_2pct": int((lab_on < 2).sum())})
    return pd.DataFrame(rows)
