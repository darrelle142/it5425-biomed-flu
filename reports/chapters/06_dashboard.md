<!-- Nguoi phu trach: TV6. Chi sua file nay. -->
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
- So lieu trong phan ket qua lay tu ban da khoa (tag v2026-11-19 tren Hugging Face).
- Xem thu ca quyen: python reports/build_report.py
- TV6 29/11/2026: so lieu trong chuong lay tu tag v2026-11-28 tren Hugging Face (kho dung 28/11, so lieu den tuan
  21/11/2026; thu muc business/ giong het commit 45eadfc8). Tag khoa so lieu v2026-11-26 trong ke hoach chua duoc tao.
  Hinh: python pipelines/06_dashboard.py --figures (tv6_*.png). So lieu cau chuyen: reports/tv6/cau_chuyen_2024_25.json.
  Dien dia chi ban online sau khi trien khai Streamlit Community Cloud (muc "Kien truc").
-->

# Dashboard và kể chuyện bằng dữ liệu

Các chương trước trả lời năm câu hỏi nghiên cứu bằng phân tích. Chương này đưa các câu trả lời đó đến người cần dùng: một dashboard Streamlit gồm 5 trang cho cán bộ y tế và 1 trang Phương pháp cho người làm mô hình, đọc thẳng dữ liệu từ kho trên Hugging Face và tự cập nhật mỗi tuần. Phần cuối chương dựng lại mùa cúm 2024-25, mùa nặng nhất kể từ khi có số liệu nhập viện NHSN, để xem dashboard sẽ nói gì nếu đã chạy vào thời điểm đó.

Mọi số liệu trong chương lấy từ tag `v2026-11-28` trên Hugging Face [@fludataset] (kho dựng ngày 28/11/2026, số liệu đến tuần kết thúc 21/11/2026, tuần 7 của mùa 2026-27). Dashboard chạy bằng `python pipelines/06_dashboard.py`; mã nằm trong `src/fluwatch/dashboard/`.

## Thiết kế cho người dùng

### Người dùng và câu hỏi

Người dùng chính là cán bộ y tế dự phòng cấp bang hoặc quốc gia (tương đương CDC tỉnh ở Việt Nam) và người quản lý bệnh viện cần lên kế hoạch giường bệnh. Họ không cần biết mô hình logistic hay kiểm định DeLong; họ cần biết tuần này thế nào, sắp tới ra sao và nên làm gì. Vì vậy mỗi trang trả lời đúng một câu hỏi nghiên cứu, còn các biểu đồ kỹ thuật (ROC, calibration, backtest, chất lượng dữ liệu) được tách sang trang Phương pháp (kế hoạch v2 mục 9.2).

| Trang | Câu hỏi của người dùng | RQ | Biểu đồ chính | Dữ liệu của |
| --- | --- | --- | --- | --- |
| 1. Tình hình hiện tại | Tuần này thế nào, mùa cúm đang ở giai đoạn nào? | RQ1 | Thẻ KPI, đèn cảnh báo, giai đoạn mùa, tile map 51 bang | TV2, TV3, TV5 |
| 2. Mùa vụ | Năm nay đến sớm hay muộn, nhẹ hay nặng? | RQ1, RQ2 | Chồng các mùa, dải mức nền, bảng khởi phát và đỉnh, phân bố tuần khởi phát, độ nặng | TV3 |
| 3. Địa lý | Bang nào lên trước, bang nào giống nhau, cúm lan đi đâu? | RQ3 | Tile map có thanh trượt tuần, bản đồ tuần khởi phát, cụm bang, heatmap bang × tuần, 10 bang tăng nhanh nhất | TV3 |
| 4. Yếu tố ảnh hưởng | Cái gì đi kèm mùa cúm sớm hơn, nặng hơn? | RQ4 | Small multiples độ ẩm và ILI, độ ẩm trước khởi phát, tương quan trễ, forest plot, bảng bằng chứng | TV4 |
| 5. Cảnh báo và đối ứng | Sắp tới cần chuẩn bị gì? | RQ5 | Xác suất vượt mức Cao 1–2 tuần tới, bảng hành động theo mức cảnh báo, what-if vaccine | TV5, TV4 |
| Phương pháp | Mô hình và dữ liệu đáng tin đến đâu? | – | ROC, calibration, backtest, giả lập; phiên bản, độ đầy đủ, quy tắc chất lượng, độ phủ | TV1, TV2, TV4, TV5 |

