# Dashboard FluWatch (TV6)

Dashboard Streamlit giám sát và cảnh báo sớm mùa cúm theo bang ở Mỹ, cho cán bộ y tế dự phòng và quản lý bệnh viện.
5 trang trả lời 5 câu hỏi nghiên cứu, cộng 1 trang Phương pháp cho người làm mô hình (kế hoạch v2 mục 9.2).

| Trang | Câu hỏi | Nội dung chính | Dữ liệu của |
| --- | --- | --- | --- |
| 1 · Tình hình hiện tại | RQ1 | Thẻ KPI (/100k, % tuần trước, so cùng kỳ), đèn mức hiện tại và mức dự báo (màu + biểu tượng + chữ), giai đoạn mùa, tile map 51 bang, diễn biến nhập viện mùa này so với mùa trước | TV2, TV3, TV5 |
| 2 · Mùa vụ | RQ1, RQ2 | Chồng các mùa (mùa cũ xám, mùa đang xem có màu, so sánh 2024-25), dải mức nền, bảng khởi phát và đỉnh, số bang đã khởi phát so với các mùa trước, độ nặng | TV3 |
| 3 · Địa lý | RQ3 | Hàng điều khiển (tô màu theo mức cảnh báo / nhập viện / ILI so với mức nền / giai đoạn mùa, thanh trượt tuần, nút phát); tile map, 10 bang tăng nhanh nhất, bản đồ tuần khởi phát, cụm bang (tên cụm tính từ dữ liệu), heatmap bang × tuần | TV3 |
| 4 · Yếu tố ảnh hưởng | RQ4 | Small multiples độ ẩm và ILI (5 × 2 vùng HHS), độ ẩm trước khởi phát (Shaman), tương quan trễ, forest plot (trục log), vaccine và độ nặng, bảng bằng chứng | TV4 |
| 5 · Cảnh báo và đối ứng | RQ5 | 4 thẻ KPI (dự báo mức Cao, kỳ vọng số bang vượt ngưỡng, đã khởi phát, sắp khởi phát theo ILI / mức nền), tile map mức dự báo, 12 bang xác suất cao nhất (bảng đầy đủ trong mục mở rộng), bảng hành động, lịch sử dự báo, what-if vaccine (giả lập) | TV5, TV4 |
| Phương pháp và sức khỏe dữ liệu | – | ROC + ngưỡng Youden, calibration, AUC/DeLong, backtest lúc công bố, kiểm tra phương pháp bằng giả lập; phiên bản dữ liệu, độ đầy đủ tuần gần nhất, 28 quy tắc chất lượng, dữ liệu chèn lỗi, độ phủ bang × năm, nhật ký nguồn gốc; định nghĩa, danh mục nguồn | TV1, TV2, TV4, TV5 |

Bộ lọc chung ở thanh bên (vùng HHS → bang, mùa) áp dụng cho mọi trang: roll-up và drill-down toàn quốc → vùng → bang
(nút ⬆ ở đầu trang để quay lên). Bộ lọc được ghi lên URL (`?vung=4`, `?bang=ga`, `?mua=2024-25`) để gửi đúng một góc nhìn.

## Chạy

```bash
pip install -r src/fluwatch/dashboard/requirements.txt    # một lần
python pipelines/06_dashboard.py                          # tải bản mới nhất từ Hugging Face, mở http://localhost:8501
python pipelines/06_dashboard.py --local                  # dùng data/business/ trên máy (vd. vừa tự chạy 03–05)
python pipelines/06_dashboard.py --revision v2026-11-30-2 # khóa đúng một bản số liệu (tag Hugging Face)
python pipelines/06_dashboard.py --check                  # chạy thử 6 trang × 8 phạm vi/mùa, không cần trình duyệt
python pipelines/06_dashboard.py --figures                # hình cho Chương 6 và slide (reports/figures/tv6_*.png)
python -m pytest tests -q                                 # test đơn vị (tests/test_dashboard.py)
```

`--check` chỉ bắt lỗi Python. Lỗi khi trình duyệt dựng biểu đồ (Vega-Lite) không hiện ở đó: sau khi sửa biểu đồ, mở
trang ở cả giao diện sáng và tối (menu ⋮ → Settings → Theme) và xem biểu đồ có hiện đủ không.

## Dữ liệu

`datasource.py` hỏi Hugging Face `DragonBornRay/FluDataset` commit hiện tại (10 phút một lần), tải các file
`business/*` đúng commit đó vào `data/business/` (như `scripts/download_data.py --samples`), rồi đọc:

