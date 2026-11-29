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
- TV6 29/11/2026: so lieu lay tu tag v2026-11-28 (nhu Chuong 6) va tu cac chuong 3-5. Neu TV3-TV5 chay lai tren ban
  khoa khac thi doi chieu lai cac con so o muc "Tra loi cac cau hoi nghien cuu".
-->

# Kết luận

Nhóm đã xây dựng một hệ thống giám sát và cảnh báo sớm mùa cúm theo bang ở Mỹ, đi trọn từ thu thập dữ liệu tự động, kho dữ liệu có kiểm soát chất lượng, phân tích thống kê đến dashboard cho cán bộ y tế. Chương này trả lời ngắn gọn năm câu hỏi nghiên cứu, nêu các hạn chế, và bàn về khả năng áp dụng cho Việt Nam. Số liệu lấy từ tag `v2026-11-28` (đến tuần 21/11/2026) và từ các chương 3–5.

## Trả lời các câu hỏi nghiên cứu

| RQ | Câu trả lời ngắn | Bằng chứng chính | Chương |
| --- | --- | --- | --- |
| RQ1. Mùa cúm đã bắt đầu chưa, đang ở giai đoạn nào? | Đã bắt đầu ở hơn nửa số bang và đang lên | 27/51 bang đã khởi phát; nhập viện 4,11/100.000, tăng 6 tuần liên tiếp; 22 bang mức Trung bình, 0 bang mức Cao | 3, 6 |
| RQ2. Năm nay sớm hay muộn, nhẹ hay nặng? | Sớm; độ nặng chưa kết luận được | 27 bang khởi phát đến tuần 5 so với trung vị 6 bang ở cùng thời điểm, sớm thứ 2/10 mùa; mùa 2024-25 cho thấy khởi phát muộn vẫn có thể nặng nhất | 3, 6 |
| RQ3. Bang nào lên trước, bang nào giống nhau, cúm lan đi đâu? | Lan từ Nam lên Bắc; các bang Đông Nam lên trước | ρ = 0,28 giữa vĩ độ và tuần khởi phát, lặp lại 12/14 mùa; cụm Đông Nam 11 bang đạt đỉnh sớm hơn 4 tuần | 3 |
| RQ4. Yếu tố nào đi kèm mùa cúm sớm hoặc nặng hơn, trễ bao nhiêu tuần? | Độ ẩm tuyệt đối thấp bất thường, trước 1–4 tuần; PM2.5 cao | Độ ẩm 2–4 tuần trước khởi phát thấp hơn bình thường 0,075 g/m³ (p = 0,0009); RR độ ẩm 0,975–0,981 ở độ trễ 1–4 tuần; RR PM2.5 1,06–1,08; vaccine chưa đủ bằng chứng | 4 |
| RQ5. 1–2 tuần tới có vượt ngưỡng không, cần chuẩn bị gì? | Dự báo được khá chính xác, nhưng chủ yếu sớm khoảng 1 tuần | AUC 0,993 (1 tuần) và 0,968 (2 tuần), hơn mô hình nền hiện trạng 0,974 và 0,912; backtest với số lúc công bố: 45/45 bang được cảnh báo trước hoặc đúng tuần | 5, 6 |

: Tóm tắt câu trả lời cho năm câu hỏi nghiên cứu

**RQ1.** Tuần kết thúc 21/11/2026 (tuần 7 của mùa 2026-27), 27/51 bang đã khởi phát theo định nghĩa chung của nhóm (3 tuần liên tiếp trên mức nền, kèm xét nghiệm dương tính ≥ 2%) và đang ở giai đoạn đang lên; 24 bang chưa bắt đầu. Tỷ lệ nhập viện toàn quốc 4,11/100.000 dân, tăng 6 tuần liên tiếp, gấp 5,8 lần cùng kỳ mùa trước, nhưng chưa bang nào đạt mức Cao của CDC. Số 4 tuần gần nhất vẫn là số sơ bộ.

**RQ2.** Mùa 2026-27 đến sớm: đến tuần 5 đã có 27 bang khởi phát, trong khi các mùa từ 2016-17 có trung vị 6 bang ở cùng thời điểm; chỉ mùa 2022-23 sớm hơn. ILI tuần 6 cao thứ 2 trong 16 mùa ở cùng tuần. Mùa này nặng hay nhẹ thì chưa thể kết luận khi chưa qua đỉnh, và câu chuyện mùa 2024-25 (Chương 6) nhắc rằng thời điểm khởi phát không dự báo được độ nặng: mùa đó khởi phát muộn (trung vị tuần 11) nhưng có đỉnh nhập viện 16,8/100.000, cao nhất kể từ khi có NHSN, với 551.438 ca nhập viện.

