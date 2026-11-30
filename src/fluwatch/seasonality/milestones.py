import numpy as np
import pandas as pd


SEVERITY_FIRST_SEASON = '2021-22'
EXCLUDED_HIST_SEASONS = ('2009-10', '2020-21')
MIN_COMPLETED_SEASON_WEEK = 34
COVID_1920_MAX_SEASON_WEEK = 24
NON_FLU_LAB_THRESHOLD = 2.0
CDC_LEVEL_NAMES = ['rat_thap', 'thap', 'trung_binh', 'cao', 'rat_cao']
LAB_MIN_PCT = 2.0
LAB_FIRST_SEASON = '2016-17'


def get_completed_seasons(df: pd.DataFrame) -> set:
    work = df[~df['is_preliminary'].fillna(False)] if 'is_preliminary' in df.columns else df
    max_sw = work.groupby('season')['season_week'].max()
    return {
        s for s, sw in max_sw.items()
        if s not in EXCLUDED_HIST_SEASONS and pd.notna(sw) and sw >= MIN_COMPLETED_SEASON_WEEK
    }


def mask_sparse_ili(df: pd.DataFrame, max_missing_ratio=0.3):
    df = df.copy()
    missing_ratio = df.groupby(['state', 'season'])['ili_pct'].transform(lambda s: s.isna().mean())
    df.loc[missing_ratio > max_missing_ratio, 'ili_pct'] = np.nan
    return df


def lab_with_region_fill(df: pd.DataFrame, dim_state: pd.DataFrame | None = None) -> pd.Series:
    if dim_state is None:
        from fluwatch.warehouse.load import load_dim_state
        dim_state = load_dim_state()
    region = df['state'].map(dim_state.set_index('state')['hhs_region'])
    lab = pd.to_numeric(df['lab_pct_pos'], errors='coerce')
    med = lab.groupby([region, df['week']]).transform('median')
    return lab.fillna(med)


def prepare_signal(df: pd.DataFrame, max_missing_ratio=0.3, dim_state: pd.DataFrame | None = None):
    df = mask_sparse_ili(df, max_missing_ratio=max_missing_ratio)
    df['lab_eff'] = lab_with_region_fill(df, dim_state)
    df['signal_value'] = np.nan
    df['source'] = pd.Series(np.nan, index=df.index, dtype='object')

    has_ili = df.groupby(['state', 'season'])['ili_pct'].transform(lambda s: s.notna().any())
    df.loc[has_ili, 'signal_value'] = df.loc[has_ili, 'ili_pct']
    df.loc[has_ili, 'source'] = 'ili'

    has_nssp = (~has_ili) & df.groupby(['state', 'season'])['ed_pct_flu'].transform(
        lambda s: s.notna().any() and s.isna().mean() <= max_missing_ratio
    )
    df.loc[has_nssp, 'signal_value'] = df.loc[has_nssp, 'ed_pct_flu']
    df.loc[has_nssp, 'source'] = 'nssp'

    if 'rate_flu' in df.columns:
        has_nhsn = (~has_ili) & (~has_nssp) & df.groupby(['state', 'season'])['rate_flu'].transform(
            lambda s: s.notna().any() and s.isna().mean() <= max_missing_ratio
        ) & (df['season'] >= SEVERITY_FIRST_SEASON)
        df.loc[has_nhsn, 'signal_value'] = df.loc[has_nhsn, 'rate_flu']
        df.loc[has_nhsn, 'source'] = 'nhsn'

    return df


def get_non_flu_mask(df: pd.DataFrame, lab_threshold=2, min_consec=3, smooth_window=3):
    smooth_lab = df['lab_pct_pos'].rolling(window=smooth_window, center=True, min_periods=1).median()
    below = (smooth_lab < lab_threshold).fillna(False)

    run_id = (~below).cumsum()
    run_lengths = below.groupby(run_id).transform('sum')

    return below & (run_lengths >= min_consec)