- bang × tuần, bang, tuần: hàm chung của TV2 `load_flu_week()`, `load_dim_state()`, `load_dim_time()`;
- file kết quả của TV3, TV4, TV5 theo hợp đồng `docs/ke_hoach.md` mục 4.2 (`season_milestones`, `season_phase`,
  `state_cluster`, `risk_rate_ratios`, `whatif`, `alert_forecast` chỉ lấy `split == "live"`, `model_eval`, `roc_points`...);
- kết quả đã commit trong git: `reports/tv4/*.csv`, `reports/data_quality/*` (TV2), `data/reference/` (ngưỡng CDC).

Server của TV1 đẩy bản mới mỗi thứ Bảy thì dashboard tự cập nhật, không phải sửa code. Câu kết luận trên đầu mỗi biểu đồ
được tính lại từ số liệu nên vẫn đúng sau mỗi lần cập nhật (kể cả tên cụm bang: xếp theo tuần đỉnh trung vị, hướng
Nam/Bắc tính từ vĩ độ trung bình). Thanh bên ghi commit và các tag trỏ vào commit đó. Không kết nối được Hugging Face
thì dùng bản trên máy và báo trên trang. File nào còn là stub (`is_stub`) hoặc thiếu thì trang báo, phần liên quan tạm
ẩn. Ngưỡng mức Cao của mô hình lấy từ cột `threshold` của `alert_forecast.parquet`; file cũ chưa có cột này thì suy
từ chính các mức cảnh báo (`metrics.infer_thresholds`) và ghi "≈".

## Đưa lên Streamlit Community Cloud

1. Gộp nhánh vào `main` trên GitHub.
2. Vào <https://share.streamlit.io> → **Create app** → chọn repo, nhánh `main`,
   **Main file path** = `src/fluwatch/dashboard/app.py`. Community Cloud tự đọc
   `src/fluwatch/dashboard/requirements.txt` (cùng thư mục với `app.py`) và `.streamlit/config.toml` ở gốc repo.
3. **Advanced settings**: Python 3.12. Muốn khóa đúng bản số liệu khi thuyết trình thì thêm secret
   `HF_REVISION = "v2026-11-30-2"` (bỏ đi để luôn dùng bản mới nhất). Dữ liệu công khai nên không cần token.
4. Lần mở đầu tải khoảng 25 MB từ Hugging Face (10–20 giây), các lần sau dùng bộ nhớ đệm.

## Cấu trúc

```
src/fluwatch/dashboard/
  app.py          điểm vào: cấu hình trang, thanh bên, điều hướng 5 trang + Phương pháp
  views/          mỗi trang một file (hien_tai, mua_vu, dia_ly, yeu_to, canh_bao, phuong_phap)
  datasource.py   phiên bản Hugging Face (commit, tag), đồng bộ, đọc mọi bảng (không import streamlit)
  metrics.py      roll-up, KPI, câu kết luận, các bảng tổng hợp (không import streamlit, có test)
  charts.py       biểu đồ Altair/Vega-Lite, màu theo giao diện sáng/tối, lớp Fill cho tile map và heatmap
  style.py        bảng màu Okabe-Ito và biến thể tối, nhãn mức cảnh báo/giai đoạn, độ tương phản WCAG, định dạng số
  tiles.py        lưới tile map 51 ô
  ui.py           bộ lọc chung, đầu trang, đèn cảnh báo, câu kết luận, dòng nguồn, bộ nhớ đệm
  check.py        chạy thử mọi trang bằng streamlit.testing (--check)
  cvd.py          giả lập mù màu, khoảng cách màu CIEDE2000 (tv6_kiem_tra_mu_mau.png)
  story.py        câu chuyện mùa đang diễn ra, cách đọc cảnh báo (tv6_cau_chuyen_<mùa>.png, reports/tv6/)
  screenshots.py  ảnh chụp các trang cho báo cáo, slide, cả một ảnh giao diện tối (Playwright)
```

## Giao diện sáng và tối

Streamlit có sẵn hai giao diện (Light nền trắng, Dark nền `#0E1117`); người xem tự đổi trong menu ⋮ → Settings.
Một biểu đồ phải đọc được ở cả hai, nên màu không cố định trong spec mà chọn lúc vẽ:

- `charts.on_bg(sáng, tối)` trả về biểu thức Vega theo độ sáng của nền (`luminance(background) < 0.5`). Chữ, trục,
  đường chính dùng `FG` / `FG_MUTED`; khe giữa các ô (tile map, heatmap) dùng `GAP` = màu nền. Không viết cứng
  `#222222`, `black` hay `white` cho chữ hoặc trục.
