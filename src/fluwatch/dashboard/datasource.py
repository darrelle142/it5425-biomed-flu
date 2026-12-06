"""Nguon du lieu cua dashboard: dong bo file tu Hugging Face, doc qua ham chung cua TV2.

- Mac dinh: phien ban moi nhat tren Hugging Face (`DragonBornRay/FluDataset`, nhanh main). Server tu dong cua TV1
  chay moi thu Bay; dashboard kiem tra phien ban moi moi 10 phut nen tu cap nhat, khong phai sua code.
- Khoa dung ban so lieu (vd. khi thuyet trinh): bien moi truong FLUWATCH_HF_REVISION=v2026-11-26, hoac secret
  HF_REVISION tren Streamlit Cloud, hoac `python pipelines/06_dashboard.py --revision v2026-11-26`.
- FLUWATCH_DASHBOARD_LOCAL=1 (`06_dashboard.py --local`): khong tai gi, doc data/business/ dang co tren may.

File tai ve dat vao data/business/ (giong `python scripts/download_data.py --samples`), roi:
- bang x tuan, bang, tuan: doc bang load_flu_week(), load_dim_state(), load_dim_time() cua TV2;
- file ket qua cua TV3, TV4, TV5: doc thang theo hop dong docs/ke_hoach.md muc 4.2 (cung ten file, cung ten cot);
- ket qua phan tich da commit trong git (reports/tv4/, reports/data_quality/): doc tu repo.
Module nay khong import streamlit, de kiem thu va dung lai trong script (vd. so lieu cho Chuong 6, slide).
"""
from __future__ import annotations

import json
import logging
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from fluwatch.dashboard import style as S
from fluwatch.warehouse import load as wl

log = logging.getLogger(__name__)

ROOT = wl.ROOT
DATA = ROOT / "data"
BUSINESS = wl.BUSINESS
REPORTS = ROOT / "reports"
REPO = os.environ.get("HF_REPO", "DragonBornRay/FluDataset")

# File tren Hugging Face can cho dashboard (khong tai fluwatch.duckdb, 15 MB, dashboard khong dung)
HF_FILES = [
    "business/_business_meta.json",
    "business/fact_flu_week.parquet", "business/dim_state.parquet", "business/dim_time.parquet",
    "business/dim_source.parquet", "business/fact_season_summary.parquet",
    # TV3
    "business/season_milestones.parquet", "business/season_phase.parquet", "business/state_cluster.parquet",
    "business/season_insights.json", "business/season_signal_lead.csv", "business/hhs_kruskal_results.csv",
    # TV4
    "business/risk_rate_ratios.csv", "business/whatif.parquet",
    # TV5
    "business/alert_forecast.parquet", "business/model_eval.json", "business/roc_points.csv",
    "business/pr_points.csv", "business/backtest_2025_26.parquet", "business/backtest_alert_lead.csv",
]
REQUIRED = {"business/fact_flu_week.parquet", "business/dim_state.parquet", "business/dim_time.parquet"}

# Ket qua da commit trong git (Streamlit Cloud clone repo nen co san)
GIT_FILES = {
    "lag_corr": REPORTS / "tv4" / "lag_correlation.csv",
    "evidence": REPORTS / "tv4" / "bang_bang_chung.csv",
    "shaman": REPORTS / "tv4" / "shaman.json",
    "sim_check": REPORTS / "tv4" / "kiem_tra_phuong_phap.csv",
    "quality": REPORTS / "data_quality" / "results.json",
    "coverage": REPORTS / "data_quality" / "coverage_state_year.csv",
    "injection": REPORTS / "data_quality" / "injection_test.md",
    "thresholds": DATA / "reference" / "cdc_level_thresholds.csv",
}

_LOCK = threading.Lock()   # Streamlit chay moi phien mot luong: khong cho hai luong cung ghi/doc data/business/


# ============================== Phien ban du lieu ==============================

