<!-- Nguoi phu trach: TV3. Chi sua file nay. -->

<!--
HUONG DAN (phan nay khong hien trong bao cao):
- Viet bang Markdown. Muc: "## Ten muc", muc nho: "### Ten muc nho". Khong tu danh so (tu dong danh so).
- Hinh: luu reports/figures/tvX_<ten>.png (300 dpi) roi chen (duong dan tinh tu thu muc reports/):
    ![Tieu de hinh la cau ket luan, vd. Mua 2024-25 len dinh som hon trung binh 3 tuan](figures/tvX_ten.png){width=90%}
- Bang: dong tieu de bang dat ngay duoi bang, bat dau bang dau hai cham:
    | Cot 1 | Cot 2 |
    | --- | --- |
    | ... | ... |

    : Tieu de bang
- Trich dan: [@shaman2010]; them tai lieu moi vao reports/references.bib.
- So lieu trong phan ket qua lay tu ban da khoa (tag v2026-11-30 tren Hugging Face).
- Xem thu ca quyen: python reports/build_report.py
- TV3 30/11/2026: so lieu chuong nay tu python pipelines/03_season_eda.py tren business/ tag v2026-11-30
  (du lieu tuan nhu tag v2026-11-28, moc mua theo code TV3 tren main). season_milestones.parquet trong tag
  trung tung o voi ban chay tren may. Rieng muc "Trang thai mua hien tai" lay tu ban da sua season_progress
  (tuan xac nhan tinh tu tuan moi nhat co so ILI); season_insights.json trong tag v2026-11-30 la ban truoc khi
  sua (ghi den tuan 5), se dung sau lan chay workflow tiep theo. Xem docs/sua_doi_moc_mua_30_11.md.
  So lieu goc: data/business/season_insights.json, season_signal_lead.csv, hhs_kruskal_results.csv, hhs_dunn_posthoc.csv.
-->

# Mô tả mùa vụ, khám phá dữ liệu và phân cụm

Chương này triển khai mô-đun phân tích mùa vụ (`src/fluwatch/seasonality/` và `pipelines/03_season_eda.py`) trên dữ liệu chuẩn hóa từ kho `data/business/` (`44.982` dòng × `90` cột trong `fact_flu_week`, phạm vi từ tuần kết thúc `2010-01-02` đến `2026-11-21`, tương ứng các mùa từ `2009-10` đến tuần thứ 7 của mùa `2026-27`; riêng ILINet và xét nghiệm mới có số đến tuần `2026-11-14`, tức tuần thứ 6) [@fludataset]. Nội dung chương trả lời ba câu hỏi nghiên cứu đầu tiên: xác định trạng thái pha dịch hiện tại (**RQ1**), so sánh mức độ sớm/muộn và nhẹ/nặng của các mùa (**RQ2**), và nhận diện trình tự lan dịch, các nhóm bang tương đồng cũng như hướng lan theo không gian (**RQ3**). Toàn bộ bảng kết quả (`season_milestones.parquet`, `season_phase.parquet`, `state_cluster.parquet`) được xuất theo chuẩn hợp đồng dữ liệu để Chương 4, Chương 5 và trang Dashboard dùng chung một hệ quy chiếu.

## Định nghĩa mốc mùa

Để đo lường đồng nhất trên 50 bang và Đặc khu Columbia (51 đơn vị hành chính) qua hơn 16 năm giám sát, hệ thống quy chuẩn tuần dịch theo lịch MMWR, trong đó mỗi mùa cúm bắt đầu từ tuần MMWR 40 (`season_week = 1`) và sử dụng cơ chế tính mốc mùa trong `milestones.py`.

### Xử lý dữ liệu thưa, điều kiện xét nghiệm và nguồn thay thế

Trước khi xác định các mốc dịch tễ, bốn quy tắc làm sạch nghiệp vụ được áp dụng nhất quán:

