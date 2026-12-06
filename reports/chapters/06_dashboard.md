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
- So lieu trong phan ket qua lay tu ban da khoa (tag v2026-11-30-2 tren Hugging Face).
- Xem thu ca quyen: python reports/build_report.py
- TV6 02/12/2026: so lieu trong chuong lay tu tag v2026-11-30-2 tren Hugging Face (commit c2823f4c, kho dung 30/11,
  so lieu den tuan 21/11/2026), cung ban voi Chuong 3-5.
  Hinh: python pipelines/06_dashboard.py --figures (tv6_*.png). So lieu cau chuyen: reports/tv6/cau_chuyen_2026_27.json.
  Dien dia chi ban online sau khi trien khai Streamlit Community Cloud (muc "Kien truc").
-->

# Dashboard và kể chuyện bằng dữ liệu

Các chương trước trả lời năm câu hỏi nghiên cứu bằng phân tích các số liệu. Chương này sẽ giải đáp các câu hỏi đó đến người dùng bằng một dashboard Streamlit gồm 5 trang cho cán bộ y tế và 1 trang Phương pháp cho người làm mô hình, đọc thẳng dữ liệu từ kho trên Hugging Face và tự cập nhật mỗi tuần, đồng thời dùng dashboard để đọc mùa cúm 2026-27 đang diễn ra (số liệu đến tuần 21/11/2026), để khám phá những thông tin mà dữ liệu thể hiện.

## Thiết kế cho người dùng

### Người dùng và câu hỏi

Người dùng chính của dashboard là cán bộ y tế dự phòng cấp bang hoặc quốc gia (tương đương CDC tỉnh ở Việt Nam) và người quản lý bệnh viện cần lên kế hoạch cho bệnh viện. Họ không cần biết mô hình logistic, các độ đo phúc tạp hay kiểm định DeLong; mà chỉ cần biết tình hình dịch bệnh tuần này thế nào, có nghiêm trọng hay không, tình hình sắp tới ra sao và tiếp theo cần làm gì. Vì vậy mỗi trang trả lời đúng một câu hỏi nghiên cứu như sau:

| Trang | Câu hỏi của người dùng | RQ | Biểu đồ chính | Phân tích ở |
| --- | --- | --- | --- | --- |
| 1. Tình hình hiện tại | Tuần này thế nào, mùa cúm đang ở giai đoạn nào? | RQ1 | Thẻ KPI, đèn mức hiện tại và mức dự báo, giai đoạn mùa, tile map 51 bang | Chương 3, 5 |
| 2. Mùa vụ | Năm nay đến sớm hay muộn, nhẹ hay nặng? | RQ1, RQ2 | Chồng các mùa, dải mức nền, bảng khởi phát và đỉnh, số bang đã khởi phát so với các mùa trước, độ nặng | Chương 3 |
| 3. Địa lý | Bang nào lên trước, bang nào giống nhau, cúm lan đi đâu? | RQ3 | Tile map chuyển tuần bằng nút lùi / tiến, 10 bang tăng nhanh nhất, bản đồ tuần khởi phát, cụm bang, heatmap bang × tuần | Chương 3 |
| 4. Yếu tố ảnh hưởng | Cái gì đi kèm mùa cúm sớm hơn, nặng hơn? | RQ4 | Small multiples độ ẩm và ILI, độ ẩm quanh tuần khởi phát, tương quan trễ, forest plot, bảng bằng chứng | Chương 4 |
| 5. Cảnh báo và đối ứng | Sắp tới cần chuẩn bị gì? | RQ5 | Thẻ KPI, xác suất vượt mức Cao 1–2 tuần tới, bảng hành động theo mức cảnh báo, what-if vaccine | Chương 4, 5 |
| Phương pháp | Mô hình và dữ liệu đáng tin đến đâu? | – | ROC, hiệu chỉnh, backtest, giả lập; phiên bản, độ đầy đủ, quy tắc chất lượng, độ phủ; định nghĩa, nguồn | Chương 2, 4, 5 |


Bộ lọc chung ở thanh bên gồm vùng HHS, bang và mùa, áp dụng cho mọi trang. Người dùng đi xuống (drill-down) từ toàn quốc → vùng → bang bằng cách chọn vùng rồi chọn bang, và đi lên (roll-up) bằng hai nút "⬆ Toàn quốc", "⬆ Vùng" ở đầu trang. Khi gộp nhiều bang, tỷ lệ nhập viện bằng tổng số ca chia tổng dân số; ILI, cấp cứu, xét nghiệm, độ ẩm lấy trung bình gia quyền theo dân số. Mức CDC toàn quốc tính từ ngưỡng "USA" của CDC; cấp vùng không có ngưỡng chính thức nên dashboard chỉ đếm số bang ở mỗi mức. Bộ lọc được ghi lên địa chỉ trang (ví dụ `?bang=ga&mua=2024-25`) để gửi cho đồng nghiệp đúng một góc nhìn.

