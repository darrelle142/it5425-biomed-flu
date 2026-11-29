"""Kiem tra bang mau cua dashboard voi nguoi mu mau (phan mo rong cua ke hoach v2 muc 9.3).

Gia lap 3 dang mu mau hoan toan (protanopia, deuteranopia, tritanopia) bang ma tran cua Machado, Oliveira & Fernandes
(2009), ap len RGB tuyen tinh; do khoang cach mau giua cac nhom bang CIEDE2000 (Sharma et al. 2005). Khoang cach nho
nhat giua hai nhom cang lon cang de phan biet (quy uoc thuong dung: < 3 kho thay, > 10 ro rang).

    python -m fluwatch.dashboard.cvd        # in bang ket qua, ve reports/figures/tv6_kiem_tra_mu_mau.png
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from fluwatch.dashboard import style as S

MACHADO = {   # muc do 1,0 (mu hoan toan)
    "Mù đỏ (protanopia)": np.array([[0.152286, 1.052583, -0.204868],
                                    [0.114503, 0.786281, 0.099216],
                                    [-0.003882, -0.048116, 1.051998]]),
    "Mù lục (deuteranopia)": np.array([[0.367322, 0.860646, -0.227968],
                                       [0.280085, 0.672501, 0.047413],
                                       [-0.011820, 0.042940, 0.968881]]),
    "Mù lam (tritanopia)": np.array([[1.255528, -0.076749, -0.178779],
                                     [-0.078411, 0.930809, 0.147602],
                                     [0.004733, 0.691367, 0.303900]]),
}
VISIONS = ["Bình thường"] + list(MACHADO)

PALETTES = {
    "Mức cảnh báo": {S.ALERT[k]["label"]: S.ALERT[k]["color"] for k in S.ALERT_ORDER} | {"Chưa có số liệu": S.NO_DATA_COLOR},
    "Cụm bang": {"Cụm 1": S.CLUSTER[1]["color"], "Cụm 2": S.CLUSTER[2]["color"], "Chưa xếp": S.NO_DATA_COLOR},
    "Giai đoạn mùa": {S.PHASE[p]["label"]: S.PHASE[p]["color"] for p in S.PHASE_ORDER},
    "Mô hình (ROC)": {k: S.MODEL_COLOR[k] for k in ("full", "base", "nhsn", "hien_trang", "persistence")},
    "Mùa (biểu đồ vaccine)": {s: S.OKABE[k] for s, k in zip(("21-22", "22-23", "23-24", "24-25", "25-26"),
                                                           ("sky", "green", "purple", "vermillion", "blue"))},
}


def hex_to_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=float) / 255


def _lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _gam(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def simulate(rgb: np.ndarray, vision: str) -> np.ndarray:
    """sRGB (0-1) -> sRGB nhin boi nguoi co dang mu mau `vision`."""
    if vision not in MACHADO:
        return rgb
    return _gam(MACHADO[vision] @ _lin(rgb))


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    m = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = m @ _lin(rgb) / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def ciede2000(lab1, lab2) -> float:
    """Khoang cach mau CIEDE2000 (Sharma, Wu & Dalal 2005)."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    c1, c2 = np.hypot(a1, b1), np.hypot(a2, b2)
    cb7 = ((c1 + c2) / 2) ** 7
    g = 0.5 * (1 - np.sqrt(cb7 / (cb7 + 25 ** 7)))
    a1p, a2p = (1 + g) * a1, (1 + g) * a2
    c1p, c2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360 if c1p else 0.0
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360 if c2p else 0.0
    dl, dc = L2 - L1, c2p - c1p
    if c1p * c2p == 0:
        dh = 0.0
    elif abs(h2p - h1p) <= 180:
        dh = h2p - h1p
    else:
        dh = h2p - h1p - 360 if h2p - h1p > 180 else h2p - h1p + 360
    dH = 2 * np.sqrt(c1p * c2p) * np.sin(np.radians(dh / 2))
    lb, cb = (L1 + L2) / 2, (c1p + c2p) / 2
    if c1p * c2p == 0:
        hb = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hb = (h1p + h2p) / 2
    else:
        hb = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    t = (1 - 0.17 * np.cos(np.radians(hb - 30)) + 0.24 * np.cos(np.radians(2 * hb))
         + 0.32 * np.cos(np.radians(3 * hb + 6)) - 0.20 * np.cos(np.radians(4 * hb - 63)))
    dtheta = 30 * np.exp(-(((hb - 275) / 25) ** 2))
    rc = 2 * np.sqrt(cb ** 7 / (cb ** 7 + 25 ** 7))
    sl = 1 + 0.015 * (lb - 50) ** 2 / np.sqrt(20 + (lb - 50) ** 2)
    sc, sh = 1 + 0.045 * cb, 1 + 0.015 * cb * t
    rt = -np.sin(np.radians(2 * dtheta)) * rc
    return float(np.sqrt((dl / sl) ** 2 + (dc / sc) ** 2 + (dH / sh) ** 2 + rt * (dc / sc) * (dH / sh)))