1. **Loại trừ mùa bất thường, sóng COVID-19 và dữ liệu thưa**: Hai mùa `2009-10` (dư âm đại dịch H1N1, không đủ tuần đầu mùa trong chuỗi bắt đầu từ tháng 1/2010) và `2020-21` (hoạt động cúm gần bằng 0 với `lab_pct_pos` trung bình `0,21%`, nhưng `% ILI` vẫn trung bình `1,15%` do COVID-19) được loại khỏi tập tính mức nền lịch sử, phân cụm, kiểm định và phân tích tự tương quan. Riêng mùa `2019-20`, do làn sóng COVID-19 đầu tiên từ nửa cuối tháng 3/2020 gây ra các đỉnh ILI giả (như `IA` tăng lên `10,82%` ở tuần `48` với `lab_pct_pos = 0%`, hay `NJ` và `NY` đạt đỉnh ở tuần `26`), việc xác định mốc mùa và trích xuất đường cong phân cụm của mùa `2019-20` được giới hạn tới hết tuần `24` (`2020-03-14`). Ngoài ra, hàm `mask_sparse_ili` đặt toàn bộ chuỗi `ili_pct` của một cặp `(bang, mùa)` thành thiếu nếu tỷ lệ thiếu vượt quá `30%`: bang Florida (`FL`) thiếu dữ liệu ILINet từ `2010-11` đến `2019-20`, Louisiana (`LA`) thiếu từ `2010-11` đến `2015-16`, và Delaware (`DE`) thiếu ở mùa `2010-11` [@delphi_epidata].
2. **Xác nhận lưu hành virus cúm chống khởi phát giả**: Sau đại dịch COVID-19, tỷ lệ `% ILI` ngoài mùa cúm tăng đáng kể do COVID-19 và RSV cũng gây hội chứng giống cúm. Nếu chỉ dựa thuần túy vào `% ILI`, mùa `2021-22` ghi nhận tới 22 bang "khởi phát" ngay tuần MMWR 40 trong khi tỷ lệ xét nghiệm cúm dương tính gần `0%`. Do đó, từ mùa `2016-17` trở đi, tuần đầu tiên của chuỗi 3 tuần vượt mức nền ở nguồn `ili` bắt buộc phải có tỷ lệ xét nghiệm cúm dương tính `lab_pct_pos >= 2,0%` (các tuần thiếu xét nghiệm cấp bang được nội suy bằng trung vị cùng tuần của các bang trong cùng vùng HHS qua hàm `lab_with_region_fill`). Ràng buộc này giúp loại bỏ hiệu quả các đợt bùng nổ giả do virus hô hấp khác, đồng thời cung cấp nhãn khởi phát tin cậy cho bài toán kiểm chứng giả thuyết độ ẩm (Chương 4) [@shaman2010] và mô hình cảnh báo sớm (Chương 5). Trước mùa `2016-17` chưa có số xét nghiệm cấp bang nên các mùa này giữ quy tắc ngưỡng 3 tuần liên tiếp theo tín hiệu chính.
3. **Cách ly số liệu sơ bộ khi tính mức nền và chốt đỉnh**: 4 tuần công bố gần nhất được gắn cờ `is_preliminary = True` do mạng lưới báo cáo của CDC thường xuyên hiệu chỉnh hồi cứu [@cdc_fluview]. Việc xác định mùa đã hoàn tất (`get_completed_seasons`: có dữ liệu xác nhận tối thiểu đến `season_week >= 34`), tính mức nền lịch sử và chốt tuần đỉnh chỉ sử dụng các tuần đã xác nhận (`~is_preliminary`). Riêng tuần khởi phát (`onset_week`) được đánh giá trên toàn bộ chuỗi đến tuần hiện tại nhưng yêu cầu đủ **3 tuần liên tiếp** vượt ngưỡng, do đó tại thời điểm tuần thứ 6 của mùa `2026-27`, các mốc khởi phát chỉ được xác nhận tối đa đến tuần thứ 4.
4. **Thứ tự ưu tiên nguồn khi thiếu ILINet**: Trong mùa `2025-26`, có 8 bang thiếu dữ liệu ILINet (`AK`, `CT`, `HI`, `NY`, `OK`, `OR`, `SD`, `UT`). Hàm `prepare_signal` gán tín hiệu chính (`signal_value`) theo thứ tự ưu tiên `ILINet (ili_pct)` → `NSSP cấp cứu (ed_pct_flu)` → `NHSN nhập viện (rate_flu)`, đồng thời lưu tên nguồn vào cột `source` (`ili`, `nssp` hoặc `nhsn`). Mức nền của từng bang–mùa luôn được tính trên **cùng cột và cùng đơn vị** tương ứng với `source` của bang–mùa đó, đảm bảo không trộn lẫn thang đo giữa % khám ngoại trú (ILI), % lượt cấp cứu (NSSP) và ca/100.000 dân (NHSN).