@dataclass(frozen=True)
class Version:
    mode: str                      # "hf" | "local" | "local_fallback" (khong ket noi duoc Hugging Face)
    repo: str = REPO
    revision: str = "main"
    sha: str | None = None
    last_modified: str | None = None
    tags: tuple = ()
    error: str | None = None

    @property
    def key(self) -> str:
        """Khoa bo nho dem: doi commit tren Hugging Face thi doc lai."""
        return self.sha or f"{self.mode}:{_local_stamp()}"

    @property
    def label(self) -> str:
        sha = (self.sha or "")[:8]
        if self.mode == "hf":
            tag = f" · tag {', '.join(self.tags)}" if self.tags else ""
            rev = "" if self.revision == "main" else f" (khóa: {self.revision})"
            return f"Hugging Face {self.repo} · commit {sha}{tag}{rev}"
        if self.mode == "local":
            return f"Bản trên máy (data/business/){' · commit ' + sha if sha else ''}"
        return f"Bản trên máy (không kết nối được Hugging Face){' · commit ' + sha if sha else ''}"


def _local_stamp() -> str:
    p = BUSINESS / "fact_flu_week.parquet"
    return str(int(p.stat().st_mtime)) if p.exists() else "none"


def _local_sha() -> str | None:
    """Commit Hugging Face cua lan tai gan nhat (data/.hf_revision do download_data.py ghi)."""
    p = DATA / ".hf_revision"
    if p.exists():
        parts = p.read_text(encoding="utf-8").split()
        return parts[-1] if parts else None
    return None


def configured_revision() -> str:
    return os.environ.get("FLUWATCH_HF_REVISION", "").strip() or "main"


def local_only() -> bool:
    return os.environ.get("FLUWATCH_DASHBOARD_LOCAL", "").strip().lower() in ("1", "true", "yes")


def _tags_of(api, sha: str, revision: str, newest: int = 3) -> tuple:
    """Tag tro den commit `sha`. target_commit trong list_repo_refs la ma doi tuong tag (tag co chu thich), khong
    phai commit, nen phai phan giai tung tag; chi xet `newest` tag moi nhat (ten theo ngay) cho nhe, cong them chinh
    `revision` neu no la tag."""
    names = sorted((t.name for t in api.list_repo_refs(REPO, repo_type="dataset").tags), reverse=True)
    found = {revision} if revision in names else set()
    for n in names[:newest]:
        if n not in found and api.dataset_info(REPO, revision=n).sha == sha:
            found.add(n)
    return tuple(sorted(found))


def resolve_version(revision: str | None = None) -> Version:
    """Hoi Hugging Face commit hien tai cua `revision` (vai lan goi API, khong tai file)."""
    revision = revision or configured_revision()
    if local_only():
        return Version(mode="local", revision="local", sha=_local_sha())
    try:
        from huggingface_hub import HfApi
        api = HfApi()
        info = api.dataset_info(REPO, revision=revision)
        tags = ()
        try:
            tags = _tags_of(api, info.sha, revision)
        except Exception as e:  # tag chi de hien thi
            log.info("Khong doc duoc danh sach tag: %s", e)
        lm = info.last_modified.isoformat() if getattr(info, "last_modified", None) else None
        return Version(mode="hf", revision=revision, sha=info.sha, last_modified=lm, tags=tags)
    except Exception as e:
        log.warning("Khong ket noi duoc Hugging Face (%s): dung ban tren may", e)
        return Version(mode="local_fallback", revision=revision, sha=_local_sha(), error=str(e)[:300])


def sync(sha: str) -> list[str]:
    """Tai cac file HF_FILES dung commit `sha` vao data/ (file da dung ban thi bo qua). Tra ve file khong co."""
    from huggingface_hub import hf_hub_download
    missing = []
    for f in HF_FILES:
        try:
            hf_hub_download(repo_id=REPO, filename=f, repo_type="dataset", revision=sha, local_dir=str(DATA))
        except Exception as e:
            if f in REQUIRED and not (DATA / f).exists():
                raise RuntimeError(f"Không tải được {f} từ Hugging Face {REPO}@{sha[:8]}: {e}") from e
            log.warning("Khong tai duoc %s: %s", f, e)
            missing.append(f)
    return missing


# ============================== Goi du lieu ==============================

