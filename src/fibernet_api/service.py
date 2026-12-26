"""Dữ liệu có sẵn và phép tính của API, gọi thẳng thư viện lõi."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Literal

from fibernet.geo import Province, load_provinces_json
from fibernet.mst import Edge, build_complete_graph_edges, kruskal_mst, prim_mst
from fibernet.ports import PortLimitError, limited_tree
from fibernet.resilience import (
    NoBackupError,
    add_backup_edges,
    edge_failures,
    two_edge_connected,
    worst_loss_floor,
)
from fibernet_api import schemas
from fibernet_api.validation import (
    FailuresRequest,
    InputErrors,
    MstRequest,
    NetworkRequest,
    PlansRequest,
)

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "provinces_points.json"
if not DATA_FILE.exists():  # cài không có -e thì mã nằm ngoài dự án; mọi lệnh chạy đều đứng ở thư mục dự án
    DATA_FILE = Path("data/processed/provinces_points.json").absolute()
SOURCE = (
    "© những người đóng góp OpenStreetMap (https://www.openstreetmap.org/copyright), "
    "dữ liệu theo giấy phép ODbL, truy cập 2026-12-24"
)



def load_built_in_points(path: Path) -> tuple[list[Province], int]:
    """Bộ điểm có sẵn và chỉ số Hà Nội (trung tâm mặc định); tệp thiếu hay hỏng thì báo cách lấy lại."""
    try:
        provinces = load_provinces_json(path)
        names = [province.name for province in provinces]
        if "Hà Nội" not in names:
            raise ValueError("không có điểm tên Hà Nội để làm trung tâm mặc định")
    except (OSError, ValueError, KeyError, TypeError) as error:
        if isinstance(error, OSError):
            reason = "không mở được tệp (thiếu tệp hoặc không có quyền đọc)"
        elif isinstance(error, json.JSONDecodeError):
            reason = f"nội dung không phải JSON hợp lệ (dòng {error.lineno})"
        elif isinstance(error, KeyError):
            reason = f"có bản ghi thiếu trường {error}"
        elif isinstance(error, TypeError):
            reason = "dữ liệu sai kiểu"
        else:
            reason = str(error)
        raise RuntimeError(
            f"Không đọc được bộ điểm {path}: {reason}. "
            f"Lấy lại tệp này từ fibernet.zip, hoặc chạy `git restore data/processed/{path.name}` nếu tải bằng Git, rồi khởi động lại."
        ) from error
    return provinces, names.index("Hà Nội")


PROVINCES, CENTER = load_built_in_points(DATA_FILE)


def _public(points: list[Province]) -> list[schemas.Point]:
    return [schemas.Point(code=p.code, name=p.name, lat=p.lat, lon=p.lon) for p in points]


def built_in_points() -> schemas.PointsResponse:
    """34 tỉnh, thành có sẵn cùng nguồn và phương pháp lấy tọa độ."""
    return schemas.PointsResponse(
        source=SOURCE, method=PROVINCES[CENTER].method, center=CENTER, points=_public(PROVINCES)
    )


def _allowed_edges(request: NetworkRequest) -> list[Edge]:
    """Đồ thị đầy đủ trừ các tuyến cấm."""
    n = len(request.points)
    matrix = request.cost_matrix
    if matrix is None:
        edges = build_complete_graph_edges(request.points, request.terrain_factor)
    else:
        edges = [Edge(u, v, matrix[u][v]) for u in range(n) for v in range(u + 1, n)]
    return [e for e in edges if (e.u, e.v) not in request.forbidden]


def _too_large() -> InputErrors:
    errors = InputErrors()
    errors.add("cost_matrix", "Tổng chi phí vượt giới hạn của số thực. Hãy dùng đơn vị lớn hơn.")
    return errors


def _unit(request: NetworkRequest) -> Literal["km", "chi phí"]:
    return "km" if request.cost_matrix is None else "chi phí"


def _public_edges(edges: list[Edge]) -> list[schemas.Edge]:
    return [schemas.Edge(u=e.u, v=e.v, weight=e.weight_km) for e in edges]


def solve_mst(request: MstRequest) -> schemas.MstResponse:
    """Cây khung nhỏ nhất trên đồ thị đầy đủ trừ các tuyến cấm."""
    n = len(request.points)
    edges = _allowed_edges(request)
    if request.algorithm == "prim":
        result = prim_mst(n, edges, request.start, request.points)
    else:
        result = kruskal_mst(n, edges, request.points)
    if not math.isfinite(result.total_weight_km):
        raise _too_large()

    return schemas.MstResponse(
        algorithm=request.algorithm,
        unit=_unit(request),
        points=_public(request.points),
        edges=_public_edges(result.edges),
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


def _plan(
    plan_id: schemas.PlanId, n: int, links: list[Edge], center: int, total: float | None = None
) -> schemas.Plan:
    """Số đo của một phương án; thiệt hại tính lại trên đúng các tuyến của nó."""
    lost = [len(points) for points in edge_failures(n, links, center)]
    ports = [0] * n
    for e in links:
        ports[e.u] += 1
        ports[e.v] += 1
    worst = max(lost)
    return schemas.Plan(
        id=plan_id,
        edges=_public_edges(links),
        total_weight=math.fsum(e.weight_km for e in links) if total is None else total,
        worst_lost_count=worst,
        worst_edge=lost.index(worst) if worst else None,
        bridges=sum(1 for count in lost if count),
        max_ports_used=max(ports),
        problem=None,
    )


def _unbuildable(plan_id: schemas.PlanId, problem: str) -> schemas.Plan:
    return schemas.Plan(
        id=plan_id, edges=[], total_weight=0, worst_lost_count=0, worst_edge=None, bridges=0,
        max_ports_used=0, problem=problem,
    )


def _redundant_plan(request: PlansRequest, edges: list[Edge], tree: list[Edge]) -> schemas.Plan:
    n = len(request.points)
    try:
        links = two_edge_connected(n, edges, tree)
    except NoBackupError as error:
        a, b = (request.points[i].name for i in (error.edge.u, error.edge.v))
        return _unbuildable(
            "redundant",
            f"Không dựng được: tuyến {a} – {b} là đường nối duy nhất được phép giữa hai phần của mạng, "
            "nên không có đường dự phòng cho nó.",
        )
    return _plan("redundant", n, links, request.center)


def _ports_plan(request: PlansRequest, edges: list[Edge]) -> schemas.Plan:
    n = len(request.points)
    try:
        links = limited_tree(n, edges, request.max_ports)
    except PortLimitError as error:
        apart, root = (request.points[i].name for i in error.points)
        return _unbuildable(
            "ports",
            f"Không dựng được: với {request.max_ports} cổng mỗi điểm, cách chọn tuyến từ rẻ đến đắt "
            f"không nối được {apart} với {root}.",
        )
    return _plan("ports", n, links, request.center)


def solve_plans(request: PlansRequest) -> schemas.PlansResponse:
    """Bốn phương án trên cùng dữ liệu: cây khung, thêm r tuyến, mạng dự phòng, giới hạn cổng."""
    n, center = len(request.points), request.center
    edges = _allowed_edges(request)
    try:
        tree = kruskal_mst(n, edges, request.points)
        if not math.isfinite(tree.total_weight_km):
            raise _too_large()
        added = add_backup_edges(n, edges, tree.edges, request.extra_links, center)
        extra = sorted(tree.edges + added, key=lambda e: (e.weight_km, e.u, e.v))
        plans = [
            _plan("tree", n, tree.edges, center, tree.total_weight_km),
            _plan("extra", n, extra, center),
            _redundant_plan(request, edges, tree.edges),
            _ports_plan(request, edges),
        ]
    except OverflowError:  # math.fsum trong lõi ném lỗi này khi tổng vượt giới hạn
        raise _too_large() from None
    return schemas.PlansResponse(
        unit=_unit(request),
        points=_public(request.points),
        center=center,
        extra_links=request.extra_links,
        max_ports=request.max_ports,
        worst_lost_floor=worst_loss_floor(n, tree.edges, request.extra_links, center),
        plans=plans,
    )


def simulate_failures(request: FailuresRequest) -> schemas.FailuresResponse:
    """Thiệt hại khi đứt từng tuyến, cùng thứ tự với yêu cầu."""
    edges = [Edge(u, v, 0.0) for u, v in request.edges]  # thiệt hại không phụ thuộc trọng số
    failures = [
        schemas.Failure(u=u, v=v, lost_count=len(lost), lost=lost)
        for (u, v), lost in zip(request.edges, edge_failures(request.num_points, edges, request.center))
    ]
    return schemas.FailuresResponse(
        center=request.center, worst_lost_count=max(f.lost_count for f in failures), failures=failures
    )