- Tô ô theo giá trị dùng lớp `Fill` (`alert_fill()`, `phase_fill()`, `seq_fill()`): `.channel()` cho kênh màu,
  `.text_cols()` tính sẵn màu chữ cho từng ô ở cả hai giao diện (trắng hay đen, theo độ tương phản WCAG), rồi lớp chữ
  dùng `transform_calculate(txt=PICK_TEXT)` với `color=alt.Color("txt:N", scale=None)`. Biểu đồ nhiều lớp có màu chữ
  kiểu này phải `.resolve_scale(color="independent")`, nếu không Vega-Lite gộp hai thang màu và báo lỗi trên trình
  duyệt (Python không thấy lỗi này).
- Bảng màu tối được chọn riêng, không đảo màu tự động: thang xanh cường độ và thang giai đoạn mùa đảo chiều (giá trị
  cao = sáng hơn trên nền tối); độ ẩm phân kỳ cam – xám – xanh (`style.DIVERGING`) có điểm giữa xám tối `#383838` và
  hai cực sáng hơn; ô thiếu số liệu `NO_DATA_DARK`; màu mức cảnh báo giữ nguyên ở cả hai giao diện.
- CSS trong `style.py` không đặt màu chữ hay nền trắng: chữ kế thừa màu của giao diện, nền dùng `rgba` trong suốt.

## Chú thích trên trang

- Mỗi biểu đồ: tiêu đề là câu kết luận tính từ số liệu, dưới đó tối đa một dòng chú thích giải thích chỉ số (định
  nghĩa, cách đọc, ý nghĩa nghiệp vụ). Nguồn dữ liệu gom thành một dòng ở cuối trang (`ui.source_note`); định nghĩa đầy
  đủ ở tab "Định nghĩa và nguồn dữ liệu" của trang Phương pháp.
- Không đưa lên trang: tên thành viên, đường dẫn file, mục kế hoạch, số chương báo cáo, giải thích lựa chọn thiết kế.
  Nhãn lấy từ file của nhóm khác (bảng chèn lỗi, tên quy tắc, danh mục nguồn không dấu) được đổi sang nhãn nghiệp vụ
  ngay trong `views/phuong_phap.py`, không sửa file gốc.

## Quy tắc thiết kế (kế hoạch v2 mục 9.3) và chỗ áp dụng

| Quy tắc | Áp dụng |
| --- | --- |
| Tile map thay choropleth | Trang 1, 3, 5: mỗi bang một ô bằng nhau |
| Okabe-Ito, không rainbow | Nhóm, cụm, mô hình; mức cảnh báo xanh lục – cam – đỏ cam; cường độ một tông xanh; độ ẩm cam – xám – xanh dương; biến thể tối riêng |
| Mã hóa trùng lặp | Mức cảnh báo luôn có biểu tượng ○ ◐ ● và chữ Thấp / Trung bình / Cao |
| Sơ bộ, giả lập nét đứt có nhãn | Đường 4 tuần sơ bộ nét đứt + "(sơ bộ)"; ô tile map tuần sơ bộ viền nét đứt; what-if nét đứt + "Giả lập" |
| Tiêu đề là câu kết luận | Mọi biểu đồ; câu tính từ số liệu |
| Cột từ 0, tỷ số trên trục log | Top 10 tăng nhanh, top 12 xác suất, giai đoạn mùa, tương quan trễ; forest plot trục log |
| Chống change blindness | Thang màu tile map cố định cả mùa; nút phát chuyển qua từng tuần |
| Kiểm tra mù màu (mở rộng) | `cvd.py`: ΔE00 nhỏ nhất giữa các mức cảnh báo 12,5 (mù lục), vẫn > 10; bảng màu tối kiểm tra cùng cách |

## Hạn chế đã biết

- Streamlit 1.45 chưa cho chọn trên biểu đồ nhiều lớp, nên drill-down làm qua bộ lọc thay vì bấm ô trên tile map.
- Giao diện Dark có sẵn của Streamlit 1.45 giữ màu nhấn đỏ cho nút chọn, thanh trượt; chỉnh riêng màu nhấn cho giao
  diện tối cần Streamlit ≥ 1.46 (`[theme.dark]`).
- Dự báo dạng quạt 1–4 tuần (mở rộng của TV5) chưa có; trang Cảnh báo dùng xác suất vượt ngưỡng 1–2 tuần.
- Kết quả quy tắc chất lượng và bảng bằng chứng đọc từ git (`reports/`), nên chỉ mới bằng lần commit gần nhất, có thể
  cũ hơn kho `business/` đang hiển thị.