@dataclass
class Bundle:
    """Moi bang dashboard can, doc mot lan cho moi phien ban du lieu (dung chung moi nguoi xem)."""
    version: Version
    source: str                                   # 'business' | 'samples' (nguon load.py cua TV2 dang doc)
    fw: pd.DataFrame                              # fact_flu_week qua load_flu_week()
    dim_state: pd.DataFrame
    dim_time: pd.DataFrame
    meta: dict = field(default_factory=dict)      # _business_meta.json
    dim_source: pd.DataFrame | None = None
    season_summary: pd.DataFrame | None = None
    milestones: pd.DataFrame | None = None        # TV3
    phase: pd.DataFrame | None = None
    cluster: pd.DataFrame | None = None
    insights: dict = field(default_factory=dict)
    signal_lead: pd.DataFrame | None = None
    kruskal: pd.DataFrame | None = None
    rr: pd.DataFrame | None = None                # TV4
    whatif: pd.DataFrame | None = None
    lag_corr: pd.DataFrame | None = None
    evidence: pd.DataFrame | None = None
    shaman: dict = field(default_factory=dict)
    sim_check: pd.DataFrame | None = None
    forecast: pd.DataFrame | None = None          # TV5
    model_eval: dict = field(default_factory=dict)
    roc: pd.DataFrame | None = None
    pr: pd.DataFrame | None = None
    backtest: pd.DataFrame | None = None
    backtest_lead: pd.DataFrame | None = None
    quality: dict = field(default_factory=dict)   # TV2 (git)
    coverage: pd.DataFrame | None = None
    injection_md: str = ""
    thresholds: pd.DataFrame | None = None        # nguong muc do CDC (reference/, git)
    missing: list = field(default_factory=list)   # file khong co (hien canh bao, trang van chay)
    stubs: list = field(default_factory=list)     # file con la stub (is_stub = true)

    # ---- thuoc tinh tien dung ----
    @property
    def last_week(self) -> pd.Timestamp:
        return pd.Timestamp(self.fw["week"].max())

    @property
    def current_season(self) -> str:
        return str(self.fw.loc[self.fw["week"] == self.fw["week"].max(), "season"].iloc[0])

    @property
    def seasons(self) -> list[str]:
        return sorted(self.fw["season"].dropna().astype(str).unique())

    @property
    def prelim_from(self) -> pd.Timestamp | None:
        p = self.fw.loc[S.as_bool(self.fw["is_preliminary"]).to_numpy(), "week"]
        return pd.Timestamp(p.min()) if len(p) else None

    def high_threshold(self, jurisdiction: str) -> float | None:
        """Nguong muc Cao (rate_flu > moderate_max la cdc_level >= 3) cua bang hoac 'usa'."""
        t = self.thresholds
        if t is None:
            return None
        r = t[(t["virus"] == "Influenza") & (t["jurisdiction"].str.lower() == jurisdiction.lower())]
        return float(r["moderate_max"].iloc[0]) if len(r) else None


def _read(path: Path, kind: str, missing: list):
    if not path.exists():
        missing.append(str(path.relative_to(ROOT)).replace("\\", "/"))
        return None
    try:
        if kind == "parquet":
            return pd.read_parquet(path)
        if kind == "csv":
            return pd.read_csv(path)
        if kind == "json":
            return json.loads(path.read_text(encoding="utf-8"))
        return path.read_text(encoding="utf-8")
    except Exception as e:
        log.warning("Khong doc duoc %s: %s", path, e)
        missing.append(str(path.relative_to(ROOT)).replace("\\", "/"))
        return None


def _norm(df: pd.DataFrame | None, date_cols=("week",)) -> pd.DataFrame | None:
    """state viet thuong kieu str; cot ngay thanh datetime64; season kieu str."""
    if df is None:
        return None
    df = df.copy()
    if "state" in df:
        df["state"] = df["state"].astype(str).str.lower()
    if "season" in df:
        df["season"] = df["season"].astype(str)
    for c in date_cols:
        if c in df:
            df[c] = pd.to_datetime(df[c])
    return df