: Năm trang và trang Phương pháp: mỗi trang trả lời một câu hỏi

Bộ lọc chung ở thanh bên gồm vùng HHS, bang và mùa, áp dụng cho mọi trang. Người dùng đi xuống (drill-down) từ toàn quốc → vùng → bang bằng cách chọn vùng rồi chọn bang, và đi lên (roll-up) bằng hai nút "⬆ Toàn quốc", "⬆ Vùng" ở đầu trang. Khi gộp nhiều bang, tỷ lệ nhập viện bằng tổng số ca chia tổng dân số; ILI, cấp cứu, xét nghiệm, độ ẩm lấy trung bình gia quyền theo dân số. Mức CDC toàn quốc tính từ ngưỡng "USA" của CDC; cấp vùng không có ngưỡng chính thức nên dashboard chỉ đếm số bang ở mỗi mức. Bộ lọc được ghi lên địa chỉ trang (ví dụ `?bang=ga&mua=2024-25`) để gửi cho đồng nghiệp đúng một góc nhìn.

### Kiến trúc: dữ liệu đi từ kho đến màn hình

Dashboard không giữ bản sao dữ liệu riêng. Mỗi 10 phút, nó hỏi Hugging Face commit mới nhất của kho; có commit mới thì tải các file `business/` của commit đó (khoảng 25 MB) và đọc bằng chính các hàm chung của TV2 (`load_flu_week()`, `load_dim_state()`, `load_dim_time()`). File kết quả của TV3, TV4, TV5 được đọc đúng theo hợp đồng tên file, tên cột đã chốt (`season_milestones`, `season_phase`, `state_cluster`, `risk_rate_ratios`, `whatif`, `alert_forecast`, `model_eval`...). Khi server tự động của TV1 chạy xong mỗi thứ Bảy, dashboard tự hiện số liệu mới mà không ai phải sửa code.

Ba cơ chế giữ cho dashboard đáng tin khi dữ liệu thay đổi:

- **Khóa phiên bản.** Đặt biến `FLUWATCH_HF_REVISION` (hoặc secret `HF_REVISION` trên Streamlit Cloud) bằng một tag như `v2026-11-28` để mọi người xem đúng bản số liệu dùng trong báo cáo. Thanh bên luôn ghi commit, tag và thời điểm dựng kho đang hiển thị.
- **Báo lỗi thay vì hiện sai.** File còn là stub (`is_stub = true`), file thiếu, hay mất kết nối Hugging Face đều hiện cảnh báo ở đầu trang; phần liên quan tạm ẩn, các phần khác vẫn chạy.
- **Câu kết luận tính từ số liệu.** Tiêu đề mỗi biểu đồ là một câu kết luận, nhưng câu đó được sinh từ số liệu đang hiển thị (ví dụ "Tuần 21/11 (sơ bộ): 0 bang mức Cao, 22 bang Trung bình, 29 bang Thấp"), nên vẫn đúng sau mỗi lần cập nhật.

Trong lúc làm dashboard, chúng tôi phát hiện hàm `load_season_summary()` vẫn đổi `onset_week`, `peak_week` sang kiểu ngày, trong khi từ 24/11 hai cột này là số tuần trong mùa (tuần 27 thành 1970-01-01). Dashboard đọc thẳng `season_milestones.parquet` của TV3 để tránh lỗi này; lỗi đã được báo cho TV2.

Bản online triển khai trên Streamlit Community Cloud với tệp chính `src/fluwatch/dashboard/app.py`; địa chỉ: *(điền sau khi triển khai)*. Trước khi đưa lên, mọi trang được chạy thử tự động bằng `python pipelines/06_dashboard.py --check`: 6 trang × 8 trường hợp (toàn quốc, một vùng, bốn bang trong đó có AK ngoài lục địa, mùa hiện tại, mùa 2024-25, mùa 2016-17), 48/48 lần chạy không lỗi; phần tính toán có 11 test đơn vị (`tests/test_dashboard.py`).

### Quy tắc trình bày

Mỗi biến được gán vào kênh thị giác hiệu quả nhất với kiểu dữ liệu của nó, theo kế hoạch v2 mục 9.3.

