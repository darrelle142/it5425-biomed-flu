<!-- Nguoi phu trach: TV1. Chi sua file nay. -->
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
- So lieu trong phan ket qua lay tu ban da khoa (tag v2026-11-30-2 tren Hugging Face).
- Xem thu ca quyen: python reports/build_report.py
-->

# Bài toán, người dùng và dữ liệu

## Bối cảnh: cúm mùa và áp lực lên hệ thống y tế

Cúm quay lại mỗi mùa đông và tạo ra một đợt tăng bệnh nhân lớn, đến gần như cùng lúc ở nhiều nơi. Theo mạng giám sát nhập viện NHSN của CDC, từ tháng 11/2024 đến tháng 4/2025 nước Mỹ có 475.998 ca nhập viện vì cúm, nhiều hơn COVID-19 (213.063) và RSV (151.292) cộng lại; đỉnh rơi vào tuần kết thúc ngày 08/02/2025 [@cdc_nhsn_hrd]. Tính trên toàn mùa 2024-25 trong kho dữ liệu của nhóm, con số này là 551.438 ca, và tại đỉnh có 48/51 bang cùng ở mức nhập viện Cao của CDC (Chương 6).

Vấn đề với người ra quyết định không phải là thiếu số liệu, mà là số liệu đến muộn và rời rạc. Mỗi nguồn giám sát trả lời một câu hỏi khác nhau, công bố vào ngày khác nhau và có đơn vị khác nhau: ILINet đo tỷ lệ khám ngoại trú vì triệu chứng giống cúm, NHSN đo số ca nhập viện, NSSP đo lượt cấp cứu, nước thải đo nồng độ virus trong cộng đồng. Bốn tuần gần nhất luôn là số sơ bộ và còn bị sửa. Trong khi đó, chuẩn bị giường bệnh, nhân lực và thuốc kháng virus cần được quyết định trước khi đỉnh dịch đến từ 1 đến 2 tuần. Một hệ thống gom các nguồn này về cùng một khung bang × tuần, kiểm tra chất lượng, rồi trả lời trực tiếp câu hỏi "mùa cúm đang ở đâu và sắp tới ra sao" sẽ rút ngắn khoảng cách đó.

## Người dùng và quyết định cần hỗ trợ

Dashboard được thiết kế cho hai nhóm người dùng chính và một nhóm phụ.

| Người dùng | Quyết định cần hỗ trợ | Cần biết | Khi nào |
| --- | --- | --- | --- |
| Cán bộ y tế dự phòng cấp bang (tương đương CDC tỉnh ở Việt Nam) | Khi nào phát cảnh báo cộng đồng, đẩy mạnh tiêm vaccine, truyền thông nguy cơ | Mùa đã bắt đầu chưa; bang mình so với các bang lân cận và các mùa trước | Mỗi tuần, sau khi CDC công bố số liệu |
| Quản lý bệnh viện | Khi nào mở thêm giường, điều chuyển nhân lực, dự trữ thuốc | Xác suất nhập viện vượt ngưỡng Cao trong 1–2 tuần tới | Mỗi tuần, đặc biệt từ tháng 11 đến tháng 2 |
| Người làm mô hình, phân tích (nhóm phụ) | Có tin được con số cảnh báo không | Độ chính xác, hiệu chỉnh xác suất, độ trễ và độ đầy đủ của dữ liệu | Khi đánh giá hoặc cải tiến hệ thống |

: Người dùng của hệ thống và quyết định họ cần đưa ra

Vì hai nhóm đầu không phải chuyên gia thống kê, mỗi trang dashboard mở đầu bằng một câu kết luận viết bằng lời thường và tính lại từ số liệu mỗi tuần; các biểu đồ kỹ thuật (ROC, calibration, kiểm định) được tách sang trang Phương pháp cho nhóm thứ ba.

## Câu hỏi nghiên cứu

Từ các quyết định trên, nhóm đặt năm câu hỏi nghiên cứu (RQ). Mỗi RQ được trả lời bằng một trang dashboard và một chương phân tích.

