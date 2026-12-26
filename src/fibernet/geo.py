from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

EARTH_RADIUS_KM = 6371.0


@dataclass(frozen=True)
class Province:
    code: str
    name: str
    lat: float      # vĩ độ (độ)
    lon: float      # kinh độ (độ)
    method: str     # ví dụ: "trụ sở"


def haversine_km(a: Province, b: Province, terrain_factor: float = 1.0) -> float:
    """Tính khoảng cách Haversine (km) nhân hệ số địa hình k >= 1."""
    if not terrain_factor >= 1.0:  # viết ngược để nan cũng bị từ chối
        raise ValueError("Hệ số địa hình k phải >= 1.0")

    phi1 = math.radians(a.lat)
    phi2 = math.radians(b.lat)
    dphi = math.radians(b.lat - a.lat)
    dlam = math.radians(b.lon - a.lon)

    h = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(dlam / 2.0) ** 2)
    )
    h = min(max(h, 0.0), 1.0)  # h đứng trước để nan vẫn là nan: max(0.0, nan) cho 0.0, tức khoảng cách 0
    return 2.0 * EARTH_RADIUS_KM * terrain_factor * math.asin(math.sqrt(h))


def load_provinces_json(
    json_path: str | Path = "data/processed/provinces_points.json",
) -> list[Province]:
    """Đọc và kiểm bộ 34 điểm. Nơi gọi bắt lỗi: OSError khi không mở được tệp, còn lại là dữ liệu sai."""
    path = Path(json_path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:  # giữ nguyên loại lỗi, chỉ nói rõ tệp nào
        raise type(error)(error.errno, "Không mở được bộ 34 điểm", str(path)) from error
    raw = json.loads(text)

    if not isinstance(raw, list) or len(raw) != 34:
        raise ValueError(f"Kỳ vọng danh sách 34 tỉnh, nhận được: {type(raw).__name__}")

    provinces: list[Province] = []
    seen_codes: set[str] = set()
    seen_coords: set[tuple[float, float]] = set()

    for item in raw:
        code = str(item["code"]).strip()
        name = str(item["name"]).strip()
        lat = float(item["lat"])
        lon = float(item["lon"])
        method = str(item.get("method", "unknown")).strip()

        if code in seen_codes:
            raise ValueError(f"Trùng mã tỉnh: {code}")
        seen_codes.add(code)

        if not (8.0 <= lat <= 24.0 and 102.0 <= lon <= 110.5):
            raise ValueError(f"Tọa độ ngoài phạm vi Việt Nam tại {name}: ({lat}, {lon})")

        coord_key = (round(lat, 5), round(lon, 5))
        if coord_key in seen_coords:
            raise ValueError(f"Trùng tọa độ tại {name}: {coord_key}")
        seen_coords.add(coord_key)

        provinces.append(Province(code=code, name=name, lat=lat, lon=lon, method=method))

    return provinces