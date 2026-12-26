"""Kiểm thử API: đúng hợp đồng, từng luật dữ liệu vào, và đối chiếu với cách tính độc lập (networkx)."""
from __future__ import annotations

import itertools
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Any

import networkx as nx
import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from fibernet_api import service
from fibernet_api.main import app

ROOT = Path(__file__).resolve().parents[1]
JSON_HEADERS = {"Content-Type": "application/json"}

# Không để Hypothesis tạo thư mục .hypothesis/ trong repo.
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY", f"{tempfile.gettempdir()}/fibernet-hypothesis")

# raise_server_exceptions=False: ngoại lệ lọt ra thành HTTP 500 đúng như người gọi thấy.
client = TestClient(app, raise_server_exceptions=False)

A = {"code": "A", "name": "Điểm A", "lat": 10.0, "lon": 106.0}
B = {"code": "B", "name": "Điểm B", "lat": 11.0, "lon": 107.0}
C = {"code": "C", "name": "Điểm C", "lat": 12.0, "lon": 108.0}


def post(path: str, request: Any) -> Any:
    """json.dumps ghi được cả NaN và Infinity, thứ mà tham số `json=` của httpx chặn từ phía gửi."""
    return client.post(path, content=json.dumps(request), headers=JSON_HEADERS)


ENGLISH = re.compile(r"\b(input|should|valid|required|error|expected|unable|parsing)\b", re.IGNORECASE)


def errors_of(response: Any) -> list[tuple[str, str]]:
    """Kiểm tra khung lỗi chung của hợp đồng, trả về các cặp (field, message)."""
    assert response.status_code == 422, response.text[:300]
    body = response.json()
    assert list(body) == ["errors"] and 1 <= len(body["errors"]) <= 50
    for error in body["errors"]:
        assert set(error) == {"field", "message"} and error["field"]
        assert any(char.isalpha() and not char.isascii() for char in error["message"]), error
        assert not ENGLISH.search(error["message"]), error
    return [(error["field"], error["message"]) for error in body["errors"]]


def distance_km(a: dict[str, Any], b: dict[str, Any]) -> float:
    """Cung tròn lớn tính từ dây cung giữa hai vectơ đơn vị, khác công thức Haversine của lõi."""
    def unit(point: dict[str, Any]) -> tuple[float, float, float]:
        lat, lon = math.radians(point["lat"]), math.radians(point["lon"])
        return math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)

    return 2 * 6371.0 * math.asin(min(1.0, math.dist(unit(a), unit(b)) / 2))


def allowed_graph(points: list[dict[str, Any]], request: dict[str, Any]) -> nx.Graph:
    """Đồ thị đầy đủ trừ tuyến cấm, trọng số tính lại từ yêu cầu."""
    forbidden = {frozenset(pair) for pair in request.get("forbidden_edges", [])}
    matrix, factor = request.get("cost_matrix"), request.get("terrain_factor", 1.0)
    graph = nx.Graph()
    graph.add_nodes_from(range(len(points)))
    for u, v in itertools.combinations(range(len(points)), 2):
        if frozenset((u, v)) not in forbidden:
            graph.add_edge(u, v, weight=matrix[u][v] if matrix else factor * distance_km(points[u], points[v]))
    return graph


def networkx_total(graph: nx.Graph) -> float:
    return sum(weight for _, _, weight in nx.minimum_spanning_tree(graph).edges(data="weight"))


def close(value: float) -> Any:
    return pytest.approx(value, rel=1e-7, abs=1e-6)


def check_mst(body: dict[str, Any], request: dict[str, Any]) -> None:
    """Kết quả là cây khung của đồ thị được phép và có tổng bằng networkx."""
    graph = allowed_graph(body["points"], request)
    tree = nx.Graph((edge["u"], edge["v"]) for edge in body["edges"])
    assert len(body["edges"]) == len(graph) - 1
    assert nx.is_tree(tree) and set(tree) == set(graph)
    for edge in body["edges"]:
        assert edge["weight"] == close(graph.edges[edge["u"], edge["v"]]["weight"])
    assert body["total_weight"] == close(networkx_total(graph))


# --- Đường chính với dữ liệu có sẵn ---


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200 and response.json() == {"status": "ok"}


def test_api_version_is_the_package_version() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert client.get("/openapi.json").json()["info"]["version"] == project["version"]


def test_points_are_the_built_in_provinces() -> None:
    body = client.get("/points").json()
    raw = json.loads((ROOT / "data/processed/provinces_points.json").read_text(encoding="utf-8"))
    assert set(body) == {"source", "method", "center", "points"}
    assert body["points"] == [{key: item[key] for key in ("code", "name", "lat", "lon")} for item in raw]
    assert len(raw) == 34 and {item["method"] for item in raw} == {body["method"]} == {"trụ sở"}
    assert body["center"] == 0 and body["points"][0]["name"] == "Hà Nội"
    assert "https://www.openstreetmap.org/copyright" in body["source"] and "ODbL" in body["source"]


