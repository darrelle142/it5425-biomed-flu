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
- So lieu muc nay: dem tren tag v2026-11-30-2 (raw/manifest.jsonl, danh sach file, lich su commit cua repo HF).
  Hinh so do: python reports/tv1_so_do_pipeline.py
-->

# Thu thập và quản trị dữ liệu

## Thu thập, tự động hóa và bảo toàn dữ liệu thô

Mục tiêu của tầng thu thập là mỗi tuần có dữ liệu mới từ 9 nguồn mà không ai phải ngồi tải tay, và dữ liệu thô đã tải thì **không bao giờ bị sửa, ghi đè hay mất**. Mọi bước sau (kho dữ liệu, phân tích, dashboard) chỉ đọc từ một kho chung trên Hugging Face [@fludataset], nên khi tầng này hỏng thì cả hệ thống dừng. Hình dưới tóm tắt luồng dữ liệu; các mục con trình bày từng phần.

![Mỗi sáng thứ Bảy, hai workflow trên GitHub Actions tải dữ liệu mới, qua ba cổng kiểm tra rồi mới đẩy lên kho chung và bản sao lưu](figures/tv1_pipeline.png){width=100%}

Tính đến bản khóa `v2026-11-30-2`, kho có 5.514 file (733 MB), trong đó 5.470 file thô thuộc 23 thư mục nguồn, cùng một nhật ký nguồn gốc 6.160 dòng ghi mọi lần tải từ 01/11 đến 30/11/2026.

### Thu thập từ 9 nguồn

Các nguồn chia thành ba nhóm theo cách truy cập.

| Nhóm | Nguồn | Cách lấy | Truy cập từ Việt Nam |
| --- | --- | --- | --- |
| API mở | ILINet, NHSN, NSSP, xét nghiệm, FluSurv-NET, NWSS | Delphi Epidata V5 [@delphi_epidata], `scripts/crawl_sample.py delphi` (khoảng 8 phút) | Được |
| API mở | Thời tiết và PM2.5 của 236 thành phố; EPA AirData | Open-Meteo [@openmeteo] (`crawl_cities_weather.py`), file EPA (`crawl_missing.py`) | Được |
| Bị chặn theo địa lý | Nước thải WVAL, độ phủ vaccine, trang ngưỡng nhập viện | data.cdc.gov, chạy trên máy chủ GitHub Actions ở Mỹ (`crawl_cdc_us.py`) | 403 |
| Bị chặn, chỉ cần một lần | Dân số bang, dân số và tọa độ đô thị (Census Vintage 2025) | Tải bằng trình duyệt qua VPN, ghi vào nhật ký bằng `register_manual.py` | 403 |

: Ba nhóm nguồn theo cách truy cập

Một số lựa chọn đáng chú ý:

- **Delphi V5 và lịch sử sửa số.** API cũ `api.delphi.cmu.edu/epidata/fluview` ngừng trả dữ liệu từ 22/09/2026, nên nhóm dùng V5 thay vì thư viện `epidatpy` bản cũ mà kế hoạch ban đầu gợi ý. Ngoài số liệu mới nhất, script tải thêm các bản công bố trước đó (`raw/*/archive__*`). Đây là đầu vào để Chương 5 backtest mô hình đúng như lúc công bố, thay vì trên số liệu đã được sửa.
- **Thời tiết theo trọng số dân số.** Mỗi bang lấy 3–5 thành phố lớn nhất (DC, HI, RI chỉ có 1), lấy trung bình theo dân số. Bản đầu chỉ lấy thành phố lớn nhất mỗi bang lệch trung bình 0,72 °C và 0,35 g/m³ độ ẩm tuyệt đối so với bản nhiều thành phố.
- **Nguồn bị chặn: không vượt chặn, chuyển chỗ chạy.** data.cdc.gov và census.gov trả 403 cho mọi yêu cầu từ Việt Nam. Thay vì dùng VPN mỗi tuần, nhóm chạy script trên GitHub Actions: máy chủ của GitHub đặt ở Mỹ nên không bị chặn. Script tra mã bộ dữ liệu theo tên qua catalog Socrata thay vì ghi cứng (kết quả: nước thải `atcp-73re`, vaccine `vh55-3he6`), kiểm tra đủ cột trước khi lưu, và nếu bị 403 thì ghi vào nhật ký rồi báo lỗi chứ không thử cách khác. User-Agent ghi rõ tên crawler của repo.
- **Không lưu bản trùng.** File nước thải khoảng 75 MB, vaccine khoảng 33 MB. Nếu sha256 trùng bản mới nhất thì chỉ ghi một dòng `"unchanged": true` vào nhật ký; đến bản khóa có 19 lần như vậy, tránh làm kho phình thêm khoảng 1 GB.

### Lưu trữ nguyên trạng và nhật ký nguồn gốc

