# FiberNet

FiberNet thiết kế mạng cáp quang nối 34 tỉnh, thành của Việt Nam. Trang web vẽ mạng lên bản đồ, chiếu lại từng bước tính, so sánh bốn phương án giữa chi phí và độ tin cậy, và cho cắt thử một tuyến cáp để xem những nơi nào mất kết nối.

Đây là bài tập lớn môn Toán rời rạc, đề tài 31. Mạng rẻ nhất là cây khung nhỏ nhất: nối đủ mọi điểm với tổng chiều dài nhỏ nhất. Mạng dự phòng là mạng 2-liên thông cạnh: đứt một tuyến bất kỳ thì vẫn không điểm nào mất kết nối. Nhóm tự cài đặt Kruskal, Prim, hợp–tìm và các thuật toán cho phương án còn lại.

![Trang FiberNet: bảng 33 tuyến cáp ở bên trái, bản đồ Việt Nam với mạng cáp ở bên phải](docs/hinh/mang-re-nhat.png)

Chỉ cần dùng, không lập trình: đọc [Hướng dẫn sử dụng](docs/HUONG_DAN_SU_DUNG.md).

## Đã làm tới đâu

| Mã | Yêu cầu của đề | Trạng thái |
|---|---|---|
| F1 | Nhập điểm, ma trận chi phí riêng, tuyến bị cấm | Đã có |
| F2 | Cây khung nhỏ nhất trên bản đồ, tổng chiều dài, từng bước Kruskal và Prim | Đã có |
| F3 | Mạng 2-liên thông cạnh, chi phí tăng thêm so với cây khung nhỏ nhất | Đã có (heuristic) |
| F4 | Cắt một tuyến, đếm số tỉnh mất kết nối, so sánh các phương án | Đã có |
| F5 | Thêm r tuyến để giảm thiệt hại lớn nhất | Đã có (heuristic), r từ 0 đến 20 |

| Hướng mở rộng của đề | Trạng thái |
|---|---|
| Giới hạn số cổng của thiết bị (cây khung có ràng buộc bậc) | Đã có (heuristic) |
| Cây Steiner (thêm điểm trung chuyển) | Chưa làm |

"Heuristic" nghĩa là cách tính cho kết quả tốt nhưng không bảo đảm là rẻ nhất. Chỉ cây khung là tối ưu.

Kết quả với 34 tỉnh, thành, trung tâm Hà Nội, khoảng cách đường chim bay:

