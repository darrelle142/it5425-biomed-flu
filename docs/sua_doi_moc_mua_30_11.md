# Chạy lại mốc mùa theo định nghĩa mới (30/11/2026)

> 📍 [Mục lục tài liệu](README.md) · Kế hoạch: [ke_hoach.md](ke_hoach.md) (mục 10: các điểm đã chốt) · Lần sửa trước: [sua_doi_tv3_4_5.md](sua_doi_tv3_4_5.md)

**Người thực hiện:** Dũng (quản lý tiến độ, TV4). Dũng làm thay phần việc của TV2 (Kiên) và TV3 (Duy) với sự đồng ý của hai bạn ngày 30/11/2026, và bấm chạy workflow thay TV1 (Hiếu). Mọi commit làm thay đều ghi rõ "Dung lam thay TVx" trong commit message.
**Trong báo cáo, mỗi phần vẫn là của thành viên phụ trách** (Chương 3 của TV3, từ điển dữ liệu và `load.py` của TV2, Chương 4 của TV4). Không chương nào nhắc tên người làm thay.
**Nhánh:** `ql/chay-lai-moc-mua`, gộp vào `main` qua Pull Request.

## 1. Vì sao phải chạy lại

| Vấn đề | Bằng chứng |
| --- | --- |
| Code mốc mùa mới của TV3 (PR #10, gộp 30/11) đổi cách tính mức nền: tuần không có cúm xác định theo xét nghiệm (< 2%), dự phòng theo tuần mùa ≥ 34 | Chạy code mới trên dữ liệu tag `v2026-11-28`: **275/918 bang-mùa đổi tuần khởi phát** (160 lệch ≥ 2 tuần), 748 đổi mức nền, 31 đổi tuần đỉnh |
| Chưa ai chạy lại, nên các chương dùng mốc khác nhau | Chương 3 theo mốc mới (dữ liệu đến 14/11); Chương 4, 5, 6 theo mốc bản 24/11 |
| Tag khóa `v2026-11-26` trong kế hoạch không tồn tại | Hugging Face chỉ có `v2026-11-24`, `v2026-11-24-2`, `v2026-11-28`; các chương ghi 4 tag khác nhau |
| `load._finalize` (TV2) vẫn đổi `onset_week`, `peak_week` sang kiểu ngày | Số 12 thành `1970-01-01 00:00:00.000000012`, `.between(5, 30)` báo `TypeError` |

**Quyết định (Dũng, 30/11):** dữ liệu tuần giữ như tag `v2026-11-28`; chạy lại mốc mùa bằng code TV3 trên `main`, rồi chạy lại TV4, TV5; mọi chương lấy số từ tag mới. Lý do:

1. **Tái lập được:** chạy code trên `main` phải ra đúng số trong báo cáo và dashboard.
2. **Không chọn phương pháp theo kết quả:** mốc bản 24/11 cho kết quả Shaman đẹp hơn (p = 0,0009 so với 0,015), nhưng định nghĩa mới gần cách của CDC hơn và được TV3 chọn trước khi biết ảnh hưởng. Kết quả theo mốc cũ được giữ làm phân tích độ nhạy, không làm kết quả chính.
3. **Một định nghĩa khởi phát cho cả nhóm**, như đã chốt ngày 24/11.
4. **Ít việc nhất:** Chương 3 đã viết theo định nghĩa mới.

## 2. Đã làm

| Việc | Phần của | Kết quả | Commit / lượt chạy |
| --- | --- | --- | --- |
| Chạy workflow `weekly_update` (steps `audit analysis merge`, có upload) | TV1 | Tag **`v2026-11-30`** (commit HF `142ce245`), đã sao lưu sang repo dự phòng. Dữ liệu tuần giống tag 28 (44.982 dòng, đến 21/11). Pipeline 03, 04, 05 chạy trên CI; kho ghép lại; 27/28 quy tắc chất lượng đạt, 1 cảnh báo (R09, mức 2) | [run 46425551472](https://github.com/darrelle142/it5425-biomed-flu/actions/runs/46425551472) |
| `load._finalize`: `onset_week`, `peak_week` giữ Int64; `onset_date`, `peak_date` kiểu ngày; `severity` float; `severity_level` string | TV2 | `load_season_summary()` dùng được, không còn lỗi kiểu | `TV2 load._finalize: ...` |
| Sinh lại `docs/tu_dien_du_lieu.md` từ `catalog.py` trên kho tag `v2026-11-30` | TV2 | Mô tả mức nền mới; thêm `onset_date`, `peak_date`, `severity_level`. Tên kiểu đổi `object` → `str` do pandas 3.1.1 (giống máy CI) | `TV2 tu dien du lieu: ...` |
| `ke_hoach.md` mục 10: cách tính mức nền mới và căn cứ bỏ tuần mùa ≤ 3; quy tắc tuần đỉnh, mùa 2019-20, tuần sơ bộ | TV3 | Căn cứ: từ 2016-17, 17,3% bang-tuần ở tuần mùa 1–3 đã có xét nghiệm dương tính ≥ 2% (2022-23: 46,2%), so với 12,7% ở tuần mùa ≥ 34; trước 2016-17, ILI tuần 1–3 cao hơn tuần ≥ 34 ở 83% bang-mùa | `ke_hoach muc 10: ...` |
| Sửa `season_progress` (`insights.py`): tuần đã xác nhận khởi phát tính từ **tuần mới nhất có số ILI**, không phải tuần mới nhất của kho | TV3 | Tag 28 có dòng tuần 21/11 nhưng 0/51 bang có ILI. Bản cũ so mùa này (chỉ đếm được đến tuần 4) với lịch sử ở tuần 5 (trung vị 6 bang, 2022-23: 35 bang). Bản sửa: 22 bang đến tuần 4, trung vị lịch sử 4, sớm thứ 2/10 | `TV3 season_progress: ...` |
| Chương 3: số liệu từ tag `v2026-11-30` | TV3 | Chạy lại 03 trên dữ liệu tag 24-2 dựng lại đúng mọi số cũ; trên dữ liệu mới, mọi kết quả lịch sử giữ nguyên. Chỉ đổi phạm vi dữ liệu, đoạn mùa hiện tại và hình `tv3_season_overlay` | `Chuong 3: ...` |
| Chương 4: Shaman theo mốc mới, bảng độ nhạy 3 định nghĩa; chạy lại toàn bộ `04 --sim` trên dữ liệu tag `v2026-11-30` | TV4 | Xem mục 3 | `Chuong 4: ...` |

## 3. Kết quả nổi bật

**Mốc mùa (Chương 3).** Mọi kết quả lịch sử không đổi so với bản Chương 3 ngày 30/11 trước đó: trung vị khởi phát tuần 8, 669 bang-mùa có khởi phát, Kruskal-Wallis giữa vùng HHS p = 0,000072, hướng lan Nam → Bắc ρ = 0,266. Mùa 2026-27: 22 bang khởi phát đến tuần 4, sớm thứ 2/10 mùa (sau 2022-23).

**Shaman (Chương 4), cùng dữ liệu tuần, cùng code:**

| Định nghĩa mốc khởi phát | Bang-mùa | Độ chênh độ ẩm trước khởi phát (g/m³) | Giả thuyết 0 | p |
| --- | --- | --- | --- | --- |
| (a) Chính thức (code TV3 trên `main`) | 498 | −0,050 | +0,030 | 0,015 |
| (b) Bản 24/11 (mức nền theo lịch) | 520 | −0,075 | +0,042 | 0,0009 |
| (c) Như (a), bỏ điều kiện xét nghiệm | 437 | +0,006 | +0,028 | 0,30 |

**Lưu ý khi đọc `reports/tv4/shaman_do_nhay.csv`:** cột `mo_ta` có dấu phẩy và được đặt trong ngoặc kép. Đừng tách cột bằng `cut -d,` hay tách chuỗi theo dấu phẩy, vì dòng (c) sẽ bị lệch cột (ví dụ cột p hiện thành 0,109, thực ra là cận trên của khoảng giả thuyết 0). Hãy đọc bằng `pandas.read_csv` hoặc Excel. Số đúng của dòng (c): 437 bang-mùa, p = 0,2954 (≈ 0,30).

Kết quả chính là (a), chọn trước khi tính (b), (c). Có xét nghiệm xác nhận thì cùng chiều Shaman với cả hai cách tính mức nền; bỏ điều kiện xét nghiệm thì liên hệ mất (22% "khởi phát" từ 2016-17 rơi vào tuần xét nghiệm dương tính < 2%). Câu "tín hiệu rõ hơn gấp ba lần" trong Chương 4 cũ đã bỏ. Tương quan trễ, Negative Binomial và what-if không dùng mốc khởi phát nên không đổi (đã đối chiếu: chênh lệch bằng 0).

**TV5 (số trên CI, chưa đưa vào Chương 5):** mô hình khởi phát AUC 0,833 (bản đầy đủ) và 0,658 (bản base), trước đây 0,820 và 0,672. Mô hình vượt ngưỡng 1 tuần AUC 0,993 [0,990–0,996]. Backtest như lúc công bố: 45 bang được báo trước tuần Cao đầu tiên, tầm báo trước trung vị 1 tuần.

## 4. Việc tiếp theo của từng người (sau khi pull `main`; đã cập nhật ở mục 5)

| Người | Việc |
| --- | --- |
| **TV1 (Hiếu)** | 1. Sau khi PR này gộp, chạy lại workflow `weekly_update` (steps `audit analysis merge`, tích upload) **trước lượt tự chạy sáng thứ Bảy**, để `season_insights.json` trên Hugging Face có bản sửa `season_progress`. Mốc mùa, kết quả TV4, TV5 không đổi (cùng dữ liệu, cùng code). Nếu để lịch tự chạy trước thì dữ liệu tuần mới sẽ vào kho, số liệu các chương sẽ lệch. 2. Nếu lượt chạy đó tạo tag mới (ví dụ `v2026-12-0x`), đổi tên tag trong mọi chương cho thống nhất (Chương 3, 4 đang ghi `v2026-11-30`). 3. `ke_hoach.md` mục 1b: ghi tag khóa thật thay cho `v2026-11-26`. 4. Đổi tag trong Chương 6, 7, phần tóm tắt; đối chiếu số ở mục "Trả lời các câu hỏi nghiên cứu" của Chương 7 với Chương 3–5; ghép lại quyển báo cáo |
| **TV5 (Hoan)** | Tải dữ liệu tag `v2026-11-30-2` (`python scripts/download_data.py`, hoặc tải `business/` của tag), chạy `python pipelines/05_alert_model.py` để có `data/business/tv5_chapter_numbers.md` (file này sinh trên CI nhưng không được đẩy lên Hugging Face), rồi cập nhật Chương 5: AUC, KTC, DeLong, ROC, PR, backtest. Đoạn "Khởi phát" thay đổi nhiều nhất (0,820 → 0,833 bản đầy đủ). Không sửa số theo tag 24 hay 28 |
| **TV6** | 1. Dashboard tự đọc bản mới nhất, không cần đổi tag trong code (xem mục 5). 2. `metrics.confirmed_by_week` có cùng lỗi như `season_progress` cũ: lấy tuần mới nhất của kho (21/11, chưa có ILI) nên tính "đã xác nhận đến tuần 5"; nên lấy tuần mới nhất có `ili_pct`. 3. `load_season_summary()` đã dùng được (ghi chú ở `datasource.py` dòng 269 không còn đúng). 4. Cập nhật Chương 6, nhất là câu chuyện mùa 2024-25 (dùng mốc khởi phát và tuần đỉnh), và slide |
| **TV2 (Kiên), TV3 (Duy)** | Đọc lại các commit làm thay ở mục 2. Nếu không đồng ý điểm nào thì sửa trên nhánh của mình và báo nhóm |

## 5. Cập nhật sau lượt chạy lại (30/11, tối)

**Tag khóa cuối: `v2026-11-30-2`** ([run 46438469562](https://github.com/darrelle142/it5425-biomed-flu/actions/runs/46438469562), sau khi gộp PR #13). Mọi chương, slide và số trên dashboard khi thuyết trình lấy từ tag này.

| Kiểm tra | Kết quả |
| --- | --- |
| Dữ liệu tuần (`fact_flu_week`) so với tag `v2026-11-28` và `v2026-11-30` | Trùng từng ô (44.982 dòng × 90 cột, 0 ô khác khi so theo giá trị) |
| `season_milestones.parquet` so với `v2026-11-30` | Cùng sha1 |
| `season_insights.json` | Đã có bản sửa `season_progress`: 22 bang khởi phát đến tuần 4, trung vị lịch sử 4, sớm thứ 2/10 |
| Mô hình TV5 (`model_eval.json`, 332 chỉ số, so với tag 28) | 45 chỉ số đổi, **tất cả thuộc mô hình khởi phát**; mô hình vượt ngưỡng 1, 2 tuần không đổi chỉ số nào |

**Không chỉnh lại mô hình.** Dữ liệu không đổi; chỉ nhãn khởi phát đổi theo định nghĩa đã chốt. Chỉnh mô hình sau khi đã thấy kết quả trên tập kiểm tra là chọn mô hình theo tập kiểm tra, sai phương pháp. TV5 chỉ cập nhật số và cách đọc kết quả.

**Phần TV5, TV6 đang có trên `main` là bản cũ** (TV5 gộp 24/11, TV6 29/11, đều trên mốc cũ). Cần cập nhật:

| Người | Chỗ | Cũ (tag 28) | Mới (tag `v2026-11-30-2`) |
| --- | --- | --- | --- |
| TV5 | Chương 5, mô hình khởi phát: AUC bản đầy đủ / base / nền hiện trạng | 0,820 / 0,672 / 0,872 | 0,833 / 0,607 / 0,845 (chạy lại DeLong; Hosmer-Lemeshow bản đầy đủ p < 0,001; tại ngưỡng train độ nhạy 0,71 → 0,56, độ đặc hiệu 0,76 → 0,90; n test 412 → 371) |
| TV6 | Chương 6 và hình trang 1: số bang đã khởi phát tuần 21/11 | 27/51 | 22/51 |
| TV6 | Chương 6: đoạn nói `load_season_summary()` còn đổi kiểu ngày | – | Bỏ (đã sửa trong PR #13) |
| TV6 | `metrics.confirmed_by_week` | Tuần mới nhất của kho | Tuần mới nhất có `ili_pct` (như `season_progress` của TV3) |

Dashboard mặc định đọc bản mới nhất trên Hugging Face nên tự có dữ liệu mới; chữ `v2026-11-26` trong `datasource.py`, `ui.py` chỉ là ví dụ trong ghi chú.

**ILI toàn quốc (chốt 30/11).** Trung bình `ili_pct` các bang có trọng số theo dân số bang, giống wILI của CDC (tuần 14/11: nhóm 3,77%, CDC 3,80%). Dashboard đã tính như vậy; Chương 3 trước đây dùng tổng ca / tổng lượt khám (3,57%, giống ILI không trọng số của CDC) nên đã đổi theo (`seasonality/plots._national_ili_by_week`, hình `tv3_season_overlay`, `tv3_lag_acf_ili`; r bậc 1 0,965 → 0,967). Kết luận không đổi. Xem `ke_hoach.md` mục 10.

### Chạy tay workflow `weekly_update`: điền ô steps thế nào

| Mục đích | Ô `steps` | Tích `upload` | Chuyện gì xảy ra |
| --- | --- | --- | --- |
| Chạy lại phân tích trên **đúng dữ liệu đã khóa** (sau khi sửa code TV3–TV5) | `audit analysis merge` | Có | Không tải số mới; chạy 03, 04, 05 trên kho hiện có, ghép lại, kiểm tra chất lượng, đẩy lên, gắn tag mới |
| Cập nhật hằng tuần (lượt tự chạy thứ Bảy, Chủ nhật làm việc này) | để trống | Có | Tải số mới từ Delphi, thời tiết, dựng lại toàn bộ kho rồi mới phân tích; **số liệu có thể đổi** |
| Chạy thử, không đẩy | bất kỳ | Không | Không ghi gì lên Hugging Face |

- `audit` bắt buộc có trong lượt có upload: `01_ingest.py` từ chối đẩy nếu lượt đó không chạy kiểm tra dữ liệu thô.
- Để trống ô steps khi cần giữ dữ liệu đã khóa là **rủi ro**: nếu CDC vừa công bố tuần mới hoặc sửa số cũ, kho đổi và số trong báo cáo không còn khớp tag. Lượt ngày 30/11 để trống nhưng số không đổi chỉ vì Delphi chưa có tuần mới (ILINet mới nhất vẫn là 14/11). Mỗi lượt có upload tạo tag mới, tag cũ giữ nguyên, nên không mất gì; chỉ là phải đổi tên tag trong báo cáo và đối chiếu lại số.