| Biến | Kiểu | Kênh thị giác trên dashboard |
| --- | --- | --- |
| Tỷ lệ nhập viện, ILI | Định lượng (tỷ lệ) | Vị trí trên trục chung (đường, cột); độ đậm một tông xanh trên tile map, heatmap |
| Độ ẩm tuyệt đối so với bình thường | Định lượng, có điểm 0 ý nghĩa | Màu phân kỳ xanh dương – cam, điểm giữa 0 (cam = khô hơn bình thường) |
| Giai đoạn mùa | Thứ bậc | Thang xanh 4 bậc kèm nhãn chữ |
| Mức cảnh báo | Thứ bậc | Màu + biểu tượng ○ ◐ ● + chữ Thấp / Trung bình / Cao |
| Bang, cụm | Danh định | Vị trí trên tile map; tối đa 2–5 màu Okabe-Ito cho cụm, mô hình, mùa |
| Số liệu sơ bộ, giả lập | Danh định | Nét đứt và nhãn chữ "sơ bộ", "Giả lập" |

: Mã hóa biến sang kênh thị giác

**Tile map thay bản đồ diện tích.** Mỗi bang một ô vuông bằng nhau, giữ vị trí tương đối Đông – Tây, Bắc – Nam. Trên bản đồ thường, Texas hay Montana chiếm diện tích lớn nên bị nhìn "nặng" hơn New Jersey hay Massachusetts dù số dân ít hơn nhiều; con người đánh giá diện tích kém chính xác (định luật Stevens), nên dùng ô bằng nhau công bằng hơn.

**Màu cho người mù màu.** Bảng màu nhóm là Okabe-Ito; cường độ dùng một tông xanh; không dùng thang cầu vồng. Mức cảnh báo không chỉ dựa vào màu: luôn có biểu tượng và chữ đi kèm. Chúng tôi kiểm tra bằng giả lập ba dạng mù màu (ma trận Machado 2009) và đo khoảng cách màu CIEDE2000 giữa các nhóm: với màu mức cảnh báo, khoảng cách nhỏ nhất là 22,2 ở người thị giác bình thường và 12,5 ở người mù màu lục (deuteranopia), vẫn trên ngưỡng 10 thường coi là phân biệt rõ.

![Màu mức cảnh báo vẫn tách được khi giả lập cả 3 dạng mù màu, và luôn đi kèm biểu tượng cùng chữ](figures/tv6_kiem_tra_mu_mau.png){width=100%}

**Số liệu chưa chắc chắn được vẽ khác đi.** Bốn tuần gần nhất là số sơ bộ (CDC còn sửa khi bệnh viện báo cáo bổ sung): trên đường vẽ nét đứt kèm nhãn "(sơ bộ)", trên tile map viền ô nét đứt. Kịch bản what-if của TV4 là số giả lập: vẽ nét đứt, có dải khoảng tin cậy và nhãn "Giả lập". Cột luôn bắt đầu từ 0; rate ratio vẽ trên trục log.

**Chống change blindness.** Thang màu của tile map được cố định cho cả mùa, nên khi kéo thanh trượt tuần hoặc bấm nút "▶ Phát", màu đậm lên là do dịch tăng thật chứ không phải do thang màu tự co giãn.

## Năm trang và trang Phương pháp

### Trang 1. Tình hình hiện tại

![Tuần 21/11/2026: 27/51 bang đã vào mùa cúm, 22 bang mức Trung bình, chưa bang nào mức Cao](figures/tv6_trang1_hien_tai.png){width=100%}

Dòng đầu trang là câu trả lời cho RQ1. Tuần kết thúc 21/11/2026, 27/51 bang đã khởi phát (giai đoạn "đang lên"), 22 bang ở mức Trung bình, 29 bang mức Thấp, chưa bang nào mức Cao. Tỷ lệ nhập viện toàn quốc 4,11/100.000 dân, tăng 14% so với tuần trước, tăng 6 tuần liên tiếp và gấp 5,8 lần cùng kỳ mùa 2025-26. Hai đèn cảnh báo cho thấy mức hiện tại (Trung bình, tính từ tổng 51 bang và ngưỡng toàn quốc) và mức dự báo tuần sau của TV5. Thẻ KPI ghi rõ tuần của từng nguồn vì các nguồn công bố trễ khác nhau: NHSN, NSSP đã có tuần 21/11, còn ILINet mới đến tuần 14/11.

