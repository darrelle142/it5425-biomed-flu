<!-- Nguoi phu trach: TV2. Chi sua file nay. -->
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
- BAN NHAP do TV1 soan ngay 06/12/2026 khi ghep bao cao (chuong con trong o han nop), tu tai lieu va code cua TV2:
  docs/quan_tri_du_lieu.md, docs/tu_dien_du_lieu.md, src/fluwatch/warehouse/, reports/data_quality/, reports/olap/.
  reports/olap/README.md va reports/data_quality/* da chay lai tren tag v2026-11-30-2:
  python pipelines/02_warehouse.py --steps olap quality. TV2 doc lai va sua theo y minh.
-->

## Kiến trúc data lake

Dữ liệu đi qua bốn vùng, theo mô hình data lake nhiều tầng: mỗi vùng có một người chịu trách nhiệm và một quy tắc riêng về việc được sửa gì. Vùng sau luôn dựng lại được hoàn toàn từ vùng trước bằng một lệnh, nên không vùng nào phải sao lưu riêng ngoài `raw/`.

| Vùng | Nội dung | Định dạng | Người ghi | Quy tắc |
| ------------------ | ---------------------------------- | ------------- | --------- | ------------------------------ |
| `raw/` (raw files) | File gốc đúng như nguồn trả về, mỗi lần tải một thư mục `<nguồn>/<ngày tải>/`, kèm `raw/manifest.jsonl` | CSV, JSON, ZIP, nén gzip | TV1 | Không sửa, không xóa, chỉ thêm (Mục 2.1) |
| `clean/` (raw data đã chuẩn hóa) | Mỗi nguồn một file `<bảng>.parquet`: mã bang chuẩn, tuần MMWR, mùa, đơn vị; chỉ 50 bang + DC | Parquet | TV2 | Mọi thao tác bỏ dòng, đặt thiếu, bỏ trùng đều ghi vào nhật ký làm sạch kèm số dòng |
| `business/` (business data) | Star schema 5 bảng, kết quả phân tích của TV3–TV5, file DuckDB | Parquet (nén snappy), DuckDB | TV2 ghép | Chỉ ghép và tính cột phái sinh; giá trị nguồn phải bằng đúng `clean/` |
| `sandbox/` | Dữ liệu giả lập, dữ liệu chèn lỗi, kịch bản what-if của TV4, TV5 | Parquet | TV4, TV5 | Luôn có cột `is_synthetic`, `sim_scenario`, `sim_seed`; không bao giờ ghép vào `business/` |

: Bốn vùng của data lake và quy tắc của từng vùng

Từ `raw/` sang `clean/` là bước ETL chính. Ví dụ với ILINet, nguồn trả cả mã ngoài 50 bang và DC (`ny_minus_nyc`, `nyc`, `pr`, `vi`); bước làm sạch bỏ 2.894 dòng này và ghi lại lý do, số dòng, mã bị bỏ vào nhật ký làm sạch. Kết quả trên bản khóa là 9 bảng `clean/` (2,9 MB), từ 864 dòng (vaccine theo bang × mùa) đến 44.982 dòng (thời tiết theo bang × tuần).

Lý do chọn Parquet cho hai vùng sau: dữ liệu được đọc theo cột (một phân tích thường chỉ cần vài trong 90 cột), Parquet giữ kiểu dữ liệu (ngày, số nguyên có thể thiếu, cờ đúng/sai) thay vì để mọi thứ thành chuỗi như CSV, và nén tốt. Cả vùng `business/` chỉ khoảng 28 MB kể cả DuckDB, đủ nhỏ để dashboard tải về trong vài giây.

## Star schema và truy vấn OLAP

### Thiết kế

Kho dữ liệu là một star schema với hạt (grain) là **bang × tuần MMWR**: mỗi dòng của bảng fact là một bang trong một tuần. Bảng fact thứ hai tổng hợp ở hạt **bang × mùa** cho các câu hỏi theo mùa (khởi phát, đỉnh, độ nặng).

| Bảng | Hạt | Dòng × cột | Nội dung chính |
| ---------------------------- | ------------ | ------------ | ---------------------------------------------- |
| `fact_flu_week` | Bang × tuần | 44.982 × 90 | Tín hiệu từ 9 nguồn, biến trễ 1–4 tuần, tốc độ tăng so với tuần trước và cùng kỳ, cờ thiếu `missing_*`, cờ số sơ bộ, ngày công bố |
| `fact_season_summary` | Bang × mùa | 918 × 27 | Mức nền, tuần khởi phát và đỉnh (của TV3), độ nặng, tổng nhập viện, độ phủ vaccine |
| `dim_state` | Bang | 51 × 10 | Tên, vùng HHS, dân số, lục địa hay không, tọa độ, cụm (của TV3) |
| `dim_time` | Tuần | 939 × 15 | Tuần MMWR, mùa, tuần trong mùa, tháng, cờ mùa cúm, ngày lễ, kỳ nghỉ đông, số tuần đến kỳ nghỉ |
| `dim_source` | Nguồn | 12 × 21 | Nhà cung cấp, quyền truy cập, mã bộ dữ liệu, đường dẫn `raw/`, bảng `clean/`, cột đóng góp, giấy phép, owner, steward, người dùng |

: Các bảng của star schema (bản khóa `v2026-11-30-2`)

Hai lựa chọn đáng chú ý:

- **Bảng fact rộng.** Thay vì một fact cho mỗi nguồn, các tín hiệu được ghép vào cùng một dòng bang × tuần, vì gần như mọi phân tích (mô hình cảnh báo, tương quan trễ, dashboard) cần nhiều tín hiệu cùng lúc. Biến trễ được tính sẵn trong kho để TV4, TV5 không tự tính lại theo những cách khác nhau.
- **`dim_source` là metadata có cấu trúc.** Mỗi nguồn khai báo một lần trong code (`SOURCES`, `src/fluwatch/warehouse/business.py`): ai phụ trách, cột nào trong fact đến từ đây, cập nhật thế nào, có bị sửa số cũ không. Bảng người phụ trách trong `docs/quan_tri_du_lieu.md` được sinh từ chính bảng này.

### Truy vấn OLAP

File `fluwatch.duckdb` dựng bốn view trên các bảng Parquet: `v_flu_week` (fact nối với các chiều), `v_region_week` và `v_nation_week` (roll-up lên vùng HHS và toàn quốc), `v_state_season`. Khi roll-up, tỷ lệ được gộp có trọng số: tỷ suất nhập viện bằng tổng ca chia tổng dân số, ILI bằng tổng ca ILI chia tổng lượt khám, không lấy trung bình cộng các bang. Tám truy vấn mẫu cho các phép OLAP chạy lại mỗi lần dựng kho và lưu kết quả ở `reports/olap/README.md`. Bảng dưới tóm tắt kết quả trên bản khóa.

| Phép | Câu hỏi | Kết quả trên bản khóa |
| ------------------------ | ---------------------------------- | ------------------------------------------ |
| Roll-up (bang → toàn quốc, tuần → mùa) | Đỉnh nhập viện toàn quốc mỗi mùa | 2024-25 cao nhất: 16,78/100.000 tuần 08/02/2025, 551.438 ca; 2025-26: 12,78/100.000 |
| Roll-up (bang → vùng HHS) | ILI cả mùa 2024-25 theo vùng | Vùng 2 (NY, NJ) cao nhất 5,50%; vùng 7 và 8 thấp nhất (2,88%, 2,89%) |
| Drill-down (toàn quốc → vùng 4 → bang) | Đỉnh nhập viện 2024-25 | Toàn quốc 16,78 → vùng 4 17,17 → KY 26,68, SC 24,10 |
| Slice (tuần mới nhất) | 10 bang có tỷ suất nhập viện cao nhất tuần 21/11/2026 | LA 8,73, PA 7,27, FL 7,00/100.000, đều ở mức Trung bình và là số sơ bộ |
| Dice (vùng 4 × 4 mùa × tuần 40–20) | Tỷ lệ bang-tuần ở mức Cao trở lên | 2024-25: 25,0% so với 2,3–9,6% ở ba mùa còn lại |
| Pivot (vùng × mùa) | Đỉnh nhập viện từng vùng qua 4 mùa | Mọi vùng đều có đỉnh 2024-25 cao hơn 2022-23 và 2023-24 |

: Các phép OLAP trên kho, chạy bằng DuckDB

Dashboard dùng cùng logic roll-up: bộ lọc vùng HHS → bang ở thanh bên là drill-down, chọn mùa là slice (Chương 6).

## Quản trị và chất lượng dữ liệu

### Vai trò và lineage

Mỗi nguồn có ba vai trò: **owner** (TV1) giữ script tải và file `raw/`; **steward** (TV2) làm sạch, giữ từ điển dữ liệu và quy tắc chất lượng; **users** (TV3–TV6) chỉ đọc qua hàm chung `fluwatch.warehouse.load`, thấy số lạ thì báo steward kèm bang, tuần, cột. Sản phẩm do thành viên khác giao (mốc mùa và cụm của TV3, dự báo của TV5, what-if của TV4) thì người đó là owner, TV2 chỉ ghép vào kho.

Lineage được giữ ở ba mức:

- **Cột:** từ điển dữ liệu `docs/tu_dien_du_lieu.md` ghi cho từng cột của `business/` ý nghĩa, đơn vị, kiểu, % thiếu và lineage (file `raw/` nào, qua phép biến đổi nào). Từ điển được sinh từ code (`catalog.py`), và quy tắc Q06 kiểm tra mỗi lần chạy rằng mọi cột đều đã được mô tả.
- **Bảng:** `clean/_clean_log.json` ghi file `raw/` đã đọc và từng bước biến đổi kèm số dòng bị ảnh hưởng.
- **Dòng:** cột `issue_date` trong `fact_flu_week` ghi ngày công bố của số liệu Delphi trong dòng đó.

**Quy tắc 4 tuần sơ bộ.** Đo trên lịch sử sửa số của Delphi từ 10/2023, bản công bố đầu tiên của NHSN lệch hơn 5% so với bản cuối ở 40% bang-tuần, ILINet 17%, NSSP 34%. Sau 4 tuần, ILINet và NSSP gần như ổn định (5% và 4%), NHSN còn 14%. Vì vậy kho tải lại toàn bộ lịch sử mỗi tuần, chỉ giữ bản công bố mới nhất, và gắn `is_preliminary` cho 4 tuần gần nhất. Dashboard vẽ các tuần này bằng nét đứt; mô hình cảnh báo khi backtest dùng số đúng như lúc công bố chứ không dùng `business/` (Chương 5).

### Quy tắc chất lượng 4 mức

Bộ kiểm tra gồm 28 quy tắc chia theo bốn mức của bài giảng về chất lượng dữ liệu. Mỗi quy tắc có mức độ `loi` (phải bằng 0 vi phạm, không đạt thì không đẩy dữ liệu lên kho chung) hoặc `canh_bao` (giá trị bất thường cần xem, chưa chắc sai).

| Mức | Số quy tắc | Ví dụ | Kết quả trên bản khóa |
| ------------ | --------- | ---------------------------------------------------- | ------------------ |
| 1 · Giá trị | 8 | Tỷ lệ trong 0–100; số đếm nguyên ≥ 0; thời tiết trong miền vật lý; tuần là thứ Bảy | 8/8 đạt |
| 2 · Bản ghi | 10 | Khóa không trùng; đủ khung 51 bang × mọi tuần; `ili_pct = num_ili / num_patients`; mẫu số 0 thì tỷ lệ để trống; biến trễ khớp tuần trước | 9 đạt, 1 cảnh báo |
| 3 · Quan hệ | 6 | Khóa ngoại fact → chiều; thuộc tính thời gian khớp `dim_time`; mọi cột có trong từ điển | 6/6 đạt |
| 4 · Nhiều bảng | 4 | Tổng nhập viện 51 bang bằng số toàn quốc và từng vùng HHS của CDC; mỗi ô nguồn trong `business/` bằng đúng ô trong `clean/`; bảng mùa khớp roll-up từ bảng tuần | 4/4 đạt |

: 28 quy tắc chất lượng và kết quả trên bản khóa `v2026-11-30-2`

Cảnh báo duy nhất (R09) là 4 ô của Minnesota mùa 2020-21, khi tỷ suất nhập viện lệch hơn 5% so với giá trị tính lại từ số ca và dân số. Đây là giai đoạn NHSN chưa bắt buộc báo cáo; giá trị được giữ nguyên và ghi nhận, không sửa tay. Hai quy tắc mức 4 (M01, M02) đối chiếu với một nguồn độc lập là file NHSN HRD tải trực tiếp từ CDC: tổng 51 bang khớp số toàn quốc ở cả 315 tuần và khớp số từng vùng ở 3.111 vùng × tuần (lệch ≤ 2% hoặc ≤ 10 ca). Riêng 4 tuần cuối của bản chụp, CDC đã sửa số sau khi tải (3 tuần lệch ở mức toàn quốc), đúng như quy tắc 4 tuần sơ bộ dưới đây dự đoán.

Báo cáo độ phủ bang × năm đi kèm cho thấy dữ liệu thiếu ở đâu, đúng với các khoảng trống đã biết của nguồn (Mục 1.6): ILINet có 28/867 ô bang × năm thiếu trên 30% (LA 2010–2016, FL 2010–2021, 8 bang năm 2026); NHSN thiếu nhiều ở năm 2020, trước khi báo cáo bắt buộc; NSSP không ô nào thiếu.

### Kiểm tra chính bộ kiểm tra

Một bộ quy tắc không báo lỗi nào chưa chứng minh được là tốt: có thể nó không bắt được lỗi. Vì vậy bộ quy tắc được chạy trên dữ liệu bị chèn lỗi có đáp án, và chấm recall (bắt được bao nhiêu lỗi) cùng số báo động giả.

| Bộ dữ liệu lỗi | Lỗi chèn | Bắt được | Báo động giả |
| ------------------------------------------------------- | ------------- | ------------------ | -------------- |
| Do TV4 dựng độc lập (tình huống thật của nguồn CDC) | 285 | 233 (81,8%) | 0 |
| Tự sinh, chỉ sửa ô dữ liệu (seed 2026) | 510 | 417 (81,8%) | 0 |
| Tự sinh, kẻ sửa tính lại cả cột phái sinh cho khớp | 510 | 155 (30,4%) | 0 |

: Kết quả chạy bộ quy tắc trên dữ liệu chèn lỗi

Mất khối nhiều tuần, trùng dòng và số sơ bộ bị sửa đều bắt được 100%. **Cả 52 lỗi bị lọt trong bộ của TV4 đều cùng một kiểu:** ô `num_ili` bị xóa trong khi `ili_pct` vẫn còn. Quy tắc R03 chỉ đối chiếu hai cột khi cả hai cùng có giá trị, nên không thấy trường hợp một cột mất. Bộ lỗi tự sinh không có kiểu lỗi này nên không phát hiện được; đây là lý do kiểm tra phải do người khác dựng dữ liệu lỗi. Thêm quy tắc "có `ili_pct` thì phải có `num_ili`" là việc đầu tiên khi phát triển tiếp. Ở chế độ khó (kẻ sửa tính lại cột phái sinh), recall giảm còn 30%, cho thấy giới hạn của kiểm tra nội bộ: muốn bắt loại lỗi này phải đối chiếu với nguồn độc lập như các quy tắc M01–M03.

Toàn bộ quy tắc chạy trong pipeline hằng tuần ở chế độ `--strict` (bước `warehouse` và `merge`, Mục 2.1): quy tắc mức lỗi không đạt thì dữ liệu không được đẩy lên Hugging Face.