### Mức nền, tuần khởi phát, tuần đỉnh, độ nặng và pha mùa

Các mốc dịch tễ học được chuẩn hóa theo phương pháp của CDC Hoa Kỳ [@cdc_fluview; @cdc_nhsn_hrd]:

| Chỉ tiêu / Cột                            | Định nghĩa và quy tắc tính                                                                                                                                                                                                                                                                                                                                                                                                                                                     | Kiểu / Giá trị                                                                      |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------- |
| `baseline`                                 | Trung bình cộng 2 lần độ lệch chuẩn ($\bar{x} + 2s$) trên tập tuần không có cúm của tối đa 3 mùa hợp lệ gần nhất trước đó. Tuần không có cúm ưu tiên xác định khi trung vị trượt 3 tuần của `lab_pct_pos < 2%` trong ít nhất 3 tuần liên tiếp; nếu số mẫu $\le 5$ tuần thì lùi về các tuần cuối mùa (`season_week >= 34`). Mùa `2010-11` không có mùa trước hợp lệ nên `baseline` để trống (`NaN`). | `float64` (theo đơn vị của `source`)                                           |
| `onset_week`, `onset_date`               | Tuần đầu tiên trong mùa (`season_week`) và ngày kết thúc tuần của chuỗi **3 tuần liên tiếp** có `signal_value >= baseline`, đồng thời từ mùa `2016-17` tuần đầu tiên ở nguồn `ili` phải đạt `lab_pct_pos >= 2,0%` (sau bù trung vị vùng HHS).                                                                                                                                                                                       | `Int64`, `datetime64[us]`                                                          |
| `peak_week`, `peak_date`, `peak_value` | Tuần đạt giá trị cực đại của `signal_value` trong các tuần có lưu hành cúm (giới hạn `season_week <= 24` với mùa `2019-20`), chỉ chốt với các mùa đã hoàn tất (`season_week >= 34`).                                                                                                                                                                                                                                                             | `Int64`, `datetime64[us]`, `float64`                                             |
| `severity`, `severity_level`             | Giá trị đỉnh tỷ lệ nhập viện `rate_flu` (ca/100.000 dân theo NHSN) và nhãn mức độ nặng tương ứng theo thang phân loại CDC trong mùa đã hoàn tất, áp dụng từ mùa `2021-22` trở đi.                                                                                                                                                                                                                                                                 | `float64`, `string` (`rat_thap`, `thap`, `trung_binh`, `cao`, `rat_cao`) |
| `season_phase`                             | Nhãn pha theo từng tuần: trước tuần khởi phát là `chua_bat_dau`; từ tuần khởi phát đến trước tuần đỉnh (hoặc mùa đang diễn ra chưa chốt đỉnh) là `dang_len`; đúng tuần đỉnh là `dinh`; sau tuần đỉnh là `dang_giam` (để `NA` nếu chưa tính được `baseline`).                                                                                                                                                              | `string` (`4` nhãn pha)                                                           |

: Định nghĩa các cột mốc mùa và nhãn pha dịch trong `season_milestones.parquet` và `season_phase.parquet`

Toàn bộ kết quả mốc mùa được xuất ra `season_milestones.parquet` (`918` dòng = `51` đơn vị × `18` mùa, gồm `12` cột tương thích với lược đồ `fact_season_summary`) và `season_phase.parquet` (`44.931` dòng × `8` cột, bổ sung `ili_tren_muc_nen`).

## Mùa năm nay so với các mùa trước (RQ1, RQ2)

### Trạng thái mùa hiện tại 2026-27 (RQ1)