### Trang 2. Mùa vụ

![Tuần 6 của mùa 2026-27, ILI toàn quốc 3,77%, cao thứ 2 trong 16 mùa ở cùng tuần](figures/tv6_trang2_mua_vu.png){width=100%}

Các mùa cũ vẽ xám, mùa đang xem xanh dương, mùa so sánh cam (mặc định 2024-25); màu chỉ dùng để làm nổi bật, nhãn ghi trực tiếp ở cuối đường thay cho chú giải. Dải xanh nhạt là vùng dưới mức nền ILI của TV3, tức ngoài mùa cúm. Với mùa đang diễn ra, trang không so trung vị tuần khởi phát (chỉ tính các bang đã khởi phát nên luôn "sớm") mà so số bang đã khởi phát đến cùng một tuần, giống cách của TV3: đến tuần 5, mùa 2026-27 có 27 bang, trong khi các mùa từ 2016-17 có trung vị 6 bang, sớm thứ 2/10 mùa (RQ2). Biểu đồ hộp ở cuối trang trả lời vế "nặng hay nhẹ": mùa 2024-25 có đỉnh nhập viện trung vị 17,9/100.000, gấp 9,7 lần mùa nhẹ nhất 2021-22.

### Trang 3. Địa lý

![Tuần đỉnh 08/02/2025: 48/51 bang ở mức Cao](figures/tv6_trang3_dia_ly_2024_25.png){width=100%}

Trang Địa lý trả lời RQ3. Tile map có thanh trượt tuần; với mùa đã kết thúc, thanh trượt mặc định ở tuần đỉnh toàn quốc (hình trên: 08/02/2025, 48 bang mức Cao). Cạnh đó là 10 bang tăng nhanh nhất so với tuần trước; chỉ xét bang có nhập viện tuần trước ≥ 1/100.000 vì mẫu số nhỏ làm phần trăm tăng rất lớn. Bên dưới, bản đồ tuần khởi phát và heatmap bang × tuần sắp theo tuần khởi phát cho thấy hướng lan: mùa 2024-25 bắt đầu ở AZ, NJ, CA (tuần 5) và kết thúc ở WY, WV, MT (tuần 19). Bản đồ cụm của TV3 cho thấy 11 bang cụm Đông Nam lên đỉnh sớm hơn các bang còn lại 4 tuần (tuần 13 so với 17), dù phân cụm không dùng tọa độ.

### Trang 4. Yếu tố ảnh hưởng

![Độ ẩm tuyệt đối thấp bất thường 2–4 tuần trước khởi phát, PM2.5 cao đi kèm ILI cao hơn](figures/tv6_trang4_yeu_to.png){width=100%}

Small multiples dùng chung trục để so sánh công bằng giữa các bang (hoặc 10 vùng HHS khi xem toàn quốc): nền mỗi ô là độ ẩm so với bình thường (cam là khô), đường đen là ILI, vạch đứt là tuần khởi phát. Biểu đồ "độ ẩm quanh tuần khởi phát" dựng lại kiểm chứng Shaman 2010 của TV4 trên 520 cặp bang-mùa: 2–4 tuần trước khởi phát, độ ẩm thấp hơn bình thường 0,075 g/m³, trong khi tuần chọn ngẫu nhiên lại cao hơn 0,042 g/m³ (kiểm định hoán vị p < 0,001) [@shaman2010]. Forest plot trên trục log và bảng bằng chứng tóm tắt RQ4: độ ẩm cao hơn đi kèm ILI thấp hơn, PM2.5 cao hơn đi kèm ILI cao hơn, còn độ phủ vaccine chưa có bằng chứng (RR 1,007, KTC 95% 0,85–1,20).

### Trang 5. Cảnh báo và đối ứng

![Dự báo tuần 05/12/2026: 32/51 bang được cảnh báo mức Cao nhưng chỉ khoảng 7 bang được kỳ vọng thực sự vượt ngưỡng](figures/tv6_trang5_canh_bao.png){width=100%}

