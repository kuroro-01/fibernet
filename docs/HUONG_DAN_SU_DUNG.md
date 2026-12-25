# Hướng dẫn sử dụng FiberNet

Dành cho người dùng trang FiberNet, không cần biết lập trình. Trang giúp bạn làm bốn việc:

1. [Xem mạng cáp rẻ nhất](#1-xem-mạng-cáp-rẻ-nhất) nối 34 tỉnh, thành.
2. [Xem từng bước](#2-xem-từng-bước) máy tìm ra mạng đó.
3. [Cắt thử một tuyến cáp](#3-cắt-thử-một-tuyến-cáp) để biết nơi nào mất kết nối.
4. [Dùng dữ liệu của bạn](#4-dùng-dữ-liệu-của-bạn) thay cho 34 tỉnh, thành.

Trang báo lỗi thì xem [Lỗi thường gặp và cách sửa](#lỗi-thường-gặp-và-cách-sửa).

## Mở FiberNet

Máy phải được cài một lần trước, theo mục [Cài đặt](../README.md#cài-đặt-làm-một-lần) trong README. Nếu chưa quen dùng dòng lệnh, hãy nhờ một bạn trong nhóm làm giúp phần đó.

Mỗi lần dùng:

1. Mở cửa sổ lệnh ở thư mục `fibernet`.
   - Windows: mở thư mục `fibernet`, gõ `powershell` vào ô địa chỉ ở phía trên rồi nhấn Enter.
   - macOS: mở ứng dụng Terminal, gõ `cd` và một dấu cách, kéo thư mục `fibernet` thả vào cửa sổ rồi nhấn Enter.
2. Bật môi trường ảo, tức là nơi chứa các thư viện của FiberNet. Bật được thì đầu dòng lệnh có chữ `(.venv)`.
   - Windows: `.venv\Scripts\Activate.ps1`
   - macOS: `source .venv/bin/activate`
3. Gõ `python scripts/run_app.py` rồi nhấn Enter.
4. Chờ dòng "FiberNet đã sẵn sàng". Trình duyệt tự mở trang http://127.0.0.1:8501.

Giữ cửa sổ lệnh mở trong lúc dùng, vì đóng nó là tắt FiberNet. Dùng xong thì nhấn Ctrl+C trong cửa sổ đó.

> Các bước dành riêng cho Windows chưa được chạy thử, vì máy viết hướng dẫn này là máy Mac (24/12/2026).

## 1. Xem mạng cáp rẻ nhất

![Mục Mạng rẻ nhất: bảng 33 tuyến cáp ở giữa, bản đồ Việt Nam với mạng cáp ở bên phải](hinh/mang-re-nhat.png)

Mục **Mạng rẻ nhất** hiện ra ngay khi mở trang.

- Dòng chữ lớn là kết quả: 33 tuyến cáp, tổng chiều dài 2894,95 km, nối đủ 34 tỉnh, thành.
- Bảng ghi từng tuyến và chiều dài của nó.
- Bản đồ vẽ các tuyến trong bảng. Rê chuột vào một điểm để xem tên, vào một tuyến để xem chiều dài. Bấm **+** và **−** để phóng to, thu nhỏ.

Muốn thử phương án khác, hãy đổi các ô ở thanh bên trái. Kết quả được tính lại ngay. Không thấy thanh bên trái thì bấm dấu **»** ở góc trên.

| Ô | Dùng để làm gì | Thử xem |
|---|---|---|
| **Hệ số địa hình k** | Chiều dài mỗi tuyến là đường chim bay nhân với k. Cáp càng phải đi vòng thì k càng lớn. | Bấm **+** ba lần để k = 1,30. Tổng thành 3763,43 km, các tuyến vẫn như cũ. |
| **Tuyến bị cấm** | Không cho kéo cáp thẳng giữa hai nơi. Gõ tên hai nơi rồi chọn. | Cấm Hải Phòng – Hưng Yên. Tổng tăng lên 2935,95 km. |
| **Thuật toán** | Chọn cách tìm: Kruskal hoặc Prim. | Chọn Prim. Tổng vẫn là 2894,95 km. |

## 2. Xem từng bước

![Mục Từng bước ở bước 21 trên 70: tuyến Đồng Tháp – Cần Thơ bị bỏ, đánh dấu chéo đỏ trên bản đồ](hinh/tung-buoc.png)

1. Chọn mục **Từng bước**.
2. Kéo thanh **Bước**. Muốn đi từng bước một, bấm vào nút trượt rồi dùng phím mũi tên trái, phải.
3. Đọc câu giải thích bên dưới. Ví dụ ở bước 21: "Bỏ tuyến Đồng Tháp – Cần Thơ (85,11 km), vì hai đầu đã nối với nhau qua các tuyến đã chọn."

| Trên bản đồ | Nghĩa là |
|---|---|
| Nét xanh | Tuyến đã chọn |
| Nét cam đậm | Tuyến đang xét, được chọn |
| Nét đỏ đứt, có dấu chéo | Tuyến đang xét, bị bỏ |
| Chấm đen | Điểm đã vào mạng |
| Vòng tròn rỗng | Điểm chưa vào mạng |

Hai thuật toán đi theo hai cách khác nhau:

- **Kruskal** xét các tuyến từ rẻ đến đắt. Tuyến nào nối hai phần còn rời nhau thì chọn, tuyến nào có hai đầu đã nối với nhau thì bỏ. Với 34 tỉnh, thành, cách này đi 70 bước.
- **Prim** bắt đầu từ một điểm rồi nối dần ra xung quanh. Khi chọn Prim, thanh bên trái có thêm ô **Điểm xuất phát**. Bắt đầu từ Hà Nội thì đi 62 bước.

## 3. Cắt thử một tuyến cáp

![Mục Cắt cáp khi đứt tuyến Hà Tĩnh – Quảng Trị: các tỉnh từ Quảng Trị trở vào là ô vuông đỏ](hinh/cat-cap.png)

1. Chọn mục **Cắt cáp**.
2. Chọn **Trung tâm**, tức là nơi mọi điểm khác cần nối tới.
3. Chọn **Tuyến bị đứt**.

Trang cho biết bao nhiêu nơi mất kết nối và kể tên từng nơi. Trong ảnh trên, đứt tuyến Hà Tĩnh – Quảng Trị thì 16/34 tỉnh, thành mất kết nối với Hà Nội.

Khi mới mở mục này, trang chọn sẵn tuyến gây thiệt hại lớn nhất. Với trung tâm Hà Nội, đó là tuyến Hà Nội – Hưng Yên: 32/34 tỉnh, thành mất kết nối.

| Trên bản đồ | Nghĩa là |
|---|---|
| Ngôi sao | Trung tâm |
| Chấm đen | Còn kết nối với trung tâm |
| Ô vuông đỏ, rỗng | Mất kết nối |
| Nét đỏ đứt, có dấu chéo | Tuyến bị đứt |
| Nét xám mảnh | Tuyến không hỏng, nhưng nằm trong phần đã bị tách ra |

Vì sao đứt một tuyến mà nhiều nơi mất kết nối? Mạng rẻ nhất không có đường vòng. Mỗi tuyến là đường duy nhất giữa hai phần của mạng, nên tuyến nào đứt cũng tách mạng làm đôi.

## 4. Dùng dữ liệu của bạn

### Bước 1. Chuẩn bị tệp điểm

Tệp điểm là tệp CSV: mỗi dòng là một điểm, các ô cách nhau bằng dấu phẩy. Cách nhanh nhất là chép tệp có sẵn [`docs/vi-du/diem.csv`](vi-du/diem.csv) ra chỗ khác, mở bằng Notepad (Windows) hoặc TextEdit (macOS) rồi sửa. Nội dung của nó, chép dùng được ngay:

```csv
code,name,lat,lon
HN,Hà Nội,21.03,105.85
HP,Hải Phòng,20.86,106.68
HUE,Huế,16.46,107.59
DN,Đà Nẵng,16.05,108.21
```

Giữ nguyên dòng đầu. Mỗi dòng sau có bốn ô:

| Ô | Là gì | Lưu ý |
|---|---|---|
| `code` | Mã của điểm | Mỗi điểm một mã, tối đa 20 ký tự |
| `name` | Tên hiện trên bản đồ | Tối đa 80 ký tự. Tên có dấu phẩy thì đặt trong ngoặc kép: `"Trạm 1, Huế"` |
| `lat` | Vĩ độ | Viết số thập phân bằng dấu chấm. Đất liền Việt Nam nằm trong khoảng 8 đến 24 |
| `lon` | Kinh độ | Viết số thập phân bằng dấu chấm. Đất liền Việt Nam nằm trong khoảng 102 đến 110 |

Tệp cần từ 2 đến 200 điểm, không có hai điểm trùng tọa độ.

Lấy tọa độ ở đâu: mở Google Maps trên máy tính, bấm chuột phải vào nơi cần lấy. Dòng đầu tiên hiện ra là vĩ độ rồi đến kinh độ; bấm vào dòng đó để chép.

### Bước 2. Tải tệp lên

1. Ở thanh bên trái, dưới chữ **Nguồn điểm**, chọn **Tệp CSV của tôi**.
2. Ở ô **Tệp điểm**, bấm **Upload** rồi chọn tệp của bạn.

Với tệp ví dụ ở trên, trang hiện: **3 tuyến cáp, tổng chiều dài 667,16 km, nối đủ 4 điểm**. Từ lúc này, cả bốn mục của trang đều dùng dữ liệu của bạn.

Tệp chỉ được đọc trên máy đang chạy FiberNet và không được lưu lại.

### Bước 3. Thêm bảng chi phí (không bắt buộc)

Không có bảng này, FiberNet tự tính chiều dài từ tọa độ. Nếu bạn đã biết chi phí giữa từng cặp điểm, hãy ghi vào một tệp thứ hai, gọi là ma trận chi phí. Ví dụ dưới đây dùng cho bốn điểm ở trên, có sẵn ở [`docs/vi-du/ma-tran.csv`](vi-du/ma-tran.csv). Các con số chỉ để minh họa.

```csv
0,12.5,90,70
12.5,0,85,95
90,85,0,10
70,95,10,0
```

Dòng và cột đều xếp theo thứ tự các điểm trong tệp điểm. Bảng trên đọc như sau:

| | Hà Nội | Hải Phòng | Huế | Đà Nẵng |
|---|---|---|---|---|
| **Hà Nội** | 0 | 12.5 | 90 | 70 |
| **Hải Phòng** | 12.5 | 0 | 85 | 95 |
| **Huế** | 90 | 85 | 0 | 10 |
| **Đà Nẵng** | 70 | 95 | 10 | 0 |

- Trong tệp không ghi tên điểm, chỉ ghi số.
- Số dòng và số cột đều bằng số điểm.
- Chi phí từ một điểm đến chính nó là 0. Không có số âm.
- Chi phí từ A đến B bằng chi phí từ B đến A.

Mở phần **Ma trận chi phí riêng** ở thanh bên trái, bấm **Upload** rồi chọn tệp. Trang hiện: **3 tuyến cáp, tổng chi phí 92,50, nối đủ 4 điểm**. Khi có ma trận, hệ số k không áp dụng.

![Trang sau khi tải cả tệp điểm và tệp ma trận: tổng chi phí 92,50](hinh/du-lieu-rieng.png)

### Khi đổi qua lại giữa các nguồn điểm

- Mục đang mở, hệ số k, thuật toán, điểm xuất phát và tệp ma trận được giữ nguyên, kể cả khi bạn vừa tải nhầm một tệp sai.
- Ô **Tuyến bị cấm** đi theo từng danh sách điểm: sang danh sách khác thì ô trống lại, quay về thì các tuyến đã cấm hiện lại.
- Quay về 34 tỉnh, thành thì phải bỏ tệp ma trận: mở phần **Ma trận chi phí riêng**, bấm dấu **×** cạnh tên tệp. Để quên thì trang báo ma trận "phải có đúng 34 phần tử".
- Nếu hai tuyến đọc giống hệt nhau, trang ghi thêm số thứ tự của hai điểm, ví dụ "(điểm 1 và 2)".

### Làm tệp bằng Excel

Nhập bảng như bình thường, rồi chọn **Save As** và loại tệp **CSV UTF-8 (Comma delimited)**. Nếu Excel trên máy bạn viết `21,03` chứ không phải `21.03`, tệp lưu ra sẽ dùng dấu chấm phẩy và trang sẽ báo lỗi. Cách sửa ở ngay bảng dưới.

## Lỗi thường gặp và cách sửa

Khi dữ liệu sai, trang không đưa ra kết quả mà liệt kê các lỗi, kèm số dòng và tên cột. Dòng đếm từ 1, tính cả dòng tên cột. Sửa tệp và lưu lại, rồi bấm dấu **+** dưới tên tệp cũ để chọn lại tệp vừa sửa.

Ví dụ, tệp này có ba lỗi:

```csv
code,name,lat,lon
HN,Hà Nội,21.03,105.85
HP,Hải Phòng,106.68,20.86
HUE,Huế,16.46,107.59
HN,Đà Nẵng,16.05,
```

![Trang báo ba lỗi, mỗi lỗi có tên tệp, số dòng và tên cột](hinh/bao-loi.png)

- Dòng 3, cột `lat`: vĩ độ và kinh độ bị đảo. Sửa thành `HP,Hải Phòng,20.86,106.68`.
- Dòng 5, cột `lon`: thiếu kinh độ. Ghi thêm `108.21` vào cuối dòng.
- Dòng 5, cột `code`: mã `HN` đã dùng ở dòng 2. Đổi thành `DN`.

### Lỗi khi mở trang

| Bạn thấy | Vì sao | Cách sửa |
|---|---|---|
| Cửa sổ lệnh báo "Cổng 8000 (API) đang bận" | FiberNet đang chạy ở một cửa sổ khác | Dùng luôn trang đang mở, hoặc nhấn Ctrl+C ở cửa sổ kia rồi chạy lại |
| Cửa sổ lệnh báo "command not found: python" hoặc "No module named uvicorn" | Chưa bật môi trường ảo, hoặc chưa cài FiberNet | Làm lại bước 2 ở mục [Mở FiberNet](#mở-fibernet). Vẫn báo thì cài lại theo README |
| Trang báo "Connection error" | Cửa sổ lệnh đã đóng hoặc FiberNet đã tắt | Chạy lại `python scripts/run_app.py` rồi tải lại trang |
| Trang báo "Không kết nối được với phần tính toán" | Trang đang chạy nhưng phần tính toán thì không | Nhấn Ctrl+C trong cửa sổ lệnh, chạy lại `python scripts/run_app.py` rồi tải lại trang |
| Bản đồ trống, bảng vẫn có số | Máy không có Internet nên không tải được thư viện vẽ bản đồ | Nối Internet rồi tải lại trang. Các con số trong bảng vẫn đúng |

### Lỗi ở tệp điểm

| Trang báo | Cách sửa |
|---|---|
| Thiếu cột … | Viết dòng đầu đúng là `code,name,lat,lon` |
| Các ô đang cách nhau bằng dấu chấm phẩy | Mở tệp bằng Notepad hoặc TextEdit. Thay mọi dấu phẩy bằng dấu chấm trước, rồi thay mọi dấu chấm phẩy bằng dấu phẩy |
| Có 6 ô, nhiều hơn 4 cột ở dòng đầu | Số thập phân đang viết bằng dấu phẩy: đổi `21,03` thành `21.03`. Nếu dấu phẩy nằm trong tên thì đặt cả tên trong ngoặc kép |
| Tệp không ở mã UTF-8 | Trong Excel, lưu lại tệp với loại CSV UTF-8 |
| Vĩ độ phải nằm trong [-90, 90] | Vĩ độ và kinh độ đang bị đảo. Ghi vĩ độ trước, kinh độ sau |
| Vĩ độ (hoặc kinh độ) bị thiếu hoặc không phải là số | Điền số vào ô đó, không kèm chữ hay dấu độ |
| Mã điểm trùng với dòng … | Đặt cho mỗi điểm một mã riêng |
| Tọa độ trùng với dòng … | Hai điểm đang ở cùng một chỗ. Sửa tọa độ hoặc bỏ bớt một điểm |
| Số điểm phải nằm trong [2, 200] | Thêm hoặc bớt điểm cho đủ từ 2 đến 200 |

### Lỗi ở ma trận chi phí và tuyến bị cấm

| Trang báo | Cách sửa |
|---|---|
| Ma trận phải đối xứng | Chi phí từ A đến B phải bằng chi phí từ B đến A. Trang ghi rõ hai ô đang khác nhau |
| Danh sách hàng của ma trận phải có đúng 4 phần tử, nhận 3 | Số dòng phải bằng số điểm. Thêm dòng còn thiếu, hoặc bỏ dòng thừa |
| Hàng của ma trận phải có đúng 4 phần tử, nhận 3 | Dòng đó thiếu hoặc thừa ô. Mỗi dòng có số ô bằng số điểm |
| Đường chéo của ma trận phải bằng 0 | Chi phí từ một điểm đến chính nó phải là 0 |
| Các tuyến cấm làm mạng mất liên thông | Bạn đã cấm mọi đường tới điểm được nêu tên. Bỏ bớt tuyến bị cấm của điểm đó |

## Hiểu đúng kết quả

- "Rẻ nhất" nghĩa là tổng chiều dài nhỏ nhất, hoặc tổng chi phí nhỏ nhất khi bạn tải ma trận lên.
- Chiều dài là đường chim bay nhân với k, không phải chiều dài cáp thật.
- Mỗi tỉnh, thành được đại diện bằng tâm hình học phần đất liền, không phải trung tâm hành chính. Tâm của Tây Ninh và TP. Hồ Chí Minh còn rơi ra ngoài ranh giới tỉnh, khoảng 2 km và 0,5 km, vì hai nơi này có hình lõm.
- Mạng rẻ nhất không có đường dự phòng. FiberNet chưa có phần thêm tuyến dự phòng.
