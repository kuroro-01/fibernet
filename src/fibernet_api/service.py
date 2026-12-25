"""Dữ liệu có sẵn và phép tính của API, gọi thẳng thư viện lõi."""
from __future__ import annotations

import math
from collections import deque
from pathlib import Path

from fibernet.geo import Province, load_provinces_json
from fibernet.mst import Edge, build_complete_graph_edges, kruskal_mst, prim_mst
from fibernet_api import schemas
from fibernet_api.validation import FailuresRequest, InputErrors, MstRequest

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "provinces_points.json"
SOURCE = "© những người đóng góp OpenStreetMap (ODbL), truy cập 2026-12-24"

PROVINCES = load_provinces_json(DATA_FILE)
CENTER = next(i for i, province in enumerate(PROVINCES) if province.name == "Hà Nội")


def _public(points: list[Province]) -> list[schemas.Point]:
    return [schemas.Point(code=p.code, name=p.name, lat=p.lat, lon=p.lon) for p in points]


def built_in_points() -> schemas.PointsResponse:
    """34 tỉnh, thành có sẵn cùng nguồn và phương pháp lấy tọa độ."""
    return schemas.PointsResponse(
        source=SOURCE, method=PROVINCES[CENTER].method, center=CENTER, points=_public(PROVINCES)
    )


def solve_mst(request: MstRequest) -> schemas.MstResponse:
    """Cây khung nhỏ nhất trên đồ thị đầy đủ trừ các tuyến cấm."""
    n = len(request.points)
    matrix = request.cost_matrix
    if matrix is None:
        edges = build_complete_graph_edges(request.points, request.terrain_factor)
    else:
        edges = [Edge(u, v, matrix[u][v]) for u in range(n) for v in range(u + 1, n)]
    edges = [e for e in edges if (e.u, e.v) not in request.forbidden]

    if request.algorithm == "prim":
        result = prim_mst(n, edges, request.start, request.points)
    else:
        result = kruskal_mst(n, edges, request.points)
    if not math.isfinite(result.total_weight_km):
        errors = InputErrors()
        errors.add("cost_matrix", "Tổng chi phí vượt giới hạn của số thực. Hãy dùng đơn vị lớn hơn.")
        raise errors

    return schemas.MstResponse(
        algorithm=request.algorithm,
        unit="km" if matrix is None else "chi phí",
        points=_public(request.points),
        edges=[schemas.Edge(u=e.u, v=e.v, weight=e.weight_km) for e in result.edges],
        total_weight=result.total_weight_km,
        comparisons=result.comparisons,
        skipped_edges=result.skipped_edges,
        steps=[
            schemas.Step(
                step=s.step, action=s.action, u=s.u, v=s.v, weight=s.weight_km,
                mst_edges_count=s.mst_edges_count, mst_weight=s.mst_weight_km, detail=s.detail,
            )
            for s in result.steps
        ],
    )


def _lost_points(neighbors: list[set[int]], center: int) -> list[int]:
    """Các điểm không còn đường tới trung tâm, theo thứ tự tăng dần."""
    lost = set(range(len(neighbors))) - {center}
    queue = deque([center])
    while queue and lost:
        reached = neighbors[queue.popleft()] & lost
        lost -= reached
        queue.extend(reached)
    return sorted(lost)


def simulate_failures(request: FailuresRequest) -> schemas.FailuresResponse:
    """Thiệt hại khi đứt từng tuyến, cùng thứ tự với yêu cầu."""
    neighbors: list[set[int]] = [set() for _ in range(request.num_points)]
    for u, v in request.edges:
        neighbors[u].add(v)
        neighbors[v].add(u)

    # shortcut: duyệt lại cả mạng cho từng tuyến, tệ nhất O(m·(n + m)); thay khi lõi có hàm DFS low-link (vai trò 2).
    failures: list[schemas.Failure] = []
    for u, v in request.edges:
        neighbors[u].remove(v)
        neighbors[v].remove(u)
        lost = _lost_points(neighbors, request.center)
        neighbors[u].add(v)
        neighbors[v].add(u)
        failures.append(schemas.Failure(u=u, v=v, lost_count=len(lost), lost=lost))
    return schemas.FailuresResponse(
        center=request.center, worst_lost_count=max(f.lost_count for f in failures), failures=failures
    )