@pytest.mark.parametrize("algorithm", ["kruskal", "prim"])
def test_built_in_mst_equals_networkx(algorithm: str) -> None:
    body = post("/mst", {"algorithm": algorithm}).json()
    assert len(body["edges"]) == 33
    assert body["total_weight"] == pytest.approx(2718.8588, abs=1e-4)
    assert body["algorithm"] == algorithm and body["unit"] == "km"
    assert body["points"] == client.get("/points").json()["points"]
    check_mst(body, {})


@pytest.mark.parametrize("algorithm", ["kruskal", "prim"])
def test_response_fields_and_step_log(algorithm: str) -> None:
    body = post("/mst", {"algorithm": algorithm}).json()
    assert set(body) == {
        "algorithm", "unit", "points", "edges", "total_weight", "comparisons", "skipped_edges", "steps"
    }
    steps = body["steps"]
    assert all(set(edge) == {"u", "v", "weight"} for edge in body["edges"])
    assert all(
        set(step) == {"step", "action", "u", "v", "weight", "mst_edges_count", "mst_weight", "detail"}
        for step in steps
    )
    accepted = [{key: step[key] for key in ("u", "v", "weight")} for step in steps if step["action"] == "accept"]
    assert accepted == body["edges"]
    skipped = [step for step in steps if step["action"] == {"kruskal": "skip_cycle", "prim": "skip_visited"}[algorithm]]
    assert len(skipped) == body["skipped_edges"]
    assert len(accepted) + len(skipped) == body["comparisons"]
    assert {step["action"] for step in steps} <= {"accept", "skip_cycle", "skip_visited", "stop_early"}
    assert [step["step"] for step in steps] == list(range(1, len(steps) + 1))
    assert (steps[-1]["mst_edges_count"], steps[-1]["mst_weight"]) == (33, body["total_weight"])


def test_kruskal_counts_from_the_contract() -> None:
    body = post("/mst", {}).json()
    assert (body["comparisons"], body["skipped_edges"]) == (122, 89)


def test_missing_fields_mean_the_documented_defaults() -> None:
    explicit: dict[str, Any] = {
        "points": None, "terrain_factor": 1.0, "cost_matrix": None, "forbidden_edges": [],
        "algorithm": "kruskal", "start": 0,
    }
    assert post("/mst", {}).json() == post("/mst", explicit).json()
    prim = {"algorithm": "prim"}  # chỉ Prim mới dùng start
    assert post("/mst", prim).json() == post("/mst", explicit | prim).json()


def check_built_in_points(source: Path, folder: Path) -> None:
    """Mã nằm ở `source`, lệnh chạy đứng ở `folder`: API vẫn phải đọc được 34 điểm."""
    code = "from fibernet_api.service import PROVINCES; print(len(PROVINCES))"
    done = subprocess.run(
        [sys.executable, "-B", "-c", code], cwd=folder, env={**os.environ, "PYTHONPATH": str(source)},
        capture_output=True, text=True, check=False,
    )
    assert done.stdout.strip() == "34", done.stderr


def test_runs_from_any_directory(tmp_path: Path) -> None:
    check_built_in_points(ROOT / "src", tmp_path)


def test_copy_installed_outside_the_project_finds_the_points(tmp_path: Path) -> None:
    """Cài không có -e thì mã nằm trong site-packages, không còn ở cạnh thư mục data/."""
    for package in ("fibernet", "fibernet_api"):
        shutil.copytree(ROOT / "src" / package, tmp_path / package)
    check_built_in_points(tmp_path, ROOT)


# --- Ý nghĩa của từng tham số ---


def test_terrain_factor_multiplies_distances() -> None:
    flat, hilly = (post("/mst", {"terrain_factor": k}).json()["total_weight"] for k in (1, 2.5))
    assert hilly == close(2.5 * flat)


@pytest.mark.parametrize("algorithm", ["kruskal", "prim"])
def test_cost_matrix_is_used_as_is(algorithm: str) -> None:
    request = {
        "points": [A, B, C], "cost_matrix": [[0, 1, 5], [1, 0, 2.5], [5, 2.5, 0]],
        "terrain_factor": 10, "algorithm": algorithm,
    }
    body = post("/mst", request).json()
    assert body["unit"] == "chi phí" and body["total_weight"] == 3.5
    assert body["edges"] == [{"u": 0, "v": 1, "weight": 1.0}, {"u": 1, "v": 2, "weight": 2.5}]


@pytest.mark.parametrize("algorithm", ["kruskal", "prim"])
def test_forbidden_edges_ignore_order_and_repeats(algorithm: str) -> None:
    free = post("/mst", {"algorithm": algorithm}).json()
    u, v = free["edges"][0]["u"], free["edges"][0]["v"]
    request = {"algorithm": algorithm, "forbidden_edges": [[v, u], [u, v], [v, u]]}
    body = post("/mst", request).json()
    assert (u, v) not in {(edge["u"], edge["v"]) for edge in body["edges"]}
    assert body == post("/mst", {"algorithm": algorithm, "forbidden_edges": [[u, v]]}).json()
    check_mst(body, request)