Tính đến tuần mới nhất có số ILINet (`2026-11-14`, tức `season_week = 6` của mùa `2026-27`; kho đã có dòng tuần `2026-11-21` nhưng ILINet và xét nghiệm của tuần này chưa công bố), chuỗi `% ILI` toàn quốc đạt `3,57%`, cao gấp gần đôi trung vị lịch sử tại cùng tuần thứ 6 (`1,86%`). Vì mỗi mốc khởi phát cần 3 tuần liên tiếp vượt ngưỡng nên tại tuần 6 chỉ có thể xác nhận khởi phát từ tuần thứ 4 trở về trước: đã có **`22` bang/đặc khu** khởi phát và được xác nhận (gồm `CA`, `TX`, `WA`, `NV` và nhiều bang phía Nam/Tây; ở tuần 6, tỷ lệ xét nghiệm dương tính của 15 bang trong số này có số cấp bang có trung vị `12,1%`, khoảng tứ phân vị `9,3%`–`16,2%`, khẳng định đây là đợt lưu hành cúm thật). Ở cùng tuần thứ 4 của `9` mùa trước kể từ `2016-17` (bỏ `2020-21`), trung vị lịch sử chỉ là **`4` bang**; trong `10` mùa so sánh, mùa `2026-27` đứng **thứ 2 sớm nhất** và chỉ xếp sau mùa bùng phát sớm kỷ lục `2022-23` (`26` bang). Phép so sánh chỉ đếm các khởi phát đến cùng tuần đã xác nhận được ở mùa hiện tại, để không so mùa đang diễn ra với các mùa đã có đủ số liệu. Theo `season_phase`, tại tuần `2026-11-21` có `22` đơn vị đang ở giai đoạn `dang_len` và `29` đơn vị ở trạng thái `chua_bat_dau`.

![Mùa 2026-27 có tỷ lệ % ILI đầu mùa cao hơn rõ rệt trung vị lịch sử cùng thời điểm](figures/tv3_season_overlay.png){width=90%}

![Mùa 2026-27 có 22 bang khởi phát đến tuần 4, sớm thứ 2 trong 10 mùa từ 2016-17](figures/tv3_season_progress.png){width=85%}

### Độ nặng và tiến độ qua các mùa lịch sử (RQ2)

Xét `15` mùa hoàn tất hợp lệ từ `2010-11` đến `2025-26` (loại `2020-21`), trong đó `14` mùa từ `2011-12` đến `2025-26` có đầy đủ `baseline` và mốc khởi phát (`669` quan sát `(bang, mùa)` có `onset_week` hợp lệ), phân bố tuần khởi phát lệch phải rõ rệt với trung vị toàn bộ là **tuần thứ `8`** (khoảng cuối tháng 11; IQR: tuần `6` đến tuần `11`), trong khi trung vị tuần đỉnh đạt **tuần thứ `16`–`17`** (giữa tháng 1).

| Mùa    | Nguồn (`ili` / `nssp`) | Số bang có `onset` | Tuần khởi phát trung vị | Tuần đỉnh trung vị | Đỉnh ILI trung vị (%) [IQR] | Độ nặng nhập viện trung vị (ca/100.000 dân) |
| ------- | --------------------------- | ---------------------- | --------------------------- | ---------------------- | ------------------------------ | -------------------------------------------------- |
| 2010-11 | 48 / 0                      | 0                      | –                          | 20                     | 4,58 [3,22–6,45]              | –                                                 |
| 2011-12 | 49 / 0                      | 46                     | 4,5                         | 23                     | 2,53 [1,47–3,66]              | –                                                 |
| 2012-13 | 49 / 0                      | 48                     | 6,0                         | 13                     | 5,62 [4,36–7,18]              | –                                                 |
| 2013-14 | 49 / 0                      | 47                     | 8,0                         | 14                     | 4,12 [2,89–5,72]              | –                                                 |
| 2014-15 | 49 / 0                      | 47                     | 7,0                         | 14                     | 6,44 [4,02–8,03]              | –                                                 |
| 2015-16 | 49 / 0                      | 45                     | 4,0                         | 23                     | 3,47 [2,58–4,42]              | –                                                 |
| 2016-17 | 50 / 0                      | 46                     | 11,0                        | 19                     | 4,86 [3,59–6,73]              | –                                                 |
| 2017-18 | 50 / 0                      | 49                     | 8,0                         | 18                     | 7,17 [5,32–10,76]             | –                                                 |
| 2018-19 | 50 / 0                      | 49                     | 10,0                        | 20                     | 5,22 [3,78–7,40]              | –                                                 |
| 2019-20 | 50 / 0                      | 49                     | 8,0                         | 19                     | 7,52 [5,32–9,80]              | –                                                 |
| 2021-22 | 51 / 0                      | 45                     | 11,0                        | 13                     | 3,70 [3,01–5,51]              | 1,9                                                |
| 2022-23 | 51 / 0                      | 50                     | 4,0                         | 9                      | 8,09 [5,81–9,82]              | 9,9                                                |
| 2023-24 | 51 / 0                      | 50                     | 8,0                         | 13                     | 6,00 [4,22–8,60]              | 6,7                                                |
| 2024-25 | 51 / 0                      | 51                     | 11,0                        | 19                     | 7,75 [5,52–10,08]             | 17,9                                               |
| 2025-26 | 43 / 8                      | 50                     | 10,0                        | 13                     | 8,06 [5,56–10,43]             | 13,2                                               |

