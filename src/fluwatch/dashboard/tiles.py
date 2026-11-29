"""Luoi tile map 51 o (50 bang + DC): moi bang mot o vuong bang nhau.

Ke hoach v2 muc 9.2: tile map thay choropleth, vi tren ban do dien tich, bang rong (TX, MT, AK) bi nhin nang hon bang
nho dong dan (NJ, MA) do nguoi xem danh gia sai dien tich (dinh luat Stevens). Bo cuc theo luoi o vuong pho bien
(kieu NPR): giu vi tri tuong doi Dong - Tay, Bac - Nam; AK o goc tren trai, HI o goc duoi trai.
"""
import pandas as pd

# (cot, hang); cot 0 = Tay, hang 0 = Bac
GRID = {
    "ak": (0, 0), "me": (10, 0),
    "vt": (9, 1), "nh": (10, 1),
    "wa": (0, 2), "id": (1, 2), "mt": (2, 2), "nd": (3, 2), "mn": (4, 2), "il": (5, 2), "wi": (6, 2),
    "mi": (7, 2), "ny": (8, 2), "ri": (9, 2), "ma": (10, 2),
    "or": (0, 3), "nv": (1, 3), "wy": (2, 3), "sd": (3, 3), "ia": (4, 3), "in": (5, 3), "oh": (6, 3),
    "pa": (7, 3), "nj": (8, 3), "ct": (9, 3),
    "ca": (0, 4), "ut": (1, 4), "co": (2, 4), "ne": (3, 4), "mo": (4, 4), "ky": (5, 4), "wv": (6, 4),
    "va": (7, 4), "md": (8, 4), "de": (9, 4),
    "az": (1, 5), "nm": (2, 5), "ks": (3, 5), "ar": (4, 5), "tn": (5, 5), "nc": (6, 5), "sc": (7, 5),
    "dc": (8, 5),
    "ok": (3, 6), "la": (4, 6), "ms": (5, 6), "al": (6, 6), "ga": (7, 6),
    "hi": (0, 7), "tx": (3, 7), "fl": (8, 7),
}
N_COLS = 1 + max(c for c, _ in GRID.values())
N_ROWS = 1 + max(r for _, r in GRID.values())


def grid_frame() -> pd.DataFrame:
    """state, col, row, abbr (chu in hoa) cho 51 o."""
    rows = [{"state": s, "col": c, "row": r, "abbr": s.upper()} for s, (c, r) in GRID.items()]
    return pd.DataFrame(rows)


def with_grid(df: pd.DataFrame) -> pd.DataFrame:
    """Ghep toa do o vao bang co cot state; bang thieu trong df van co o (de ve o xam 'chua co so lieu')."""
    g = grid_frame()
    d = df.copy()
    d["state"] = d["state"].astype(str).str.lower()
    return g.merge(d, on="state", how="left")
