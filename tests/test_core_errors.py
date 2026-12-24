"""Các nhánh báo lỗi của lõi mà ba tệp kiểm thử kiểu main() chưa đi qua (R3: phủ nhánh từ 85%)."""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from fibernet.dsu import DisjointSetUnion
from fibernet.geo import Province, haversine_km, load_provinces_json
from fibernet.mst import Edge, build_complete_graph_edges, kruskal_mst, prim_mst

DATA = Path(__file__).parents[1] / "data" / "processed" / "provinces_points.json"
A = Province("A", "Điểm A", 21.0, 105.8, "thử")
B = Province("B", "Điểm B", 10.8, 106.7, "thử")


@pytest.mark.parametrize(
    ("call", "error", "message"),
    [
        (lambda: DisjointSetUnion(-1), ValueError, "Số đỉnh n"),
        (lambda: haversine_km(A, B, 0.9), ValueError, "Hệ số địa hình"),
        (lambda: build_complete_graph_edges([A, B], 0.9), ValueError, "Hệ số địa hình"),
        (lambda: kruskal_mst(0, []), ValueError, "num_nodes"),
        (lambda: prim_mst(0, []), ValueError, "num_nodes"),
        (lambda: prim_mst(2, [Edge(0, 1, 1.0)], start=2), IndexError, "Đỉnh xuất phát"),
        (lambda: prim_mst(3, [Edge(0, 1, 1.0)]), ValueError, "không liên thông"),
    ],
)
def test_rejects_bad_arguments(call: Callable[[], object], error: type[Exception], message: str) -> None:
    with pytest.raises(error, match=message):
        call()


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda items: items.pop(), "34 tỉnh"),
        (lambda items: items[1].update(code=items[0]["code"]), "Trùng mã"),
        (lambda items: items[1].update(lat=48.9, lon=2.4), "ngoài phạm vi"),
        (lambda items: items[1].update(lat=items[0]["lat"], lon=items[0]["lon"]), "Trùng tọa độ"),
    ],
)
def test_loader_rejects_bad_files(change: Callable[[list[dict[str, Any]]], object], message: str, tmp_path: Path) -> None:
    items = json.loads(DATA.read_text(encoding="utf-8"))
    change(items)
    path = tmp_path / "points.json"
    path.write_text(json.dumps(items), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_provinces_json(path)


def test_loader_names_the_file_it_cannot_open(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match=r"Không mở được bộ 34 điểm: '.*thieu\.json'"):
        load_provinces_json(tmp_path / "thieu.json")