**RQ3.** Cúm thường lan từ Nam lên Bắc, không theo hướng Đông – Tây: tuần khởi phát tăng theo vĩ độ (Spearman ρ = 0,28, p < 0,001, lặp lại ở 12/14 mùa) nhưng không liên quan đến kinh độ (p = 0,27). Phân cụm theo hình dạng đường cong, không dùng tọa độ, vẫn tạo ra các cụm liền nhau về địa lý: 88% bang cùng cụm với các láng giềng gần nhất (ngẫu nhiên 66%, p = 0,0002), và cụm Đông Nam 11 bang đạt đỉnh sớm hơn 4 tuần. Tín hiệu báo sớm nhất là ILI, đạt nửa đỉnh trước nhập viện 2,5 tuần ở 87% bang-mùa; nước thải chỉ đi trước 0,3 tuần.

**RQ4.** Trên 48 bang lục địa và DC, độ ẩm tuyệt đối 2–4 tuần trước khởi phát thấp hơn bình thường 0,075 g/m³, trong khi ở tuần chọn ngẫu nhiên lại cao hơn 0,042 g/m³ (kiểm định hoán vị p = 0,0009), khớp với Shaman và cộng sự [@shaman2010]. Hồi quy Negative Binomial có hiệu ứng cố định bang, mùa và tuần trong mùa cho thấy mỗi g/m³ độ ẩm cao hơn đi kèm ILI thấp hơn 2–2,5% sau 1–4 tuần, và PM2.5 cao hơn 10 µg/m³ đi kèm ILI cao hơn 6–8%. Độ phủ vaccine chưa có bằng chứng (RR 1,007, KTC 95% 0,85–1,20). Đây là liên hệ thống kê, không phải quan hệ nhân quả, và tín hiệu độ ẩm là xu hướng trung bình qua nhiều mùa: riêng mùa 2024-25 chỉ 20/49 bang khô hơn bình thường trước khởi phát.

**RQ5.** Mô hình logistic dự báo bang vượt mức Cao tuần sau với AUC 0,993 (KTC 95% 0,990–0,996) và 2 tuần sau với AUC 0,968, hơn mô hình nền hiện trạng (0,974 và 0,912; DeLong p < 0,001), xác suất tầm 1 tuần khớp tần suất thực tế (Hosmer-Lemeshow p = 0,99). Backtest mùa 2025-26 với số liệu đúng như lúc công bố: 45/45 bang được cảnh báo trước hoặc đúng tuần lên mức Cao, trung vị sớm 1 tuần. Thêm nước thải và cấp cứu không cải thiện mô hình (DeLong p = 0,35 và 0,26). Để báo khởi phát, tỷ số ILI trên mức nền (AUC 0,872) lại tốt hơn mô hình logistic (0,820). Về chuẩn bị, ngưỡng cảnh báo được chọn để bắt khoảng 95% số tuần vượt ngưỡng nên có nhiều báo động giả (cứ 100 lần báo Cao trước 1 tuần thì 57 lần đúng); dashboard đi kèm bảng hành động theo mức cảnh báo.

## Hạn chế và hướng phát triển

**Dữ liệu.** ILINet thiếu 8 bang trong mùa 2025-26 và thiếu FL, LA nhiều năm đầu; số liệu nhập viện NHSN chỉ đủ 51 bang từ mùa 2022-23, nên mô hình cảnh báo chỉ có 3 mùa để học. Bốn tuần gần nhất luôn là số sơ bộ: bản công bố đầu của NHSN lệch hơn 5% so với bản cuối ở 40% bang-tuần. Bộ quy tắc chất lượng chưa đối chiếu `num_ili` với `ili_pct`, nên bỏ sót 52/285 lỗi trong bộ dữ liệu chèn lỗi của TV4.

**Phương pháp.** Tầm báo trước thực tế chủ yếu là 1 tuần; xác suất tầm 2 tuần chưa hiệu chỉnh tốt (Hosmer-Lemeshow p = 0,04). Ngưỡng Youden thấp làm nhiều bang bị báo Cao mà không lên Cao: trong 7 tuần đầu mùa 2026-27, trung bình 15 bang mỗi tuần được dự báo mức Cao trước 2 tuần trong khi chưa bang nào thực sự lên Cao. Phân tích yếu tố ảnh hưởng là nghiên cứu sinh thái ở cấp bang × tuần, có thể còn nhiễu do yếu tố chưa đo.

**Quy trình.** Tag khóa số liệu `v2026-11-26` trong kế hoạch chưa được tạo; các chương dùng số từ các lần chạy khác nhau (ví dụ Chương 3 dùng bản 22/11, Chương 6 dùng bản 28/11), nên một vài con số lệch nhẹ giữa các chương.

**Hướng phát triển.**