def compute_baselines(df: pd.DataFrame, lab_threshold=2, min_consec=3, smooth_window=3):
    work = df[~df['is_preliminary'].fillna(False)] if 'is_preliminary' in df.columns else df
    work = work.sort_values(['state', 'season', 'season_week']).copy()
    seasons = sorted(work['season'].unique())

    col_by_source = {'ili': 'ili_pct', 'nssp': 'ed_pct_flu', 'nhsn': 'rate_flu'}
    records = []
    for (state, season), grp in work.groupby(['state', 'season'], sort=False):
        source = grp['source'].iloc[0]

        if season in EXCLUDED_HIST_SEASONS or pd.isna(source):
            records.append({
                'state': state,
                'season': season,
                'baseline': np.nan
            })
            continue

        prev_candidates = [s for s in seasons if s < season and s not in EXCLUDED_HIST_SEASONS]
        val_col = col_by_source.get(source, 'ili_pct')

        valid_samples = []
        for ps in reversed(prev_candidates):
            s_grp = work[(work['state'] == state) & (work['season'] == ps)]

            lab_mask = get_non_flu_mask(s_grp, lab_threshold, min_consec, smooth_window)
            s_vals = s_grp.loc[lab_mask, val_col].dropna()

            if len(s_vals) <= 5:
                cal_mask = s_grp['season_week'] >= 34
                s_vals = s_grp.loc[cal_mask, val_col].dropna()

            if len(s_vals) > 5:
                valid_samples.append(s_vals)

            if len(valid_samples) == 3:
                break

        if valid_samples:
            sub = pd.concat(valid_samples)
            baseline = sub.mean() + 2 * sub.std(ddof=1)
        else:
            baseline = np.nan

        records.append({
            'state': state,
            'season': season,
            'baseline': baseline
        })

    return pd.DataFrame(records)


def _severity_label(grp: pd.DataFrame):
    valid_rate = grp['rate_flu'].dropna()
    if valid_rate.empty:
        return pd.NA
    peak_idx = valid_rate.idxmax()
    if 'cdc_level_name' in grp.columns and pd.notna(grp.loc[peak_idx, 'cdc_level_name']):
        return str(grp.loc[peak_idx, 'cdc_level_name'])
    if 'cdc_level' in grp.columns and pd.notna(grp.loc[peak_idx, 'cdc_level']):
        lvl = int(grp.loc[peak_idx, 'cdc_level'])
        if 0 <= lvl < len(CDC_LEVEL_NAMES):
            return CDC_LEVEL_NAMES[lvl]
    return pd.NA


def first_onset(values, lab, need_lab):
    for i in range(len(values) - 2):
        if values[i] and values[i + 1] and values[i + 2]:
            if need_lab and not (np.isnan(lab[i]) or lab[i] >= LAB_MIN_PCT):
                continue
            return i
    return None