def min_distance(colors: dict, vision: str) -> tuple[float, str]:
    labs = {k: rgb_to_lab(simulate(hex_to_rgb(v), vision)) for k, v in colors.items()}
    best = (np.inf, "")
    for (ka, la), (kb, lb) in itertools.combinations(labs.items(), 2):
        d = ciede2000(la, lb)
        if d < best[0]:
            best = (d, f"{ka} – {kb}")
    return best


def check() -> pd.DataFrame:
    rows = []
    for pal, colors in PALETTES.items():
        for v in VISIONS:
            d, pair = min_distance(colors, v)
            rows.append({"bang_mau": pal, "thi_giac": v, "deltaE00_min": round(d, 1), "cap_gan_nhat": pair})
    return pd.DataFrame(rows)


def figure(res: pd.DataFrame, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pals = list(PALETTES)
    fig, axes = plt.subplots(len(VISIONS), len(pals), figsize=(3.1 * len(pals), 1.25 * len(VISIONS) + 1.2))
    for i, v in enumerate(VISIONS):
        for j, pal in enumerate(pals):
            ax = axes[i, j]
            cols = list(PALETTES[pal].values())
            for k, h in enumerate(cols):
                ax.add_patch(plt.Rectangle((k, 0), 0.92, 1, color=simulate(hex_to_rgb(h), v)))
            ax.set_xlim(0, len(cols))
            ax.set_ylim(0, 1)
            ax.set_xticks([])
            ax.set_yticks([])
            for s in ax.spines.values():
                s.set_visible(False)
            d = res[(res["bang_mau"] == pal) & (res["thi_giac"] == v)]["deltaE00_min"].iloc[0]
            ax.set_title(f"ΔE00 nhỏ nhất {str(d).replace('.', ',')}", fontsize=8, color="#444", pad=2)
            if j == 0:
                ax.set_ylabel(v, rotation=0, ha="right", va="center", fontsize=9)
            if i == 0:
                ax.text(0, 1.32, pal, transform=ax.transAxes, fontsize=10, fontweight="bold")
    worst = res[res["bang_mau"] == "Mức cảnh báo"]["deltaE00_min"].min()
    fig.suptitle(f"Màu mức cảnh báo vẫn tách được khi giả lập cả 3 dạng mù màu (ΔE00 nhỏ nhất {str(worst).replace('.', ',')}),"
                 " và luôn đi kèm biểu tượng ○ ◐ ● cùng chữ", x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.text(0.01, 0.005, "Giả lập Machado et al. (2009), mức độ 1,0; khoảng cách màu CIEDE2000. Quy ước: < 3 khó phân biệt, "
             "> 10 rõ ràng. Giai đoạn mùa là thang một tông màu: phân biệt bằng độ sáng.", fontsize=8, color="#555")
    fig.tight_layout(rect=(0, 0.03, 1, 0.92))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    res = check()
    print(res.pivot(index="bang_mau", columns="thi_giac", values="deltaE00_min")[VISIONS].to_string())
    out = Path(__file__).resolve().parents[3] / "reports" / "figures" / "tv6_kiem_tra_mu_mau.png"
    figure(res, out)
    print("Ghi", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