: Tổng hợp các mốc mùa và độ nặng qua 15 mùa hoàn tất từ `2010-11` đến `2025-26` (không tính mùa `2020-21`)

Bốn đặc điểm chính nổi bật qua bảng tổng hợp và các biểu đồ phân phối:

- **Đến sớm không đồng nghĩa với mùa dịch nặng**: Mùa `2022-23` bùng phát sớm nhất chuỗi lịch sử (trung vị khởi phát tuần `4`, đỉnh tuần `9`), nhưng độ nặng nhập viện NHSN trung vị (`9,9` ca/100.000 dân) thấp hơn rõ rệt so với hai mùa khởi phát muộn là `2024-25` (`17,9` ca/100.000 dân — nặng nhất kể từ khi NHSN phủ đủ 51 bang, với toàn bộ `51/51` đơn vị đạt mức `cao` hoặc `rat_cao`) và `2025-26` (`13,2` ca/100.000 dân, tăng tốc lên đỉnh chỉ sau 3 tuần từ tuần `10` đến tuần `13`). Vì vậy, việc mùa `2026-27` khởi phát sớm chưa đủ cơ sở để kết luận năm nay sẽ có gánh nặng nhập viện cao.
- **Cẩn trọng khi dùng đỉnh `% ILI` để so sánh độ nặng trước và sau COVID-19**: Đỉnh `% ILI` các mùa hậu đại dịch (`7,75%–8,09%`) cao hơn mặt bằng trước đại dịch một phần do mức nền ILI ngoại trú sau COVID-19 đã dịch chuyển lên cao hơn; do đó, đánh giá độ nặng giữa các năm cần dựa vào tỷ lệ nhập viện NHSN thay vì chỉ dựa vào `% ILI`.
- **Không có xu hướng sớm dần hay muộn dần mang ý nghĩa thống kê**: Kiểm định xu hướng phi tham số Mann–Kendall trên trung vị tuần khởi phát toàn quốc qua `14` mùa (`2011-12` đến `2025-26`) cho kết quả **Kendall $\tau = 0,375$, $p = 0,073$** — chưa đạt ngưỡng ý nghĩa $\alpha = 0,05$, cho thấy biến động sớm/muộn chủ yếu mang tính đặc thù từng mùa hơn là xu thế dài hạn.
- **Quán tính ngắn hạn rất mạnh của chuỗi `% ILI`**: Phân tích tự tương quan trong nội bộ từng mùa trên dữ liệu toàn quốc cho thấy hệ số tương quan bậc 1 đạt **`r = 0,965`** và giảm đều qua các độ trễ tuần tiếp theo. Đặc tính này giải thích vì sao các đặc trưng trễ của `ili_pct` giữ vai trò nền tảng trong mô hình dự báo vượt ngưỡng (Chương 5), đồng thời đòi hỏi ước lượng sai số chuẩn cụm theo bang trong hồi quy giải thích (Chương 4).

![Đỉnh % ILI giữa các mùa biến động mạnh, các mùa sau đại dịch có trung vị cao hơn](figures/tv3_severity_boxplot.png){width=90%}

![Tuần khởi phát dịch giữa các bang lệch phải và tập trung ở nửa đầu mùa](figures/tv3_onset_histogram.png){width=90%}

![Phân bố tuần khởi phát dịch dịch chuyển rõ rệt qua các mùa cúm](figures/tv3_onset_ridgeline.png){width=85%}

![Chuỗi % ILI theo tuần có tự tương quan bậc 1 rất mạnh (r = 0,965) và giảm đều qua nhiều tuần trễ](figures/tv3_lag_acf_ili.png){width=90%}

## Tín hiệu nào báo sớm nhất