### Kiến trúc: dữ liệu đi từ kho đến màn hình

Dashboard không giữ bản sao dữ liệu riêng. Mỗi 10 phút, nó hỏi Hugging Face commit mới nhất của kho; có commit mới thì tải các file `business/` của commit đó (khoảng 25 MB) và đọc bằng chính các hàm đọc dữ liệu chung của kho. Kết quả phân tích của Chương 3–5 được đọc đúng theo tên file, tên cột đã thống nhất trong nhóm (`season_milestones`, `season_phase`, `state_cluster`, `risk_rate_ratios`, `whatif`, `alert_forecast`, `model_eval`...). Khi quy trình cập nhật tự động  chạy xong mỗi thứ Bảy, dashboard tự cập nhật số liệu mới.

Các cơ chế giữ cho dashboard đáng tin cậy khi dữ liệu thay đổi:

- **Khóa phiên bản.** Đặt biến `FLUWATCH_HF_REVISION` (hoặc secret `HF_REVISION` trên Streamlit Cloud) bằng một tag như `v2026-11-30-2` để mọi người xem đúng bản số liệu dùng trong báo cáo. Thanh bên luôn ghi commit, thời điểm dựng kho và các tag trỏ vào commit đang hiển thị.
- **Báo lỗi thay vì hiện sai.** File còn là stub (`is_stub = true`), file thiếu, hay mất kết nối Hugging Face đều hiện cảnh báo ở đầu trang; phần liên quan tạm ẩn, các phần khác vẫn chạy.
- **Câu kết luận tính từ số liệu.** Tiêu đề mỗi biểu đồ là một câu kết luận, được sinh từ số liệu đang hiển thị (ví dụ "Tuần 21/11 (sơ bộ): 0 bang mức Cao, 22 bang Trung bình, 29 bang Thấp"), giúp người sử dụng nắm được tổng quát tình hình được thể hiện trên dashboard. 

### Quy tắc trình bày

Mỗi biến được gán vào kênh thị giác phù hợp nhất với kiểu dữ liệu của nó.

| Biến | Kiểu | Kênh thị giác trên dashboard |
| --- | --- | --- |
| Tỷ lệ nhập viện, ILI | Định lượng (tỷ lệ) | Vị trí trên trục chung (đường, cột); độ đậm một tông xanh trên tile map, heatmap |
| Độ ẩm tuyệt đối so với bình thường | Định lượng, có điểm 0 ý nghĩa | Màu phân kỳ cam – xám – xanh dương, điểm giữa 0 (cam = khô hơn bình thường) |
| Xác suất vượt mức Cao | Định lượng (0–100%) | Độ dài cột trên trục bắt đầu từ 0; số % ghi ở đầu cột và trong ô tile map |
| Giai đoạn mùa | Nhãn rời rạc | Thang xanh 4 bậc kèm nhãn chữ |
| Mức cảnh báo | Nhãn rời rạc | Màu + biểu tượng ○ ◐ ● + chữ Thấp / Trung bình / Cao |
| Bang, cụm | Định danh | Vị trí trên tile map; tối đa 2–5 màu Okabe-Ito cho cụm, mô hình, mùa |
| Số liệu sơ bộ, giả lập | Định danh | Nét đứt và nhãn chữ "sơ bộ", "Giả lập" |


**Tile map thay bản đồ diện tích.** Mỗi bang một ô vuông bằng nhau, giữ vị trí tương đối Đông – Tây, Bắc – Nam. Trên bản đồ thường, Texas hay Montana chiếm diện tích lớn nên bị nhìn "nặng" hơn New Jersey hay Massachusetts dù số dân ít hơn nhiều; con người đánh giá diện tích kém chính xác (định luật Stevens), nên dùng ô bằng nhau công bằng hơn.

**Màu cho người mù màu.** Bảng màu nhóm là Okabe-Ito; cường độ dùng một tông xanh; không dùng thang cầu vồng. Mức cảnh báo không chỉ dựa vào màu mà luôn có biểu tượng và chữ đi kèm. Dashboard đã được kiểm tra bằng giả lập ba dạng mù màu (ma trận Machado 2009) và đo khoảng cách màu CIEDE2000 giữa các nhóm: với màu mức cảnh báo, khoảng cách nhỏ nhất là 22,2 ở người thị giác bình thường và 12,5 ở người mù màu lục (deuteranopia), vẫn trên ngưỡng 10 thường coi là phân biệt rõ. Thang giai đoạn mùa là thang một tông nên các bậc gần nhau hơn (nhỏ nhất 9,4 ở người mù màu đỏ); các bậc phân biệt bằng độ sáng và luôn có nhãn chữ.

