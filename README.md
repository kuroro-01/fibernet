# FiberNet

FiberNet thiết kế mạng cáp quang nối 34 tỉnh, thành của Việt Nam. Trang web vẽ mạng lên bản đồ, chiếu lại từng bước tính, so sánh bốn phương án giữa chi phí và độ tin cậy, và cho cắt thử một tuyến cáp để xem những nơi nào mất kết nối.

Đây là bài tập lớn môn Toán rời rạc, đề tài 31. Mạng rẻ nhất là cây khung nhỏ nhất: nối đủ mọi điểm với tổng chiều dài nhỏ nhất. Mạng dự phòng là mạng 2-liên thông cạnh: đứt một tuyến bất kỳ thì vẫn không điểm nào mất kết nối. Lõi thuật toán (Kruskal, Prim, hợp–tìm và cách tính ba phương án còn lại) chỉ dùng thư viện chuẩn của Python, không gọi thư viện đồ thị nào. Phần do công cụ AI viết được khai ở phụ lục C của báo cáo.

![Trang FiberNet: bảng 33 tuyến cáp ở bên trái, bản đồ Việt Nam với mạng cáp ở bên phải](docs/hinh/mang-re-nhat.png)

Dùng thử ngay, không cần cài gì: mở https://fibernet-de-tai-31.netlify.app (xem [Bản chạy online](#bản-chạy-online)).

Chỉ cần dùng, không lập trình: đọc [Hướng dẫn sử dụng](docs/HUONG_DAN_SU_DUNG.md).

Video demo (dưới 5 phút) nộp kèm hồ sơ, tệp `Video_demo_FiberNet.mp4`; tệp video không nằm trong kho này.

Sản phẩm của từng giai đoạn (đề cương, lõi, bản thử nghiệm, bản hoàn thiện) nằm ở đâu: xem [docs/giai-doan/](docs/giai-doan/README.md).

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

Cần có Python 3.12 trở lên và Internet. Xem phiên bản đang có bằng `py --version` (Windows) hoặc `python3 --version` (macOS, Linux); thấp hơn 3.12 thì cài bản mới từ https://www.python.org/downloads/ trước. Máy Windows dùng chip ARM thì cài Python bản x64, đừng cài bản ARM64: pyarrow, thư viện mà Streamlit cần, chưa có bản cho Windows ARM64.

**1. Lấy mã về**

Có bản nén `fibernet.zip` thì giải nén, rồi mở cửa sổ lệnh ở thư mục `fibernet` vừa có. Cách này không cần Git.

Không có bản nén thì tải từ GitHub, cần cài Git trước:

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

Bước này mất khoảng 1 phút, thư mục `.venv` nặng khoảng 540 MB. Giữ nguyên `-e` để mỗi lần sửa mã là có tác dụng ngay, không phải cài lại.

Nếu pip báo không tìm thấy `setup.py` thì Python đang cũ hơn 3.12: xóa thư mục `.venv`, cài bản Python mới rồi làm lại từ bước 2.

Nếu PowerShell không cho chạy `Activate.ps1` (Windows mặc định chặn), gõ `Set-ExecutionPolicy -Scope Process -Force RemoteSigned` rồi bật lại. Lệnh này chỉ có hiệu lực trong cửa sổ đang mở; mở cửa sổ mới thì gõ lại, hoặc khỏi bật mà chạy thẳng `.venv\Scripts\python scripts/run_app.py`.

Trên Windows, nếu bước 3 báo `UnicodeEncodeError` thì đường dẫn tới thư mục `fibernet` có chữ có dấu, còn Python là bản 3.12.0 đến 3.12.3. Chuyển cả thư mục sang chỗ không dấu, ví dụ `C:\fibernet`, hoặc cài bản Python mới hơn; sau đó xóa thư mục `.venv` và làm lại từ bước 2.

## Chạy

```
python scripts/run_app.py
```

Trình duyệt tự mở trang http://127.0.0.1:8501. Muốn tắt, quay lại cửa sổ lệnh và nhấn Ctrl+C. Những lần sau chỉ cần vào thư mục `fibernet`, bật môi trường ảo rồi chạy lệnh này.

- API chạy ở http://127.0.0.1:8000, trang thử API ở http://127.0.0.1:8000/docs (trang thử này cần Internet). Cả API và trang chỉ mở được trên chính máy đang chạy.
- Thêm `--no-browser` nếu không muốn trình duyệt tự mở.
- Cài xong thì trang chạy được khi không có Internet, kể cả bản đồ.
- Nếu lệnh báo cổng 8000 hoặc 8501 đang bận, hãy tắt chương trình đang dùng cổng đó rồi chạy lại.