- Mạng rẻ nhất dài 2718,86 km. Đứt một tuyến có thể làm 21/34 điểm mất kết nối.
- Mạng dự phòng dài 4216,91 km (thêm 55,1 %). Đứt một tuyến bất kỳ thì không điểm nào mất kết nối. Mạng này dài hơn mạng dự phòng tối ưu 0,45 %.
- Mạng dự phòng có tuyến Sơn La – An Giang chạy phần lớn ngoài lãnh thổ. Xem [Đường vẽ ra ngoài lãnh thổ](docs/HUONG_DAN_SU_DUNG.md#đường-vẽ-ra-ngoài-lãnh-thổ).

## Cài đặt (làm một lần)

Cần có Git, Python 3.12 trở lên và Internet. Xem phiên bản đang có bằng `py --version` (Windows) hoặc `python3 --version` (macOS, Linux); thấp hơn 3.12 thì cài bản mới từ https://www.python.org/downloads/ trước.

**1. Tải mã về**

```
git clone https://github.com/kuroro-01/fibernet.git
cd fibernet
```

**2. Tạo môi trường ảo và bật nó lên**

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS, Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**3. Cài FiberNet và công cụ kiểm thử**

```
python -m pip install -e ".[dev]"
```

Giữ nguyên `-e`, vì API đọc dữ liệu ngay trong thư mục dự án.

Nếu PowerShell không cho chạy `Activate.ps1`, gõ `Set-ExecutionPolicy -Scope Process RemoteSigned` rồi bật lại. Lệnh này chỉ có hiệu lực trong cửa sổ đang mở.

## Chạy

```
python scripts/run_app.py
```

Trình duyệt tự mở trang http://127.0.0.1:8501. Muốn tắt, quay lại cửa sổ lệnh và nhấn Ctrl+C. Những lần sau chỉ cần vào thư mục `fibernet`, bật môi trường ảo rồi chạy lệnh này.

- API chạy ở http://127.0.0.1:8000, trang thử API ở http://127.0.0.1:8000/docs. Cả API và trang chỉ mở được trên chính máy đang chạy.
- Thêm `--no-browser` nếu không muốn trình duyệt tự mở.
- Bản đồ cần Internet để tải thư viện Leaflet. Mất mạng thì bản đồ trống, các bảng số vẫn đúng.
- Nếu lệnh báo cổng 8000 hoặc 8501 đang bận, hãy tắt chương trình đang dùng cổng đó rồi chạy lại.

### Chạy bằng Docker

Không cần Python, chỉ cần Docker:

```
docker compose up --build
```

Mở http://127.0.0.1:8501. Nhấn Ctrl+C để dừng, chạy `docker compose down` để dọn hai container.

> **Chưa chạy thử:** các lệnh dành riêng cho Windows và phần Docker, vì máy viết tài liệu không có hai thứ này. CI có sẵn bước thử cả hai nhưng chưa chạy trên bản mã này. Các lệnh cài đặt, chạy và kiểm thử cho macOS đã chạy ngày 24/12/2026 trên macOS 26.7.3.

## Kiểm thử

```
python -m pytest                   # chạy toàn bộ bài kiểm thử
python -m pytest --cov             # thêm độ phủ của lõi; dưới 85% là báo lỗi
python -m mypy                     # kiểm tra kiểu tĩnh
python scripts/benchmark_mst.py    # đo Kruskal và Prim, ghi kết quả vào outputs/step4/
```

Kết quả ngày 24/12/2026: 345 bài đạt, độ phủ nhánh của lõi 100% (200/200 nhánh), mypy không báo lỗi; như nhau trên Python 3.12 và 3.15. <!-- chờ F -->

Chạy lại toàn bộ thực nghiệm trong báo cáo: <!-- chờ F -->

```
python scripts/experiments.py
```

Kiểm thử đột biến (sửa sai một chỗ trong lõi rồi xem bài kiểm thử có phát hiện không): <!-- chờ F -->

## Chứng minh bằng Lean

- `lean/UnionFind.lean`: chứng minh hợp–tìm đúng. Đây là bản viết lại bằng Lean, bám theo `src/fibernet/dsu.py`; nó không chứng minh trực tiếp mã Python.
- `lean/FibernetMst.lean`: mô hình đặc tả, kèm vài ví dụ nhỏ.

CI biên dịch hai tệp bằng Lean 4.37.1. Muốn tự chạy, cài đúng bản đó rồi gõ:

```
lean -DwarningAsError=true lean/UnionFind.lean
lean -DwarningAsError=true lean/FibernetMst.lean
```

Lệnh đầu in ra sáu định lý chính và các tiên đề chúng dùng: `propext`, `Classical.choice`, `Quot.sound`, là các tiên đề chuẩn của Lean.

## Cấu trúc thư mục

```
src/fibernet/        Lõi: khoảng cách, hợp–tìm, Kruskal, Prim, thiệt hại khi đứt tuyến,
                     mạng dự phòng, thêm r tuyến, giới hạn cổng. Chỉ dùng thư viện chuẩn của Python
src/fibernet_api/    Dịch vụ FastAPI: kiểm tra dữ liệu vào rồi gọi lõi
src/fibernet_ui/     Trang Streamlit và bản đồ: chỉ nói chuyện với API qua HTTP
data/raw/            Bảng nơi đặt trung tâm và các phần tử tải từ OpenStreetMap
data/processed/      Tọa độ 34 điểm dùng để tính
data/README.md       Nguồn và cách tạo lại dữ liệu
scripts/             Mở ứng dụng, chuẩn bị dữ liệu, đo thời gian
tests/               Kiểm thử của cả ba lớp
lean/                Đặc tả và chứng minh bằng Lean 4
docs/                Hướng dẫn sử dụng, ảnh và tệp CSV mẫu
.github/             CI và mẫu pull request
```

## Dữ liệu

**Tọa độ 34 điểm**, `data/processed/provinces_points.json`. Mỗi tỉnh, thành (đơn vị từ 1/7/2025) được đại diện bằng trụ sở cấp tỉnh tại nơi đặt trung tâm hành chính.

- Nguồn: OpenStreetMap, qua Overpass API (https://overpass-api.de/api/interpreter), trạng thái 24/12/2026 lúc 06:00 UTC, truy cập ngày 2026-12-24.
- Giấy phép: Open Database License (ODbL) 1.0. Khi dùng lại, ghi câu sau:

  > © những người đóng góp OpenStreetMap (OpenStreetMap contributors), dữ liệu theo giấy phép ODbL

  kèm đường dẫn https://www.openstreetmap.org/copyright.
- Đối chiếu với GeoNames (CC BY 4.0): lệch trung vị 0,88 km, lớn nhất 9,34 km (TP. Hồ Chí Minh). Cả 34 điểm nằm trong ranh giới tỉnh của nó.
- Quyền riêng tư: không chứa dữ liệu cá nhân.

Tạo lại, chạy ở thư mục dự án:

```
python scripts/make_capitals.py
python scripts/prepare_data.py data/raw/Provincial_capitals.geojson data/processed/provinces_points.json
```

Cách chọn điểm, mã SHA-256 và cách tải lại từ OpenStreetMap ghi trong [data/README.md](data/README.md).

**Ranh giới tỉnh làm nền bản đồ**, `src/fibernet_ui/provinces.geojson`:

- Nguồn: tệp `Provinces.geojson` của Free-GIS-Data, tải ngày 2026-12-24, rút gọn bằng `scripts/make_provinces.py`. Có đủ Hoàng Sa và Trường Sa.
- Tệp này chỉ để vẽ, không tham gia tính toán.
- Kho Free-GIS-Data không gắn giấy phép chuẩn. README của kho cho dùng công khai miễn phí và yêu cầu trích dẫn. Khi dùng lại, hãy ghi nguồn:

> Nguyễn Duy Liêm. (2025, 10 tháng 7). *Dữ liệu GIS Việt Nam*. GitHub. https://github.com/nguyenduy1133/Free-GIS-Data

## Nhánh và pull request

1. Tạo nhánh từ `main` mới nhất: `git switch -c feat/ten-viec`.
2. Sửa xong thì chạy `python -m pytest` và `python -m mypy`.
3. Đẩy nhánh lên, mở pull request vào `main`, điền đủ mẫu có sẵn.
4. Chờ CI đạt và ít nhất một thành viên khác duyệt rồi mới gộp. Không đẩy thẳng vào `main`.

CI chạy ba nhóm việc: Python (cài, kiểm thử, độ phủ, mypy, mở ứng dụng; trên Ubuntu và Windows, với Python 3.12 và 3.15), Lean và Docker.

**Người quản trị repo phải bật quy tắc chặn một lần (yêu cầu R9).** Khi chưa bật, GitHub vẫn cho gộp mà không cần ai duyệt. Vào *Settings* → *Branches* → *Add classic branch protection rule*, nhập tên nhánh `main`, rồi chọn:

- *Require a pull request before merging*, *Require approvals*, số người duyệt là 1.
- *Require status checks to pass before merging*, rồi thêm đúng sáu tên dưới đây. Sai một chữ là GitHub chờ mãi, không cho gộp. GitHub chỉ nhận mục đã chạy đạt trong bảy ngày gần nhất, nên hãy để CI chạy một lần trước khi bật.
  - `Python 3.12 (ubuntu-latest)`
  - `Python 3.12 (windows-latest)`
  - `Python 3.15 (ubuntu-latest)`
  - `Python 3.15 (windows-latest)`
  - `Lean`
  - `Docker`
- *Do not allow bypassing the above settings*, để quy tắc áp dụng cho cả quản trị viên.
