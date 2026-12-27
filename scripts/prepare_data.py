"""Chuẩn bị dữ liệu 34 tỉnh cho FiberNet.

Nhận một trong hai tệp:
  - data/raw/Provincial_capitals.geojson : trụ sở cấp tỉnh từ OpenStreetMap, do make_capitals.py tạo (đang dùng)
  - Provinces.geojson của Free-GIS-Data  : ranh giới tỉnh (dự phòng, lấy tâm hình học)

Chạy ở gốc dự án:
  python scripts/prepare_data.py data/raw/Provincial_capitals.geojson data/processed/provinces_points.json
Chỉ dùng thư viện chuẩn của Python.
"""
import json
import sys
import unicodedata
from contextlib import suppress
from itertools import pairwise
from pathlib import Path

NAME_KEYS = ("TinhThanh", "ten_tinh", "TenTinh", "name", "Name", "NAME")
CODE_KEYS = ("Ma", "ma", "MaTinh", "code", "Code", "ma_tinh")
# Lỗi đã biết trong Provinces.geojson: bản ghi mã 31 mang tên "Lạng Sơn"
# nhưng hình dạng nằm ở đồng bằng sông Cửu Long (Đồng Tháp).
KNOWN_FIXES = {("31", "Lạng Sơn"): "Đồng Tháp"}
LON_RANGE, LAT_RANGE = (102.0, 110.0), (8.0, 24.0)  # đất liền Việt Nam
EXPECTED = 34


class DataError(Exception):
    pass


def _pick(props, keys, what):
    for k in keys:
        if k in props and props[k] not in (None, ""):
            return str(props[k]).strip()
    raise DataError(f"Không tìm thấy cột {what}; các cột có: {sorted(props)}")


def _ring_centroid(ring):
    """Diện tích có dấu và tâm của một vòng đa giác (phẳng, đủ chính xác ở quy mô tỉnh)."""
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in pairwise(ring):
        k = x0 * y1 - x1 * y0
        a += k
        cx += (x0 + x1) * k
        cy += (y0 + y1) * k
    a /= 2
    if a == 0:
        raise DataError("Vòng đa giác có diện tích 0")
    return a, (cx / (6 * a), cy / (6 * a))


def representative_point(geom):
    """Trả về (kinh độ, vĩ độ) và nhãn cách tính."""
    t, c = geom["type"], geom["coordinates"]
    if t == "Point":
        return (c[0], c[1]), "trụ sở"
    if t == "Polygon":
        c = [c]
    elif t != "MultiPolygon":
        raise DataError(f"Loại hình học không hỗ trợ: {t}")
    # chỉ lấy đa giác lớn nhất (bỏ các đảo xa, ví dụ Hoàng Sa, Trường Sa)
    biggest = max(c, key=lambda poly: abs(_ring_centroid(poly[0])[0]))
    return _ring_centroid(biggest[0])[1], "tâm hình học"


def load_points(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("type") != "FeatureCollection":
        raise DataError("Không phải FeatureCollection")
    out, notes = [], []
    for ft in data["features"]:
        props = ft["properties"]
        code = _pick(props, CODE_KEYS, "mã")
        name = unicodedata.normalize("NFC", _pick(props, NAME_KEYS, "tên"))
        fix = KNOWN_FIXES.get((code, name))
        if fix:
            (lon, lat), _ = representative_point(ft["geometry"])
            if not 10.0 <= lat <= 11.5:
                raise DataError("Bản ghi mã 31 không nằm ở vùng Đồng Tháp, kiểm tra lại")
            notes.append(f"Đã sửa tên bản ghi mã {code}: {name} -> {fix}")
            name = fix
        (lon, lat), how = representative_point(ft["geometry"])
        out.append({"code": code, "name": name, "lon": round(lon, 5),
                    "lat": round(lat, 5), "method": how})
    validate(out)
    out.sort(key=lambda p: int(p["code"]) if p["code"].isdigit() else p["code"])
    return out, notes


def validate(points):
    if len(points) != EXPECTED:
        raise DataError(f"Cần đúng {EXPECTED} điểm, tệp có {len(points)}")
    for key in ("code", "name"):
        vals = [p[key] for p in points]
        dup = sorted({v for v in vals if vals.count(v) > 1})
        if dup:
            raise DataError(f"Trùng {key}: {dup}")
    coords = [(p["lon"], p["lat"]) for p in points]
    if len(set(coords)) != len(coords):
        raise DataError("Có hai tỉnh trùng tọa độ")
    for p in points:
        if not (LON_RANGE[0] <= p["lon"] <= LON_RANGE[1]
                and LAT_RANGE[0] <= p["lat"] <= LAT_RANGE[1]):
            raise DataError(f"{p['name']}: tọa độ ({p['lon']}, {p['lat']}) ngoài Việt Nam; "
                            "có thể đã đảo kinh độ và vĩ độ")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Windows, trước Python 3.15: xem run_app.py
        stream.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        pts, notes = load_points(sys.argv[1])
    except DataError as e:
        sys.exit(f"LỖI DỮ LIỆU: {e}")
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
        sys.exit(f"Không đọc được {sys.argv[1]}: {e!r}. Cần Provincial_capitals.geojson (make_capitals.py tạo) hoặc Provinces.geojson của Free-GIS-Data.")
    target = Path(sys.argv[2])
    if not target.name:  # ".", "/" hay chuỗi rỗng
        sys.exit(f"Không ghi được {sys.argv[2]!r}: đây là thư mục, cần tên tệp. Ví dụ data/processed/provinces_points.json")
    temporary = target.with_name(target.name + ".tmp")
    try:  # ghi ra tệp tạm rồi đổi tên, để lỗi giữa chừng không làm hỏng bộ điểm đang có
        temporary.write_text(json.dumps(pts, ensure_ascii=False, indent=1), encoding="utf-8")
        temporary.replace(target)
    except OSError as e:
        with suppress(OSError):
            temporary.unlink()
        sys.exit(f"Không ghi được {target}: {e}. Kiểm tra thư mục đích và quyền ghi.")
    for n in notes:
        print("Lưu ý:", n)
    print(f"Đã ghi {len(pts)} tỉnh ({pts[0]['method']}) vào {sys.argv[2]}")
