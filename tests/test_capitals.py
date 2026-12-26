"""Bộ điểm trụ sở (tiêu chí N1): đủ 34, đúng mã và tên, nằm trong đúng tỉnh, tạo lại được từ tệp nguồn."""
from __future__ import annotations

import csv
import itertools
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from fibernet.geo import Province, haversine_km

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from make_capitals import (
    CapitalsError,
    main,
    match_capitals,
    read_centre_table,
    replace_file,
)
from prepare_data import load_points

# Mã tỉnh của từng đa giác trong provinces.geojson (tệp rút gọn không giữ thuộc tính, chỉ giữ thứ tự).
OUTLINE_CODES = ["32", "02", "34", "33", "07", "21", "25", "13", "28", "31", "24", "01", "18", "04", "20", "05", "23", "14", "26", "11", "09", "17", "06", "12", "22", "03", "19", "15", "27", "10", "16", "79", "08", "30"]


def read(path: str) -> Any:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def inside(lon: float, lat: float, geometry: dict[str, Any]) -> bool:
    """Bắn tia sang đông: số cạnh cắt lẻ thì điểm ở trong đa giác (vòng trong tính luôn là lỗ)."""
    polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    crossings = 0
    for ring in (ring for polygon in polygons for ring in polygon):
        for (x0, y0), (x1, y1) in itertools.pairwise(ring):
            if (y0 > lat) != (y1 > lat) and lon < x0 + (lat - y0) * (x1 - x0) / (y1 - y0):
                crossings += 1
    return crossings % 2 == 1


def test_codes_and_names_keep_their_order() -> None:
    points = read("data/processed/provinces_points.json")
    table = read_centre_table(ROOT / "data/raw/centres.csv")
    assert len(points) == 34 and {p["method"] for p in points} == {"trụ sở"}
    assert [(p["code"], p["name"]) for p in points] == [(row["Ma"], row["TinhThanh"]) for row in table]
    assert [p["code"] for p in points] == [f"{n:02d}" for n in [*range(1, 29), *range(30, 35), 79]]
    assert all(8.0 <= p["lat"] <= 24.0 and 102.0 <= p["lon"] <= 110.0 for p in points)


def test_each_point_lies_in_its_own_province() -> None:
    outlines = read("src/fibernet_ui/provinces.geojson")["features"]
    assert len(outlines) == len(set(OUTLINE_CODES)) == 34
    for point in read("data/processed/provinces_points.json"):
        hits = [
            code for code, outline in zip(OUTLINE_CODES, outlines)
            if inside(point["lon"], point["lat"], outline["geometry"])
        ]
        assert hits == [point["code"]], point["name"]


def test_committed_files_are_what_the_scripts_produce() -> None:
    source = read("data/raw/osm_seats.json")["elements"]
    assert len(source) == 34
    table = read_centre_table(ROOT / "data/raw/centres.csv")
    assert match_capitals(table, source) == read("data/raw/Provincial_capitals.geojson")
    points, notes = load_points(ROOT / "data/raw/Provincial_capitals.geojson")
    assert points == read("data/processed/provinces_points.json") and notes == []


def test_gaps_to_geonames_are_the_reported_ones() -> None:
    """Tính lại số đã ghi ở mục 5.2 của báo cáo (trung vị, lớn nhất) và ở data/README.md (hai nơi lệch trên 5 km).

    Chạy với -s thì in hai số của báo cáo ra màn hình.
    """
    points = [Province(**point) for point in read("data/processed/provinces_points.json")]
    with open(ROOT / "data/raw/geonames_seats.csv", encoding="utf-8", newline="") as file:
        seats = [
            Province(row["Ma"], row["Ten"], float(row["ViDo"]), float(row["KinhDo"]), row["Loai"])
            for row in csv.DictReader(file)
        ]
    assert [seat.code for seat in seats] == [point.code for point in points]
    gaps = sorted((haversine_km(point, seat), point.name) for point, seat in zip(points, seats))
    median, (largest, farthest) = statistics.median(gap for gap, _ in gaps), gaps[-1]
    sys.stdout.reconfigure(encoding="utf-8")  # chạy với -s trên Windows, trước Python 3.15: xem scripts/run_app.py
    print(f"\nLệch so với GeoNames: trung vị {median:.2f} km, lớn nhất {largest:.2f} km ({farthest})")
    assert round(median, 2) == 0.88
    assert [(name, round(gap, 2)) for gap, name in gaps if gap > 5] == [("Quảng Ninh", 5.28), ("TP. Hồ Chí Minh", 9.34)]