### Chạy bằng Docker

Không cần Python, chỉ cần Docker:

```
docker compose up --build
```

Mở http://127.0.0.1:8501. Nhấn Ctrl+C để dừng, chạy `docker compose down` để dọn hai container.

### Bản chạy online

Địa chỉ công khai: https://fibernet-de-tai-31.netlify.app

Bản này không có máy chủ. Trình duyệt tải Python cùng mã của kho rồi chạy cả giao diện lẫn phần tính ngay trên máy người xem, bằng stlite (Streamlit chạy trên Pyodide). Giao diện không gọi API qua HTTP mà gọi thẳng các hàm của API qua `src/fibernet_api/local.py`; `tests/test_local.py` kiểm hai đường trả cùng câu trả lời.

- Cần Internet. Lần mở đầu tải khoảng 34 MB (Python và các thư viện); trên máy thử mất khoảng 11 giây, mạng chậm thì lâu hơn.
- Tệp CSV bạn tải lên được đọc ngay trong trình duyệt, không gửi đi đâu.
- Trang chạy mã của đúng một commit: xem mã nguồn trang, dòng `const source` ghi mã commit đó.
- Khác bản cài trên máy: Python là bản 3.14 của Pyodide; pydantic và pandas là bản Pyodide đóng gói sẵn (2.12.5 và 3.0.2, trong khi bản cài ghim 2.14.4 và 3.1.2), các thư viện khác kê trong `pyproject.toml` đúng bản ghim; không có trang thử API `/docs`; và không có giới hạn chờ 3 phút, tệp nặng thì trang cứ tính tiếp.
- Mỗi lần mở, trình duyệt tải trang và nhãn từ Netlify, tải stlite, Pyodide và mã của kho từ cdn.jsdelivr.net, các gói Python từ pypi.org và files.pythonhosted.org; những máy chủ đó thấy địa chỉ IP của người xem. "Đúng một commit" là nói mã của kho; các gói mà thư viện ghim kéo theo (ví dụ branca của folium) lấy bản mới nhất còn hợp lệ.
- Tạo lại trang: `python scripts/make_online_page.py <mã commit đủ 40 ký tự> index.html` (lấy mã bằng `git rev-parse HEAD`; chạy ở đúng commit đó, và commit phải đã có trên GitHub), rồi đặt `index.html` lên một nơi phát tệp tĩnh. Bản đang chạy đặt ở Netlify, gói miễn phí, nên góc dưới bên phải trang có nhãn "Powered by Netlify" do Netlify tự chèn. Tệp `index.html` đang phát cũng được lưu ở nhánh `gh-pages` của kho này.
- Muốn chạy kiểu này trên máy, không mở API: đặt biến môi trường `FIBERNET_API_URL=inprocess` rồi chạy `python -m streamlit run src/fibernet_ui/app.py`.

> **Đã thử đến đâu.** Các lệnh cài đặt, chạy và kiểm thử cho macOS đã chạy ngày 24/12/2026 trên macOS 26.7.3. Phần Docker đã dựng và chạy được ngày 25/12/2026 trong một máy ảo Ubuntu 26.04, cùng lúc với hai nhóm việc Python và Lean của CI. Trên Windows, các bước cài, kiểm thử, kiểm tra kiểu và mở ứng dụng chạy trong CI của kho, trên máy Windows của GitHub, từ ngày 25/12/2026 (Windows Server 2025, Python 3.12.10 và 3.15.3); trước đó chúng mới chạy bằng Python bản Windows qua Wine trên máy Mac (462 bài đạt, 2 bài bỏ qua, trước khi thêm bản cài thứ hai vào lõi). Các lệnh dành riêng cho Windows ở mục cài đặt (tạo và bật môi trường ảo trong PowerShell) **chưa có ai chạy trên một máy Windows thật**. Kết quả từng lượt CI xem ở thẻ Actions của kho. Bản chạy online đã được mở ngày 27/12/2026 bằng Chromium không có bộ đệm: năm mục ra đúng số của bản cài, và tải tệp CSV lên chạy được; chưa thử trên Firefox, Safari hay điện thoại.

## Kiểm thử

```
python -m pytest                   # chạy toàn bộ bài kiểm thử
python -m pytest --cov             # thêm độ phủ của lõi; dưới 85% là báo lỗi
python -m mypy                     # kiểm tra kiểu tĩnh
python scripts/benchmark_mst.py    # đo Kruskal và Prim, ghi kết quả vào outputs/step4/
```

