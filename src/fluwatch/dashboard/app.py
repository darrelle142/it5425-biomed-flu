"""FluWatch: dashboard giam sat va canh bao som mua cum theo bang o My (TV6).

Chay:  python pipelines/06_dashboard.py            (hoac: streamlit run src/fluwatch/dashboard/app.py)
Online: Streamlit Community Cloud, Main file path = src/fluwatch/dashboard/app.py
        (thu vien: src/fluwatch/dashboard/requirements.txt, Cloud doc file cung thu muc voi app.py).

5 trang cho can bo y te + trang Phuong phap cho nguoi lam mo hinh (ke hoach v2 muc 9.2). Du lieu doc thang tu
Hugging Face (datasource.py), tu cap nhat khi server cua TV1 day ban moi.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import streamlit as st  # noqa: E402

from fluwatch.dashboard import style as S  # noqa: E402
from fluwatch.dashboard import ui  # noqa: E402

st.set_page_config(page_title="FluWatch · Giám sát cúm mùa theo bang (Mỹ)", page_icon="🩺", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown(S.CSS, unsafe_allow_html=True)

b = ui.load()
ui.sidebar(b)

pages = {
    "Dashboard cho cán bộ y tế": [
        st.Page("views/hien_tai.py", title="1 · Tình hình hiện tại", icon=":material/monitor_heart:",
                default=True),
        st.Page("views/mua_vu.py", title="2 · Mùa vụ", icon=":material/show_chart:"),
        st.Page("views/dia_ly.py", title="3 · Địa lý", icon=":material/map:"),
        st.Page("views/yeu_to.py", title="4 · Yếu tố ảnh hưởng", icon=":material/humidity_percentage:"),
        st.Page("views/canh_bao.py", title="5 · Cảnh báo và đối ứng", icon=":material/notifications_active:"),
    ],
    "Cho người làm mô hình": [
        st.Page("views/phuong_phap.py", title="Phương pháp và sức khỏe dữ liệu", icon=":material/science:"),
    ],
}
pg = st.navigation(pages)
st.session_state["_page"] = pg.url_path or "hien_tai"
with st.sidebar:
    st.caption("Dữ liệu: CDC (ILINet, NHSN, NSSP, FluView, NWSS, FluVaxView) qua Delphi Epidata và data.cdc.gov; "
               "thời tiết Open-Meteo (CC BY 4.0); PM2.5 EPA. Kho: Hugging Face "
               "[DragonBornRay/FluDataset](https://huggingface.co/datasets/DragonBornRay/FluDataset).")
pg.run()