Bên cạnh ILINet, kho dữ liệu tích hợp thêm tỷ lệ xét nghiệm dương tính (`lab_pct_pos`), tỷ lệ khám cấp cứu do cúm (`ed_pct_flu`, NSSP), nồng độ virus trong nước thải (`wval_mean`, WVAL) và tỷ lệ nhập viện (`rate_flu`, NHSN). Trên 4 mùa có đầy đủ cả 5 nguồn tín hiệu (`2022-23` đến `2025-26`), mô-đun `insights.signal_lead()` xác định tuần đầu tiên mỗi tín hiệu đạt **một nửa đỉnh của chính nó** trong mùa và so sánh với mốc nửa đỉnh của nhập viện NHSN (cách chuẩn hóa theo nửa đỉnh giúp loại bỏ sự khác biệt về thang đo và mức nền giữa các nguồn).

| Tín hiệu giám sát                         | Số cặp bang–mùa (`n`) | Đi trước nhập viện (trung vị / trung bình, tuần) | Tỷ lệ bang–mùa đi trước | Giá trị $p$ (Wilcoxon) |
| --------------------------------------------- | --------------------------- | -------------------------------------------------------- | ------------------------------ | -------------------------- |
| `ili_pct` — ILI (khám ngoại trú)        | 195                         | 2,0 / 2,46                                               | 87,2%                          | < 0,001                    |
| `lab_pct_pos` — Xét nghiệm dương tính | 153                         | 1,0 / 1,26                                               | 75,8%                          | < 0,001                    |
| `ed_pct_flu` — Cấp cứu (NSSP)            | 203                         | 1,0 / 0,56                                               | 54,2%                          | < 0,001                    |
| `wval_mean` — Nước thải (WVAL)          | 173                         | 1,0 / 0,33                                               | 52,6%                          | < 0,001                    |

: Thời điểm đạt nửa đỉnh của từng tín hiệu so với nhập viện NHSN, giai đoạn `2022-23` đến `2025-26`

![ILI đạt nửa đỉnh trước nhập viện 2,5 tuần ở 87% bang-mùa; nước thải và cấp cứu gần như cùng lúc](figures/tv3_signal_lead.png){width=85%}

Trái với kỳ vọng phổ biến rằng dữ liệu nước thải luôn phản ánh dịch sớm nhất, ở cấp độ bang × tuần, `wval_mean` chỉ đạt nửa đỉnh trước nhập viện trung bình `0,33` tuần (khoảng 2 ngày) và chỉ đi trước ở `52,6%` số cặp bang–mùa; tương tự, cấp cứu NSSP đi trước trung bình `0,56` tuần (`54,2%`). Ngược lại, **tỷ lệ khám ngoại trú `ili_pct` là tín hiệu báo sớm nhất và ổn định nhất**, đi trước nhập viện trung bình **`2,46` tuần** (trung vị `2,0` tuần) trên **`87,2%`** cặp bang–mùa, tiếp theo là `lab_pct_pos` (`1,26` tuần, `75,8%`). Phát hiện này tương đồng với kết quả thực nghiệm ở Chương 5 khi việc bổ sung nước thải và cấp cứu không cải thiện đáng kể độ chính xác dự báo vượt ngưỡng so với cụm biến ILI và xét nghiệm.

## Bang nào lên trước, bang nào giống nhau (RQ3)

### Trình tự lan dịch giữa các bang qua biểu đồ nhiệt

Khi sắp xếp `51` bang/đặc khu của mùa `2024-25` theo thứ tự tuần khởi phát từ sớm nhất đến muộn nhất, biểu đồ nhiệt cho thấy khoảng cách khởi phát giữa nhóm bang đầu và cuối kéo dài tới `15` tuần: các bang phía Nam và vùng Duyên hải Vịnh như `LA` (tuần `3`), `NJ` (tuần `4`), `AZ`, `FL` (tuần `6`) và `GA` (tuần `7`) bùng phát sớm nhất, trong khi các bang vùng núi phía Bắc và Trung Tây như `ND` (tuần `16`), `MT` và `WV` (tuần `18`) khởi phát muộn hơn hơn 3 tháng nhưng đạt đỉnh gần như đồng thời với phần còn lại của cả nước quanh tuần `17`–`20`.

![Sắp xếp các bang theo tuần khởi phát mùa 2024-25 cho thấy rõ trình tự lan dịch](figures/tv3_heatmap_state_week.png){width=90%}

### Hướng lan không gian và khác biệt giữa 10 vùng HHS

Phân tích tương quan Spearman giữa thứ hạng phần trăm tuần khởi phát trong từng mùa và tọa độ trọng tâm của `49` đơn vị lục địa (`48` bang lục địa và `DC`, loại `AK` và `HI`) trên `643` cặp bang–mùa qua `14` mùa hoàn tất cho thấy:

