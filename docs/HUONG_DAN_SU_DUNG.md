# Hướng dẫn sử dụng FiberNet

Dành cho người dùng trang FiberNet, không cần biết lập trình. Trang giúp bạn làm năm việc:

1. [Xem mạng cáp rẻ nhất](#1-xem-mạng-cáp-rẻ-nhất) nối 34 tỉnh, thành.
2. [Xem từng bước](#2-xem-từng-bước) máy tìm ra mạng đó.
3. [So sánh các phương án](#3-so-sánh-các-phương-án) có đường dự phòng.
4. [Cắt thử một tuyến cáp](#4-cắt-thử-một-tuyến-cáp) để biết nơi nào mất kết nối.
5. [Dùng dữ liệu của bạn](#5-dùng-dữ-liệu-của-bạn) thay cho 34 tỉnh, thành.

Trang báo lỗi thì xem [Lỗi thường gặp và cách sửa](#lỗi-thường-gặp-và-cách-sửa).

## Mở FiberNet

Cách nhanh nhất: mở https://fibernet-de-tai-31.netlify.app bằng trình duyệt, không cần cài gì. Nhãn "Powered by Netlify" ở góc dưới bên phải trang là của dịch vụ lưu trữ, không phải của FiberNet. Lần đầu trang tải khoảng 34 MB nên phải chờ một lúc (khoảng 11 giây trên máy thử, mạng chậm thì lâu hơn); cần có Internet. Trang đã được thử bằng Chromium (nhân của Chrome và Edge) trên máy tính; Firefox, Safari và điện thoại thì chưa thử. Trang đó chạy cùng mã với bản cài trên máy nên các bước từ mục 1 đến mục 5 làm y như nhau, và tệp bạn tải lên không rời khỏi máy bạn.

Muốn chạy trên máy mình, kể cả khi không có Internet, thì làm như sau. Máy phải được cài một lần trước, theo mục [Cài đặt](../README.md#cài-đặt-làm-một-lần) trong README. Nếu chưa quen dùng dòng lệnh, hãy nhờ một bạn trong nhóm làm giúp phần đó.

Mỗi lần dùng:

1. Mở cửa sổ lệnh ở thư mục `fibernet`.
   - Windows: mở thư mục `fibernet`, gõ `powershell` vào ô địa chỉ ở phía trên rồi nhấn Enter.
   - macOS: mở ứng dụng Terminal, gõ `cd` và một dấu cách, kéo thư mục `fibernet` thả vào cửa sổ rồi nhấn Enter.
2. Bật môi trường ảo, tức là nơi chứa các thư viện của FiberNet. Bật được thì đầu dòng lệnh có chữ `(.venv)`.
   - Windows: `.venv\Scripts\Activate.ps1`
   - macOS: `source .venv/bin/activate`
3. Gõ `python scripts/run_app.py` rồi nhấn Enter.
4. Chờ dòng "FiberNet đã sẵn sàng". Trình duyệt tự mở trang http://127.0.0.1:8501. Máy không cần có Internet.

Giữ cửa sổ lệnh mở trong lúc dùng, vì đóng nó là tắt FiberNet. Dùng xong thì nhấn Ctrl+C trong cửa sổ đó.

Tải lại trang hoặc bấm nút lùi của trình duyệt thì trang trở về như lúc mới mở: các lựa chọn và tệp đã tải lên đều mất.

Vài chữ có sẵn trên trang là tiếng Anh: "Upload" là tải tệp lên, "No results" là không tìm thấy, "Press Enter to apply" là nhấn Enter để nhận số vừa gõ.

> Các bước dành riêng cho Windows (tạo và bật môi trường ảo trong PowerShell) chưa có ai làm trên một máy Windows thật, vì máy viết hướng dẫn này là máy Mac. Phần cài đặt, kiểm thử và mở ứng dụng thì từ ngày 25/12/2026 chạy tự động trên máy Windows của GitHub mỗi khi mã đổi; trước đó mới chạy thử bằng Python bản Windows qua Wine.

## 1. Xem mạng cáp rẻ nhất

![Mục Mạng rẻ nhất: bảng 33 tuyến cáp ở giữa, bản đồ Việt Nam với mạng cáp ở bên phải](hinh/mang-re-nhat.png)

Mục **Mạng rẻ nhất** hiện ra ngay khi mở trang.

- Dòng chữ lớn là kết quả: 33 tuyến cáp, tổng chiều dài 2718,86 km, nối đủ 34 tỉnh, thành.
- Bảng ghi từng tuyến và chiều dài của nó.
- Bản đồ vẽ các tuyến trong bảng. Rê chuột vào một điểm để xem tên, vào một tuyến để xem chiều dài. Bấm **+** và **−** để phóng to, thu nhỏ.

Muốn thử cách tính khác, hãy đổi các ô ở thanh bên trái. Kết quả được tính lại ngay. Không thấy thanh bên trái thì bấm dấu **»** ở góc trên.

| Ô | Dùng để làm gì | Thử xem |
|---|---|---|
| **Hệ số địa hình k (1 đến 10)** | Chiều dài mỗi tuyến là đường chim bay nhân với k. Cáp càng phải đi vòng thì k càng lớn. | Bấm **+** ba lần để k = 1,30. Tổng thành 3534,52 km, các tuyến vẫn như cũ. |
| **Tuyến bị cấm** | Không cho kéo cáp thẳng giữa hai nơi. Gõ một tên có dấu tiếng Việt rồi chọn tuyến trong danh sách. | Gõ `Hà Nội Hưng Yên` rồi chọn Hà Nội – Hưng Yên. Tổng tăng lên 2742,02 km. |
| **Thuật toán** | Chọn cách tìm: Kruskal hoặc Prim. | Chọn Prim. Tổng vẫn là 2718,86 km. |

Thử xong thì bỏ tuyến bị cấm và đưa k về 1,00 để có lại các số trong hướng dẫn này.

## 2. Xem từng bước

![Mục Từng bước ở bước 26 trên 123: tuyến Đồng Tháp – Cần Thơ bị bỏ, có dấu chéo đỏ và vòng tròn đỏ quanh hai đầu trên bản đồ](hinh/tung-buoc.png)

1. Chọn mục **Từng bước**.
2. Kéo thanh **Bước**. Muốn đi từng bước một, bấm vào nút trượt rồi dùng phím mũi tên trái, phải.
3. Đọc câu giải thích bên dưới. Ví dụ ở bước 26: "Bỏ tuyến Đồng Tháp – Cần Thơ (72,05 km), vì hai đầu đã nối với nhau qua các tuyến đã chọn."

| Trên bản đồ | Nghĩa là |
|---|---|
| Nét xanh | Tuyến đã chọn |
| Nét cam đậm | Tuyến đang xét, được chọn |
| Nét đỏ đứt, có dấu chéo | Tuyến đang xét, bị bỏ |
| Vòng tròn cam hoặc đỏ quanh một điểm | Một đầu của tuyến đang xét: cam là được chọn, đỏ là bị bỏ |
| Chấm đen | Điểm đã vào mạng |
| Vòng tròn rỗng | Điểm chưa vào mạng |

Hai thuật toán đi theo hai cách khác nhau:

- **Kruskal** xét các tuyến từ rẻ đến đắt. Tuyến nào nối hai phần còn rời nhau thì chọn, tuyến nào có hai đầu đã nối với nhau thì bỏ. Với 34 tỉnh, thành, cách này đi 123 bước.
- **Prim** bắt đầu từ một điểm rồi nối dần ra xung quanh. Khi chọn Prim, thanh bên trái có thêm ô **Điểm xuất phát**. Bắt đầu từ Hà Nội thì đi 110 bước.

## 3. So sánh các phương án

Mạng rẻ nhất không có đường vòng, nên đứt tuyến nào cũng có nơi mất kết nối. Mục **Phương án** cho bạn xem phải trả thêm bao nhiêu cáp để giảm thiệt hại đó.

![Mục Phương án: ba ô chọn, bảng so sánh bốn phương án, lời giải thích và bản đồ](hinh/phuong-an.png)

### Ba ô chọn

| Ô | Nghĩa là | Mặc định |
|---|---|---|
| **Số tuyến thêm r** | Được thêm tối đa bao nhiêu tuyến vào mạng rẻ nhất. Chọn từ 0 đến 20 | 2 |
| **Số cổng tối đa mỗi điểm b (2 đến 199)** | Mỗi điểm cắm được nhiều nhất bao nhiêu tuyến cáp | 2 |
| **Trung tâm** | Nơi mọi điểm khác cần nối tới. Ô này dùng chung với mục Cắt cáp | Hà Nội |

### Bốn phương án

| Phương án | Là gì |
|---|---|
| **Rẻ nhất (cây khung)** | Mạng ở mục đầu |
| **Thêm r tuyến** | Giữ mạng rẻ nhất, thêm tối đa r tuyến để số nơi mất kết nối trong trường hợp xấu nhất thấp đi |
| **Dự phòng (2-liên thông cạnh)** | Mạng mà đứt một tuyến bất kỳ thì vẫn không nơi nào mất kết nối. Có thể bỏ vài tuyến của mạng rẻ nhất |
| **Giới hạn cổng** | Mạng như mạng rẻ nhất nhưng không điểm nào dùng quá b cổng |

Với r = 2, b = 2, trung tâm Hà Nội, bảng ghi:

| Phương án | Số tuyến | Tổng (km) | Thêm so với cây | Mất kết nối nhiều nhất | Tuyến là cầu | Cổng nhiều nhất |
|---|---|---|---|---|---|---|
| Rẻ nhất (cây khung) | 33 | 2718,86 | 0 | 21/34 | 33 | 4 |
| Thêm 2 tuyến | 35 | 4109,93 | +1391,07 km (+51,2 %) | 1/34 | 4 | 4 |
| Dự phòng (2-liên thông cạnh) | 34 | 4216,91 | +1498,05 km (+55,1 %) | 0/34 | 0 | 2 |
| Giới hạn cổng (b = 2) | 33 | 2983,56 | +264,70 km (+9,7 %) | 21/34 | 33 | 2 |

- **Mất kết nối nhiều nhất**: thử đứt từng tuyến một, lấy lần mất nhiều nơi nhất.
- **Tuyến là cầu**: số tuyến mà đứt thì có nơi mất kết nối. Bằng 0 là tốt nhất.

Cuộn xuống dưới bảng, trang giải thích từng phương án. Ở đó có tên các tuyến được thêm (với r = 2 là Quảng Ninh – Lạng Sơn và Điện Biên – An Giang) và tên các tỉnh, thành mà mạng rẻ nhất dùng quá b cổng (với b = 2 là Bắc Ninh 4 tuyến, Lâm Đồng 3 tuyến).

Vài điều đọc được từ bảng:

- Mạng dự phòng ngắn hơn "thêm 3 tuyến" (4546,56 km) dù cả hai đều không mất nơi nào, vì mạng dự phòng được bỏ bớt 6 tuyến của mạng rẻ nhất.
- Đổi r thành 1: còn mất nhiều nhất 2/34, nhưng tuyến được thêm là Sơn La – An Giang. Xem [mục dưới](#đường-vẽ-ra-ngoài-lãnh-thổ) trước khi dùng kết quả này.
- Đặt r từ 3 trở lên: chỉ thêm 3 tuyến, vì khi đó đã không còn nơi nào mất kết nối.
- Đổi b thành 3: chỉ còn Bắc Ninh vượt giới hạn, và mạng chỉ dài thêm 13,05 km (0,5 %). Giới hạn cổng không làm giảm thiệt hại.

### Xem từng phương án trên bản đồ

Cuộn xuống hàng **Xem trên bản đồ** rồi chọn một phương án.

![Mạng dự phòng trên bản đồ: tuyến thêm vẽ nét cam đứt, tuyến bị bỏ vẽ chấm xám](hinh/du-phong.png)

| Trên bản đồ | Nghĩa là |
|---|---|
| Nét xanh liền | Tuyến có trong cây khung (mạng rẻ nhất) |
| Nét cam đứt | Tuyến không có trong cây khung, được thêm vào |
| Chấm xám | Tuyến của cây khung bị bỏ |

Nếu các tuyến bị cấm làm một phương án không dựng được, bảng có thêm cột **Ghi chú** nói lý do. Các phương án khác vẫn hiện bình thường.

### Đường vẽ ra ngoài lãnh thổ

FiberNet tính chiều dài bằng đường chim bay và không biết đường biên giới. Việt Nam dài và cong, nên đường thẳng nối hai điểm ở hai đầu đất nước có thể chạy ra ngoài lãnh thổ hoặc qua biển.

Rõ nhất là tuyến **Sơn La – An Giang** (1263,61 km): chỉ 13 % chiều dài nằm trong ranh giới các tỉnh. Máy chọn nó vì một đường vòng nối hai đầu đất nước bảo vệ được rất nhiều nơi cùng lúc. Tuyến này có trong mạng dự phòng, và là tuyến được thêm khi r = 1. Với r = 2 (mặc định) có một tuyến tương tự là Điện Biên – An Giang (1283,68 km). Ngoài thực tế, cáp phải đi đường khác, dài hơn.

Muốn loại một tuyến rồi tính lại:

1. Ở thanh bên trái, bấm vào ô **Tuyến bị cấm**.
2. Gõ `Sơn La An Giang` (có dấu tiếng Việt, không cần dấu gạch) rồi chọn dòng hiện ra. Không nhớ nơi nào đứng trước thì chỉ gõ một tên.
3. Đọc lại bảng. Cả năm mục của trang đều đã tính lại.

Sau khi cấm tuyến này, mạng dự phòng dài 4269,30 km (+57,0 % so với mạng rẻ nhất) và vẫn không nơi nào mất kết nối. Nhưng cấm một tuyến chưa đủ: với r = 1, máy chọn ngay một tuyến dài khác là Sơn La – Cần Thơ (1270,62 km), và lúc xấu nhất vẫn mất 2/34. Ngoài Sơn La – An Giang còn tám tuyến khác đạt mức 2/34 này. Chúng đều nối Sơn La, Điện Biên hoặc Lai Châu với An Giang, Cần Thơ hoặc Cà Mau, và đều có chưa tới một phần tư chiều dài nằm trong ranh giới các tỉnh. Cấm lần lượt 12 tuyến dài thì máy vẫn chọn một tuyến dài hơn 1200 km, nên cách cấm tay chỉ hợp với vài tuyến cụ thể. Hãy xem lại bản đồ sau mỗi lần cấm.

Có một phép thử loại hết các tuyến như vậy: chỉ cho phép tuyến có ít nhất một nửa chiều dài trong ranh giới tỉnh. Mức một nửa là lựa chọn của phép thử, không phải quy định nào. Khi đó mạng dự phòng dài 4344,65 km (thêm 59,8 %) và vẫn không nơi nào mất kết nối. Còn thêm 1 tuyến thì chỉ giảm được xuống 8/34, không phải 2/34. Trang không có ô cho phép thử này; nó là phần E9 của `scripts/experiments.py` (chạy cả tệp mất khoảng 18 phút), cách chạy ghi ở mục [Kiểm thử](../README.md#kiểm-thử) trong README.

## 4. Cắt thử một tuyến cáp

![Mục Cắt cáp khi đứt tuyến Hà Tĩnh – Quảng Trị: các tỉnh từ Quảng Trị trở vào là ô vuông đỏ](hinh/cat-cap.png)

1. Chọn mục **Cắt cáp**.
2. Chọn **Phương án bị cắt**. Mặc định là Rẻ nhất (cây khung). Số r và b lấy theo mục Phương án.
3. Chọn **Trung tâm**.
4. Chọn **Tuyến bị đứt**.

Trang cho biết bao nhiêu nơi mất kết nối và kể tên từng nơi. Trong ảnh trên, đứt tuyến Hà Tĩnh – Quảng Trị thì 16/34 tỉnh, thành mất kết nối với Hà Nội.

Khi mới mở mục này, trang chọn sẵn tuyến gây thiệt hại lớn nhất. Với mạng rẻ nhất và trung tâm Hà Nội, đó là tuyến Hà Nội – Hưng Yên: 21/34 tỉnh, thành mất kết nối.

Chọn phương án **Dự phòng (2-liên thông cạnh)** thì tuyến nào đứt trang cũng báo 0/34, kèm câu "Đứt bất kỳ tuyến nào trong 34 tuyến cũng không làm mất kết nối."

| Trên bản đồ | Nghĩa là |
|---|---|
| Ngôi sao | Trung tâm |
| Chấm đen | Còn kết nối với trung tâm |
| Ô vuông đỏ, rỗng | Mất kết nối |
| Nét đỏ đứt, có dấu chéo | Tuyến bị đứt |
| Nét xanh | Tuyến còn dùng |
| Nét xám mảnh | Tuyến không hỏng, nhưng nằm trong phần đã bị tách ra |

## 5. Dùng dữ liệu của bạn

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
| `name` | Tên hiện trên bản đồ | Mỗi điểm một tên, tối đa 80 ký tự. Tên có dấu phẩy thì đặt trong ngoặc kép: `"Trạm 1, Huế"` |
| `lat` | Vĩ độ | Viết số thập phân bằng dấu chấm. Đất liền Việt Nam nằm trong khoảng 8 đến 24 |
| `lon` | Kinh độ | Viết số thập phân bằng dấu chấm. Đất liền Việt Nam nằm trong khoảng 102 đến 110 |

Tệp cần từ 2 đến 200 điểm, không có hai điểm trùng tọa độ.

Lấy tọa độ ở đâu: mở Google Maps trên máy tính, bấm chuột phải vào nơi cần lấy. Dòng đầu tiên hiện ra là vĩ độ rồi đến kinh độ; bấm vào dòng đó để chép.

### Bước 2. Tải tệp lên

1. Ở thanh bên trái, dưới chữ **Nguồn điểm**, chọn **Tệp CSV của tôi**.
2. Ở ô **Tệp điểm**, bấm **Upload** rồi chọn tệp của bạn. Trang chỉ nhận tệp .csv, tối đa 2 MB.

Với tệp ví dụ ở trên, trang hiện: **3 tuyến cáp, tổng chiều dài 667,16 km, nối đủ 4 điểm**. Từ lúc này, cả năm mục của trang đều dùng dữ liệu của bạn. Trung tâm lúc đầu là điểm đầu tiên trong tệp, trừ khi bạn đã chọn trung tâm trước đó và tệp có điểm cùng tên. Ví dụ đã mở mục Cắt cáp với trung tâm Hà Nội, rồi tải một tệp có Hà Nội ở dòng sau: trung tâm vẫn là Hà Nội.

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

Mở phần **Ma trận chi phí riêng** ở thanh bên trái, bấm **Upload** rồi chọn tệp (cũng là .csv, tối đa 2 MB). Trang hiện: **3 tuyến cáp, tổng chi phí 92,50, nối đủ 4 điểm**. Khi có ma trận, hệ số k không áp dụng.

![Trang sau khi tải cả tệp điểm và tệp ma trận: tổng chi phí 92,50](hinh/du-lieu-rieng.png)

### Khi đổi qua lại giữa các nguồn điểm

- Mục đang mở, hệ số k, thuật toán, điểm xuất phát và tệp ma trận được giữ nguyên, kể cả khi bạn vừa tải nhầm một tệp sai.
- Tệp điểm thì không được giữ: sang 34 tỉnh, thành rồi quay lại **Tệp CSV của tôi** thì phải tải tệp điểm lên lần nữa.
- Ô **Tuyến bị cấm** đi theo từng danh sách điểm: sang danh sách khác thì ô trống lại, quay về thì các tuyến đã cấm hiện lại.
- Quay về 34 tỉnh, thành thì phải bỏ tệp ma trận: mở phần **Ma trận chi phí riêng**, bấm dấu **×** cạnh tên tệp. Để quên thì trang báo "Ma trận chi phí phải có đúng 34 dòng" và nhắc lại cách bỏ tệp này.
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
| PowerShell báo "running scripts is disabled on this system" khi bật môi trường ảo | Windows mặc định không cho chạy tệp `Activate.ps1` | Bỏ qua bước bật môi trường ảo. Ở bước 3, gõ `.venv\Scripts\python scripts/run_app.py` |
| Cửa sổ lệnh báo "command not found: python" hoặc "No module named uvicorn" | Chưa bật môi trường ảo, hoặc chưa cài FiberNet | Làm lại bước 2 ở mục [Mở FiberNet](#mở-fibernet). Vẫn báo thì cài lại theo README |
| Trang báo "Connection error" | Cửa sổ lệnh đã đóng hoặc FiberNet đã tắt | Chạy lại `python scripts/run_app.py` rồi tải lại trang |
| Trang báo "Không kết nối được với phần tính toán" | Trang đang chạy nhưng phần tính toán thì không | Nhấn Ctrl+C trong cửa sổ lệnh, chạy lại `python scripts/run_app.py` rồi tải lại trang |
| Trang online tải mãi không hiện gì | Mạng chậm hoặc mất mạng giữa chừng (lần đầu phải tải khoảng 34 MB), hoặc trình duyệt chưa được thử | Chờ thêm, rồi tải lại trang. Vẫn không được thì mở bằng Chrome hoặc Edge trên máy tính, hoặc dùng bản cài trên máy |
| Trang online cứ quay mãi sau khi tải một tệp rất lớn | Bản online tính ngay trong trình duyệt và không có giới hạn 3 phút | Chờ, hoặc tải lại trang rồi thử với ít điểm hơn |
| Trang báo "Phần tính toán vẫn đang chạy nhưng quá 3 phút chưa xong" | Tệp rất lớn kèm ma trận chi phí chỉ có vài mức giá: tìm mạng dự phòng mất nhiều thời gian | Thử lại với ít điểm hơn. Bộ 34 tỉnh, thành tính xong trong chưa tới một giây |
| Vừa đổi cỡ cửa sổ, vài điểm nằm ngoài khung bản đồ | Bản đồ chỉ tự canh lúc mới mở | Bấm **−** để thu nhỏ bản đồ. Tải lại trang cũng được, nhưng phải chọn lại các ô và tải lại tệp |

### Lỗi ở tệp điểm

| Trang báo | Cách sửa |
|---|---|
| Tên tệp hiện trên nền đỏ, có dấu chấm than, kết quả không đổi | Tệp không phải .csv hoặc nặng hơn 2 MB nên trang không nhận. Lưu lại thành CSV UTF-8 |
| Thiếu cột … | Viết dòng đầu đúng là `code,name,lat,lon` |
| Thiếu cột code, name, lat, lon, dù dòng đầu có đủ bốn tên | Các ô đang cách nhau bằng dấu tab. Thay mọi dấu tab bằng dấu phẩy, hoặc lưu lại từ Excel với loại CSV UTF-8 |
| Các ô đang cách nhau bằng dấu chấm phẩy | Mở tệp bằng Notepad hoặc TextEdit. Thay mọi dấu phẩy bằng dấu chấm trước, rồi thay mọi dấu chấm phẩy bằng dấu phẩy |
| Có 6 ô, nhiều hơn 4 cột ở dòng đầu | Số thập phân đang viết bằng dấu phẩy: đổi `21,03` thành `21.03`. Nếu dấu phẩy nằm trong tên thì đặt cả tên trong ngoặc kép |
| Tệp không ở mã UTF-8 | Trong Excel, lưu lại tệp với loại CSV UTF-8 |
| Vĩ độ phải nằm trong [-90, 90] | Vĩ độ và kinh độ đang bị đảo. Ghi vĩ độ trước, kinh độ sau |
| Vĩ độ (hoặc kinh độ) bị thiếu hoặc không phải là số | Điền số vào ô đó, không kèm chữ hay dấu độ |
| Mã điểm trùng với dòng … | Đặt cho mỗi điểm một mã riêng |
| Tên điểm trùng với dòng … | Đặt cho mỗi điểm một tên riêng |
| Tọa độ trùng với dòng … | Hai điểm đang ở cùng một chỗ. Sửa tọa độ hoặc bỏ bớt một điểm |
| Số điểm phải nằm trong [2, 200] | Thêm hoặc bớt điểm cho đủ từ 2 đến 200 |
| Số điểm phải nằm trong [2, 200], nhận 1, dù tệp có nhiều dòng | Có một dấu ngoặc kép mở mà không đóng. Xem dòng được nêu cùng lúc, thêm dấu ngoặc còn thiếu hoặc bỏ dấu ngoặc thừa |

### Lỗi ở ma trận chi phí và tuyến bị cấm

| Trang báo | Cách sửa |
|---|---|
| Ma trận phải đối xứng | Chi phí từ A đến B phải bằng chi phí từ B đến A. Trang ghi rõ hai ô đang khác nhau |
| Ma trận chi phí phải có đúng 4 dòng, nhận 3 | Số dòng phải bằng số điểm. Thêm dòng còn thiếu, hoặc bỏ dòng thừa |
| Dòng này của ma trận phải có đúng 4 ô, nhận 3 | Dòng đó thiếu hoặc thừa ô. Mỗi dòng có số ô bằng số điểm |
| Đường chéo của ma trận phải bằng 0 | Chi phí từ một điểm đến chính nó phải là 0 |
| Các tuyến cấm làm mạng mất liên thông | Bạn đã cấm mọi đường tới điểm được nêu tên. Bỏ bớt tuyến bị cấm của điểm đó |

### Một phương án không dựng được

Đây không phải lỗi tệp. Lý do ghi ở cột **Ghi chú** của mục Phương án.

| Trang báo | Cách sửa |
|---|---|
| Không dựng được: tuyến … là đường nối duy nhất được phép giữa hai phần của mạng | Không thể có đường dự phòng. Bỏ bớt tuyến bị cấm |
| Không dựng được: với … cổng mỗi điểm … | Tăng số cổng b, hoặc bỏ bớt tuyến bị cấm |

## Hiểu đúng kết quả

- "Rẻ nhất" nghĩa là tổng chiều dài nhỏ nhất, hoặc tổng chi phí nhỏ nhất khi bạn tải ma trận lên. Chỉ mạng này được chứng minh là rẻ nhất.
- Ba phương án còn lại không bảo đảm rẻ nhất. Với 34 tỉnh, thành, so với lời giải tối ưu do một bộ giải quy hoạch nguyên tìm ra thì mạng dự phòng dài hơn 0,45 %; khi thêm r tuyến, phần cáp thêm bằng tối ưu với r = 1 và 2, còn r = 3 dài hơn 8,7 %.
- Mạng dự phòng chỉ bảo đảm khi đứt đúng một tuyến. Đứt hai tuyến cùng lúc thì vẫn có thể mất kết nối.
- Chiều dài là đường chim bay nhân với k, không phải chiều dài cáp phải mua. Đường thẳng có thể chạy ra ngoài lãnh thổ hoặc qua biển.
- Mỗi tỉnh, thành được đại diện bằng một điểm: trụ sở cấp tỉnh tại trung tâm hành chính. Mục **Dữ liệu** ghi tọa độ từng điểm và nguồn: © những người đóng góp OpenStreetMap (OpenStreetMap contributors), dữ liệu theo giấy phép ODbL.