![Màu mức cảnh báo vẫn tách được khi giả lập cả 3 dạng mù màu, và luôn đi kèm biểu tượng cùng chữ](figures/tv6_kiem_tra_mu_mau.png){width=100%}

**Số liệu chưa chắc chắn được vẽ khác đi.** Bốn tuần gần nhất là số sơ bộ (CDC còn sửa khi bệnh viện báo cáo bổ sung): trên đường vẽ nét đứt kèm nhãn "(sơ bộ)", trên tile map viền ô nét đứt. Kịch bản what-if về độ phủ vaccine (Chương 4) là số giả lập: vẽ nét đứt, có dải khoảng tin cậy và nhãn "Giả lập". Cột luôn bắt đầu từ 0; rate ratio vẽ trên trục log.


## Năm trang và trang Phương pháp

Mọi trang dùng chung một khung. Thanh bên trái có menu hai nhóm (năm trang cho cán bộ y tế, trang Phương pháp cho người làm mô hình), bộ lọc chung và hộp "Phiên bản dữ liệu". Đầu mỗi trang là tên trang, câu hỏi mà trang trả lời và dòng phạm vi đang xem (toàn quốc › vùng › bang, mùa, tuần có số liệu mới nhất), kèm hai nút "⬆ Toàn quốc", "⬆ Vùng" khi đang xem một vùng hoặc một bang. Thân trang chia thành các khối ngăn bằng đường kẻ: khối trả lời trực tiếp câu hỏi của trang đặt trên cùng, các khối chi tiết xếp dần xuống dưới. Mỗi biểu đồ mở đầu bằng câu kết luận và tối đa một dòng chú thích giải thích chỉ số; nguồn dữ liệu gom thành một dòng ở cuối trang.

### Trang 1. Tình hình hiện tại

![Trang Tình hình hiện tại (toàn quốc): câu trả lời ở dòng đầu, hàng thẻ KPI, tile map mức cảnh báo bên trái, hai đèn cảnh báo và giai đoạn mùa bên phải](figures/tv6_trang1_hien_tai.png){width=100%}

Trang trả lời RQ1, đi từ tổng quát đến chi tiết. Dòng đầu là một câu trả lời tính cho phạm vi đang chọn: bao nhiêu bang đã vào mùa cúm, bao nhiêu bang ở mỗi mức cảnh báo, nhập viện đang tăng hay giảm (khi chọn một bang: giai đoạn mùa, mức cảnh báo và tỷ lệ nhập viện của bang); dòng chú thích bên dưới ghi tuần số liệu và nhắc 4 tuần gần nhất là số sơ bộ. Tiếp theo là hàng 5 thẻ KPI: nhập viện /100.000 dân kèm % thay đổi so với tuần trước, tỷ số so với cùng kỳ mùa trước, ILI (%), cấp cứu NSSP (%) và số bang mức Cao (khi chọn một bang, thẻ cuối đổi thành giai đoạn mùa). Tên mỗi thẻ ghi tuần của nguồn tương ứng vì các nguồn công bố trễ khác nhau; biểu tượng ? mở định nghĩa chỉ số.

Phần giữa chia hai cột. Cột trái là tile map 51 bang tô theo mức cảnh báo của tuần (màu, biểu tượng ○ ◐ ● và chú giải chữ), viền nét đứt cho số sơ bộ, ô mờ cho bang ngoài phạm vi đang chọn. Cột phải có hai đèn cảnh báo: đèn mức hiện tại của phạm vi (toàn quốc tính từ tổng 51 bang và ngưỡng toàn quốc của CDC; vùng lấy trung vị theo dân số của các bang vì CDC không có ngưỡng cấp vùng; bang dùng mức CDC của bang) và đèn mức dự báo cho tuần kế tiếp của mô hình Chương 5 (khi xem nhiều bang, đèn lấy mức trung vị theo dân số, kèm số bang được dự báo mức Cao và số bang kỳ vọng thực sự vượt ngưỡng). Dưới hai đèn là biểu đồ cột đếm số bang ở mỗi giai đoạn mùa (khi chọn một bang: giai đoạn và tuần khởi phát của bang). Cuối trang là đường nhập viện theo tuần trong mùa của mùa này đặt cạnh mùa trước, có vạch đứt ngưỡng mức Cao của CDC.

### Trang 2. Mùa vụ

![Trang Mùa vụ: chọn chỉ số và mùa so sánh, rồi chồng các mùa theo tuần trong mùa (mùa cũ xám, mùa đang xem xanh dương, mùa so sánh cam, dải nhạt dưới mức nền)](figures/tv6_trang2_mua_vu.png){width=100%}

