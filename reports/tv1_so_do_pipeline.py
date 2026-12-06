"""Ve hinh so do thu thap va cap nhat hang tuan cho Chuong 2.1 (TV1).

Chay tu thu muc goc repo:  python reports/tv1_so_do_pipeline.py
Ket qua: reports/figures/tv1_pipeline.png (300 dpi). Can matplotlib.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parent / "figures" / "tv1_pipeline.png"

# Okabe-Ito (an toan cho nguoi mu mau), cung bang mau voi dashboard
BLUE, ORANGE, GREEN, VERMIL, GREY = "#0072B2", "#E69F00", "#009E73", "#D55E00", "#555555"


def box(ax, x, y, w, h, title, body="", color=BLUE, fill="#FFFFFF"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                lw=1.4, ec=color, fc=fill))
    ax.text(x + w / 2, y + h - 0.16, title, ha="center", va="top", fontsize=8.6, fontweight="bold", color=color)
    if body:
        ax.text(x + w / 2, y + h - 0.44, body, ha="center", va="top", fontsize=7.2, color="#222222",
                linespacing=1.3)


def arrow(ax, x1, y1, x2, y2, color=GREY, ls="-"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=11, lw=1.2,
                                 color=color, linestyle=ls, shrinkA=2, shrinkB=2))


def main():
    fig, ax = plt.subplots(figsize=(11, 6.4))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 6.4)
    ax.axis("off")

    # Hang 1: nguon (data.cdc.gov o cot phai, ngay tren workflow cua no)
    ax.text(0.1, 6.25, "Nguồn dữ liệu", fontsize=9.5, fontweight="bold", color=GREY, va="top")
    src = [
        ("Delphi Epidata V5", "ILINet, NHSN, NSSP,\nxét nghiệm, FluSurv, NWSS", BLUE),
        ("Open-Meteo + EPA", "thời tiết, PM2.5\n236 thành phố", BLUE),
        ("census.gov", "dân số, tọa độ đô thị; 403 từ VN:\ntải tay 1 lần qua VPN, ghi\nmanifest rồi đẩy lên HF",
         VERMIL),
        ("data.cdc.gov", "nước thải WVAL, vaccine,\ntrang ngưỡng (403 từ VN)", VERMIL),
    ]
    for i, (t, b, c) in enumerate(src):
        box(ax, 0.1 + i * 2.75, 4.75, 2.45, 1.2, t, b, c)


    # Hang 2: hai workflow
    w = 8.05
    box(ax, 0.1, 1.75, w, 2.2, "weekly_update.yml → pipelines/01_ingest.py",
        "GitHub Actions (máy chủ ở Mỹ) · 04:17 sáng thứ Bảy, dự phòng sáng Chủ nhật\n"
        "chỉ chạy khi Delphi có số liệu mới", ORANGE)
    box(ax, 8.35, 2.55, 2.55, 1.4, "crawl_cdc.yml",
        "GitHub Actions · 02:17 thứ Bảy\ntải WVAL, vaccine,\nngưỡng; trùng sha256\nthì chỉ ghi log", ORANGE)
    steps = ["download", "verify", "delphi", "weather", "build", "audit", "warehouse", "analysis", "merge",
             "upload\n+ tag", "backup"]
    sx, step = 0.22, (w - 0.24) / len(steps)
    sw = step - 0.08
    for i, s in enumerate(steps):
        gate = s in ("verify", "audit", "warehouse")
        c = VERMIL if gate else GREY
        ax.add_patch(FancyBboxPatch((sx + i * step, 2.3), sw, 0.5, boxstyle="round,pad=0.01,rounding_size=0.05",
                                    lw=1.2 if gate else 0.8, ec=c, fc="#FFF4EC" if gate else "#F4F4F4"))
        ax.text(sx + i * step + sw / 2, 2.55, s, ha="center", va="center", fontsize=6.6, color=c)
        if i:
            arrow(ax, sx + i * step - 0.09, 2.55, sx + i * step + 0.01, 2.55)
    ax.text(0.1 + w / 2, 2.15, "ô đỏ = cổng chặn: sha256 lệch, nguồn không đạt hoặc quy tắc chất lượng mức lỗi\n"
            "thì dừng, không đẩy gì lên Hugging Face", ha="center", va="top", fontsize=6.9, color=VERMIL,
            style="italic")

    # Hang 3: noi luu
    box(ax, 0.1, 0.05, 2.9, 1.25, "Người dùng dữ liệu", "TV2–TV5: download_data.py\nDashboard: đọc theo tag", GREEN)
    box(ax, 3.3, 0.05, 4.85, 1.25, "Hugging Face DragonBornRay/FluDataset",
        "công khai · raw/<nguồn>/<ngày tải>/ + manifest.jsonl\n(chỉ thêm) → samples/ → clean/ → business/\n"
        "mỗi lần cập nhật gắn tag vYYYY-MM-DD", GREEN)
    box(ax, 8.45, 0.05, 2.45, 1.25, "FluDataset-backup",
        "riêng tư · bản sao thứ hai,\ncùng tag; khôi phục\nđã chạy thử", GREEN)

    # Mui ten
    for i in range(2):  # Delphi, Open-Meteo -> weekly
        arrow(ax, 1.33 + i * 2.75, 4.75, 1.33 + i * 2.75, 3.95, BLUE)
    arrow(ax, 9.58, 4.75, 9.58, 3.95, VERMIL)  # data.cdc.gov -> crawl_cdc
    arrow(ax, 8.6, 2.55, 7.9, 1.3, ORANGE)  # crawl_cdc -> HF
    arrow(ax, 4.0, 1.75, 4.6, 1.3, ORANGE)  # weekly -> HF
    arrow(ax, 8.15, 0.68, 8.45, 0.68, GREEN)  # HF -> backup
    arrow(ax, 3.3, 0.68, 3.0, 0.68, GREEN)  # HF -> nguoi dung

    fig.tight_layout()
    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT, dpi=300)
    print("Da luu", OUT)


if __name__ == "__main__":
    main()