1. Dự báo dạng quạt 1–4 tuần và hiệu chỉnh số sơ bộ (nowcasting) bằng lịch sử sửa số đã lưu, để biết trước số tuần này sẽ được sửa thành bao nhiêu.
2. Chọn ngưỡng cảnh báo theo chi phí: cân giữa chi phí báo động giả và chi phí bỏ sót, thay cho Youden.
3. Mô hình SIRS điều khiển bằng độ ẩm, kiểm định Granger cho nước thải và cấp cứu (phần mở rộng của kế hoạch v2).
4. Thêm RSV, COVID-19 và số giường bệnh để cảnh báo áp lực lên bệnh viện, không chỉ riêng cúm.
5. Lưu ngưỡng cảnh báo của mô hình vào tệp dự báo, sửa hàm `load_season_summary()` và gắn tag khóa số liệu tự động trong workflow.

## Liên hệ với Việt Nam

**Khí hậu khác thì quan hệ có thể ngược chiều.** Kết quả RQ4 (độ ẩm thấp bất thường đi trước mùa cúm) là của vùng ôn đới. Thai và cộng sự dùng số liệu ILI theo tỉnh của Việt Nam và thấy mùa vụ độ ẩm tuyệt đối giải thích được mùa vụ ILI: tỉnh có độ ẩm dao động mạnh theo mùa thì ILI cũng có mùa rõ, nhưng ngược với vùng ôn đới, ở Việt Nam độ ẩm **cao** mới đi kèm ILI tăng [@thai2015]. Tamerius và cộng sự cũng chỉ ra hai kiểu điều kiện gắn với mùa cúm: lạnh – khô ở vùng ôn đới và ẩm – mưa ở vùng nhiệt đới [@tamerius2013]. Việt Nam trải dài từ miền Bắc có mùa đông lạnh đến miền Nam nhiệt đới, nên không thể chép nguyên hệ số của Mỹ. Cái chuyển được là **phương pháp**: dùng độ chênh độ ẩm so với bình thường của cùng tỉnh, cùng tuần; tương quan theo độ trễ; Negative Binomial có hiệu ứng cố định tỉnh và mùa; kiểm định hoán vị quanh tuần khởi phát; rồi ước lượng lại chiều và độ lớn cho từng vùng.

**Cẩn thận với kỳ nghỉ lễ.** Ở Mỹ, tuần lễ Tạ ơn, Giáng sinh, Năm mới có ít lượt khám bệnh khác nên ILI% tăng một phần do mẫu số giảm (Chương 4). Tết Nguyên đán ở Việt Nam dài hơn và làm lượng khám thường quy giảm mạnh hơn, nên ILI% quanh Tết dễ tăng giả. Dashboard cho Việt Nam nên đánh dấu các tuần Tết và đọc kèm số ca, tỷ lệ xét nghiệm dương tính thay vì chỉ nhìn ILI%.

**Phần hạ tầng dùng lại được gần như nguyên vẹn.**

- Quy trình thu thập tự động, lưu nguyên trạng dữ liệu thô kèm nhật ký nguồn gốc, kho dữ liệu nhiều tầng và cổng chất lượng chặn dữ liệu hỏng (Chương 2) không phụ thuộc vào nước nào.
- Định nghĩa khởi phát có điều kiện xét nghiệm giúp tránh "khởi phát giả" khi COVID-19 và RSV cùng lưu hành, một vấn đề Việt Nam cũng gặp.
- Dữ liệu thời tiết Open-Meteo phủ toàn cầu [@openmeteo], nên các biến độ ẩm, nhiệt độ tính được ngay cho từng tỉnh.
- Tile map còn dễ làm hơn: từ Nghị quyết 202/2025/QH15, Việt Nam còn 34 đơn vị hành chính cấp tỉnh, ít hơn 51 ô của Mỹ. Cấp "vùng" để roll-up có thể là các vùng giám sát của hệ thống y tế dự phòng (miền Bắc, miền Trung, Tây Nguyên, miền Nam).

**Khoảng trống lớn nhất là dữ liệu mở.** Mỹ có số nhập viện theo bang, theo tuần, công khai và tải được bằng API; Việt Nam hiện chưa có nguồn tương tự công khai ở cấp tỉnh. Một bước đi thực tế là thí điểm ở vài tỉnh với số ILI và tỷ lệ xét nghiệm dương tính từ các điểm giám sát trọng điểm, cộng dữ liệu thời tiết, cập nhật mỗi tuần kèm từ điển dữ liệu và quy tắc chất lượng như dự án này. Khi có từ 3 mùa số liệu trở lên, có thể tính mức nền, tuần khởi phát và huấn luyện mô hình cảnh báo theo cùng cách đã làm cho Mỹ, rồi đánh giá lại bằng backtest đúng như lúc công bố trước khi dùng để ra quyết định.