Trang trả lời RQ1 và RQ2: mùa này đến sớm hay muộn, nhẹ hay nặng. Hàng điều khiển ở đầu trang chọn chỉ số (ILI có từ 2010; nhập viện NHSN và cấp cứu NSSP có từ 2022-23) và mùa so sánh (mặc định 2024-25, mùa nặng nhất kể từ khi có NHSN). Biểu đồ chính chồng mọi mùa theo tuần trong mùa (tuần 1 = đầu tháng 10): các mùa cũ vẽ xám, mùa đang xem xanh dương, mùa so sánh cam; màu chỉ dùng để làm nổi bật, nhãn ghi trực tiếp ở cuối đường thay cho chú giải, đoạn sơ bộ vẽ nét đứt. Với ILI, dải nhạt là vùng dưới mức nền (Chương 3), tức ngoài mùa cúm. Câu kết luận phía trên xếp hạng mùa đang xem với các mùa khác ở cùng tuần (mùa đang diễn ra) hoặc theo thời điểm và độ cao của đỉnh (mùa đã kết thúc).

Bên dưới là hai khối đặt cạnh nhau. Bên trái là bảng mốc mùa, mỗi mùa một dòng: số bang đã khởi phát, tuần khởi phát trung vị và sớm nhất, tuần đỉnh trung vị, giá trị đỉnh và độ nặng (khi chọn một bang, bảng đổi sang mốc của chính bang đó). Bên phải là biểu đồ phân bố tuần khởi phát theo mùa từ 2016-17, mỗi chấm một bang, vạch đậm là trung vị. Với mùa đang diễn ra, câu kết luận của hai khối không so trung vị tuần khởi phát (chỉ tính các bang đã khởi phát nên luôn có vẻ "sớm") mà so số bang đã khởi phát đến cùng một tuần với các mùa trước, như Chương 3; tuần so sánh lùi 2 tuần so với tuần ILINet mới nhất vì khởi phát cần 3 tuần liên tiếp trên mức nền mới được xác nhận. Cuối trang, biểu đồ hộp phân bố đỉnh nhập viện của 51 bang theo từng mùa từ 2021-22 trả lời vế "nhẹ hay nặng"; khi chọn vùng hoặc bang, các bang trong phạm vi hiện thành chấm đỏ cam.

### Trang 3. Địa lý

![Trang Địa lý (mùa 2024-25, mở ở tuần đỉnh toàn quốc): hàng điều khiển chọn chỉ số tô màu và chuyển tuần, tile map của tuần đang xem cạnh 10 bang tăng nhanh nhất; bên dưới là bản đồ tuần khởi phát và bản đồ cụm](figures/tv6_trang3_dia_ly_2024_25.png){width=100%}

Trang trả lời RQ3. Hàng điều khiển ở đầu trang gom hai thao tác trên một dòng: chọn chỉ số tô màu tile map (mức cảnh báo, nhập viện /100.000, ILI so với mức nền, giai đoạn mùa) và chuyển tuần bằng hai nút lùi, tiến 1 tuần đặt hai bên nhãn tuần đang xem (kèm thứ tự của tuần trong các tuần có số liệu của mùa). Mùa đang diễn ra mở ở tuần mới nhất, mùa đã kết thúc mở ở tuần đỉnh toàn quốc. Thang màu giữ nguyên cả mùa, nên khi bấm qua từng tuần, ô đậm lên là do dịch tăng thật chứ không phải do thang màu tự co giãn.

Nửa trên trang là tile map của tuần đang xem (số trong ô đổi theo chỉ số tô màu, viền nét đứt cho số sơ bộ) và, bên phải, 10 bang có nhập viện tăng nhanh nhất so với tuần trước; chỉ xét bang có nhập viện tuần trước ≥ 1/100.000 vì mẫu số nhỏ làm phần trăm tăng rất lớn. Giữa trang là hai tile map cạnh nhau. Bản đồ tuần khởi phát ghi tuần khởi phát trong từng ô (ô xám là bang chưa khởi phát); câu kết luận đo hướng lan Nam → Bắc của mùa bằng tương quan Spearman giữa vĩ độ và tuần khởi phát trên 48 bang lục địa và DC, cùng cách tính với Chương 3. Bản đồ cụm tô hai cụm Ward của Chương 3; nhãn cụm ghi tuần đỉnh điển hình của cụm và câu kết luận cho biết cụm nào nghiêng về phía Nam theo vĩ độ trung bình, đều tính từ dữ liệu nên không phụ thuộc vào số thứ tự cụm. Cuối trang là heatmap bang × tuần với hai lựa chọn: sắp các bang theo tuần khởi phát, cụm, vĩ độ hoặc vùng HHS, và tô màu theo ILI so với mức nền hoặc nhập viện /100.000; chấm trên mỗi hàng đánh dấu tuần khởi phát.