- **Dịch cúm có xu hướng lan rõ rệt từ Nam lên Bắc**: Thứ hạng khởi phát tương quan thuận có ý nghĩa thống kê rất mạnh với vĩ độ (**Spearman $\rho = 0,266$, $p = 6,59 \times 10^{-12}$**), lặp lại cùng chiều dương ở **`11/14` mùa** (rõ nét nhất ở mùa `2022-23` với $\rho = 0,597$ và `2023-24` với $\rho = 0,532$). Kết quả này giữ nguyên khi đối chiếu trên trung vị tuần khởi phát đa mùa của từng bang (`tv3_spatial_onset_correlation.png`), phù hợp với cơ chế kích hoạt sớm của điều kiện độ ẩm tuyệt đối và mật độ giao lưu ở vĩ độ thấp [@shaman2010].
- **Không có hướng lan tuyến tính theo trục Đông–Tây**: Tương quan với kinh độ không có ý nghĩa thống kê (**Spearman $\rho = -0,050$, $p = 0,209$**).

![Bang phía Nam khởi phát sớm hơn bang phía Bắc](figures/tv3_onset_latitude.png){width=85%}

![Tương quan trung vị tuần khởi phát đa mùa theo vĩ độ và kinh độ trên 49 đơn vị lục địa](figures/tv3_spatial_onset_correlation.png){width=90%}

Ở cấp độ hành chính vùng, kiểm định phi tham số Kruskal–Wallis qua **10 vùng HHS** kết hợp hậu kiểm Dunn (hiệu chỉnh Holm) khẳng định:

| Chỉ tiêu kiểm định                | Số quan sát (`n`) | Thống kê $H$ (Kruskal–Wallis) | Giá trị $p$ | Kết luận ($\alpha = 0,05$)   |
| -------------------------------------- | --------------------- | ---------------------------------- | --------------- | -------------------------------- |
| `onset_week` (Tuần khởi phát)     | 669                   | 34,5226                            | 0,000072        | Có khác biệt có ý nghĩa    |
| `peak_value` (Đỉnh `% ILI`)      | 740                   | 143,9986                           | < 0,000001      | Có khác biệt rất mạnh       |
| `severity` (Đỉnh nhập viện NHSN) | 255                   | 5,8466                             | 0,755169        | Không khác biệt có ý nghĩa |

: Kết quả kiểm định Kruskal–Wallis giữa 10 vùng HHS

Tổng cộng có **`23` cặp vùng HHS** khác biệt có ý nghĩa thống kê ở ngưỡng Holm $p_{\text{adj}} < 0,05$ đối với `onset_week` và `peak_value` (các vùng phía Nam và Trung Đại Tây Dương khởi phát sớm hơn và có đỉnh `% ILI` cao hơn nhóm vùng miền núi/Tây Bắc). Ngược lại, tỷ lệ nhập viện đỉnh `severity` không khác biệt giữa các vùng ($p = 0,7552$), cho thấy gánh nặng nhập viện chịu chi phối nhiều hơn bởi đặc thù chủng virus từng mùa thay vì ranh giới địa lý cố định, đồng thời củng cố lập luận không dùng trực tiếp mức `% ILI` thô để so sánh độ nặng giữa các vùng.

### Phân cụm hình dạng đường cong mùa vụ (Ward và K-Means)

Để phân nhóm các bang theo **hình dạng động học mùa vụ** (lên sớm hay muộn, nhọn hay trải rộng) mà không bị chi phối bởi độ cao tuyệt đối của tỷ lệ khám, `cluster_states()` chuẩn hóa Z-score chuỗi `ili_pct` trong từng `(bang, mùa)` trên các mùa hoàn tất (bỏ phần sau tuần `24` của mùa `2019-20`), sau đó lấy trung bình thành đường cong đại diện theo `season_week` (`1..52`). Bang Florida (`FL`) bị loại do không đủ tối thiểu 6 mùa ILINet đầy đủ, còn lại **`50` đơn vị** (`49` bang và `DC`).

Thuật toán phân cụm thứ bậc (liên kết Ward) chọn **`k = 2`** theo hệ số Silhouette (`0,1753` tại $k = 2$, so với `0,1560` tại $k = 3$, `0,1614` tại $k = 4$, `0,1706` tại $k = 5$ và `0,1507` tại $k = 6$):

