"""Tạo data/raw/Provincial_capitals.geojson: 34 điểm trụ sở cấp tỉnh lấy từ OpenStreetMap.

Đầu vào:
  data/raw/centres.csv     bảng ghép tỉnh, thành - nơi đặt trung tâm hành chính - phần tử OSM
  data/raw/osm_seats.json  đúng 34 phần tử đó, tải từ Overpass API (© OpenStreetMap, giấy phép ODbL)

Chạy ở gốc dự án:
  python scripts/make_capitals.py --download   (chỉ khi cần tải lại osm_seats.json, cần Internet)
  python scripts/make_capitals.py
  python scripts/prepare_data.py data/raw/Provincial_capitals.geojson data/processed/provinces_points.json
Chỉ dùng thư viện chuẩn của Python.
"""

from __future__ import annotations

import csv
import http.client
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
SNAPSHOT = "2026-12-24T06:00:00Z"  # chốt trạng thái OSM, để tải lại ra cùng tọa độ
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
COLUMNS = ["Ma", "TinhThanh", "TrungTam", "OSM"]


class CapitalsError(Exception):
    pass


def read_centre_table(path: Path) -> list[dict[str, str]]:
    advice = f"Lấy lại tệp này từ fibernet.zip, hoặc chạy `git restore data/raw/{path.name}` nếu tải bằng Git."
    try:
        with open(path, encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            rows, columns = list(reader), reader.fieldnames
    except (OSError, ValueError, csv.Error) as error:
        raise CapitalsError(f"Không đọc được {path}: {error}. {advice}") from error
    if (
        columns != COLUMNS
        or not rows
        or not all(None not in row and all(row.values()) and row["OSM"].count("/") == 1 for row in rows)
    ):
        raise CapitalsError(f"{path} rỗng hoặc sai cột (cần {', '.join(COLUMNS)}). {advice}")
    return rows


def read_elements(path: Path) -> list[dict[str, Any]]:
    try:
        elements = json.loads(path.read_text(encoding="utf-8"))["elements"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise CapitalsError(f"Không đọc được {path}: {error!r}. Chạy lại với --download.") from error
    if not isinstance(elements, list):
        raise CapitalsError(f"{path}: 'elements' không phải danh sách. Chạy lại với --download.")
    return elements


def build_overpass_query(rows: list[dict[str, str]]) -> str:
    parts = "".join("{}({});".format(*row["OSM"].split("/")) for row in rows)
    return f'[out:json][date:"{SNAPSHOT}"];({parts});out center tags;'


def match_capitals(rows: list[dict[str, str]], elements: list[dict[str, Any]]) -> dict[str, Any]:
    """Ghép mỗi dòng của bảng với tọa độ phần tử OSM cùng mã định danh."""
    features = []
    for row in rows:
        try:
            element = next(e for e in elements if f"{e['type']}/{e['id']}" == row["OSM"])
            point = element.get("center", element)  # way và relation chỉ có tâm hình bao
            coordinates = [float(point["lon"]), float(point["lat"])]
        except (StopIteration, KeyError, TypeError, ValueError, AttributeError) as error:
            raise CapitalsError(
                f"{row['TinhThanh']}: tệp nguồn thiếu phần tử {row['OSM']} hoặc tọa độ của nó. "
                "Sửa data/raw/centres.csv hoặc chạy lại với --download."
            ) from error
        features.append(
            {"type": "Feature", "properties": row, "geometry": {"type": "Point", "coordinates": coordinates}}
        )
    note = "Trụ sở cấp tỉnh, © những người đóng góp OpenStreetMap, giấy phép ODbL 1.0."
    return {"type": "FeatureCollection", "note": note, "features": features}


def replace_file(path: Path, content: bytes) -> None:
    """Ghi qua tệp tạm rồi đổi tên, nên lỗi giữa chừng không làm hỏng tệp đang dùng."""
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_bytes(content)
        os.replace(temporary, path)
    except OSError as error:
        raise CapitalsError(f"Không ghi được {path}: {error}. Kiểm tra quyền ghi và dung lượng đĩa.") from error
    finally:
        temporary.unlink(missing_ok=True)


def download_elements(rows: list[dict[str, str]], path: Path) -> None:
    body = urllib.parse.urlencode({"data": build_overpass_query(rows)}).encode()
    request = urllib.request.Request(OVERPASS_URL, data=body, headers={"User-Agent": "fibernet-student-project"})
    try:
        with urllib.request.urlopen(request, timeout=200) as response:
            content = response.read()
        found = {f"{e['type']}/{e['id']}" for e in json.loads(content)["elements"]}
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as error:
        raise CapitalsError(f"Không tải được từ {OVERPASS_URL}: {error}. Đợi vài phút rồi thử lại.") from error
    missing = [row["OSM"] for row in rows if row["OSM"] not in found]
    if missing:
        raise CapitalsError(f"{OVERPASS_URL} trả thiếu {', '.join(missing)}. Đợi vài phút rồi thử lại.")
    replace_file(path, content)


def main(arguments: list[str], raw: Path = RAW) -> None:
    rows = read_centre_table(raw / "centres.csv")
    if arguments == ["--download"]:
        target = raw / "osm_seats.json"
        download_elements(rows, target)
    else:
        target = raw / "Provincial_capitals.geojson"
        result = match_capitals(rows, read_elements(raw / "osm_seats.json"))
        replace_file(target, (json.dumps(result, ensure_ascii=False, indent=1) + "\n").encode())
    print("Đã ghi", target)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Windows, trước Python 3.15: xem run_app.py
        stream.reconfigure(encoding="utf-8")
    if sys.argv[1:] not in ([], ["--download"]):
        sys.exit(__doc__)
    try:
        main(sys.argv[1:])
    except CapitalsError as error:
        sys.exit(f"LỖI: {error}")