def test_prim_starts_from_the_requested_point() -> None:
    first = post("/mst", {"algorithm": "prim", "start": 33}).json()["steps"][0]
    assert 33 in (first["u"], first["v"])


def test_disconnecting_forbidden_edges_give_the_same_error_for_both_algorithms() -> None:
    names = [point["name"] for point in client.get("/points").json()["points"]]
    forbidden = [[32, other] for other in range(34) if other != 32]
    kruskal, prim = (
        errors_of(post("/mst", {"algorithm": algorithm, "forbidden_edges": forbidden}))
        for algorithm in ("kruskal", "prim")
    )
    assert kruskal == prim
    [(field, message)] = kruskal
    advice = "Hãy bỏ bớt tuyến bị cấm của điểm vừa nêu."
    assert field == "forbidden_edges" and message.endswith(f"Điểm bị cô lập: {names[32]}. {advice}")


@pytest.mark.parametrize("algorithm", ["kruskal", "prim"])
def test_largest_allowed_input(algorithm: str) -> None:
    chooser = random.Random(200)
    points = [  # mười điểm một vĩ độ: trùng một trong hai tọa độ thì vẫn là hai điểm
        {"code": f"{i}", "name": f"Điểm {i}", "lat": 8 + i // 10 * 0.8, "lon": chooser.uniform(102, 110)}
        for i in range(200)
    ]
    request = {"points": points, "algorithm": algorithm, "start": 199}
    check_mst(post("/mst", request).json(), request)


def test_many_isolated_points_are_summarized() -> None:
    everything = [list(pair) for pair in itertools.combinations(range(34), 2)]
    [(field, message)] = errors_of(post("/mst", {"forbidden_edges": everything}))
    assert field == "forbidden_edges" and "và 28 điểm khác" in message


# --- Luật kiểm tra dữ liệu vào ---

MST_RULES: list[tuple[dict[str, Any], str, str]] = [
    ({"points": 5}, "points", "không phải là danh sách"),
    ({"points": []}, "points", "[2, 200], nhận 0"),
    ({"points": [A]}, "points", "[2, 200], nhận 1"),
    ({"points": [{"code": f"{i}", "name": f"{i}", "lat": i / 10, "lon": 0} for i in range(201)]}, "points", "nhận 201"),
    ({"points": [A, 5]}, "points[1]", "đối tượng JSON"),
    ({"points": [A, B | {"tinh": 1}]}, "points[1].tinh", "Trường lạ"),
    ({"points": [A, {"name": "B", "lat": 11, "lon": 107}]}, "points[1].code", "bị thiếu"),
    ({"points": [A, B | {"code": 2}]}, "points[1].code", "chuỗi ký tự"),
    ({"points": [A, B | {"code": "  "}]}, "points[1].code", "để trống"),
    ({"points": [A, B | {"code": "x" * 21}]}, "points[1].code", "tối đa 20 ký tự, nhận 21"),
    ({"points": [A, B | {"code": " A "}]}, "points[1].code", "trùng với points[0]"),
    ({"points": [A, B | {"code": "\ud800"}]}, "points[1].code", "ký tự không hợp lệ"),
    ({"points": [A, {"code": "B", "lat": 11, "lon": 107}]}, "points[1].name", "bị thiếu"),
    ({"points": [A, B | {"name": ""}]}, "points[1].name", "để trống"),
    ({"points": [A, B | {"name": "x" * 81}]}, "points[1].name", "tối đa 80 ký tự, nhận 81"),
    ({"points": [A, B | {"name": "Điểm A"}]}, "points[1].name", "trùng với points[0]"),
    ({"points": [A, B | {"name": unicodedata.normalize("NFD", "Điểm A")}]}, "points[1].name", "trùng với points[0]"),
    ({"points": [A, {"code": "B", "name": "B", "lon": 107}]}, "points[1].lat", "bị thiếu"),
    ({"points": [A, B | {"lat": None}]}, "points[1].lat", "không phải là số"),
    ({"points": [A, B | {"lat": "11"}]}, "points[1].lat", "không phải là số"),
    ({"points": [A, B | {"lat": True}]}, "points[1].lat", "không phải là số"),
    ({"points": [A, B | {"lat": math.nan}]}, "points[1].lat", "hữu hạn"),
    ({"points": [A, B | {"lat": 10**400}]}, "points[1].lat", "hữu hạn"),
    ({"points": [A, B | {"lat": -90.5}]}, "points[1].lat", "[-90, 90], nhận -90.5"),
    ({"points": [A, B | {"lon": 180.5}]}, "points[1].lon", "[-180, 180], nhận 180.5"),
    ({"points": [A, B | {"lon": -math.inf}]}, "points[1].lon", "hữu hạn"),
    ({"points": [A, B | {"lat": 10.000004, "lon": 105.999996}]}, "points[1]", "Tọa độ trùng với points[0]"),
    ({"points": [A | {"lon": 180}, B | {"lat": A["lat"], "lon": -180}]}, "points[1]", "Tọa độ trùng với points[0]"),
    ({"points": [A | {"lat": 90}, B | {"lat": 90}]}, "points[1]", "Tọa độ trùng với points[0]"),  # cực: kinh độ nào cũng là một điểm
    ({"terrain_factor": 0.99}, "terrain_factor", "[1, 10], nhận 0.99"),
    ({"terrain_factor": 10.01}, "terrain_factor", "[1, 10], nhận 10.01"),
    ({"terrain_factor": "2"}, "terrain_factor", "không phải là số"),
    ({"terrain_factor": None}, "terrain_factor", "không phải là số"),
    ({"terrain_factor": math.nan}, "terrain_factor", "hữu hạn"),
    ({"terrain_factor": math.inf}, "terrain_factor", "hữu hạn"),
    ({"points": [A, B], "cost_matrix": 5}, "cost_matrix", "không phải là danh sách"),
    ({"points": [A, B], "cost_matrix": [[0, 1]]}, "cost_matrix", "đúng 2 dòng, nhận 1"),
    ({"points": [A, B], "cost_matrix": [[0, 1], 5]}, "cost_matrix[1]", "không phải là danh sách"),
    ({"points": [A, B], "cost_matrix": [[0, 1], [1]]}, "cost_matrix[1]", "đúng 2 ô, nhận 1"),
    ({"points": [A, B], "cost_matrix": [[0, "1"], [1, 0]]}, "cost_matrix[0][1]", "không phải là số"),
    ({"points": [A, B], "cost_matrix": [[0, 1], [math.nan, 0]]}, "cost_matrix[1][0]", "hữu hạn"),
    ({"points": [A, B], "cost_matrix": [[0, 1], [-1, 0]]}, "cost_matrix[1][0]", "lớn hơn hoặc bằng 0, nhận -1"),
    ({"points": [A, B], "cost_matrix": [[0, 1], [1, 3]]}, "cost_matrix[1][1]", "bằng 0, nhận 3"),
    ({"points": [A, B], "cost_matrix": [[0, 1], [2, 0]]}, "cost_matrix[0][1]", "đối xứng"),
    (
        {"points": [A, B, C], "cost_matrix": [[0, 1e308, 1e308], [1e308, 0, 1e308], [1e308, 1e308, 0]]},
        "cost_matrix", "vượt giới hạn",
    ),
    ({"forbidden_edges": None}, "forbidden_edges", "không phải là danh sách"),
    ({"forbidden_edges": [5]}, "forbidden_edges[0]", "cặp chỉ số"),
    ({"forbidden_edges": [[0, 1], [0]]}, "forbidden_edges[1]", "cặp chỉ số"),
    ({"forbidden_edges": [[0, 1, 2]]}, "forbidden_edges[0]", "cặp chỉ số"),
    ({"forbidden_edges": [[0, 34]]}, "forbidden_edges[0]", "[0, 33], nhận 34"),
    ({"forbidden_edges": [[-1, 0]]}, "forbidden_edges[0]", "[0, 33], nhận -1"),
    ({"forbidden_edges": [[0, 1.5]]}, "forbidden_edges[0]", "số nguyên"),
    ({"forbidden_edges": [[0, True]]}, "forbidden_edges[0]", "số nguyên"),
    ({"forbidden_edges": [[3, 3]]}, "forbidden_edges[0]", "khác nhau"),
    ({"points": [A, B], "forbidden_edges": [[1, 0]]}, "forbidden_edges", "cô lập: Điểm B"),
    ({"algorithm": "dijkstra"}, "algorithm", '"kruskal" hoặc "prim"'),
    ({"algorithm": ["prim"]}, "algorithm", '"kruskal" hoặc "prim"'),
    ({"start": -1}, "start", "[0, 33], nhận -1"),
    ({"start": 34}, "start", "[0, 33], nhận 34"),
    ({"points": [A, B], "start": 2, "algorithm": "prim"}, "start", "[0, 1], nhận 2"),
    ({"start": "0"}, "start", "số nguyên"),
    ({"forbiden_edges": []}, "forbiden_edges", "Trường lạ"),
    ({"\ud800" + "x" * 5000: 1}, "?" + "x" * 99, "Trường lạ"),
]


@pytest.mark.parametrize(("request_body", "field", "text"), MST_RULES, ids=lambda value: str(value)[:40])
def test_mst_rule(request_body: dict[str, Any], field: str, text: str) -> None:
    """Mỗi lỗi đơn lẻ báo đúng một dòng, đúng chỗ, không kéo theo lỗi dây chuyền."""
    [(got_field, message)] = errors_of(post("/mst", request_body))
    assert got_field == field and text in message


def test_swapped_coordinates_message_matches_the_contract() -> None:
    response = post("/mst", {"points": [A, B, C | {"lat": 105.7, "lon": 21.0}]})
    message = "Vĩ độ phải nằm trong [-90, 90], nhận 105.7. Có thể đã đảo vĩ độ và kinh độ."
    assert response.json() == {"errors": [{"field": "points[2].lat", "message": message}]}
    for wrong in ({"lon": 200}, {"lat": 181}):  # số này đảo lại cũng không thành tọa độ đúng
        assert "đảo" not in errors_of(post("/mst", {"points": [A | wrong, B]}))[0][1]


def test_mst_reports_every_error_at_once() -> None:
    request = {
        "points": [7, A | {"lat": 105.7}, A | {"name": ""}, C | {"lon": "x"}],  # phần tử hỏng không che lỗi phía sau
        "terrain_factor": 0.5,
        "cost_matrix": [[0, 1, 2, 3], [1, 0, -3, 4], [2, 3, 0, 5], [9, 4, 5, 1]],
        "forbidden_edges": [[1], [0, 9]],
        "algorithm": "bfs",
        "start": 4,
        "la": 1,
    }
    assert sorted(field for field, _ in errors_of(post("/mst", request))) == sorted([
        "la", "points[0]", "points[1].lat", "points[2].name", "points[2].code", "points[3].lon", "terrain_factor",
        "cost_matrix[1][2]", "cost_matrix[0][3]", "cost_matrix[3][3]", "forbidden_edges[0]", "forbidden_edges[1]",
        "algorithm", "start",
    ])


def test_disconnection_is_reported_together_with_other_errors() -> None:
    request = {"points": [A, B], "forbidden_edges": [[0, 1]], "terrain_factor": 0, "la": 1}
    assert {field for field, _ in errors_of(post("/mst", request))} == {"la", "terrain_factor", "forbidden_edges"}


def test_at_most_50_errors() -> None:
    points = [{"code": f"{i}", "name": f"{i}", "lat": 91 + i, "lon": 200 + i} for i in range(200)]
    assert len(errors_of(post("/mst", {"points": points}))) == 50


BAD_BODIES = {
    "rỗng": b"",
    "JSON hỏng": b'{"points": ',
    "null": b"null",
    "danh sách": b"[]",
    "số": b"5",
    "chuỗi": b'"abc"',
    "NaN trần": b"NaN",
    "không phải UTF-8": b'{"algorithm": "\xff"}',
    "lồng quá sâu": b"[" * 200_000,
    "số quá dài": b"1" * 5000,
}


@pytest.mark.parametrize("path", ["/mst", "/failures"])
@pytest.mark.parametrize("content", BAD_BODIES.values(), ids=BAD_BODIES.keys())
def test_bad_body(path: str, content: bytes) -> None:
    assert [field for field, _ in errors_of(client.post(path, content=content, headers=JSON_HEADERS))] == ["body"]


@pytest.mark.parametrize("path", ["/mst", "/failures"])
def test_body_without_json_content_type_says_what_to_send(path: str) -> None:
    [(field, message)] = errors_of(client.post(path, content=b"{}"))
    assert field == "body" and "Content-Type: application/json" in message


def test_other_http_errors_are_vietnamese_too(monkeypatch: pytest.MonkeyPatch) -> None:
    assert client.get("/khong-co").status_code == 404
    assert client.get("/khong-co").json()["errors"][0]["message"] == "API không có địa chỉ này."
    wrong_method = client.get("/mst")
    assert (wrong_method.status_code, wrong_method.headers["allow"]) == (405, "POST")
    assert wrong_method.json()["errors"][0]["message"] == "Địa chỉ này không nhận phương thức vừa gọi."
    monkeypatch.setattr(service, "solve_mst", lambda request: 1 / 0)
    crash = post("/mst", {})
    assert crash.status_code == 500 and crash.json()["errors"][0]["message"] == "Lỗi bên trong máy chủ API."


# --- /failures ---


def edge(u: Any, v: Any, weight: Any = 1.0) -> dict[str, Any]:
    return {"u": u, "v": v, "weight": weight}


NETWORK = {"num_points": 3, "center": 0, "edges": [edge(0, 1), edge(1, 2)]}


def without(key: str) -> dict[str, Any]:
    return {name: value for name, value in NETWORK.items() if name != key}


def networkx_failures(request: dict[str, Any]) -> dict[str, Any]:
    """Tính lại bằng thành phần liên thông của networkx."""
    graph = nx.Graph((e["u"], e["v"]) for e in request["edges"])
    failures = []
    for u, v in [(e["u"], e["v"]) for e in request["edges"]]:
        graph.remove_edge(u, v)
        lost = sorted(set(graph) - nx.node_connected_component(graph, request["center"]))
        graph.add_edge(u, v)
        failures.append({"u": u, "v": v, "lost_count": len(lost), "lost": lost})
    worst = max(failure["lost_count"] for failure in failures)
    return {"center": request["center"], "worst_lost_count": worst, "failures": failures}


def test_failures_worked_by_hand() -> None:
    """Tam giác 0-1-2 nối đuôi 2-3-4, trung tâm 1: chỉ hai tuyến đuôi gây mất điểm."""
    request = {"num_points": 5, "center": 1, "edges": [edge(4, 3), edge(0, 1), edge(1, 2), edge(2, 0), edge(2, 3)]}
    response = post("/failures", request)
    assert response.status_code == 200
    assert response.json() == {
        "center": 1,
        "worst_lost_count": 2,
        "failures": [
            {"u": 4, "v": 3, "lost_count": 1, "lost": [4]},
            {"u": 0, "v": 1, "lost_count": 0, "lost": []},
            {"u": 1, "v": 2, "lost_count": 0, "lost": []},
            {"u": 2, "v": 0, "lost_count": 0, "lost": []},
            {"u": 2, "v": 3, "lost_count": 2, "lost": [3, 4]},
        ],
    }


@pytest.mark.parametrize("algorithm", ["kruskal", "prim"])
def test_failures_of_the_built_in_tree(algorithm: str) -> None:
    edges = post("/mst", {"algorithm": algorithm}).json()["edges"]
    request = {"num_points": 34, "edges": edges, "center": 0}
    body = post("/failures", request).json()
    assert body == networkx_failures(request)
    assert all(failure["lost_count"] >= 1 for failure in body["failures"])  # cây khung: tuyến nào cũng là cầu


def test_failures_of_a_large_network_with_cycles() -> None:
    chooser = random.Random(31)
    pairs = {(chooser.randrange(i), i) for i in range(1, 200)}
    while len(pairs) < 260:
        u, v = sorted(chooser.sample(range(200), 2))
        pairs.add((u, v))
    request = {"num_points": 200, "edges": [edge(u, v) for u, v in sorted(pairs)], "center": 57}
    assert post("/failures", request).json() == networkx_failures(request)


FAILURES_RULES: list[tuple[dict[str, Any], str, str]] = [
    (without("num_points"), "num_points", "bị thiếu"),
    (NETWORK | {"num_points": 1, "edges": []}, "num_points", "[2, 200], nhận 1"),
    (NETWORK | {"num_points": 201}, "num_points", "[2, 200], nhận 201"),
    (NETWORK | {"num_points": 3.0}, "num_points", "số nguyên"),
    (without("center"), "center", "bị thiếu"),
    (NETWORK | {"center": -1}, "center", "[0, 2], nhận -1"),
    (NETWORK | {"center": 3}, "center", "[0, 2], nhận 3"),
    (without("edges"), "edges", "bị thiếu"),
    (NETWORK | {"edges": {}}, "edges", "không phải là danh sách"),
    (NETWORK | {"edges": []}, "edges", "không liên thông"),
    (NETWORK | {"edges": [edge(0, 1)]}, "edges", "bị tách rời: 2."),
    (NETWORK | {"edges": [edge(0, 1), 5]}, "edges[1]", "đối tượng JSON"),
    (NETWORK | {"edges": [edge(0, 1), edge(1, 2) | {"km": 1}]}, "edges[1].km", "Trường lạ"),
    (NETWORK | {"edges": [edge(0, 1), {"v": 2, "weight": 1}]}, "edges[1].u", "bị thiếu"),
    (NETWORK | {"edges": [edge(0, 1), edge(3, 2)]}, "edges[1].u", "[0, 2], nhận 3"),
    (NETWORK | {"edges": [edge(0, 1), edge(1, "2")]}, "edges[1].v", "số nguyên"),
    (NETWORK | {"edges": [edge(0, 1), edge(1, 2, None)]}, "edges[1].weight", "không phải là số"),
    (NETWORK | {"edges": [edge(0, 1), edge(1, 2, math.nan)]}, "edges[1].weight", "hữu hạn"),
    (NETWORK | {"edges": [edge(0, 1), edge(1, 2), edge(2, 2)]}, "edges[2]", "khác nhau"),
    (NETWORK | {"edges": [edge(0, 1), edge(1, 2), edge(1, 0)]}, "edges[2]", "trùng với edges[0]"),
    (NETWORK | {"points": []}, "points", "Trường lạ"),
]


@pytest.mark.parametrize(("request_body", "field", "text"), FAILURES_RULES, ids=lambda value: str(value)[:40])
def test_failures_rule(request_body: dict[str, Any], field: str, text: str) -> None:
    [(got_field, message)] = errors_of(post("/failures", request_body))
    assert got_field == field and text in message


def test_failures_reports_every_error_at_once() -> None:
    request = {
        "num_points": 4, "center": 9, "la": 1,
        "edges": [edge(0, 1), edge(1, 0), edge(2, 2, "x")],
    }
    assert sorted(field for field, _ in errors_of(post("/failures", request))) == sorted([
        "la", "center", "edges[1]", "edges[2]", "edges[2].weight", "edges",
    ])
    broken = request | {"edges": [5, edge(9, 1), edge(2, 2)]}  # phần tử hỏng không che lỗi phía sau
    assert {"edges[0]", "edges[1].u", "edges[2]"} <= {field for field, _ in errors_of(post("/failures", broken))}


# --- Phần mô tả thân yêu cầu ở /docs ---


def described(path: str) -> dict[str, Any]:
    operation = client.get("/openapi.json").json()["paths"][path]["post"]
    schema: dict[str, Any] = operation["requestBody"]["content"]["application/json"]["schema"]
    return schema


@pytest.mark.parametrize("path", ["/mst", "/plans", "/failures"])
def test_docs_list_the_fields_the_api_takes(path: str) -> None:
    schema = described(path)
    [example] = schema["examples"]
    assert post(path, example).status_code == 200
    [(_, message)] = errors_of(post(path, example | {"la": 1}))
    assert message == f"Trường lạ. Chỉ nhận: {', '.join(schema['properties'])}."
    for name, field in schema["properties"].items():
        assert field["type"] and field["description"], name
        answer = post(path, {key: value for key, value in example.items() if key != name})
        assert (answer.status_code == 422) == (name in schema["required"]), name


@pytest.mark.parametrize(
    ("path", "field", "request_with"),
    [
        ("/mst", "terrain_factor", lambda value: {"terrain_factor": value}),
        (
            "/mst", "points",
            lambda size: {"points": [A | {"code": f"{i}", "name": f"{i}", "lat": i / 9} for i in range(size)]},
        ),
        ("/mst", "points[1].code", lambda size: {"points": [A, B | {"code": "x" * size}]}),
        ("/mst", "points[1].name", lambda size: {"points": [A, B | {"name": "x" * size}]}),
        ("/mst", "points[1].lat", lambda value: {"points": [A, B | {"lat": value}]}),
        ("/mst", "points[1].lon", lambda value: {"points": [A, B | {"lon": value}]}),
        ("/mst", "forbidden_edges[0]", lambda size: {"forbidden_edges": [[0, 3, 5][:size]]}),
        ("/plans", "extra_links", lambda value: {"extra_links": value}),
        ("/plans", "max_ports", lambda value: {"max_ports": value}),
        ("/failures", "num_points", lambda value: NETWORK | {"num_points": value}),
    ],
)
def test_docs_give_the_range_the_api_enforces(
    path: str, field: str, request_with: Callable[[int], dict[str, Any]]
) -> None:
    schema = described(path)
    for name in re.findall(r"\w+", field):
        schema = schema["items"] if name.isdigit() else schema["properties"][name]
    limits = (("minimum", "maximum"), ("minLength", "maxLength"), ("minItems", "maxItems"))
    least, most = next(pair for pair in limits if pair[0] in schema)
    low, high = round(schema[least]), round(schema[most])
    for value, allowed in ((low, True), (low - 1, False), (high, True), (high + 1, False)):
        response = post(path, request_with(value))
        rejected = response.status_code == 422 and field in dict(errors_of(response))
        assert rejected != allowed, value


# --- Dữ liệu ngẫu nhiên ---


def labels(count: int, max_length: int) -> st.SearchStrategy[list[str]]:
    """Mã hoặc tên bất kỳ mà hợp đồng chấp nhận: không rỗng, không trùng, không quá dài."""
    text = st.text(st.characters(exclude_categories=["Cs"]), min_size=1, max_size=max_length)
    clean = text.map(lambda value: unicodedata.normalize("NFC", value).strip())
    fits = clean.filter(lambda value: 0 < len(value) <= max_length)
    return st.lists(fits, min_size=count, max_size=count, unique=True)


@st.composite
def mst_requests(draw: st.DrawFn) -> dict[str, Any]:
    """Yêu cầu /mst hợp lệ, có khi cấm đủ tuyến để tách rời mạng."""
    coords = draw(st.lists(
        st.tuples(st.floats(-90, 90), st.floats(-180, 180)), min_size=2, max_size=8,
        # Cùng luật trùng tọa độ với API: kinh độ 180 và -180 là một, ở hai cực thì mọi kinh độ là một.
        unique_by=lambda point: (
            round(point[0], 5), 0.0 if abs(round(point[0], 5)) == 90 else round(point[1], 5) % 360
        ),
    ))
    n = len(coords)
    pairs = [list(pair) for pair in itertools.combinations(range(n), 2)]
    forbidden = draw(st.lists(st.sampled_from(pairs).flatmap(st.permutations), max_size=len(pairs)))
    if draw(st.integers(0, 3)) == 0:
        alone = draw(st.integers(0, n - 1))
        forbidden += [pair for pair in pairs if alone in pair]
    matrix = None
    if draw(st.booleans()):
        cost = st.integers(0, 9) | st.floats(0, 1e6) | st.floats(0, sys.float_info.max)
        matrix = [[0.0] * n for _ in range(n)]
        for u, v in pairs:
            matrix[u][v] = matrix[v][u] = draw(cost)
    return {
        "points": [
            {"code": code, "name": name, "lat": lat, "lon": lon}
            for code, name, (lat, lon) in zip(draw(labels(n, 20)), draw(labels(n, 80)), coords, strict=True)
        ],
        "terrain_factor": draw(st.floats(1, 10)),
        "cost_matrix": matrix,
        "forbidden_edges": forbidden,
        "algorithm": draw(st.sampled_from(["kruskal", "prim"])),
        "start": draw(st.integers(0, n - 1)),
    }


@settings(max_examples=300, deadline=None)
@given(request=mst_requests())
def test_random_valid_mst_requests(request: dict[str, Any]) -> None:
    response = post("/mst", request)
    graph = allowed_graph(request["points"], request)
    if not nx.is_connected(graph):
        assert response.status_code == 422
        [error] = response.json()["errors"]
        assert error["field"] == "forbidden_edges"
        *smaller, largest = sorted(nx.connected_components(graph), key=len)
        if len(smaller[-1]) < len(largest):  # hai cụm lớn bằng nhau thì gọi bên nào là bị cô lập cũng đúng
            first_isolated = request["points"][min(set(graph) - largest)]["name"]
            assert error["message"].split("Điểm bị cô lập: ", 1)[1].startswith(first_isolated)
    elif math.isinf(networkx_total(graph)):
        assert [field for field, _ in errors_of(response)] == ["cost_matrix"]
    else:
        assert response.status_code == 200, response.text[:300]
        assert response.json()["points"] == request["points"]
        check_mst(response.json(), request)


@st.composite
def connected_networks(draw: st.DrawFn) -> dict[str, Any]:
    """Cây ngẫu nhiên cộng thêm vài tuyến tạo chu trình, xáo thứ tự và chiều."""
    n = draw(st.integers(2, 12))
    tree = {(draw(st.integers(0, i - 1)), i) for i in range(1, n)}
    extra = draw(st.sets(st.sampled_from(list(itertools.combinations(range(n), 2))), max_size=n))
    pairs = draw(st.permutations(sorted(tree | extra)))
    return {
        "num_points": n,
        "center": draw(st.integers(0, n - 1)),
        "edges": [edge(v, u) if draw(st.booleans()) else edge(u, v) for u, v in pairs],
    }


@settings(max_examples=300, deadline=None)
@given(request=connected_networks())
def test_random_failures_equal_networkx(request: dict[str, Any]) -> None:
    response = post("/failures", request)
    assert response.status_code == 200, response.text[:300]
    assert response.json() == networkx_failures(request)
    harmful = {frozenset((f["u"], f["v"])) for f in response.json()["failures"] if f["lost"]}
    bridges = nx.bridges(nx.Graph((e["u"], e["v"]) for e in request["edges"]))
    assert harmful == {frozenset(bridge) for bridge in bridges}


ANY_JSON = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats() | st.text(),
    lambda inner: st.lists(inner, max_size=4) | st.dictionaries(st.text(max_size=5), inner, max_size=4),
    max_leaves=12,
)
SMALL = st.integers(-1, 4)
POINT = st.fixed_dictionaries({}, optional={key: ANY_JSON for key in ("code", "name", "lat", "lon")})
EDGE = st.fixed_dictionaries({}, optional={"u": SMALL | ANY_JSON, "v": SMALL | ANY_JSON, "weight": ANY_JSON})
FIELDS: dict[str, dict[str, st.SearchStrategy[Any]]] = {
    "/mst": {
        "points": st.none() | st.lists(POINT, max_size=4),
        "terrain_factor": st.floats(0, 11),
        "cost_matrix": st.none() | st.lists(st.lists(SMALL, max_size=4), max_size=4),
        "forbidden_edges": st.lists(st.lists(SMALL, max_size=3), max_size=4),
        "algorithm": st.sampled_from(["kruskal", "prim"]),
        "start": SMALL,
    },
    "/failures": {"num_points": SMALL, "center": SMALL, "edges": st.lists(EDGE, max_size=5)},
}


@pytest.mark.parametrize("path", FIELDS)
@settings(max_examples=400, deadline=None)
@given(data=st.data())
def test_any_json_is_answered_or_explained(path: str, data: st.DataObject) -> None:
    """Kiểu dữ liệu sai cỡ nào cũng chỉ ra 200 hoặc 422 đúng khung, không bao giờ 500."""
    known = st.fixed_dictionaries({}, optional={name: usual | ANY_JSON for name, usual in FIELDS[path].items()})
    response = post(path, data.draw(known | ANY_JSON))
    if response.status_code != 200:
        errors_of(response)


@pytest.mark.parametrize("path", FIELDS)
@settings(max_examples=100, deadline=None)
@given(content=st.binary(max_size=60))
def test_any_bytes_are_answered_or_explained(path: str, content: bytes) -> None:
    response = client.post(path, content=content, headers=JSON_HEADERS)
    if response.status_code != 200:
        errors_of(response)
