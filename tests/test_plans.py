"""Kiểm thử POST /plans; mọi số đo của từng phương án được tính lại độc lập bằng networkx."""

from __future__ import annotations

import json
from collections.abc import Callable
from itertools import combinations
from pathlib import Path
from typing import Any

import networkx as nx
import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from fibernet_api import service
from fibernet_api.main import app

IDS = ["tree", "extra", "redundant", "ports"]
THREE = [
    {"code": "A", "name": "Điểm A", "lat": 10.0, "lon": 106.0},
    {"code": "B", "name": "Điểm B", "lat": 11.0, "lon": 107.0},
    {"code": "C", "name": "Điểm C", "lat": 12.0, "lon": 108.5},
]
FOUR = [*THREE, {"code": "D", "name": "Điểm D", "lat": 13.0, "lon": 107.0}]


def post(body: dict[str, Any]) -> Any:
    return TestClient(app).post("/plans", json=body)


def solve(body: dict[str, Any]) -> Any:
    response = post(body)
    assert response.status_code == 200, response.text
    return response.json()


def check(answer: dict[str, Any]) -> dict[str, Any]:
    """Đối chứng từng phương án; trả các phương án theo id."""
    n, center = len(answer["points"]), answer["center"]
    assert [plan["id"] for plan in answer["plans"]] == IDS
    plans = {plan["id"]: plan for plan in answer["plans"]}
    for plan in answer["plans"]:
        edges = plan["edges"]
        if plan["problem"]:
            numbers = (plan["total_weight"], plan["worst_lost_count"], plan["bridges"], plan["max_ports_used"])
            assert not edges and plan["worst_edge"] is None and numbers == (0, 0, 0, 0)
            continue
        graph = nx.Graph([(edge["u"], edge["v"]) for edge in edges])
        assert graph.number_of_nodes() == n and graph.number_of_edges() == len(edges) and nx.is_connected(graph)
        lost = []
        for edge in edges:
            graph.remove_edge(edge["u"], edge["v"])
            lost.append(n - len(nx.node_connected_component(graph, center)))
            graph.add_edge(edge["u"], edge["v"])
        worst = max(lost)
        assert plan["total_weight"] == pytest.approx(sum(edge["weight"] for edge in edges))
        assert plan["worst_lost_count"] == worst
        assert plan["worst_edge"] == (lost.index(worst) if worst else None)
        assert plan["bridges"] == len(list(nx.bridges(graph)))
        assert plan["max_ports_used"] == max(degree for _, degree in graph.degree())

    tree, extra, redundant, ports = (plans[name] for name in IDS)
    pairs = {name: {(edge["u"], edge["v"]) for edge in plan["edges"]} for name, plan in plans.items()}
    assert len(tree["edges"]) == n - 1 and tree["bridges"] == n - 1
    assert pairs["tree"] <= pairs["extra"] and len(pairs["extra"] - pairs["tree"]) <= answer["extra_links"]
    assert answer["worst_lost_floor"] <= extra["worst_lost_count"] <= tree["worst_lost_count"]
    if not redundant["problem"]:
        assert (redundant["worst_lost_count"], redundant["bridges"]) == (0, 0)
    if not ports["problem"]:
        assert len(ports["edges"]) == n - 1 and ports["max_ports_used"] <= answer["max_ports"]
    return plans


def test_built_in_points_give_the_four_plans() -> None:
    answer = solve({})
    assert (answer["unit"], answer["center"], answer["extra_links"], answer["max_ports"]) == ("km", 0, 2, 2)
    plans = check(answer)
    mst = TestClient(app).post("/mst", json={}).json()
    assert plans["tree"]["edges"] == mst["edges"] and plans["tree"]["total_weight"] == mst["total_weight"]
    assert all(plan["problem"] is None for plan in plans.values())
    found = [(len(p["edges"]), round(p["total_weight"], 2), p["worst_lost_count"]) for p in plans.values()]
    assert found == [(33, 2718.86, 21), (35, 4109.93, 1), (34, 4216.91, 0), (33, 2983.56, 21)]


@pytest.mark.parametrize(
    ("extra_links", "added", "total", "worst"),
    [(0, 0, 2718.86, 21), (1, 1, 3982.47, 2), (3, 3, 4546.56, 0), (20, 3, 4546.56, 0)],
)
def test_extra_links_may_add_fewer_than_allowed(extra_links: int, added: int, total: float, worst: int) -> None:
    plan = check(solve({"extra_links": extra_links}))["extra"]
    assert (len(plan["edges"]) - 33, round(plan["total_weight"], 2), plan["worst_lost_count"]) == (added, total, worst)


def test_port_limit_three_and_another_center() -> None:
    answer = solve({"max_ports": 3, "center": 5})
    assert answer["center"] == 5
    assert round(check(answer)["ports"]["total_weight"], 2) == 2731.91


def test_own_points_default_to_the_first_center() -> None:
    answer = solve({"points": FOUR, "center": None})
    assert answer["center"] == 0
    check(answer)


def test_two_points_cannot_have_a_backup() -> None:
    plans = check(solve({"points": THREE[:2]}))
    assert "Điểm A – Điểm B" in plans["redundant"]["problem"]
    assert plans["ports"]["problem"] is None and plans["extra"]["worst_lost_count"] == 1


def test_forbidden_links_can_leave_two_plans_unbuildable() -> None:
    # Chỉ còn hình sao quanh Điểm A: không có đường dự phòng, và 2 cổng không đủ cho tâm sao.
    plans = check(solve({"points": FOUR, "forbidden_edges": [[1, 2], [1, 3], [2, 3]]}))
    assert "Điểm A – Điểm " in plans["redundant"]["problem"]
    assert "2 cổng" in plans["ports"]["problem"] and "Điểm A" in plans["ports"]["problem"]
    assert plans["tree"]["problem"] is None and plans["extra"]["problem"] is None