Kết quả ngày 27/12/2026: 668 bài đạt, 2 bài bỏ qua, độ phủ nhánh của lõi 96,6 % (338/350 nhánh), mypy không báo lỗi. Dòng `TOTAL` mà lệnh `--cov` in ra ghi 98 %: số đó gộp cả dòng lệnh lẫn nhánh (854/866 dòng và 338/350 nhánh), còn 96,6 % chỉ tính nhánh. Riêng năm mô-đun mà ứng dụng dùng được phủ 100 % (220/220 nhánh). Hai bài bỏ qua là bài vẽ biểu đồ, cần matplotlib; cài thêm `.[exp]` như dưới đây thì chúng chạy và đạt (670 bài đạt, như nhau trên Python 3.12 và 3.15).

Chạy lại toàn bộ thực nghiệm trong báo cáo:

```
python -m pip install -e ".[dev,exp]"
python scripts/experiments.py         # khoảng 18 phút trên máy 12 lõi, ghi bảng số vào outputs/experiments/
python scripts/plot_experiments.py    # vẽ bốn biểu đồ từ các bảng đó, ghi vào cùng thư mục
```

- Chỉ muốn thử xem lệnh có chạy không: `python scripts/experiments.py --quick`, chưa tới một phút. Bản này lấy ít mẫu hơn nên vài con số khác báo cáo, và nó ghi đè kết quả cũ trong `outputs/experiments/` (bảng cũ của phần bị bỏ qua thì bị xóa).
- Kiểm thử đột biến (sửa sai một chỗ trong lõi rồi xem bài kiểm thử có phát hiện không) là phần E8 của lệnh `experiments.py`, không có lệnh riêng. Phần này cần mutmut và hệ điều hành có `fork`, nên trên Windows nó tự bỏ qua. `--quick` cũng bỏ qua phần này.

Lần chạy dùng trong báo cáo được giữ ở [`docs/thuc-nghiem/`](docs/thuc-nghiem/): `ket-qua.json` là kết quả đầy đủ, 21 tệp CSV là các bảng, bốn tệp PNG là biểu đồ. Máy chạy là Apple M4 Pro (12 lõi, RAM 24 GiB), macOS 26.7.3, Python 3.15.2. Ngày giờ và bản mã của lần chạy nằm ở phần `meta` đầu tệp `ket-qua.json`, hai trường `date` và `commit`.

Muốn đối chiếu, so `ket-qua.json` bạn vừa tạo với tệp này. Phần `results` phải giống hệt khi dùng cùng phiên bản thư viện ghi ở phần `meta`, trừ `max_distance_formula_difference_km` ở E1: đó là sai số làm tròn, cỡ 10⁻¹² km, mỗi hệ điều hành cho một số. Phần `timing` là thời gian đo nên đổi theo máy.

## Chứng minh bằng Lean

- `lean/UnionFind.lean`: chứng minh hợp–tìm đúng. Đây là bản viết lại bằng Lean, bám theo `src/fibernet/dsu.py`; nó không chứng minh trực tiếp mã Python.
- `lean/FibernetMst.lean`: chỉ khai báo kiểu dữ liệu và kiểm hai ví dụ ba điểm. Tệp này không chứng minh tính chất nào của Kruskal hay Prim.

Việc `Lean` của CI gồm ba lệnh dưới đây, dùng Lean 4.37.1. Muốn tự chạy, cài đúng bản đó rồi gõ:

```
lean -DwarningAsError=true lean/UnionFind.lean
lean -DwarningAsError=true lean/FibernetMst.lean
python scripts/check_lean.py
```

Lệnh đầu in ra sáu định lý chính và các tiên đề chúng dùng: `propext`, `Classical.choice`, `Quot.sound`, là các tiên đề chuẩn của Lean.

`python scripts/check_lean.py` biên dịch `UnionFind.lean`, rồi thử sáu bản cố ý viết sai; cả sáu phải bị Lean từ chối. Nếu `lean` không nằm trong PATH, ghi thêm đường dẫn tới nó ở cuối lệnh.

## Cấu trúc thư mục