### Trang 4. Yếu tố ảnh hưởng

![Trang Yếu tố ảnh hưởng (toàn quốc): small multiples độ ẩm và ILI của 10 vùng HHS ở trên; độ ẩm quanh tuần khởi phát và tương quan theo độ trễ ở dưới](figures/tv6_trang4_yeu_to.png){width=100%}

Trang trả lời RQ4. Khối đầu là small multiples dùng chung trục để so sánh công bằng: khi xem toàn quốc, mỗi ô là một vùng HHS (lưới 5 × 2, gộp gia quyền dân số); khi chọn vùng hoặc bang, mỗi ô là một bang của vùng đó, bang đang chọn đánh dấu ◆. Nền mỗi ô tô theo độ ẩm tuyệt đối so với bình thường bằng thang phân kỳ cam – xám – xanh dương (cam là khô hơn), đường là ILI, vạch đứt là tuần khởi phát; câu kết luận đếm số bang trong phạm vi có độ ẩm thấp hơn bình thường 2–4 tuần trước khởi phát ở mùa đang xem.

Hai khối tiếp theo đặt cạnh nhau. Bên trái, biểu đồ "độ ẩm quanh tuần khởi phát" dựng lại kiểm chứng Shaman 2010 của Chương 4 [@shaman2010]: đường độ chênh độ ẩm trung bình theo số tuần so với tuần khởi phát, dải khoảng tin cậy bootstrap theo bang, nền xám đánh dấu cửa sổ 2–4 tuần trước khởi phát, vạch đứt dọc là tuần khởi phát và vạch ngang là mức trung bình khi chọn tuần khởi phát ngẫu nhiên. Bên phải, biểu đồ cột tương quan Spearman (trung vị các bang) giữa độ chênh đã loại mùa vụ của độ ẩm hoặc PM2.5 ở tuần t − k và ILI ở tuần t, với độ trễ k từ 0 đến 4 tuần, có thanh khoảng tin cậy. Hàng dưới gồm forest plot rate ratio trên trục log (độ ẩm, PM2.5 theo từng độ trễ, độ phủ vaccine, tuần nghỉ lễ) từ mô hình Negative Binomial của Chương 4 và biểu đồ tán xạ độ phủ vaccine với đỉnh nhập viện của từng bang-mùa. Cuối trang là bảng đối chiếu chiều tác động mà các nghiên cứu đã công bố ghi nhận với kết quả trên số liệu Mỹ.

### Trang 5. Cảnh báo và đối ứng

![Trang Cảnh báo và đối ứng (toàn quốc): chọn tầm dự báo, hàng 4 thẻ KPI, tile map mức dự báo của tuần đích và 12 bang có xác suất vượt mức Cao cao nhất](figures/tv6_trang5_canh_bao.png){width=100%}

Trang trả lời RQ5 bằng dự báo vận hành của Chương 5 (dòng `split = live`). Dòng đầu là câu trả lời cho phạm vi đang chọn, luôn ghi tuần đích thay vì chỉ ghi "tuần tới"; chú thích ngay dưới nêu tuần phát hành dự báo, các mùa mô hình đã học, định nghĩa xác suất vượt mức Cao và cách đặt mức cảnh báo (Cao khi xác suất ≥ ngưỡng Youden của mô hình, Trung bình khi ≥ nửa ngưỡng; đây là mức của mô hình, không phải mức CDC). Nút chọn tầm dự báo (1 hoặc 2 tuần tới, ghi kèm ngày của tuần đích) điều khiển các khối bên dưới. Hàng 4 thẻ KPI đặt lên đầu bốn con số người dùng cần trước tiên: số bang được dự báo mức Cao, số bang kỳ vọng thực sự vượt ngưỡng (tổng xác suất của các bang), số bang đã khởi phát và số bang sắp khởi phát (chưa khởi phát nhưng ILI tuần gần nhất đã trên mức nền). Thẻ cuối dùng tỷ số ILI / mức nền thay cho xác suất khởi phát của mô hình logistic, vì Chương 5 cho thấy mô hình không tốt hơn tỷ số này.