def test_reported_gaps_are_printed_when_the_output_is_not_utf8() -> None:
    """README bảo chạy bài trên với -s. Trong Git Bash hoặc khi ghi ra tệp, Windows dùng cp1252: in dấu làm hỏng bài."""
    done = subprocess.run(
        [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "tests/test_capitals.py", "-k", "geonames", "-s"],
        cwd=ROOT, capture_output=True, encoding="utf-8", check=False, env=os.environ | {"PYTHONIOENCODING": "cp1252"},
    )
    assert done.returncode == 0 and "Lệch so với GeoNames: trung vị 0.88 km" in done.stdout, done.stdout


ROW = {"Ma": "01", "TinhThanh": "Hà Nội", "TrungTam": "Hà Nội", "OSM": "node/1"}
TABLE = "Ma,TinhThanh,TrungTam,OSM\n01,Hà Nội,Hà Nội,node/1\n"


@pytest.mark.parametrize(
    "elements",
    [
        [],
        [{"type": "node", "id": 2, "lat": 21.0, "lon": 105.8}],
        [{"type": "node", "id": 1}],
        [{"type": "node", "id": 1, "lat": None, "lon": 105.8}],
    ],
    ids=["rỗng", "sai mã", "không tọa độ", "tọa độ null"],
)
def test_missing_or_empty_element_names_the_province(elements: list[dict[str, Any]]) -> None:
    with pytest.raises(CapitalsError, match="Hà Nội: .*node/1"):
        match_capitals([ROW], elements)


@pytest.mark.parametrize(
    "table",
    [None, "", "Ma,TinhThanh,TrungTam,OSM\n", "Ma,TinhThanh\n01,Hà Nội\n", TABLE.replace("node/1", "")],
    ids=["thiếu tệp", "rỗng", "chỉ có tiêu đề", "sai cột", "ô trống"],
)
def test_bad_centre_table_is_reported(tmp_path: Path, table: str | None) -> None:
    if table is not None:
        (tmp_path / "centres.csv").write_text(table, encoding="utf-8")
    with pytest.raises(CapitalsError, match=r"centres\.csv.*fibernet\.zip.*git restore data/raw/centres\.csv"):
        main([], tmp_path)


@pytest.mark.parametrize(
    "source", [None, "", "<html>502</html>", "null", "{}", '{"elements": null}'],
    ids=["thiếu tệp", "rỗng", "không phải JSON", "null", "thiếu elements", "elements null"],
)
def test_bad_source_keeps_the_old_output(tmp_path: Path, source: str | None) -> None:
    (tmp_path / "centres.csv").write_text(TABLE, encoding="utf-8")
    if source is not None:
        (tmp_path / "osm_seats.json").write_text(source, encoding="utf-8")
    (tmp_path / "Provincial_capitals.geojson").write_text("cũ", encoding="utf-8")
    with pytest.raises(CapitalsError, match="osm_seats.json.*--download"):
        main([], tmp_path)
    assert (tmp_path / "Provincial_capitals.geojson").read_text(encoding="utf-8") == "cũ"


def test_prepare_data_asks_for_a_file_name(tmp_path: Path) -> None:
    done = subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts/prepare_data.py"), str(ROOT / "data/raw/Provincial_capitals.geojson"), "."],
        cwd=tmp_path, capture_output=True, encoding="utf-8", check=False,
    )
    assert done.returncode == 1 and "cần tên tệp" in done.stderr and "Traceback" not in done.stderr
    assert not list(tmp_path.iterdir())


def test_unwritable_target_is_reported(tmp_path: Path) -> None:
    (tmp_path / "output").mkdir()  # đích là thư mục nên không thay được
    with pytest.raises(CapitalsError, match="Không ghi được .*output"):
        replace_file(tmp_path / "output", b"x")
    assert not (tmp_path / "output.tmp").exists()