| RQ | Câu hỏi | Dữ liệu chính | Trang dashboard | Chương |
| --- | --- | --- | --- | --- |
| RQ1 | Mùa cúm năm nay đã bắt đầu chưa, đang ở giai đoạn nào (chưa bắt đầu, đang lên, đỉnh, đang giảm)? | ILINet, xét nghiệm, NHSN | 1 · Tình hình hiện tại | 3, 6 |
| RQ2 | So với các mùa trước, năm nay đến sớm hay muộn, nhẹ hay nặng? | ILINet 16 mùa, NHSN | 2 · Mùa vụ | 3 |
| RQ3 | Bang nào lên dịch sớm nhất, nhanh nhất; bang nào có diễn biến giống nhau; cúm lan từ đâu sang đâu? | ILINet theo bang, tọa độ | 3 · Địa lý | 3 |
| RQ4 | Yếu tố nào (độ ẩm tuyệt đối, bụi mịn, độ phủ vaccine, kỳ nghỉ lễ) đi kèm mùa cúm sớm hơn hoặc nặng hơn, với độ trễ bao nhiêu tuần? | Thời tiết, PM2.5, vaccine, lịch nghỉ lễ | 4 · Yếu tố ảnh hưởng | 4 |
| RQ5 | 1–2 tuần tới bang nào có thể vượt ngưỡng nhập viện Cao, và cần chuẩn bị gì? | NHSN, ILINet, NSSP, nước thải, lịch sử sửa số | 5 · Cảnh báo và đối ứng | 5, 6 |

: Năm câu hỏi nghiên cứu, nơi trả lời trên dashboard và trong báo cáo

## Phạm vi

- **Không gian:** 50 bang và Đặc khu Columbia (DC), tổng 51 đơn vị. Roll-up lên 10 vùng HHS và toàn quốc. Riêng phân tích độ ẩm (RQ4) làm trên 48 bang lục địa và DC như Shaman và cộng sự [@shaman2010], vì Alaska và Hawaii có khí hậu khác hẳn.
- **Thời gian:** tuần dịch tễ MMWR (chủ nhật đến thứ bảy). Một mùa cúm tính từ tuần 40 năm trước đến tuần 39 năm sau. Chuỗi ILINet dùng từ mùa 2010-11; nhập viện NHSN đủ 51 bang từ mùa 2022-23. Số liệu trong báo cáo dừng ở tuần kết thúc 21/11/2026 (tuần 7 của mùa 2026-27), là bản khóa `v2026-11-30-2` trên Hugging Face [@fludataset].
- **Vì sao chọn dữ liệu Mỹ:** đây là nơi có dữ liệu giám sát cúm công khai ở cấp bang, theo tuần, đủ dài và tải được bằng API, kèm lịch sử các lần sửa số để đánh giá mô hình đúng như lúc công bố. Việt Nam hiện chưa có nguồn tương đương công khai ở cấp tỉnh.
- **Liên hệ Việt Nam:** phương pháp và hạ tầng (thu thập tự động, kho nhiều tầng, quy tắc chất lượng, mốc mùa, mô hình cảnh báo) không phụ thuộc vào nước nào. Ở Việt Nam, mùa vụ cúm cũng gắn với độ ẩm tuyệt đối nhưng theo chiều khác vùng ôn đới [@thai2015]; Chương 7 bàn chi tiết những gì chuyển được và những gì phải ước lượng lại.
- **Ngoài phạm vi:** RSV, COVID-19, số giường bệnh; dự báo dạng quạt 1–4 tuần và hiệu chỉnh số sơ bộ (nowcasting). Đây là hướng phát triển ở Chương 7.

## Nguồn dữ liệu

Nhóm dùng 9 nguồn, đều là dữ liệu công khai. Tám nguồn đưa được về cấp bang × tuần MMWR; FluSurv-NET chỉ có ở 18 bang nên chỉ dùng để đối chiếu độ nặng. Cách lấy, lịch cập nhật và cơ chế bảo toàn của từng nguồn được trình bày ở Mục 2.1.