Mỗi lần tải được lưu vào `raw/<nguồn>/<ngày tải>/`, giữ nguyên nội dung gốc (chỉ nén gzip). Tải lại trong cùng ngày thì thêm giờ vào tên file, không ghi đè. Mỗi lần tải, kể cả lần lỗi, thêm một dòng vào `raw/manifest.jsonl` với các trường: nguồn, file, URL, thời điểm, mã HTTP, kích thước, sha256, mã bộ dữ liệu, thời điểm nguồn cập nhật, và máy chạy (`github-actions` hay máy cá nhân). Đây là lớp *raw files* của data lake; các tầng `samples/`, `clean/`, `business/` phía sau đều dựng lại được từ đây.

| Kết quả lần tải | Số dòng | Ý nghĩa |
| --- | --- | --- |
| 200 | 5.951 | Tải thành công |
| 503 | 166 | Máy chủ Open-Meteo quá tải; script bỏ qua file đã có, lượt sau tải lại |
| Lỗi mạng (mã 0) | 30 | Mất kết nối, hết thời gian chờ |
| `manual` | 8 | File tải tay (Census, file CDC ban đầu), ghi kèm tên người tải |
| 403 | 3 | Bị chặn theo địa lý, trước khi chuyển sang GitHub Actions |
| 404, 429 | 2 | Sai đường dẫn; hết lượt miễn phí trong ngày |

: Nhật ký nguồn gốc đến bản khóa: 6.160 dòng, lần tải lỗi cũng được ghi

Nhờ nhật ký, mỗi con số trong kho truy được về file gốc, thời điểm tải và người tải. Từ điển dữ liệu (`docs/tu_dien_du_lieu.md`, Mục 2.4) nối tiếp chuỗi này từ file thô đến từng cột trong `business/`.

### Tự động hóa hằng tuần

Cập nhật hằng tuần do hai workflow trên GitHub Actions đảm nhiệm. Hai workflow dùng chung nhóm `concurrency` nên không bao giờ cùng ghi lên kho.

| | `crawl_cdc.yml` | `weekly_update.yml` |
| --- | --- | --- |
| Lịch (giờ Việt Nam) | 02:17 thứ Bảy, dự phòng 02:17 Chủ nhật | 04:17 thứ Bảy, dự phòng 04:17 Chủ nhật |
| Việc | Tải nước thải, vaccine, trang ngưỡng từ data.cdc.gov | Toàn bộ pipeline `pipelines/01_ingest.py` |
| Chạy tay | Có, tùy chọn `dry_run` | Có, tùy chọn `upload` và chọn bước |
| Thời gian | Vài phút | Khoảng 15–25 phút, tối đa 60 phút |

: Hai workflow cập nhật hằng tuần

`pipelines/01_ingest.py` gồm các bước: `download` (tải kho hiện tại) → `verify` (kiểm tra toàn vẹn) → `delphi` → `weather` → `build` (dựng `samples/`) → `audit` (cổng chất lượng nguồn) → `warehouse` (kho của TV2 và 28 quy tắc chất lượng) → `analysis` (pipeline của TV3–TV5) → `merge` (ghép mốc mùa, cụm của TV3 vào kho rồi kiểm tra lại) → `upload` (đẩy và gắn tag) → `backup`. Một số quyết định thiết kế:

- **Chỉ chạy khi có số mới.** Lịch tự động dùng `--only-if-new`: nếu Delphi chưa có tuần mới hơn bản đã lưu thì dừng sớm. Lịch dự phòng Chủ nhật vì vậy không tạo bản trùng.
- **Giới hạn thời gian từng bước và bước mềm.** Mỗi bước có giới hạn riêng, để một nguồn bị treo không kéo cả job đến hết giờ. Thời tiết và phân tích là bước mềm: lỗi thì ghi cảnh báo lên trang tóm tắt của lần chạy và chạy tiếp với số liệu cũ, vì chúng không chặn cảnh báo nhập viện.
- **Minh chứng mỗi lần chạy.** Bảng kiểm tra toàn vẹn, kết quả audit từng nguồn và 28 quy tắc chất lượng được in ra trang tóm tắt của lần chạy và lưu thành artifact `audit-<run_id>`.
- **Bí mật tách quyền.** Token Hugging Face là loại fine-grained, mỗi token chỉ có quyền ghi trên đúng một repo (`HF_TOKEN` cho repo chính, `HF_BACKUP_TOKEN` cho bản sao), lưu trong GitHub Secrets, không bao giờ nằm trong mã hay log.

Đến bản khóa, repo dữ liệu có 26 commit, trong đó 18 commit do workflow tự tạo, và 10 tag phiên bản từ `v2026-11-14` đến `v2026-11-30-2`.

### Bảo toàn dữ liệu thô

Thu thập tự động chỉ có ích khi tin được kết quả. Nhóm dùng nhiều lớp bảo vệ chồng lên nhau, mỗi lớp chặn một kiểu hỏng khác nhau.

