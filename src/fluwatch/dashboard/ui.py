"""Thanh phan giao dien dung chung cua cac trang: tai du lieu (bo nho dem theo phien ban), bo loc chung
(vung HHS -> bang, mua; roll-up va drill-down), tieu de trang, cau ket luan, den canh bao, hien bieu do."""
from __future__ import annotations

import html
import os
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from fluwatch.dashboard import charts as C
from fluwatch.dashboard import datasource as DS
from fluwatch.dashboard import metrics as M
from fluwatch.dashboard import style as S

ALL = "__all__"
VERSION_TTL = 600          # giay: moi 10 phut hoi Hugging Face mot lan xem co commit moi khong


# ============================== Du lieu ==============================

def configured_revision() -> str:
    rev = os.environ.get("FLUWATCH_HF_REVISION", "").strip()
    if not rev:
        try:
            rev = str(st.secrets.get("HF_REVISION", "")).strip()
        except Exception:        # khong co file secrets
            rev = ""
    return rev or "main"


@st.cache_data(ttl=VERSION_TTL, show_spinner=False)
def _version(revision: str) -> DS.Version:
    return DS.resolve_version(revision)


@st.cache_resource(max_entries=2, show_spinner=False)
def _bundle(key: str, _version: DS.Version) -> DS.Bundle:
    return DS.load_bundle(_version)


def load() -> DS.Bundle:
    v = _version(configured_revision())
    with st.spinner("Đang tải dữ liệu từ Hugging Face (lần đầu khoảng 10–20 giây)…"):
        return _bundle(v.key, v)


@st.cache_data(max_entries=128, show_spinner=False)
def _series(key: str, states: tuple, us: bool, _b: DS.Bundle) -> pd.DataFrame:
    return M.rollup(_b.fw, _b.dim_state, list(states), M.us_thresholds(_b.thresholds) if us else None)


# ============================== Ngu canh trang ==============================

@dataclass
class Ctx:
    b: DS.Bundle
    scope: M.Scope
    season: str

    @property
    def states(self) -> list[str]:
        return self.scope.states(self.b.dim_state)

    @property
    def names(self) -> dict:
        return self.b.dim_state.set_index("state")["state_name"].to_dict()

    @property
    def region_of(self) -> dict:
        return self.b.dim_state.set_index("state")["hhs_region"].astype(int).to_dict()

    def series(self, scope: M.Scope | None = None) -> pd.DataFrame:
        sc = scope or self.scope
        return _series(self.b.version.key, tuple(sc.states(self.b.dim_state)), sc.kind == "us", self.b)

    @property
    def label(self) -> str:
        return self.scope.label(self.b.dim_state)

    @property
    def jurisdiction(self) -> str | None:
        """Ma dung tra nguong muc Cao: bang, 'usa' cho toan quoc, None cho vung (CDC khong co nguong vung)."""
        return self.scope.state or ("usa" if self.scope.kind == "us" else None)


def ctx() -> Ctx:
    return st.session_state["_ctx"]


def _set_scope(region, state):
    st.session_state["f_region"] = region
    st.session_state["f_state"] = state


def _on_region():
    ss = st.session_state
    b = ss["_ctx"].b if "_ctx" in ss else None
    if b is None or ss.get("f_state", ALL) == ALL:
        return
    reg = b.dim_state.set_index("state")["hhs_region"].astype(int).to_dict()
    if ss["f_region"] == ALL or reg.get(ss["f_state"]) != ss["f_region"]:
        ss["f_state"] = ALL


def _on_state():
    ss = st.session_state
    b = ss["_ctx"].b if "_ctx" in ss else None
    if b is not None and ss.get("f_state", ALL) != ALL:
        ss["f_region"] = int(b.dim_state.set_index("state").loc[ss["f_state"], "hhs_region"])