| # | Nguồn | Cột trong kho | RQ | Tần suất | Cách lấy |
| --- | --- | --- | --- | --- | --- |
| 1 | NHSN Hospital Respiratory Data | `hosp_flu`, `rate_flu` | 1, 2, 5 | Hằng tuần | Delphi Epidata V5 [@delphi_epidata] |
| 2 | NHSN mức nhập viện của CDC | `cdc_level` | 5 | Hằng tuần | Tự tính từ bảng ngưỡng công bố của CDC (khớp 99,4% với file CDC) |
| 3 | ILINet | `ili_pct`, `num_ili`, `num_patients` | 1–5 | Hằng tuần | Delphi Epidata V5 [@cdc_fluview] |
| 4 | FluSurv-NET | `flusurv_rate` | 2 (đối chiếu) | Hằng tuần | Delphi Epidata V5 |
| 5 | Nước thải NWSS (WVAL) | `wval` | 5 | Hằng tuần | data.cdc.gov qua GitHub Actions |
| 6 | NSSP lượt cấp cứu | `ed_pct_flu` | 1, 5 | Hằng tuần | Delphi Epidata V5 |
| 7 | Open-Meteo thời tiết và chất lượng không khí; EPA AirData | `temp_mean`, `abs_humidity`, `ah_anomaly`, `pm25_mean` | 4 | Hằng tuần (EPA vài lần mỗi năm) | API Open-Meteo, 236 thành phố [@openmeteo]; file EPA |
| 8 | CDC FluVaxView | `flu_vax_pct` | 4 | Hằng tháng | data.cdc.gov qua GitHub Actions |
| 9 | Census Vintage 2025 | `population`, trọng số thành phố | Mọi RQ | Hằng năm | Tải tay một lần |
| – | Ngày lễ, kỳ nghỉ đông | `holiday_week`, `weeks_to_holiday` | 4 | – | Tự tạo |
| – | Xét nghiệm lâm sàng (FluView) | `lab_pct_pos` | 1, 2 | Hằng tuần | Delphi Epidata V5 |

: Chín nguồn dữ liệu và vai trò trong kho

Sau khi ghép, bảng fact chính `fact_flu_week` có 44.982 dòng bang × tuần và 90 cột (gồm biến trễ, cờ số sơ bộ, cờ thiếu), kèm bảng mùa `fact_season_summary` (918 dòng bang × mùa) và các bảng chiều bang, thời gian, nguồn. Chi tiết thiết kế kho ở Mục 2.2–2.4; ý nghĩa, đơn vị và lineage của từng cột ở `docs/tu_dien_du_lieu.md`.

## Hạn chế của dữ liệu

Mọi dữ liệu tải tự động đều đủ; các khoảng trống dưới đây đến từ chính nguồn gốc, tải lại không khắc phục được. Không RQ nào bị chặn, nhưng mỗi khoảng trống có cách xử lý riêng.

| Khoảng trống | RQ ảnh hưởng | Cách xử lý |
| --- | --- | --- |
| ILINet thiếu 8 bang (AK, CT, HI, NY, OK, OR, SD, UT) từ 10/2025 đến 10/2026, khoảng 11% dân số | 1–3 (mùa 2025-26) | Xác định mốc mùa bằng NSSP, rồi NHSN; ghi rõ số bang thực dùng |
| ILINet thiếu FL từ 2010 đến 2021, LA từ 2010 đến 2016 | 1–4 | Loại hai bang ở các mùa thiếu; FL không tham gia phân cụm |
| NHSN chỉ bắt buộc báo cáo từ 11/2024; báo cáo ít từ 5/2024 đến 10/2024 | 2, 5 | Mô hình cảnh báo chỉ học trên các mùa đủ 51 bang; loại các tuần báo cáo ít |
| Bốn tuần gần nhất là số sơ bộ, còn bị sửa | 1, 5 | Cờ `is_preliminary`; dashboard vẽ nét đứt; backtest dùng đúng bản công bố |
| Xét nghiệm lâm sàng không có NY, RI | 1 | Dùng NSSP và NHSN thay thế |
| Nước thải không có ND; vaccine trống ở một số bang-mùa (MS 2025-26; DC, NJ 2018-19) | 4, 5 | Để trống, không nội suy; ghi chú trong chương liên quan |
| EPA PM2.5 có 8 tuần trung bình âm (MT, 1 trạm) | 4 | Quy tắc chất lượng đặt thành thiếu, ghi log |
| Vùng lãnh thổ lẫn vào nguồn (PR, GU, VI) | Mọi RQ | Lọc về 50 bang + DC khi dựng `clean/` |

: Các khoảng trống của dữ liệu và cách xử lý

Danh sách đầy đủ, kèm mức ảnh hưởng tới từng RQ, ở `docs/han_che_du_lieu.md`. Hai hạn chế có ảnh hưởng lớn nhất tới kết luận là chuỗi NHSN ngắn (mô hình cảnh báo chỉ có 3 mùa để học) và số sơ bộ của các tuần gần nhất. Vì nhóm lưu lại mọi bản công bố của ILINet, NHSN và NSSP (Mục 2.1), Chương 5 đo được trực tiếp ảnh hưởng của số sơ bộ: AUC chỉ giảm 0,002–0,004, nhưng lúc phát hành mới có ILI cho 63% số bang-tuần.