| Lớp | Cơ chế | Chặn được |
| --- | --- | --- |
| Chỉ thêm, không sửa | Khi đẩy, nhật ký trên máy phải bắt đầu bằng đúng nhật ký trên Hugging Face; dòng mới trỏ tới file đã có thì dừng | Ghi đè dữ liệu cũ |
| Không ghi đè khi đẩy chen | Mọi commit dùng `parent_commit` là commit vừa tải; có người đẩy chen giữa thì Hugging Face từ chối | Hai người hoặc hai job ghi cùng lúc |
| Kiểm tra toàn vẹn 3 chiều | `verify_integrity.py` đối chiếu nhật ký ↔ file trên máy (sha256) ↔ file trên Hugging Face; lệch thì dừng trước khi tải hay đẩy gì | File hỏng, mất, bị thay |
| Hai cổng chất lượng | `audit_data.py --strict` cho từng nguồn; 28 quy tắc của TV2 cho kho. Quy tắc mức lỗi không đạt thì không đẩy | Dữ liệu sai cấu trúc, thiếu bang, giá trị vô lý |
| Phiên bản | Mỗi lần cập nhật gắn tag `vYYYY-MM-DD`; `download_data.py --revision <tag>` tải lại đúng bản đó | Báo cáo, dashboard và các chương lệch số nhau |
| Bản sao thứ hai | Sau mỗi lần đẩy, sao sang repo riêng tư `FluDataset-backup`, gắn lại cùng tag | Mất hoặc xóa nhầm repo chính |
| Khôi phục đã chạy thử | `restore.py`: tải từ bản sao → kiểm tra toàn vẹn → dựng lại bảng → so với bảng đã lưu | Bản sao có nhưng không dùng được |

: Các lớp bảo toàn dữ liệu thô

**Sự cố được phát hiện nhờ kiểm tra toàn vẹn.** Lần chạy đầu tiên của `verify_integrity.py` (10/11/2026) báo 472 file thời tiết có sha256 không khớp nhật ký. Nguyên nhân: cùng ngày, thời tiết được tải hai lần (trên máy và trên GitHub Actions) vào cùng đường dẫn; khi đẩy, script thấy file đã có nên bỏ qua bản sau nhưng nhật ký vẫn ghi sha của bản sau. Không mất dữ liệu cũ, chỉ bản tải lại 35 ngày gần nhất không được lưu (tuần sau được tải lại). Sau sự cố, tải trùng tên trong ngày thì thêm giờ vào tên file, và script đẩy dừng lại thay vì bỏ qua. Vì nhật ký chỉ được thêm dòng, 472 file này được ghi nhận là cảnh báo chứ không sửa lịch sử.

**Chạy thử khôi phục (10/11/2026).** Từ bản sao thứ hai, `restore.py` tải về 1.072 file, kiểm tra toàn vẹn đạt (1.732 dòng nhật ký, 1.057 file thô), dựng lại được 6/6 bảng và khớp từng dòng với bản đã lưu (ví dụ `state_week_sample` 44.829 dòng), tổng thời gian khoảng 9 phút. Quy trình khôi phục khi repo chính hỏng được ghi thành 5 bước trong `docs/bao_toan_du_lieu.md`.

### Sự cố vận hành và cách xử lý

Phần lớn công sức của tầng thu thập nằm ở việc làm cho nó chạy ổn định mỗi tuần, không phải ở lần tải đầu tiên. Bảng dưới ghi các sự cố chính trong một tháng vận hành.

| Ngày | Sự cố | Cách xử lý |
| --- | --- | --- |
| 02/11 | data.cdc.gov và census.gov trả 403 từ Việt Nam | Census tải tay một lần qua VPN; nguồn CDC chuyển sang GitHub Actions (chạy thật từ 10/11) |
| 10/11 | Tải thời tiết từng thành phố trên GitHub Actions lỗi mạng liên tục, ước tính mất khoảng 4 giờ | Gom 50 thành phố mỗi lượt gọi API: 10 lượt, khoảng 1 phút; chỉ tải 35 ngày gần nhất |
| 10/11 | 472 file thời tiết lệch sha256 | Như trên; sửa cách đặt tên và cách đẩy |
| 14/11 | Lịch `schedule` của GitHub không kích hoạt dù đã đến giờ | Đặt phút lẻ (GitHub hay bỏ lịch đúng phút :00 lúc đông), dời sang rạng sáng, thêm lịch dự phòng Chủ nhật; lịch tự chạy từ 15/11 |
| 24/11 | Kho luôn chậm một lượt so với kết quả của TV3 (mốc mùa, cụm được tính sau khi kho đã dựng) | Thêm bước `merge` sau `analysis`: ghép kết quả vào kho và chạy lại 28 quy tắc trước khi đẩy |
| 30/11 | Cần một bản số liệu chung cho cả báo cáo sau khi TV3 đổi định nghĩa mốc mùa | Chạy lại toàn bộ, gắn tag khóa `v2026-11-30-2`; mọi chương, slide và dashboard đọc từ tag này |

: Sự cố vận hành của tầng thu thập, tháng 11/2026

Bài học chung là mọi bước phải chạy lại được mà không gây hại: tải trùng thì không ghi đè, đẩy chen thì bị từ chối, lịch chạy hai lần thì lần sau tự bỏ qua. Nhờ vậy, khi một lượt tự động thất bại, cách sửa luôn chỉ là chạy lại.
