"""Chay thu dashboard khong can trinh duyet (streamlit.testing AppTest): moi trang x nhieu pham vi va mua.

    python pipelines/06_dashboard.py --check        (hoac: python -m fluwatch.dashboard.check)

In mot dong moi lan chay; co ngoai le thi in loi va thoat ma 1 (dung duoc trong workflow hang tuan cua TV1).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().with_name("app.py")
PAGES = ["hien_tai", "mua_vu", "dia_ly", "yeu_to", "canh_bao", "phuong_phap"]
# (vung, bang, mua): None = mac dinh (mua hien tai)
CASES = [("__all__", "__all__", None), (4, "__all__", None), (4, "ga", None), (2, "ny", None), (10, "ak", None),
         ("__all__", "__all__", "2024-25"), (6, "tx", "2024-25"), ("__all__", "__all__", "2016-17")]


def run_case(page: str, region, state, season) -> tuple[int, str, float]:
    from streamlit.testing.v1 import AppTest
    t = time.time()
    at = AppTest.from_file(str(APP), default_timeout=300)
    at.session_state["f_region"] = region
    at.session_state["f_state"] = state
    if season:
        at.session_state["f_season"] = season
    if page != "hien_tai":
        at.switch_page(f"views/{page}.py")
    at.run()
    exc = list(at.exception)
    msg = "; ".join(e.message.splitlines()[0][:200] for e in exc)
    return len(exc), msg, time.time() - t


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    fails = 0
    for page in PAGES:
        for region, state, season in CASES:
            n, msg, sec = run_case(page, region, state, season)
            fails += n
            print(f"{'LOI' if n else 'ok ':<3} {page:<12} vung={str(region):<8} bang={state:<8} mua={season or 'hien tai':<9} "
                  f"{sec:5.1f}s {msg}", flush=True)
    print(f"\n{'KHONG DAT' if fails else 'DAT'}: {len(PAGES) * len(CASES)} lan chay, {fails} ngoai le")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