def sidebar(b: DS.Bundle) -> Ctx:
    ss = st.session_state
    seasons = [s for s in reversed(b.seasons) if s not in ("2009-10",)]
    ss.setdefault("f_region", ALL)
    ss.setdefault("f_state", ALL)
    if ss.get("f_season") not in seasons:
        ss["f_season"] = b.current_season
    ds = b.dim_state.set_index("state")
    _from_url(ss, ds, seasons)
    if ss["f_state"] != ALL and ss["f_state"] not in ds.index:
        ss["f_state"] = ALL
    # dat ngu canh truoc khi ve widget (callback can b)
    ss["_ctx"] = Ctx(b, M.Scope(), ss["f_season"])

    with st.sidebar:
        st.markdown("**Bộ lọc chung** · áp dụng cho mọi trang")
        st.selectbox("Vùng HHS", [ALL] + list(range(1, 11)), key="f_region", on_change=_on_region,
                     format_func=lambda r: "Toàn quốc" if r == ALL else S.region_label(r),
                     help="Roll-up: chọn 'Toàn quốc'. Drill-down: chọn vùng, rồi chọn bang (hoặc bấm ô trên bản đồ).")
        reg = ss["f_region"]
        pool = ds if reg == ALL else ds[ds["hhs_region"] == reg]
        opts = [ALL] + sorted(pool.index, key=lambda s: ds.loc[s, "state_name"])
        if ss["f_state"] not in opts:
            ss["f_state"] = ALL
        st.selectbox("Bang", opts, key="f_state", on_change=_on_state,
                     format_func=lambda s: ("Tất cả bang trong vùng" if reg != ALL else "Tất cả bang")
                     if s == ALL else f"{ds.loc[s, 'state_name']} ({s.upper()})")
        st.selectbox("Mùa", seasons, key="f_season",
                     format_func=lambda s: f"{s} (hiện tại)" if s == b.current_season else s,
                     help="Mùa cúm tính từ tuần MMWR 40 (đầu tháng 10) đến tuần 39 năm sau.")
        _version_box(b)

    region = None if ss["f_region"] == ALL else int(ss["f_region"])
    state = None if ss["f_state"] == ALL else ss["f_state"]
    c = Ctx(b, M.Scope(region=region, state=state), ss["f_season"])
    ss["_ctx"] = c
    _to_url(c, b)
    return c


def _from_url(ss, ds: pd.DataFrame, seasons: list[str]):
    """Lan dau mo phien: doc bo loc tu URL (?vung=4&bang=ga&mua=2024-25) de chia se dung mot goc nhin."""
    if ss.get("_url_read"):
        return
    ss["_url_read"] = True
    qp = st.query_params
    s = str(qp.get("bang", "")).lower()
    v = str(qp.get("vung", ""))
    if s in ds.index:
        ss["f_state"], ss["f_region"] = s, int(ds.loc[s, "hhs_region"])
    elif v.isdigit() and 1 <= int(v) <= 10:
        ss["f_region"], ss["f_state"] = int(v), ALL
    if qp.get("mua") in seasons:
        ss["f_season"] = qp.get("mua")


def _to_url(c: Ctx, b: DS.Bundle):
    """Ghi bo loc hien tai len URL (khong rerun); mac dinh thi khong ghi."""
    want = {}
    if c.scope.state:
        want["bang"] = c.scope.state
    elif c.scope.region:
        want["vung"] = str(c.scope.region)
    if c.season != b.current_season:
        want["mua"] = c.season
    have = {k: st.query_params.get(k) for k in ("bang", "vung", "mua") if k in st.query_params}
    if have != want:
        st.query_params.from_dict(want)


def _version_box(b: DS.Bundle):
    v = b.version
    with st.expander("Phiên bản dữ liệu", expanded=False):
        st.caption(v.label)
        meta = b.meta or {}
        lines = [f"Số liệu đến tuần kết thúc **{S.date(b.last_week)}**",
                 f"Sơ bộ từ tuần {S.date(b.prelim_from)} (CDC còn sửa)" if b.prelim_from is not None else "",
                 f"Kho TV2 dựng lúc {meta.get('built_at', '–').replace('T', ' ')}"]
        if v.mode == "hf":
            lines.append(f"Tự kiểm tra bản mới mỗi {VERSION_TTL // 60} phút")
        st.markdown("  \n".join(x for x in lines if x))
        if v.mode == "hf" and v.revision == "main":
            st.caption("Khóa đúng bản số liệu: đặt FLUWATCH_HF_REVISION hoặc secret HF_REVISION (vd. v2026-11-26).")


