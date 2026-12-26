"""Tạo lại provinces.geojson, nền của bản đồ, từ ranh giới tỉnh của Free-GIS-Data (Nguyễn Duy Liêm).

FiberNet không cần tệp này khi chạy; chỉ dùng khi muốn đổi nguồn hoặc mức rút gọn.
Cần cài thêm shapely 2.2.0 (không nằm trong pyproject.toml, nên cài ở môi trường riêng).

  1. Tải Provinces.geojson trong thư mục "Vietnam Administrative Divisions (Post-2025) ..." của
     https://github.com/nguyenduy1133/Free-GIS-Data. Bản dùng ở đây có SHA-256
     d8a06b4d3a0e5612ec3319afed4c75ff7ffc46e6ffd82e9e40df24090133a664.
  2. python scripts/make_provinces.py Provinces.geojson src/fibernet_ui/provinces.geojson
"""

from __future__ import annotations

import json
import sys
from typing import Any

try:
    import shapely
    import shapely.geometry
except ImportError as error:
    sys.exit(f"Không nạp được shapely ({error}). Cài ở một môi trường riêng: python -m pip install shapely==2.2.0")

TOLERANCE = 0.015  # độ, chừng 1,7 km: nhỏ hơn một điểm ảnh khi xem cả nước
MIN_ISLET = 0.0004  # độ vuông, chừng 5 km2
OFFSHORE = 0.1  # độ, chừng 11 km
ARCHIPELAGO_LON = 110.0  # phía đông kinh độ này chỉ có Hoàng Sa và Trường Sa


def polygons(geometry: Any) -> list[Any]:
    return [part for part in getattr(geometry, "geoms", [geometry]) if part.geom_type == "Polygon"]


def simplify(source: dict[str, Any]) -> dict[str, Any]:
    """Rút gọn đường ranh giới chung một lần cho cả hai tỉnh kề nhau, để không hở khe."""
    provinces = [
        polygons(shapely.make_valid(shapely.geometry.shape(feature["geometry"]))) for feature in source["features"]
    ]
    if not provinces or not all(provinces):  # tệp điểm hay tệp rỗng: không được ghi đè nền bản đồ bằng hình rỗng
        raise TypeError("có đối tượng không phải vùng")
    mainland = shapely.union_all([part for parts in provinces for part in parts if part.area >= 0.05])
    large = [
        shapely.MultiPolygon([p for p in parts if p.area >= MIN_ISLET and p.centroid.x <= ARCHIPELAGO_LON])
        for parts in provinces
    ]

    features = []
    archipelago_count = 0
    for parts, outline in zip(provinces, shapely.coverage_simplify(large, TOLERANCE)):
        archipelago = [p for p in parts if p.centroid.x > ARCHIPELAGO_LON]
        offshore = [
            p
            for p in parts
            if p.centroid.x <= ARCHIPELAGO_LON and p.area < MIN_ISLET and p.distance(mainland) > OFFSHORE
        ]
        archipelago_count += len(archipelago)
        islets = [p.convex_hull.simplify(TOLERANCE) for p in archipelago + offshore]
        kept = [shapely.Polygon(p.exterior) for p in polygons(outline)]
        rounded = shapely.set_precision(shapely.MultiPolygon(kept + islets), 0.001, mode="pointwise")
        features.append({"type": "Feature", "properties": {}, "geometry": shapely.geometry.mapping(rounded)})

    note = (
        "Ranh giới 34 tỉnh, thành, rút gọn từ Provinces.geojson của Free-GIS-Data (Nguyễn Duy Liêm), "
        "https://github.com/nguyenduy1133/Free-GIS-Data, tải ngày 2026-12-24. "
        f"Cách rút gọn: shapely.coverage_simplify({TOLERANCE}); chỉ bỏ đảo ven bờ (cách đất liền dưới {OFFSHORE} độ) "
        f"nhỏ hơn {MIN_ISLET} độ vuông; giữ mọi đảo xa bờ, trong đó có đủ {archipelago_count} đảo, đá, bãi "
        "của Hoàng Sa và Trường Sa."
    )
    return {"type": "FeatureCollection", "note": note, "features": features}


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Windows, trước Python 3.15: xem run_app.py
        stream.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        with open(sys.argv[1], encoding="utf-8") as file:
            source = json.load(file)
    except (OSError, ValueError) as error:
        sys.exit(f"Không đọc được {sys.argv[1]}: {error}")
    # Tính xong hết rồi mới mở tệp đích, để lỗi giữa chừng không xóa trắng bản đang dùng.
    try:
        result = json.dumps(simplify(source), ensure_ascii=False, separators=(",", ":")) + "\n"
    except (KeyError, TypeError, AttributeError) as error:
        sys.exit(f"{sys.argv[1]} không phải tệp ranh giới tỉnh: {error!r}. Cần Provinces.geojson của Free-GIS-Data.")
    try:
        with open(sys.argv[2], "w", encoding="utf-8") as file:
            file.write(result)
    except OSError as error:
        sys.exit(f"Không ghi được {sys.argv[2]}: {error}")