def detect_season_milestones(df: pd.DataFrame, dim_state: pd.DataFrame | None = None):
    df_full = prepare_signal(df, dim_state=dim_state)
    df_full['week'] = pd.to_datetime(df_full['week'])
    if 'lab_eff' not in df_full.columns:
        df_full['lab_eff'] = df_full['lab_pct_pos'] if 'lab_pct_pos' in df_full.columns else np.nan

    df_conf = (
        df_full[~df_full['is_preliminary'].fillna(False)].copy()
        if 'is_preliminary' in df_full.columns
        else df_full.copy()
    )
    completed_seasons = get_completed_seasons(df_conf)
    baselines = compute_baselines(df_conf)

    df_full = df_full.merge(baselines, on=['state', 'season'], how='left')
    df_conf = df_conf.merge(baselines, on=['state', 'season'], how='left')
    conf_groups = {
        key: grp.sort_values('season_week')
        for key, grp in df_conf.groupby(['state', 'season'], sort=False)
    }

    summary_rows = []
    phase_frames = []

    for (state, season), full_grp in df_full.groupby(['state', 'season'], sort=False):
        full_grp = full_grp.sort_values('season_week').copy()
        baseline = full_grp['baseline'].iloc[0]
        source = full_grp['source'].iloc[0]
        is_completed = season in completed_seasons
        need_lab = (season >= LAB_FIRST_SEASON) and pd.notna(source) and (source == 'ili')

        onset_grp = (
            full_grp[full_grp['season_week'] <= COVID_1920_MAX_SEASON_WEEK]
            if season == '2019-20'
            else full_grp
        )
        onset_week = pd.NA
        onset_date = pd.NaT
        onset_lab = np.nan
        if not np.isnan(baseline):
            vals = onset_grp['signal_value'].to_numpy(dtype=float)
            labs = onset_grp['lab_eff'].to_numpy(dtype=float)
            idx = first_onset(vals >= baseline, labs, need_lab)
            if idx is not None:
                onset_week = int(onset_grp['season_week'].iloc[idx])
                onset_date = pd.Timestamp(onset_grp['week'].iloc[idx])
                onset_lab = float(labs[idx])

        conf_grp = conf_groups.get((state, season))
        peak_week = pd.NA
        peak_date = pd.NaT
        peak_value = np.nan
        severity = np.nan
        severity_level = pd.NA

        if is_completed and conf_grp is not None and not conf_grp.empty:
            peak_grp = (
                conf_grp[conf_grp['season_week'] <= COVID_1920_MAX_SEASON_WEEK]
                if season == '2019-20'
                else conf_grp
            )
            if need_lab:
                lab_ok = peak_grp['lab_eff'].isna() | (peak_grp['lab_eff'] >= LAB_MIN_PCT)
                valid_peak = peak_grp[peak_grp['signal_value'].notna() & lab_ok]
                if valid_peak.empty:
                    valid_peak = peak_grp[peak_grp['signal_value'].notna()]
            else:
                valid_peak = peak_grp[peak_grp['signal_value'].notna()]

            if not valid_peak.empty:
                peak_idx = valid_peak['signal_value'].idxmax()
                peak_value = round(float(valid_peak.loc[peak_idx, 'signal_value']), 4)
                peak_week = int(valid_peak.loc[peak_idx, 'season_week'])
                peak_date = pd.Timestamp(valid_peak.loc[peak_idx, 'week'])

            has_nhsn = season >= SEVERITY_FIRST_SEASON and conf_grp['rate_flu'].notna().any()
            if has_nhsn:
                severity = round(float(conf_grp['rate_flu'].max()), 4)
                severity_level = _severity_label(conf_grp)

        phases = []
        for sw in full_grp['season_week'].values:
            if pd.isna(baseline):
                phases.append(pd.NA)
            elif pd.isna(onset_week) or sw < onset_week:
                phases.append("chua_bat_dau")
            elif not is_completed:
                phases.append("dang_len")
            elif pd.notna(peak_week) and sw == peak_week:
                phases.append("dinh")
            elif pd.notna(peak_week) and sw < peak_week:
                phases.append("dang_len")
            else:
                phases.append("dang_giam")

        full_grp['season_phase'] = pd.Series(phases, index=full_grp.index, dtype='string')
        full_grp['ili_tren_muc_nen'] = np.where(
            (full_grp['source'] == 'ili').fillna(False),
            (full_grp['ili_pct'] - full_grp['baseline']).round(4),
            np.nan
        )
        phase_frames.append(
            full_grp[['state', 'week', 'epiweek', 'season', 'season_week', 'baseline', 'ili_tren_muc_nen', 'season_phase']]
        )

        summary_rows.append({
            'state': state,
            'season': season,
            'source': source if pd.notna(source) else pd.NA,
            'baseline': round(float(baseline), 4) if not np.isnan(baseline) else np.nan,
            'onset_week': onset_week,
            'onset_date': onset_date,
            'onset_lab_pct_pos': round(onset_lab, 2) if not np.isnan(onset_lab) else np.nan,
            'peak_week': peak_week,
            'peak_date': peak_date,
            'peak_value': peak_value,
            'severity': severity,
            'severity_level': severity_level,
        })

    all_pairs = df_full[['state', 'season']].drop_duplicates()
    season_milestones = all_pairs.merge(pd.DataFrame(summary_rows), on=['state', 'season'], how='left')

    season_milestones['state'] = season_milestones['state'].astype('string')
    season_milestones['season'] = season_milestones['season'].astype('string')
    season_milestones['source'] = season_milestones['source'].astype('string')
    season_milestones['severity_level'] = season_milestones['severity_level'].astype('string')
    season_milestones['baseline'] = pd.to_numeric(season_milestones['baseline'], errors='coerce').astype('float64')
    season_milestones['onset_week'] = pd.to_numeric(season_milestones['onset_week'], errors='coerce').astype('Int64')
    season_milestones['onset_date'] = pd.to_datetime(season_milestones['onset_date']).astype('datetime64[us]')
    season_milestones['onset_lab_pct_pos'] = pd.to_numeric(season_milestones['onset_lab_pct_pos'], errors='coerce').astype('float64')
    season_milestones['peak_week'] = pd.to_numeric(season_milestones['peak_week'], errors='coerce').astype('Int64')
    season_milestones['peak_date'] = pd.to_datetime(season_milestones['peak_date']).astype('datetime64[us]')
    season_milestones['peak_value'] = pd.to_numeric(season_milestones['peak_value'], errors='coerce').astype('float64')
    season_milestones['severity'] = pd.to_numeric(season_milestones['severity'], errors='coerce').astype('float64')

    season_milestones = season_milestones.sort_values(['state', 'season']).reset_index(drop=True)
    season_phase_df = pd.concat(phase_frames, ignore_index=True).sort_values(['state', 'week']).reset_index(drop=True)

    return season_milestones, season_phase_df