- **Cụm 1 (`26` đơn vị)**: `AK`, `AR`, `CT`, `DE`, `HI`, `IA`, `IN`, `KS`, `KY`, `MA`, `ME`, `MI`, `MN`, `MO`, `MT`, `ND`, `NE`, `NH`, `OH`, `OK`, `RI`, `SD`, `VT`, `WI`, `WV`, `WY` — tập trung chủ yếu ở vùng Đông Bắc, Trung Tây và miền núi phía Bắc.
- **Cụm 2 (`24` đơn vị)**: `AL`, `AZ`, `CA`, `CO`, `DC`, `GA`, `ID`, `IL`, `LA`, `MD`, `MS`, `NC`, `NJ`, `NM`, `NV`, `NY`, `OR`, `PA`, `SC`, `TN`, `TX`, `UT`, `VA`, `WA` — tập trung ở miền Nam, Duyên hải Vịnh, Trung Đại Tây Dương và Bờ Tây.

![Phân cụm Ward 50 bang theo hình dạng đường cong mùa cúm](figures/tv3_dendrogram.png){width=90%}

Chỉ số Silhouette (`0,1753`) và mức độ tương đồng giữa phân cụm Ward với K-Means (`ARI = 0,3024`) ở mức vừa phải cho thấy hình dạng đường cong mùa vụ biến thiên liên tục giữa các bang thay vì tách thành các cụm rời rạc. Tuy nhiên, dù thuật toán **không hề sử dụng thông tin tọa độ**, kiểm định hoán vị 5.000 lần trên các bang lục địa chứng minh tính liên kết vùng rất chặt chẽ: **`77,78%`** các cặp `(bang, 1 trong 3 láng giềng gần nhất)` nằm cùng một cụm, cao hơn hẳn mức ngẫu nhiên **`48,88%`** (**`p = 0,0002`**). Như vậy, các bang lân cận về địa lý chia sẻ nhịp điệu bùng phát dịch tương đồng, khớp nhất quán với quy luật lan từ Nam lên Bắc.

## Nhận xét

Tổng hợp các phát hiện từ mô-đun mùa vụ mang lại bốn hàm ý trực tiếp cho giám sát dịch tễ và cho các mô-đun mô hình hóa tiếp theo:

1. **Mùa `2026-27` khởi phát rất sớm nhưng chưa đủ kết luận về độ nặng**: Với `22` bang đã xác nhận khởi phát tính đến tuần thứ 4 (sớm thứ 2 trong 10 mùa gần nhất), hệ thống y tế cần kích hoạt sớm kế hoạch chuẩn bị nguồn lực; tuy nhiên, bài học từ mùa `2022-23` cho thấy mùa đến sớm không nhất thiết gây đỉnh nhập viện cao, do đó cần tiếp tục theo dõi sát dự báo nhập viện ở Chương 5.
2. **Ưu tiên giám sát các bang phía Nam làm chỉ báo dẫn đường**: Quy luật lan từ Nam lên Bắc ($\rho = 0,266, p = 6,59 \times 10^{-12}$) cùng tính liên kết vùng của phân cụm đường cong ($p = 0,0002$) cho phép sử dụng diễn biến tại các bang vĩ độ thấp và vùng Đông Nam làm tín hiệu cảnh báo sớm cho các bang phía Bắc và miền núi.
3. **Tập trung vào ILINet và xét nghiệm dương tính thay vì kỳ vọng quá mức vào nước thải**: Ở cấp bang × tuần, `ili_pct` đi trước nhập viện trung bình `2,46` tuần (`87,2%` bang–mùa), vượt trội so với nước thải (`0,33` tuần) và cấp cứu (`0,56` tuần); đồng thời điều kiện `lab_pct_pos >= 2,0%` là bắt buộc để loại bỏ các đợt tăng ILI giả hậu COVID-19.
4. **Hạn chế của dữ liệu**: Giai đoạn trước mùa `2016-17` thiếu chuỗi xét nghiệm cấp bang nên các mốc khởi phát thời kỳ này có độ bất định cao hơn; bang `FL` thiếu nhiều năm ILINet nên không tham gia phân cụm; ngoài ra `% ILI` đo hội chứng lâm sàng và chịu ảnh hưởng bởi cơ cấu phòng khám từng bang nên chương này tập trung so sánh thời điểm và hình dạng đường cong thay vì so sánh trực tiếp mức `% ILI` thô giữa các bang.