def load_bundle(version: Version) -> Bundle:
    """Dong bo (neu doc tu Hugging Face) roi doc moi bang. Goi trong khoa: an toan khi nhieu nguoi xem cung luc."""
    with _LOCK:
        missing: list[str] = []
        if version.mode == "hf" and version.sha:
            missing += sync(version.sha)
        wl.clear_cache()
        src = wl.source()
        b = Bundle(version=version, source=src, fw=wl.load_flu_week(), dim_state=wl.load_dim_state(),
                   dim_time=wl.load_dim_time())

        rd = lambda name, kind: _read(BUSINESS / name, kind, missing)  # noqa: E731
        b.meta = rd("_business_meta.json", "json") or {}
        b.dim_source = rd("dim_source.parquet", "parquet")
        # Doc thang file: chi can vai cot (flu_vax_pct), _norm chuan hoa kieu nhu cac bang khac.
        b.season_summary = _norm(rd("fact_season_summary.parquet", "parquet"))
        b.milestones = _norm(rd("season_milestones.parquet", "parquet"), ("onset_date", "peak_date"))
        b.phase = _norm(rd("season_phase.parquet", "parquet"))
        b.cluster = _norm(rd("state_cluster.parquet", "parquet"))
        b.insights = rd("season_insights.json", "json") or {}
        b.signal_lead = rd("season_signal_lead.csv", "csv")
        b.kruskal = rd("hhs_kruskal_results.csv", "csv")
        b.rr = rd("risk_rate_ratios.csv", "csv")
        b.whatif = _norm(rd("whatif.parquet", "parquet"))
        b.forecast = _norm(rd("alert_forecast.parquet", "parquet"), ("week", "target_week"))
        b.model_eval = rd("model_eval.json", "json") or {}
        b.roc = rd("roc_points.csv", "csv")
        b.pr = rd("pr_points.csv", "csv")
        b.backtest = _norm(rd("backtest_2025_26.parquet", "parquet"))
        b.backtest_lead = _norm(rd("backtest_alert_lead.csv", "csv"), ("first_high", "first_alert"))

        rg = lambda key, kind: _read(GIT_FILES[key], kind, missing)  # noqa: E731
        b.lag_corr = rg("lag_corr", "csv")
        b.evidence = rg("evidence", "csv")
        b.shaman = rg("shaman", "json") or {}
        b.sim_check = rg("sim_check", "csv")
        b.quality = rg("quality", "json") or {}
        b.coverage = rg("coverage", "csv")
        b.injection_md = rg("injection", "text") or ""
        b.thresholds = rg("thresholds", "csv")

        b.fw = _norm(b.fw)
        b.dim_state = _norm(b.dim_state, ())
        b.missing = sorted(set(missing))
        b.stubs = _stubs(b)
        return b


def manifest_summary(version: Version) -> pd.DataFrame:
    """Tom tat nhat ky nguon goc du lieu tho cua TV1 (raw/manifest.jsonl, ~7 MB): moi nguon so lan tai, lan tai gan
    nhat, may tai, ma HTTP. Doc ban tren may neu co, khong thi tai tu Hugging Face (bo nho dem cua huggingface_hub)."""
    p = DATA / "raw" / "manifest.jsonl"
    if not p.exists() or version.mode == "hf":
        from huggingface_hub import hf_hub_download
        p = Path(hf_hub_download(repo_id=REPO, filename="raw/manifest.jsonl", repo_type="dataset",
                                 revision=version.sha or "main"))
    rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    m = pd.DataFrame(rows)
    m["fetched_at"] = pd.to_datetime(m["fetched_at"], utc=True, errors="coerce")
    if "runner" not in m:
        m["runner"] = None
    m["runner"] = m["runner"].fillna("máy thành viên")
    last = m.sort_values("fetched_at").groupby("source").tail(1).set_index("source")
    g = m.groupby("source")
    out = pd.DataFrame({
        "so_lan_tai": g.size(),
        "lan_dau": g["fetched_at"].min(),
        "lan_gan_nhat": g["fetched_at"].max(),
        "may_tai_gan_nhat": last["runner"],
        "http_gan_nhat": last.get("http_status"),
        "dung_luong_mb": g["bytes"].sum() / 1e6 if "bytes" in m else np.nan,
    }).reset_index().sort_values("lan_gan_nhat", ascending=False)
    return out


def _stubs(b: Bundle) -> list[str]:
    """File ket qua con la stub (hop dong ke_hoach.md muc 4.2: cot hoac khoa is_stub = true)."""
    out = []
    for name in ("milestones", "phase", "cluster", "whatif", "forecast", "backtest"):
        df = getattr(b, name)
        if df is not None and "is_stub" in df and S.as_bool(df["is_stub"]).any():
            out.append(name)
    for name in ("model_eval", "insights"):
        if getattr(b, name, {}).get("is_stub"):
            out.append(name)
    return out