def status_banner(b: DS.Bundle):
    """Canh bao nguon du lieu (hien o dau moi trang neu co van de)."""
    v = b.version
    if v.mode == "local_fallback":
        st.warning(f"Không kết nối được Hugging Face, đang dùng bản trên máy. Lỗi: {v.error}")
    if b.source != "business":
        st.warning("Hàm đọc chung của TV2 đang đọc data/samples/ (bản cũ), không phải kho data/business/.")
    if b.stubs:
        st.warning("Các file sau vẫn là bản stub (số liệu giả): " + ", ".join(b.stubs))
    if b.missing:
        with st.expander(f"Thiếu {len(b.missing)} file kết quả: phần liên quan sẽ bị ẩn"):
            st.write(b.missing)


# ============================== Thanh phan trang ==============================

def header(title: str, question: str, rq: str, c: Ctx):
    st.title(title)
    st.markdown(f"<div class='fw-q'><span class='fw-tag'>{rq}</span>{html.escape(question)}</div>",
                unsafe_allow_html=True)
    breadcrumb(c)
    status_banner(c.b)


def breadcrumb(c: Ctx):
    sc, ds = c.scope, c.b.dim_state
    parts = ["Toàn quốc"]
    if sc.region:
        parts.append(S.region_label(sc.region))
    if sc.state:
        parts.append(sc.label(ds))
    cols = st.columns([6, 1.4, 1.6])
    cols[0].markdown(f"<div class='fw-crumb'>Phạm vi: <b>{' › '.join(parts)}</b> · mùa <b>{c.season}</b> · "
                     f"số liệu đến {S.date(c.b.last_week)}</div>", unsafe_allow_html=True)
    if sc.kind != "us":
        cols[1].button("⬆ Toàn quốc", on_click=_set_scope, args=(ALL, ALL), key=f"up_us_{st.session_state.get('_page', '')}",
                       help="Roll-up lên toàn quốc")
    if sc.state:
        cols[2].button(f"⬆ Vùng {sc.region}", on_click=_set_scope, args=(sc.region, ALL),
                       key=f"up_reg_{st.session_state.get('_page', '')}", help="Roll-up lên vùng HHS")


def conclusion(text: str, note: str | None = None):
    """Tieu de bieu do = cau ket luan (ke hoach v2 muc 9.2)."""
    st.markdown(f"<div class='fw-concl'>{html.escape(text)}</div>", unsafe_allow_html=True)
    if note:
        st.caption(note)


def light(alert: str | None, title: str, caption: str = ""):
    """Den canh bao: mau + bieu tuong + chu (ma hoa trung lap, khong chi dua vao mau)."""
    a = S.ALERT.get(alert, S.NO_DATA)
    st.markdown(
        f"<div class='fw-light' style='border-left:10px solid {a['color']}'>"
        f"<div class='ic' style='color:{a['color']}'>{a['icon']}</div><div>"
        f"<div class='cap'>{html.escape(title)}</div><div class='lv'>{a['label']}</div>"
        f"<div class='cap'>{html.escape(caption)}</div></div></div>", unsafe_allow_html=True)


def show(ch, key: str | None = None, on_select="ignore", stretch: bool = True):
    kw = {"use_container_width": stretch}
    if key:
        kw["key"] = key
    if on_select != "ignore":
        kw["on_select"] = on_select
    return st.altair_chart(C.finish(ch, stretch), **kw)


def source_note(text: str):
    st.markdown(f"<div class='fw-note'>Nguồn: {html.escape(text)}</div>", unsafe_allow_html=True)


def need(obj, what: str) -> bool:
    """False va hien thong bao neu file ket qua chua co."""
    ok = obj is not None and not (isinstance(obj, (pd.DataFrame, dict)) and len(obj) == 0)
    if not ok:
        st.info(f"Chưa có {what} trên Hugging Face: phần này tạm ẩn.")
    return ok
