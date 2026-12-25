# Dữ liệu 34 điểm

Mỗi tỉnh, thành (đơn vị từ 1/7/2025) được đại diện bằng trụ sở cấp tỉnh tại nơi đặt trung tâm hành chính.

## Danh sách nơi đặt trung tâm hành chính

- Nghị quyết 60-NQ/TW ngày 12/4/2025, phụ lục: https://xaydungchinhsach.chinhphu.vn/du-kien-ten-goi-cac-don-vi-hanh-chinh-cap-tinh-moi-sau-sap-nhap-hop-nhat-119250414065709871.htm
- Quyết định 759/QĐ-TTg ngày 14/4/2025 (ghi tên thành phố, quận đặt trung tâm của 23 đơn vị sáp nhập): https://xaydungchinhsach.chinhphu.vn/6-tieu-chi-va-phuong-an-sap-xep-52-don-vi-hanh-chinh-cap-tinh-119250415092825884.htm
- 11 đơn vị không sáp nhập giữ trung tâm cũ.

Sau đó Đồng Nai (30/4/2026), Quảng Ninh (1/9/2026) và Bắc Ninh (20/9/2026) thành thành phố trực thuộc Trung ương. Tên và mã trong dữ liệu giữ như cũ. Mã là mã của Free-GIS-Data, không phải mã đơn vị hành chính chính thức.

## Tọa độ

- Nguồn: OpenStreetMap, qua Overpass API (https://overpass-api.de/api/interpreter), trạng thái ngày 2026-12-24T06:00:00Z, truy cập 2026-12-24.
- Giấy phép: Open Database License (ODbL) 1.0, https://www.openstreetmap.org/copyright. Bảng trích trong `raw/` và `processed/` cũng theo ODbL, trừ `raw/geonames_seats.csv` (xem mục Kiểm chéo).
- Câu ghi nguồn: © những người đóng góp OpenStreetMap (OpenStreetMap contributors), dữ liệu theo giấy phép ODbL.
- `raw/centres.csv`: bảng ghép tỉnh, thành – nơi đặt trung tâm – mã phần tử OSM.
- `raw/osm_seats.json`: 34 phần tử tải về. SHA-256 `df25dfa1e2c51090f33566479eaec7ca84bd4e9660346490706a297b337612b0`.
- Điểm là cơ quan cấp tỉnh (UBND, HĐND – UBND hoặc khu hành chính). Với đường bao tòa nhà, lấy tâm hình bao.

Tạo lại, chạy ở gốc dự án:

```
python scripts/make_capitals.py
python scripts/prepare_data.py data/raw/Provincial_capitals.geojson data/processed/provinces_points.json
```

`python scripts/make_capitals.py --download` tải lại `raw/osm_seats.json` (cần Internet; tệp mới có dấu thời gian khác nên SHA-256 khác).

## Kiểm chéo

So từng điểm với điểm của thành phố tỉnh lỵ tương ứng trong GeoNames: lệch trung vị 0,88 km, lớn nhất 9,34 km. Hai nơi lệch trên 5 km:

- TP. Hồ Chí Minh (9,34 km): điểm GeoNames 1566083 có loại `PPL`, tọa độ 10,823; 106,630, nằm ngoài khu trung tâm (Quận 1 cũ). Điểm dùng là trụ sở UBND Thành phố.
- Quảng Ninh (5,28 km): điểm GeoNames là điểm của thành phố Hạ Long; khu trụ sở tỉnh nằm ở phía đông.

Tính lại các số trên, chạy ở gốc dự án:

```
python -m pytest tests/test_capitals.py -k geonames -s
```

Lệnh in ra trung vị và khoảng lệch lớn nhất, và báo lỗi nếu có số khác với số ghi ở đây.

- `raw/geonames_seats.csv`: 34 dòng, mỗi tỉnh, thành một dòng. Cột `Ma` là mã tỉnh, thêm vào để ghép với bộ điểm. Năm cột sau chép nguyên từ tệp `VN.txt` của GeoNames: mã điểm, tên, vĩ độ, kinh độ, loại điểm (`PPLC` thủ đô, `PPLA` trung tâm hành chính cấp một, `PPLA2` cấp hai, `PPL` điểm dân cư).
- Nguồn: https://download.geonames.org/export/dump/VN.zip, truy cập 2026-12-24, SHA-256 `02d400949682a6e1ef8071de9e4f5832cfd61b4fa94ad62c5544c4492f678144`. GeoNames cập nhật tệp này hằng ngày nên bản tải sau có SHA-256 khác; muốn lấy lại 34 dòng thì tìm theo mã ở cột `GeoNames`.
- Giấy phép: Creative Commons Attribution 4.0 (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/.
- Câu ghi nguồn: Dữ liệu của GeoNames (https://www.geonames.org), giấy phép CC BY 4.0; đã trích 34 điểm và thêm cột mã tỉnh.

Cả 34 điểm nằm trong ranh giới tỉnh của nó theo `Provinces.geojson` của Free-GIS-Data (SHA-256 `d8a06b4d3a0e5612ec3319afed4c75ff7ffc46e6ffd82e9e40df24090133a664`).