Giữa trang, tile map mức cảnh báo dự báo của tuần đích (số trong ô là xác suất, viền nét đứt khi dự báo dựa trên số sơ bộ) đặt cạnh biểu đồ 12 bang có xác suất cao nhất; bảng đủ 51 bang, kèm xác suất cả hai tầm, ILI so với mức nền và tuần khởi phát, nằm trong một mục mở rộng để trang không quá dài. Khi chọn một bang (hình dưới), thẻ KPI chuyển sang số của bang (mức dự báo, xác suất, ILI / mức nền, tuần khởi phát) và khối bên phải chuyển thành cột xác suất của từng tầm so với vạch ngưỡng mức Cao của mô hình đang dùng. Ngưỡng này lấy từ cột `threshold` của tệp dự báo; tệp trong bản `v2026-11-30-2` chưa có cột đó nên dashboard suy ngưỡng từ chính các mức cảnh báo trong tệp (mức Cao khi xác suất ≥ t, Trung bình khi ≥ t/2) và ghi "≈" cạnh ngưỡng.

![Khi chọn một bang (Georgia), thẻ KPI chuyển sang số của bang và khối bên phải là cột xác suất từng tầm dự báo so với vạch ngưỡng của mô hình](figures/tv6_trang5_canh_bao_georgia.png){width=100%}

Phần dưới trang hướng vào hành động. Bảng hành động theo mức cảnh báo có bốn cột (truyền thông, tiêm chủng, bệnh viện và giường, giám sát), tô sáng hàng ứng với mức cao nhất của phạm vi đang xem ở tầm đã chọn và ghi rõ đây là gợi ý tham khảo, không phải khuyến cáo chính thức của CDC. Biểu đồ lịch sử dự báo trong mùa so số bang được dự báo mức Cao với số bang thực tế ở mức Cao theo từng tuần (khi chọn một bang: đường xác suất dự báo trước 1 và 2 tuần trên nền các tuần bang thực tế ở mức Cao), để người dùng tự thấy mức báo động giả của ngưỡng đang dùng. Cuối trang là kịch bản what-if về độ phủ vaccine (Chương 4), vẽ nét đứt, có dải khoảng tin cậy và nhãn "Giả lập".

### Trang Phương pháp và sức khỏe dữ liệu

![Tab Mô hình cảnh báo: chọn nhãn dự báo, đường ROC của các mô hình kèm điểm ngưỡng Youden bên trái, biểu đồ hiệu chỉnh bên phải](figures/tv6_trang6_phuong_phap.png){width=100%}

Trang dành cho người làm mô hình và quản trị dữ liệu, chia ba tab. Tab Mô hình cảnh báo có nút chọn nhãn dự báo (vượt mức Cao sau 1 tuần, sau 2 tuần, khởi phát trong 2 tuần tới). Với mỗi nhãn, trang hiện đường ROC của các mô hình logistic và mô hình nền, có đánh dấu điểm ngưỡng Youden; biểu đồ hiệu chỉnh theo 10 nhóm xác suất với khoảng tin cậy Wilson; bảng AUC (khoảng tin cậy bootstrap), average precision, Brier và p Hosmer-Lemeshow; kiểm định DeLong từng cặp mô hình nằm trong một mục mở rộng. Tiếp theo là backtest mùa 2025-26 với số liệu đúng như lúc công bố, có ô chọn bang để xem xác suất từng tuần so với ngưỡng, tuần cảnh báo đầu tiên và các tuần thực tế ở mức Cao; cuối tab là bảng kiểm tra phương pháp bằng dữ liệu giả lập biết trước đáp án (Chương 4). Mỗi độ đo có một dòng giải thích ý nghĩa, ví dụ AUC là xác suất một tuần-bang dương được chấm điểm cao hơn một tuần-bang âm.

![Tab Sức khỏe dữ liệu: phiên bản đang hiển thị, số bang có số liệu ở 8 tuần gần nhất của từng nguồn và bảng quy tắc chất lượng](figures/tv6_trang6_suc_khoe_du_lieu.png){width=100%}

Tab Sức khỏe dữ liệu gom phần quản trị dữ liệu (Chương 2) vào một chỗ, theo thứ tự: phiên bản đang hiển thị (tuần số liệu, thời điểm dựng kho, commit); heatmap số bang có số liệu ở 8 tuần gần nhất của từng nguồn, cho thấy nguồn nào công bố chậm; bảng quy tắc chất lượng theo bốn mức kiểm tra (giá trị, bản ghi, quan hệ giữa các bảng, nhiều bảng) với kết quả và số vi phạm của từng quy tắc; kết quả chạy bộ quy tắc trên bộ dữ liệu cố ý chèn lỗi; heatmap độ phủ bang × năm của từng nguồn; và nút tải bản tóm tắt nhật ký nguồn gốc dữ liệu thô. Tab thứ ba gom các định nghĩa dùng trên mọi trang (đơn vị thời gian, mức nền, khởi phát, đỉnh, độ nặng, giai đoạn mùa, mức CDC và mức cảnh báo, cách gộp nhiều bang, số sơ bộ, giả lập) và danh mục nguồn dữ liệu.

## Câu chuyện mùa cúm 2026-27

