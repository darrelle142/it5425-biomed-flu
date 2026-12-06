<!-- Nguoi phu trach: TV1 (tong hop). Chi sua file nay. -->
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
- TV1 01/12/2026: so lieu tom tat lay tu Chuong 3, 4, 5 (deu chay tren tag v2026-11-30-2). Chuong nao chay lai thi
  doi chieu lai doan tom tat. % dong gop: nhom chot 01/12 (cung so voi slide dau tien, reports/slides/make_slides.py).
-->

# Tóm tắt {-}

Cúm mùa gây áp lực lớn lên bệnh viện mỗi mùa đông, nhưng số liệu giám sát đến muộn, rời rạc và bị sửa nhiều lần. Nhóm xây dựng một hệ thống giám sát và cảnh báo sớm mùa cúm cho 50 bang và DC của Mỹ, đi trọn từ thu thập đến ra quyết định. Dữ liệu từ 9 nguồn công khai (ILINet, NHSN, NSSP, nước thải, thời tiết, PM2.5, vaccine, dân số) được hai workflow GitHub Actions tự tải mỗi tuần, lưu nguyên trạng kèm nhật ký nguồn gốc, kiểm tra toàn vẹn, gắn tag phiên bản và sao lưu trên Hugging Face, rồi dựng thành kho dữ liệu star schema (Parquet, DuckDB) với 28 quy tắc chất lượng chặn dữ liệu hỏng trước khi công bố. Trên bản số liệu khóa đến tuần 21/11/2026, mùa 2026-27 đến sớm: 22 bang đã khởi phát đến tuần thứ 4 của mùa, sớm thứ 2 trong 10 mùa gần nhất, và ILI toàn quốc cao gần gấp đôi trung vị lịch sử cùng tuần. Cúm có xu hướng lan từ Nam lên Bắc (Spearman ρ = 0,27 với vĩ độ, lặp lại ở 11/14 mùa), và ILI đạt nửa đỉnh trước nhập viện khoảng 2,5 tuần. Độ ẩm tuyệt đối thấp bất thường đi trước khởi phát (kiểm định hoán vị p = 0,015, khớp Shaman 2010) và mỗi g/m³ độ ẩm cao hơn đi kèm ILI thấp hơn 2–2,5% sau 1–4 tuần; PM2.5 cao đi kèm ILI cao hơn, còn vaccine chưa đủ bằng chứng. Mô hình logistic dự báo bang vượt mức nhập viện Cao với AUC 0,993 (1 tuần) và 0,968 (2 tuần), hơn cách chỉ nhìn số nhập viện hiện tại, và khi backtest với số liệu đúng như lúc công bố đã cảnh báo trước hoặc đúng tuần cho 45/45 bang lên mức Cao của mùa 2025-26. Kết quả được đưa lên dashboard Streamlit 5 trang cho cán bộ y tế, tự cập nhật theo kho; phương pháp và hạ tầng có thể dùng lại cho Việt Nam khi có dữ liệu giám sát cấp tỉnh.

## Phân công và mức đóng góp {-}

| Thành viên | Vai trò | Công việc chính | Đóng góp |
| --- | --- | --- | --- |
| TV1 · Đặng Trung Hiếu | Thu thập, tự động hóa, bảo toàn dữ liệu; điều phối | 9 nguồn dữ liệu; hai workflow tự động hằng tuần; kiểm tra toàn vẹn, tag phiên bản, sao lưu, khôi phục; tích hợp pipeline TV2–TV5; duyệt PR; ghép báo cáo; Chương 0, 1, 2.1 | 20% |
| TV2 · Nguyễn Quang Kiên | Kho dữ liệu, chất lượng dữ liệu | `clean/`, `business/` star schema, DuckDB OLAP; 28 quy tắc chất lượng 4 mức; từ điển dữ liệu, lineage; Chương 2.2–2.4 | 16% |
| TV3 · Đào Duy Anh | Mùa vụ, EDA, phân cụm | Mức nền, khởi phát có điều kiện xét nghiệm, đỉnh, độ nặng; EDA; phân cụm bang; kiểm định (RQ1–RQ3); Chương 3 | 16% |
| TV4 · Nguyễn Trọng Dũng | Giả lập, yếu tố ảnh hưởng; quản lý tiến độ | Bảng bằng chứng, tương quan trễ, kiểm chứng Shaman, Negative Binomial, giả lập kiểm tra phương pháp, dữ liệu chèn lỗi, what-if (RQ4); Chương 4 | 16% |
| TV5 · Bùi Công Hoan | Mô hình cảnh báo | Logistic, ROC/AUC, PR, calibration, DeLong, backtest đúng như lúc công bố (RQ5); Chương 5 | 16% |
| TV6 · Đinh Bảo Long | Dashboard, storytelling | Streamlit 5 trang và trang Phương pháp; câu chuyện mùa 2024-25; slide; Chương 6, 7 | 16% |

: Phân công công việc và mức đóng góp (tổng 100%)