Trang này trả lời RQ5 bằng dự báo vận hành của TV5 (chỉ lấy dòng `split = live`), luôn ghi tuần đích thay vì chỉ ghi "tuần tới". Với dự báo phát hành tuần 21/11/2026, 21 bang được cảnh báo mức Cao cho tuần 28/11 và 32 bang cho tuần 05/12. Tổng xác suất cho thấy chỉ khoảng 4 và 7 bang được kỳ vọng thực sự vượt ngưỡng. Khoảng cách này là có chủ đích: ngưỡng Youden của TV5 chỉ vài phần trăm để bắt được khoảng 95% số tuần vượt ngưỡng, đổi lại có báo động giả (ở mùa kiểm tra, cứ 100 lần báo Cao trước 1 tuần thì 57 lần đúng; trước 2 tuần là 43 lần). Dashboard nói thẳng điều này: biểu đồ lịch sử mùa 2026-27 ghi "mỗi tuần trung bình 15 bang bị dự báo mức Cao trước 2 tuần, nhưng chưa bang nào thực tế lên mức Cao".

Vì tệp dự báo không lưu ngưỡng của mô hình vận hành, dashboard suy ngưỡng từ chính các mức cảnh báo trong tệp (mức Cao khi xác suất ≥ t, Trung bình khi ≥ t/2) và ghi "≈". Bảng hành động theo mức cảnh báo (truyền thông, tiêm chủng, bệnh viện, giám sát) tô sáng hàng ứng với mức của phạm vi đang xem. Kịch bản what-if của TV4 vẽ nét đứt, có dải khoảng tin cậy và nhãn "Giả lập", kèm câu kết luận trung thực: tăng độ phủ vaccine 10 điểm % chưa đủ bằng chứng để kỳ vọng ILI giảm.

![Chọn một bang (Georgia): xác suất từng tầm so với ngưỡng, xác suất khởi phát, lịch sử dự báo](figures/tv6_trang5_canh_bao_georgia.png){width=100%}

### Trang Phương pháp và sức khỏe dữ liệu

![Cảnh báo 1 tuần: AUC 0,993 so với 0,974 của mô hình nền hiện trạng; xác suất khớp tần suất thực tế](figures/tv6_trang6_phuong_phap.png){width=100%}

Tab Mô hình hiển thị ROC kèm điểm ngưỡng Youden, đường hiệu chỉnh (Hosmer-Lemeshow p = 0,991 với tầm 1 tuần), bảng AUC có khoảng tin cậy bootstrap, kiểm định DeLong từng cặp, backtest mùa 2025-26 với số liệu đúng như lúc công bố (45/45 bang được cảnh báo trước hoặc đúng tuần lên mức Cao) và kết quả kiểm tra phương pháp bằng giả lập của TV4. Tab Sức khỏe dữ liệu gom phần quản trị dữ liệu của TV1 và TV2 vào một chỗ: phiên bản đang hiển thị, số bang có số liệu ở 8 tuần gần nhất của từng nguồn, 28 quy tắc chất lượng (27 đạt, 1 cảnh báo), kết quả trên bộ dữ liệu chèn lỗi của TV4 (bắt 233/285 lỗi, 0 báo động giả), độ phủ bang × năm và nhật ký nguồn gốc dữ liệu thô.

![Tuần 21/11/2026: NHSN, NSSP, thời tiết, PM2.5 đủ 51 bang; ILINet, xét nghiệm, nước thải chưa công bố](figures/tv6_trang6_suc_khoe_du_lieu.png){width=100%}

## Câu chuyện mùa cúm 2024-25

Để kiểm tra dashboard có giúp được người dùng thật không, chúng tôi dựng lại mùa 2024-25 theo trình tự một cán bộ y tế sẽ trải qua.

**Mùa bắt đầu muộn.** Trung vị tuần khởi phát của 51 bang là tuần 11 (khoảng 14/12/2024), muộn hơn trung vị tuần 8 của 7 mùa trước đó. Nhìn trang Mùa vụ vào đầu tháng 12, người dùng dễ nghĩ đây là một mùa nhẹ.

**Rồi lên rất nhanh, thành hai đợt.** Tỷ lệ nhập viện toàn quốc vượt ngưỡng mức Cao (8,04/100.000) vào cuối tháng 12, đạt đỉnh đợt 1 ngày 04/01/2025 (11,7/100.000), giảm nhẹ, rồi lên đỉnh chính ngày 08/02/2025 với 16,8/100.000 dân và 48/51 bang ở mức Cao. Toàn quốc ở trên ngưỡng Cao 10 tuần. Cả mùa có 551.438 ca nhập viện vì cúm, gấp 2,2 lần mùa 2023-24 (247.152); đỉnh 2024-25 cao nhất trong 4 mùa có NHSN đầy đủ (2025-26: 12,8; 2022-23: 8,1; 2023-24: 6,6). Bài học đầu tiên: **khởi phát muộn không có nghĩa là mùa nhẹ**.

