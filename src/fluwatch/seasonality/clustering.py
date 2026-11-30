import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from fluwatch.seasonality.milestones import *


MIN_WEEKS = 45
MIN_SEASONS = 6
N_PERM = 5000


def _zscore(s: pd.Series):
    std = s.std()
    if pd.isna(std) or std == 0:
        return s - s.mean()
    return (s - s.mean()) / std


def state_curves(df: pd.DataFrame, min_weeks: int = MIN_WEEKS, min_seasons: int = MIN_SEASONS):
    completed = get_completed_seasons(df)
    work = df[~df['is_preliminary'].fillna(False)].copy() if 'is_preliminary' in df.columns else df.copy()
    work = work[work['season'].isin(completed) & (work['season_week'] <= 52)].copy()
    valid_weeks = work.groupby(['state', 'season'])['ili_pct'].transform('count')
    work = work[valid_weeks >= min_weeks].copy()
    work.loc[
        (work['season'] == '2019-20') & (work['season_week'] > COVID_1920_MAX_SEASON_WEEK),
        'ili_pct',
    ] = np.nan
    work['ili_z'] = work.groupby(['state', 'season'])['ili_pct'].transform(_zscore)
    n_seasons = work.dropna(subset=['ili_z']).groupby('state')['season'].nunique()
    work = work[work['state'].isin(n_seasons[n_seasons >= min_seasons].index)]

    pivot_curve = work.pivot_table(index='state', columns='season_week', values='ili_z', aggfunc='mean')
    pivot_curve = pivot_curve.interpolate(axis=1, limit_direction='both').dropna(how='all')

    row_means = pivot_curve.mean(axis=1)
    row_stds = pivot_curve.std(axis=1).replace(0, 1)
    z_curves = pivot_curve.sub(row_means, axis=0).div(row_stds, axis=0).fillna(0)

    return z_curves


def _haversine_km(lat: np.ndarray, lon: np.ndarray):
    la, lo = np.radians(lat)[:, None], np.radians(lon)[:, None]
    a = np.sin((la - la.T) / 2) ** 2 + np.cos(la) * np.cos(la.T) * np.sin((lo - lo.T) / 2) ** 2
    return 2 * 6371 * np.arcsin(np.sqrt(a))


def geographic_coherence(labels: np.ndarray, lat: np.ndarray, lon: np.ndarray, k_nn: int = 3, seed: int = 2026):
    d = _haversine_km(lat, lon)
    np.fill_diagonal(d, np.inf)
    nn = np.argsort(d, axis=1)[:, :k_nn]

    def agree(lab: np.ndarray) -> float:
        return float((lab[nn] == lab[:, None]).mean())

    obs = agree(labels)
    rng = np.random.default_rng(seed)
    null = np.array([agree(rng.permutation(labels)) for _ in range(N_PERM)])
    return {
        'k_nn': k_nn,
        'same_cluster_share': round(obs, 4),
        'null_share': round(float(null.mean()), 4),
        'p_value': round(float((np.sum(null >= obs) + 1) / (N_PERM + 1)), 6),
    }


def cluster_states(df: pd.DataFrame, k_range: range = range(2, 7), dim_state: pd.DataFrame | None = None, min_weeks: int = MIN_WEEKS, min_seasons: int = MIN_SEASONS):
    z_curves = state_curves(df, min_weeks=min_weeks, min_seasons=min_seasons)
    X = z_curves.values
    Z = linkage(X, method='ward')

    scores = {
        k: round(float(silhouette_score(X, fcluster(Z, t=k, criterion='maxclust'))), 4)
        for k in k_range
    }
    best_k = max(scores, key=scores.get)

    final_hier_labels = fcluster(Z, t=best_k, criterion='maxclust')
    kmeans_labels = KMeans(n_clusters=best_k, random_state=42, n_init=10).fit_predict(X) + 1

    cluster_df = pd.DataFrame({
        'state': pd.Series(z_curves.index, dtype='string'),
        'cluster_id': pd.Series(final_hier_labels, dtype='Int64'),
        'kmeans_cluster_id': pd.Series(kmeans_labels, dtype='Int64'),
        'peak_season_week': pd.Series(z_curves.idxmax(axis=1).to_numpy(), dtype='Int64'),
    })

    meta = {
        'best_k': int(best_k),
        'silhouette_scores': scores,
        'states': list(z_curves.index),
        'ari_ward_kmeans': round(float(adjusted_rand_score(final_hier_labels, kmeans_labels)), 4),
        'excluded_states': sorted(set(df['state'].dropna()) - set(z_curves.index)),
    }

    if dim_state is not None:
        ds = dim_state.copy()
        ds['_state_key'] = ds['state'].str.upper()
        ds = ds.drop_duplicates('_state_key').set_index('_state_key').reindex(z_curves.index.str.upper())

        if 'contiguous' in ds.columns:
            cont = ds['contiguous'].fillna(False).astype(bool).to_numpy()
        else:
            cont = ~ds.index.isin(['AK', 'HI'])

        valid_geo = cont & ds['lat'].notna().to_numpy() & ds['lon'].notna().to_numpy()
        if valid_geo.sum() > 3:
            meta['geography'] = geographic_coherence(
                final_hier_labels[valid_geo],
                ds['lat'].to_numpy(dtype=float)[valid_geo],
                ds['lon'].to_numpy(dtype=float)[valid_geo],
            )

    return cluster_df, Z, meta
