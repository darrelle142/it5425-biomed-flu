"""TV6: dashboard Streamlit. Mot lenh chay toan bo phan cua TV6.

    python pipelines/06_dashboard.py                          # tai ban moi nhat tu Hugging Face, mo http://localhost:8501
    python pipelines/06_dashboard.py --local                  # dung data/business/ dang co tren may (vd. vua tu chay 03-05)
    python pipelines/06_dashboard.py --revision v2026-11-26   # dung dung ban so lieu da khoa (tag tren Hugging Face)
    python pipelines/06_dashboard.py --check                  # khong mo trinh duyet: chay thu moi trang, loi thi thoat ma 1
    python pipelines/06_dashboard.py --figures                # hinh cho Chuong 6, slide: cau chuyen 2024-25, kiem tra mu
                                                              # mau, anh chup cac trang (reports/figures/tv6_*.png)
    python pipelines/06_dashboard.py --port 8502 --headless   # cong khac, khong tu mo trinh duyet

Can thu vien cua dashboard (mot lan): pip install -r src/fluwatch/dashboard/requirements.txt
Ban online: Streamlit Community Cloud, Main file path = src/fluwatch/dashboard/app.py (xem src/fluwatch/dashboard/README.md).
Chay tu thu muc goc repo.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "src" / "fluwatch" / "dashboard" / "app.py"

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--local", action="store_true", help="khong tai tu Hugging Face, doc data/business/ tren may")
ap.add_argument("--revision", help="tag hoac commit Hugging Face (mac dinh: ban moi nhat, nhanh main)")
ap.add_argument("--port", type=int, default=8501)
ap.add_argument("--headless", action="store_true", help="khong tu mo trinh duyet")
ap.add_argument("--check", action="store_true", help="chay thu moi trang bang streamlit.testing (khong mo trinh duyet)")
ap.add_argument("--figures", action="store_true",
                help="ve hinh cho Chuong 6 va slide (can scikit-learn, matplotlib; anh chup can Playwright)")
a = ap.parse_args()

try:
    import streamlit  # noqa: F401
except ImportError:
    sys.exit("Chua cai Streamlit. Chay: pip install -r src/fluwatch/dashboard/requirements.txt")

# src/ vao duong dan (khong can pip install -e .); console Windows ma cu khong in duoc tieng Viet
env = {**os.environ, "PYTHONIOENCODING": "utf-8",
       "PYTHONPATH": os.pathsep.join(filter(None, [str(ROOT / "src"), os.environ.get("PYTHONPATH")]))}
if a.local:
    env["FLUWATCH_DASHBOARD_LOCAL"] = "1"
if a.revision:
    env["FLUWATCH_HF_REVISION"] = a.revision

if a.check:
    sys.exit(subprocess.run([sys.executable, "-m", "fluwatch.dashboard.check"], cwd=ROOT, env=env).returncode)

if a.figures:
    # hinh cua chuong dung du lieu tren may (data/business/, tai bang download_data.py) tru khi chi dinh --revision
    if not a.revision:
        env["FLUWATCH_DASHBOARD_LOCAL"] = "1"
    codes = [subprocess.run([sys.executable, "-m", f"fluwatch.dashboard.{m}"], cwd=ROOT, env=env).returncode
             for m in ("story", "cvd", "screenshots")]
    sys.exit(max(codes))

# Luon headless: lan dau chay, Streamlit (che do thuong) dung lai hoi "Email:" trong terminal va chua mo server.
# Trinh duyet do lenh nay tu mo khi server da len (tru khi --headless).
cmd = [sys.executable, "-m", "streamlit", "run", str(APP), "--server.port", str(a.port), "--server.headless", "true"]
url = f"http://localhost:{a.port}"


def _open_when_ready():
    import time
    import urllib.request
    import webbrowser
    for _ in range(120):
        try:
            with urllib.request.urlopen(url + "/healthz", timeout=2) as r:
                if r.status == 200:
                    print(f"\nDashboard: {url}  (Ctrl+C de dung)", flush=True)
                    if not a.headless:
                        webbrowser.open(url)
                    return
        except OSError:
            time.sleep(1)
    print(f"\nServer chua len sau 2 phut: xem loi o tren. Cong {a.port} co dang bi chuong trinh khac dung?", flush=True)


print(">>>", " ".join(cmd[2:]), flush=True)
import threading  # noqa: E402

threading.Thread(target=_open_when_ready, daemon=True).start()
try:
    sys.exit(subprocess.run(cmd, cwd=ROOT, env=env).returncode)
except KeyboardInterrupt:
    pass