Để kiểm tra dashboard có giúp được người dùng thật không, chúng tôi đọc mùa đang diễn ra 2026-27 theo trình tự một cán bộ y tế sẽ đi qua các trang vào tuần 21/11/2026 (tuần 7 của mùa). Đây là tuần mới nhất của bản dữ liệu khóa `v2026-11-30-2` trên Hugging Face [@fludataset], cùng bản với Chương 3–5. Số liệu 4 tuần gần nhất (từ 31/10) vẫn là số sơ bộ, và mùa chưa qua đỉnh, nên phần này trả lời "đang thế nào, cần chuẩn bị gì", chưa trả lời được mùa này nặng hay nhẹ.

**Trang Tình hình hiện tại: đang lên, chưa bang nào ở mức Cao.** Tỷ lệ nhập viện vì cúm toàn quốc tuần 21/11 là 4,11/100.000 dân (sơ bộ), tăng 14% so với tuần trước, tăng 6 tuần liên tiếp và gấp 5,8 lần cùng kỳ mùa trước; toàn quốc ở mức Trung bình. Tile map có 22 bang ở mức Trung bình, 29 bang ở mức Thấp và chưa bang nào ở mức Cao; tỷ lệ cao nhất là LA (8,7/100.000), PA (7,3) và FL (7,0). Theo giai đoạn mùa, 22 bang đang lên, 29 bang chưa bắt đầu.

**Trang Mùa vụ: sớm hơn hầu hết các mùa trước.** Đến tuần 4, tuần gần nhất đã xác nhận được khởi phát (cần 3 tuần liên tiếp trên mức nền, và ILINet công bố chậm hơn nhập viện 1 tuần), đã có 22 bang khởi phát, trong khi trung vị của 9 mùa từ 2016-17 (bỏ 2020-21) ở cùng thời điểm chỉ là 4 bang: mùa này sớm thứ 2 trong 10 mùa, chỉ sau 2022-23 (Chương 3). Thêm 17 bang chưa khởi phát nhưng ILI tuần 14/11 đã vượt mức nền. ILI toàn quốc tuần 14/11 là 3,77%, cao thứ 2 trong 16 mùa ở cùng tuần (trung vị các mùa khác 1,86%); tỷ lệ nhập viện tuần 21/11 cao nhất ở cùng tuần kể từ khi NHSN phủ đủ 51 bang, hơn cả mùa 2022-23 (3,30).

**Trang Địa lý: bắt đầu rải rác khắp nơi.** Ngay tuần đầu mùa (đầu tháng 10) đã có 7 bang khởi phát: CA, OR, WA ở Bờ Tây, CO, LA, WV và HI. Đến tuần 4, các bang đã khởi phát có mặt ở cả 10 vùng HHS, từ Đông Bắc (MA, NH, VT, NY) đến miền Nam (FL, SC, TX), nên chưa thấy hướng lan Nam → Bắc như xu hướng chung (ρ = 0,06 trên 21 đơn vị lục địa đã khởi phát, so với ρ gộp 14 mùa = 0,27; Chương 3). Danh sách 10 bang tăng nhanh nhất tuần 21/11 dẫn đầu là RI (gấp đôi tuần trước), IN, VT và WY (tăng 84–89%); đây là số sơ bộ nên còn có thể được sửa.

**Trang Yếu tố ảnh hưởng: để hiểu bối cảnh, chưa để dự báo.** Tính trung bình qua nhiều mùa, độ ẩm tuyệt đối thấp hơn bình thường 2–4 tuần trước khởi phát (Chương 4). Với mùa này, trang mới tính được cho 10 bang khởi phát từ tuần 3 trở đi (8/10 khô hơn bình thường); các bang khởi phát sớm hơn có khoảng 2–4 tuần trước khởi phát rơi vào mùa trước nên chưa được tính. Mười bang là quá ít để kết luận, và đây vẫn chỉ là xu hướng trung bình: ở mùa 2025-26, chỉ 22/48 đơn vị lục địa có mốc khởi phát khô hơn bình thường trước khởi phát. Vì vậy trang này dùng để hiểu bối cảnh, không để đoán bang nào sắp lên.

