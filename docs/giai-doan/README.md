# Sản phẩm của từng giai đoạn

Đề chia bài tập lớn thành bốn giai đoạn (mục 1.3, bảng 1) và yêu cầu sản phẩm của mỗi giai đoạn được lưu trong kho mã nguồn. Bảng dưới đây chỉ ra từng sản phẩm nằm ở đâu.

Số có dấu # là số pull request, ngày đi kèm là ngày gộp vào `main`. Xem từng pull request ở https://github.com/kuroro-01/fibernet/pulls?q=is%3Apr.

| Giai đoạn | Sản phẩm đề yêu cầu | Nằm ở đâu | Từ khi nào |
|---|---|---|---|
| 1. Đề cương | Đề cương | [De_cuong_FiberNet_De_tai_31.pdf](De_cuong_FiberNet_De_tai_31.pdf) | Đề cương ghi ngày 15/12/2026; tệp PDF đưa vào kho ở #15 |
| 2. Lõi thuật toán | Lõi chạy được trên dữ liệu nhỏ | [src/fibernet/](../../src/fibernet/): khoảng cách (`geo.py`), hợp–tìm (`dsu.py`), Kruskal và Prim (`mst.py`) | 19/12/2026: commit đầu tiên của kho (`geo.py`), #1 (`dsu.py`), #2 (`mst.py`) |
| | | Cùng thư mục: cắt cáp, mạng dự phòng, thêm r tuyến (`resilience.py`), giới hạn cổng (`ports.py`) | #7, 25/12/2026 |
| | | Bản cài thứ hai của bốn phần đó (`failure_analysis.py`, `backup_network.py`, `resilience_greedy.py`, `degree_limited.py`) | Commit `2aaf9c4` và `a2c3d91` (mã), `af4cccf` (bài kiểm thử), 24/12/2026, không qua pull request. `resilience_greedy.py` lúc đó tên là `resilience.py`, đổi tên ở #4, 25/12/2026. Sửa ở #12 và #14, 27/12/2026 |
| | Bộ kiểm thử đối chứng với vét cạn | [tests/](../../tests/): `test_core_properties.py`, `test_resilience.py`, `test_ports.py` | #7, 25/12/2026 |
| | | Cùng thư mục: `test_invariants.py` | #10, 25/12/2026 |
| | Mô hình toán hoàn chỉnh | Chương 3 (mô hình) và chương 4 (thuật toán, chứng minh) của báo cáo. Phần chứng minh hợp–tìm bằng Lean ở [lean/UnionFind.lean](../../lean/UnionFind.lean) | #6, 25/12/2026 (tệp Lean) |
| 3. Sản phẩm thử nghiệm | Bản thử nghiệm có giao diện | [src/fibernet_api/](../../src/fibernet_api/) và [src/fibernet_ui/](../../src/fibernet_ui/), mở bằng `python scripts/run_app.py` | #5, 25/12/2026; mục so sánh phương án ở #7, cùng ngày |
| | Kết quả thực nghiệm sơ bộ | Lần chạy ngày 24/12/2026: [ket-qua.json ở commit 5b15410](https://github.com/kuroro-01/fibernet/blob/5b15410c83a74e8e343e6d290fa1c29ceaa623e1/docs/thuc-nghiem/ket-qua.json) | #9, 25/12/2026 |
| | Bản nháp báo cáo | Nộp kèm hồ sơ cuối; không đặt trong kho công khai này | |
| 4. Hoàn thiện và bảo vệ | Hồ sơ hoàn chỉnh | Mã nguồn: kho này, ở thẻ `v1.0` | |
| | | Kết quả thực nghiệm dùng trong báo cáo: [docs/thuc-nghiem/](../thuc-nghiem/) | #10, 25/12/2026 |
| | | Báo cáo, slide, video demo và bảng phân công: nộp kèm hồ sơ, không nằm trong kho này | |

Đề cương là kế hoạch ban đầu nên có chỗ khác bản nộp: tọa độ lấy từ OpenStreetMap thay cho Free-GIS-Data, thư mục lõi là `src/fibernet/` thay cho `core/`, dữ liệu vào được kiểm bằng mã viết riêng thay cho pydantic, tệp Lean biên dịch bằng `lean` thay cho `lake build`. Những thay đổi về cách tính và cách đo ghi ở mục "Khác với đề cương" của báo cáo.