def test_cost_matrix_is_the_weight() -> None:
    matrix = [[0, 1, 5, 2], [1, 0, 1, 5], [5, 1, 0, 1], [2, 5, 1, 0]]
    answer = solve({"points": FOUR, "cost_matrix": matrix, "terrain_factor": 3})
    assert answer["unit"] == "chi phí"
    plans = check(answer)
    assert plans["tree"]["total_weight"] == 3 and plans["redundant"]["total_weight"] == 5


@pytest.mark.parametrize("matrix_value", [1e308, 1.7e308])
def test_huge_costs_are_reported_not_crashed(matrix_value: float) -> None:
    matrix = [[0 if i == j else matrix_value for j in range(3)] for i in range(3)]
    response = post({"points": THREE, "cost_matrix": matrix})
    assert response.status_code == 422
    assert response.json() == TestClient(app).post("/mst", json={"points": THREE, "cost_matrix": matrix}).json()


def test_huge_costs_outside_the_tree_are_reported_too() -> None:
    # Cây khung còn tính được, nhưng tổng của cả đồ thị trong lõi thì không.
    matrix = [[0 if i == j else 1 if 0 in (i, j) else 1e308 for j in range(4)] for i in range(4)]
    response = post({"points": FOUR, "cost_matrix": matrix})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "cost_matrix"


def test_every_error_is_reported_at_once() -> None:
    body = {"terrain_factor": 0, "center": 34, "extra_links": 21, "max_ports": 1, "algorithm": "prim"}
    response = post(body)
    assert response.status_code == 422
    fields = {error["field"] for error in response.json()["errors"]}
    assert fields == {"terrain_factor", "center", "extra_links", "max_ports", "algorithm"}


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"extra_links": -1}, "extra_links"),
        ({"extra_links": 2.5}, "extra_links"),
        ({"extra_links": None}, "extra_links"),
        ({"max_ports": 200}, "max_ports"),
        ({"max_ports": True}, "max_ports"),
        ({"center": -1}, "center"),
        ({"center": "0"}, "center"),
        ({"points": THREE, "forbidden_edges": [[0, 1], [0, 2]]}, "forbidden_edges"),
    ],
)
def test_each_bad_value_names_its_field(body: dict[str, Any], field: str) -> None:
    response = post(body)
    assert response.status_code == 422
    assert [error["field"] for error in response.json()["errors"]] == [field]


@pytest.mark.parametrize("content", [b"", b"[]"])
def test_bad_body(content: bytes) -> None:
    response = TestClient(app).post("/plans", content=content, headers={"Content-Type": "application/json"})
    assert response.status_code == 422 and response.json()["errors"]


@st.composite
def requests(draw: st.DrawFn) -> dict[str, Any]:
    places = draw(st.lists(st.tuples(st.integers(9, 22), st.integers(103, 109)), min_size=2, max_size=9, unique=True))
    n = len(places)
    points = [{"code": f"{i}", "name": f"P{i}", "lat": lat, "lon": lon} for i, (lat, lon) in enumerate(places)]
    # Giữ đường 0 - 1 - ... để đồ thị được phép luôn liên thông.
    spare = [[u, v] for u, v in combinations(range(n), 2) if v - u > 1]
    forbidden = draw(st.lists(st.sampled_from(spare), unique_by=tuple)) if spare else []
    return {
        "points": points,
        "forbidden_edges": forbidden,
        "center": draw(st.integers(0, n - 1)),
        "extra_links": draw(st.integers(0, 4)),
        "max_ports": draw(st.integers(2, 4)),
    }


@settings(max_examples=150, deadline=None)
@given(requests())
def test_random_networks_match_networkx(body: dict[str, Any]) -> None:
    answer = solve(body)
    plans = check(answer)
    banned = {tuple(pair) for pair in body["forbidden_edges"]}
    for plan in answer["plans"]:
        assert not banned & {(min(e["u"], e["v"]), max(e["u"], e["v"])) for e in plan["edges"]}
    graph = nx.complete_graph(len(body["points"]))
    graph.remove_edges_from(banned)
    assert bool(plans["redundant"]["problem"]) == nx.has_bridges(graph)


def broken(change: Callable[[list[dict[str, Any]]], Any]) -> str:
    records = json.loads(service.DATA_FILE.read_text(encoding="utf-8"))
    change(records)
    return json.dumps(records, ensure_ascii=False)


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (lambda: None, "không mở được tệp"),
        (lambda: '[{"code": "01",', "JSON hợp lệ"),
        (lambda: broken(lambda records: records[3].pop("lat")), "thiếu trường 'lat'"),
        (lambda: broken(lambda records: records[3].update(lat=None)), "sai kiểu"),
        (lambda: broken(lambda records: records.pop()), "34"),
        (lambda: broken(lambda records: records[0].update(name="Khác")), "Hà Nội"),
    ],
    ids=["thiếu tệp", "JSON cụt", "thiếu trường", "sai kiểu", "thiếu tỉnh", "thiếu Hà Nội"],
)
def test_broken_point_set_says_how_to_get_it_back(
    tmp_path: Path, content: Callable[[], str | None], reason: str
) -> None:
    path = tmp_path / "provinces_points.json"
    if (text := content()) is not None:
        path.write_text(text, encoding="utf-8")
    with pytest.raises(RuntimeError) as caught:
        service.load_built_in_points(path)
    message = str(caught.value)
    assert str(path) in message and reason in message and "git restore" in message
    assert caught.value.__cause__ is not None