**Trang Cảnh báo và đối ứng: nhiều bang được báo Cao, nhưng cần đọc đúng.** Dự báo phát hành tuần 21/11 dùng mô hình vận hành (học đến 2025-26); vì ILINet tuần này chưa công bố, cả 51 bang đều dùng bản chỉ nhập viện. Mô hình báo 21 bang mức Cao cho tuần 28/11 và 32 bang cho tuần 05/12; xác suất vượt mức Cao ở tầm 2 tuần cao nhất là TN (48%), PA (46%), LA (44%) và AL (43%). Nhưng ô "Kỳ vọng số bang vượt mức Cao" (tổng xác suất của các bang) chỉ khoảng 4 cho tuần 28/11 và 7 cho tuần 05/12: mô hình kỳ vọng khoảng 7 bang thật sự lên mức Cao vào đầu tháng 12, không phải 32. Hai con số chênh nhau vì ngưỡng Youden được chọn để gần như không bỏ sót (Chương 5). Trong backtest mùa 2025-26 của Chương 5, cách cảnh báo này báo trước hoặc đúng tuần cho cả 45/45 bang lên mức Cao (trung vị sớm 1 tuần), đổi lại 4 bang được báo mà cả mùa không lên Cao. Mùa này đến nay cũng vậy: mỗi tuần trung bình 15 bang bị dự báo mức Cao trước 2 tuần, trong khi chưa bang nào thực sự lên Cao. Cũng cần nhớ số liệu tuần 21/11 được công bố khoảng một tuần sau, nên lúc người dùng xem thì tuần 28/11 đang diễn ra; chỉ dự báo cho tuần 05/12 mới thực sự là báo trước (Chương 5).

![Mùa 2026-27 đến sớm: nhập viện tuần 21/11 gấp 5,8 lần cùng kỳ mùa trước; mô hình báo 32/51 bang mức Cao cho tuần 05/12, nhưng kỳ vọng chỉ khoảng 7 bang thật sự vượt ngưỡng](figures/tv6_cau_chuyen_2026_27.png){width=100%}

**Cần chuẩn bị gì.** Bảng hành động cuối trang Cảnh báo (gợi ý tham khảo, không phải khuyến cáo chính thức của CDC) tô hàng của mức cao nhất đang được dự báo, ở đây là mức Cao. Với tình hình tuần 21/11, cách đọc hợp lý là: các bang đang ở mức Trung bình làm theo hàng Trung bình (truyền thông nguy cơ cho người cao tuổi, người có bệnh nền, phụ nữ mang thai, trẻ nhỏ; đẩy mạnh tiêm cho nhóm nguy cơ; rà soát giường, thuốc kháng virus, vật tư; theo dõi 2 lần/tuần), còn các bang có xác suất cao nhất như TN, PA, LA, AL chuẩn bị sẵn các bước của hàng Cao (kế hoạch tăng giường, dùng thuốc kháng virus sớm) để kích hoạt ngay khi số liệu xác nhận.

**Ba thông điệp cho người dùng.** Thứ nhất, mùa này đến sớm và đang lên, nhưng đến sớm không có nghĩa là sẽ nặng: mùa 2022-23 khởi phát sớm nhất nhưng độ nặng nhập viện trung vị chỉ 9,9/100.000 (Chương 3), còn mùa 2024-25 khởi phát muộn (trung vị tuần 11) lại nặng nhất kể từ khi có NHSN, với đỉnh toàn quốc 16,8/100.000 dân và 551.438 ca nhập viện cả mùa. Mùa nặng hay nhẹ chỉ biết được khi đã qua đỉnh. Thứ hai, đừng chờ nhiều bang lên mức Cao mới chuẩn bị: mùa trước (2025-26), tỷ lệ nhập viện toàn quốc lên đỉnh chỉ 4 tuần sau mốc khởi phát trung vị; hãy theo dõi tốc độ tăng (thẻ KPI, 10 bang tăng nhanh nhất) cùng đèn cảnh báo. Thứ ba, đọc mức cảnh báo như tín hiệu để chuẩn bị, không như điều chắc chắn: luôn xem kèm ô kỳ vọng số bang và xác suất của từng bang, nhất là ở tầm 2 tuần, nơi xác suất chưa hiệu chỉnh tốt (Chương 5).

## Hạn chế của dashboard

- Streamlit 1.45 chưa cho chọn trực tiếp trên biểu đồ nhiều lớp, nên drill-down làm qua bộ lọc thay vì bấm ô trên tile map.
- Giao diện tối có sẵn của Streamlit 1.45 giữ màu nhấn đỏ cho các nút chọn; muốn chỉnh màu nhấn riêng cho giao diện tối phải nâng lên Streamlit 1.46 trở lên.
- Chưa có dự báo dạng quạt 1–4 tuần; trang Cảnh báo dùng xác suất vượt ngưỡng 1–2 tuần.
- Kết quả kiểm tra chất lượng dữ liệu và bảng bằng chứng của Chương 4 được đọc từ git (`reports/`), nên chỉ mới bằng lần commit gần nhất: bộ quy tắc đang hiển thị chạy ngày 16/11/2026, trong khi kho dựng ngày 30/11/2026. Các bảng trong kho `business/` thì luôn theo đúng phiên bản đang chọn.