**Lan theo từng bang.** Trên trang Địa lý, heatmap sắp theo tuần khởi phát tạo thành một "bậc thang": AZ, NJ, CA vào mùa ở tuần 5, WY, WV, MT ở tuần 19. Trong mùa này, hướng Nam → Bắc chỉ là xu hướng nhẹ; qua 14 mùa, TV3 tìm thấy xu hướng này rõ hơn (ρ = 0,28 với vĩ độ, lặp lại ở 12/14 mùa). Riêng độ ẩm thì mùa 2024-25 chỉ có 20/49 bang khô hơn bình thường 2–4 tuần trước khởi phát: tín hiệu độ ẩm của RQ4 là xu hướng trung bình qua nhiều mùa, không đủ để dự báo riêng một mùa.

**Nếu dashboard đã chạy lúc đó.** Chúng tôi lấy nguyên thư viện mô hình của TV5 nhưng chỉ cho học hai mùa trước (2022-23 và 2023-24), rồi dự báo cho từng tuần của mùa 2024-25, cùng cách tính với backtest ở Chương 5. Cả **51/51 bang** lên mức Cao đều nhận cảnh báo trước hoặc đúng tuần đó: 9 bang đúng tuần, 20 bang trước 1 tuần, 11 bang trước 2 tuần, 11 bang trước 3–7 tuần (trung vị sớm 1 tuần, khoảng tứ phân vị 1–2 tuần). Trên hình dưới, đường "đã nhận cảnh báo" luôn đi trước đường "đã lên mức Cao".

![Mùa 2024-25 nặng nhất kể từ khi có NHSN; mô hình chỉ học 2 mùa trước vẫn cảnh báo 51/51 bang trước hoặc đúng tuần lên mức Cao](figures/tv6_cau_chuyen_2024_25.png){width=100%}

Kết quả này dùng số liệu đã sửa vì không có số liệu lúc công bố cho mùa 2024-25, nên là cận trên của thực tế. Kiểm tra nghiêm ngặt hơn ở Chương 5 (mùa 2025-26, số liệu đúng như lúc công bố) cho kết quả tương tự: 45/45 bang, trung vị sớm 1 tuần.

**Ba thông điệp cho người dùng.** Thứ nhất, đừng đánh giá độ nặng của mùa qua thời điểm khởi phát; hãy theo dõi tốc độ tăng nhập viện (thẻ KPI và top 10 bang tăng nhanh). Thứ hai, cảnh báo của mô hình cho thêm khoảng 1 tuần chuẩn bị: đủ để rà soát giường, thuốc kháng virus và truyền thông nguy cơ, chưa đủ cho các quyết định cần nhiều tuần như đặt mua vaccine; muốn sớm hơn phải dùng tầm 2 tuần và chấp nhận nhiều báo động giả hơn. Thứ ba, mức cảnh báo đáng tin hơn con số phần trăm: xác suất tầm 2 tuần chưa hiệu chỉnh tốt (Chương 5), nên dashboard nhấn vào mức Thấp / Trung bình / Cao và luôn ghi kèm ngưỡng.

## Hạn chế của dashboard

- Streamlit 1.45 chưa cho chọn trực tiếp trên biểu đồ nhiều lớp, nên drill-down làm qua bộ lọc thay vì bấm ô trên tile map.
- Chưa có dự báo dạng quạt 1–4 tuần (phần mở rộng của TV5); trang Cảnh báo dùng xác suất vượt ngưỡng 1–2 tuần.
- Ngưỡng cảnh báo của mô hình vận hành phải suy từ tệp dự báo vì tệp không lưu ngưỡng; nên bổ sung cột ngưỡng vào `alert_forecast.parquet`.
- Kết quả chất lượng dữ liệu và kết quả của TV4 trong `reports/` được đọc từ git, nên chỉ mới bằng lần commit gần nhất; các bảng trong kho `business/` thì luôn theo phiên bản mới nhất.
