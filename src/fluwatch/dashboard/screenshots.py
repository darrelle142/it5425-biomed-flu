"""Chup anh man hinh cac trang dashboard cho Chuong 6 va slide (reports/figures/tv6_trang*.png).

    python -m fluwatch.dashboard.screenshots          (hoac: python pipelines/06_dashboard.py --figures)

Tu bat server Streamlit (cong 8599, doc data/business/ tren may de khop so lieu chuong), chup bang Playwright qua
Chrome hoac Edge da cai tren may, roi tat server. Can: pip install playwright (khong can tai trinh duyet rieng neu
may co Chrome/Edge; neu khong: python -m playwright install chromium).
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
APP = Path(__file__).resolve().with_name("app.py")
OUT = ROOT / "reports" / "figures"
PORT = 8599
# (trang, tham so URL, tab can bam, ten file, chieu cao khung chup)
SHOTS = [
    ("", "", None, "tv6_trang1_hien_tai.png", 1080),
    ("mua_vu", "", None, "tv6_trang2_mua_vu.png", 1000),
    ("dia_ly", "?mua=2024-25", None, "tv6_trang3_dia_ly_2024_25.png", 1080),
    ("yeu_to", "", None, "tv6_trang4_yeu_to.png", 1150),
    ("canh_bao", "", None, "tv6_trang5_canh_bao.png", 1100),
    ("canh_bao", "?bang=ga", None, "tv6_trang5_canh_bao_georgia.png", 1100),
    ("phuong_phap", "", None, "tv6_trang6_phuong_phap.png", 1080),
    ("phuong_phap", "", "Sức khỏe dữ liệu (TV1, TV2)", "tv6_trang6_suc_khoe_du_lieu.png", 1250),
]


def _wait_up(url: str, timeout: int = 90):
    t = time.time()
    while time.time() - t < timeout:
        try:
            with urllib.request.urlopen(url + "/healthz", timeout=3) as r:
                if r.status == 200:
                    return
        except OSError:
            time.sleep(1)
    raise RuntimeError("Server Streamlit không lên sau %d giây" % timeout)


def _browser(p):
    for kw in ({"channel": "chrome"}, {"channel": "msedge"}, {}):
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue
    raise RuntimeError("Không mở được trình duyệt. Cài Chrome/Edge hoặc chạy: python -m playwright install chromium")


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Cần Playwright: pip install playwright")
        return 1
    env = {**os.environ, "FLUWATCH_DASHBOARD_LOCAL": os.environ.get("FLUWATCH_DASHBOARD_LOCAL", "1"),
           "PYTHONPATH": os.pathsep.join(filter(None, [str(ROOT / "src"), os.environ.get("PYTHONPATH")]))}
    server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(APP), "--server.port", str(PORT),
                               "--server.headless", "true"], cwd=ROOT, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://localhost:{PORT}"
    try:
        _wait_up(base)
        OUT.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as p:
            br = _browser(p)
            page = br.new_page(viewport={"width": 1500, "height": 1000}, device_scale_factor=2)
            for path, query, tab, name, height in SHOTS:
                page.set_viewport_size({"width": 1500, "height": height})
                page.goto(f"{base}/{path}{query}", wait_until="networkidle")
                page.wait_for_selector("[data-testid='stMain']", timeout=120000)
                time.sleep(6)
                if tab:
                    page.get_by_role("tab", name=tab).click()
                    time.sleep(4)
                page.screenshot(path=str(OUT / name))
                print("Ghi", (OUT / name).relative_to(ROOT).as_posix(), flush=True)
            br.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