```
src/fibernet/        Lõi: khoảng cách, hợp–tìm, Kruskal, Prim, thiệt hại khi đứt tuyến,
                     mạng dự phòng, thêm r tuyến, giới hạn cổng. Chỉ dùng thư viện chuẩn của Python.
                     Bốn tệp failure_analysis.py, backup_network.py, resilience_greedy.py và
                     degree_limited.py là bản cài thứ hai của bốn phần sau cùng: có bài kiểm thử
                     riêng, ứng dụng không gọi tới. Trên 34 điểm, hai bản cho cùng kết quả ở phần
                     cắt cáp (F4) và giới hạn cổng. Ở F3 bản thứ hai ra mạng dài hơn (4689,66 km so
                     với 4216,91 km). Ở F5 hai bản hạ thiệt hại xuống cùng mức, nhưng bản thứ hai
                     tốn cáp hơn: với trung tâm Hà Nội là 1480,09 so với 1263,61 km khi r = 1, và
                     1694,18 so với 1391,07 km khi r = 2. Vì vậy báo cáo và ứng dụng chỉ dùng số của
                     resilience.py và ports.py
src/fibernet_api/    Dịch vụ FastAPI: kiểm tra dữ liệu vào rồi gọi lõi. local.py trả lời cùng các yêu cầu
                     ngay trong tiến trình, cho bản chạy online
src/fibernet_ui/     Trang Streamlit và bản đồ: chỉ nói chuyện với API, qua HTTP hoặc qua local.py
data/raw/            Bảng nơi đặt trung tâm, các phần tử tải từ OpenStreetMap,
                     34 điểm GeoNames để đối chiếu
data/processed/      Tọa độ 34 điểm dùng để tính
data/README.md       Nguồn và cách tạo lại dữ liệu
scripts/             Mở ứng dụng, chuẩn bị dữ liệu, đo thời gian; chạy thực nghiệm (experiments.py),
                     vẽ biểu đồ (plot_experiments.py), thử các bản Lean viết sai (check_lean.py),
                     in hai bản cài cạnh nhau (compare_implementations.py),
                     tạo trang của bản chạy online (make_online_page.py)
tests/               Kiểm thử của cả ba lớp
lean/                Chứng minh hợp–tìm bằng Lean 4
docs/                Hướng dẫn sử dụng, ảnh, tệp CSV mẫu, kết quả thực nghiệm (thuc-nghiem/),
                     sản phẩm của từng giai đoạn (giai-doan/)
.github/             CI và mẫu pull request
```

## Dữ liệu

**Tọa độ 34 điểm**, `data/processed/provinces_points.json`. Mỗi tỉnh, thành (đơn vị từ 1/7/2025) được đại diện bằng trụ sở cấp tỉnh tại nơi đặt trung tâm hành chính.

- Nguồn: OpenStreetMap, qua Overpass API (https://overpass-api.de/api/interpreter), trạng thái 24/12/2026 lúc 06:00 UTC, truy cập ngày 2026-12-24.
- Nơi đặt trung tâm hành chính: theo phụ lục Nghị quyết 60-NQ/TW và Quyết định 759/QĐ-TTg (đường dẫn ở [data/README.md](data/README.md)), truy cập ngày 2026-12-24.
- Giấy phép: Open Database License (ODbL) 1.0. Khi dùng lại, ghi câu sau:

  > © những người đóng góp OpenStreetMap (OpenStreetMap contributors), dữ liệu theo giấy phép ODbL

  kèm đường dẫn https://www.openstreetmap.org/copyright.
- Đối chiếu với GeoNames (CC BY 4.0): lệch trung vị 0,88 km, lớn nhất 9,34 km (TP. Hồ Chí Minh). Tính lại bằng `python -m pytest tests/test_capitals.py -k geonames -s`. Cả 34 điểm nằm trong ranh giới tỉnh của nó.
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

**Thư viện vẽ bản đồ Leaflet 1.9.4**, `src/fibernet_ui/leaflet.js` và `leaflet.css`:

- Nguồn: https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/, tải ngày 24/12/2026, giữ nguyên bản gốc.
- Giấy phép: BSD 2 điều khoản. Toàn văn và mã SHA-256 ở [src/fibernet_ui/LICENSE-leaflet.txt](src/fibernet_ui/LICENSE-leaflet.txt).

## Nhánh và pull request

1. Tạo nhánh từ `main` mới nhất: `git switch -c feat/ten-viec`.
2. Sửa xong thì chạy `python -m pytest` và `python -m mypy`.
3. Đẩy nhánh lên, mở pull request vào `main`, điền đủ mẫu có sẵn.
4. Chờ CI đạt và ít nhất một thành viên khác duyệt rồi mới gộp. Không đẩy thẳng vào `main`.
5. Nếu đã sửa `src/`, `data/processed/`, `.streamlit/` hoặc danh sách thư viện thì sau khi gộp, tạo lại trang của [bản chạy online](#bản-chạy-online) và đặt lên chỗ cũ. Không làm thì trang công khai vẫn chạy mã cũ.

CI gồm ba nhóm việc: Python (cài, kiểm thử, độ phủ, mypy, mở ứng dụng; trên Ubuntu và Windows, với Python 3.12 và 3.15), Lean và Docker.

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
