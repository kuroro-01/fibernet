from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

from fibernet.dsu import DisjointSetUnion
from fibernet.geo import Province, haversine_km


@dataclass(frozen=True)
class Edge:
    u: int
    v: int
    weight_km: float


@dataclass(frozen=True)
class StepLog:
    step: int
    algorithm: str       # "kruskal" | "prim"
    action: str          # "accept" | "skip_cycle" | "skip_visited" | "stop_early"
    u: int
    v: int
    weight_km: float
    mst_edges_count: int
    mst_weight_km: float
    detail: str


@dataclass
class MstResult:
    algorithm: str
    num_nodes: int
    edges: list[Edge]
    total_weight_km: float
    steps: list[StepLog]
    comparisons: int
    skipped_edges: int


def build_complete_graph_edges(
    provinces: list[Province],
    terrain_factor: float = 1.0,
) -> list[Edge]:
    """Sinh danh sách cạnh vô hướng cho đồ thị đầy đủ n đỉnh (u < v)."""
    if terrain_factor < 1.0:
        raise ValueError("Hệ số địa hình k phải >= 1.0")

    n = len(provinces)
    edges: list[Edge] = []
    for u in range(n):
        for v in range(u + 1, n):
            w = haversine_km(provinces[u], provinces[v], terrain_factor=terrain_factor)
            edges.append(Edge(u=u, v=v, weight_km=w))
    return edges


def kruskal_mst(
    num_nodes: int,
    edges: list[Edge],
    provinces: list[Province] | None = None,
) -> MstResult:
    """Tìm MST bằng Kruskal + DisjointSetUnion, có xuất log từng bước.

    Đồ thị rời thì trả về rừng khung nhỏ nhất mà không báo lỗi; nơi gọi phải kiểm số cạnh.
    """
    if num_nodes <= 0:
        raise ValueError("num_nodes phải > 0")

    sorted_edges = sorted(edges, key=lambda e: (e.weight_km, e.u, e.v))
    dsu = DisjointSetUnion(num_nodes)

    mst_edges: list[Edge] = []
    steps: list[StepLog] = []
    total_weight = 0.0
    comparisons = 0
    skipped = 0
    step_idx = 0

    def label(idx: int) -> str:
        return f"{idx}:{provinces[idx].name}" if provinces and idx < len(provinces) else str(idx)

    for edge in sorted_edges:
        if dsu.components == 1 or len(mst_edges) == num_nodes - 1:
            step_idx += 1
            steps.append(
                StepLog(
                    step=step_idx,
                    algorithm="kruskal",
                    action="stop_early",
                    u=edge.u,
                    v=edge.v,
                    weight_km=edge.weight_km,
                    mst_edges_count=len(mst_edges),
                    mst_weight_km=total_weight,
                    detail="Đã đủ n-1 cạnh (1 thành phần liên thông), dừng sớm.",
                )
            )
            break

        comparisons += 1
        step_idx += 1
        if dsu.union(edge.u, edge.v):
            mst_edges.append(edge)
            total_weight += edge.weight_km
            steps.append(
                StepLog(
                    step=step_idx,
                    algorithm="kruskal",
                    action="accept",
                    u=edge.u,
                    v=edge.v,
                    weight_km=edge.weight_km,
                    mst_edges_count=len(mst_edges),
                    mst_weight_km=total_weight,
                    detail=f"Chọn cạnh ({label(edge.u)} - {label(edge.v)}), còn {dsu.components} cụm.",
                )
            )
        else:
            skipped += 1
            steps.append(
                StepLog(
                    step=step_idx,
                    algorithm="kruskal",
                    action="skip_cycle",
                    u=edge.u,
                    v=edge.v,
                    weight_km=edge.weight_km,
                    mst_edges_count=len(mst_edges),
                    mst_weight_km=total_weight,
                    detail=f"Bỏ cạnh ({label(edge.u)} - {label(edge.v)}) vì tạo chu trình.",
                )
            )

    return MstResult(
        algorithm="kruskal",
        num_nodes=num_nodes,
        edges=mst_edges,
        total_weight_km=total_weight,
        steps=steps,
        comparisons=comparisons,
        skipped_edges=skipped,
    )


def prim_mst(
    num_nodes: int,
    edges: list[Edge],
    start: int = 0,
    provinces: list[Province] | None = None,
) -> MstResult:
    """Tìm MST bằng Prim (min-heap), có xuất log từng bước."""
    if num_nodes <= 0:
        raise ValueError("num_nodes phải > 0")
    if not (0 <= start < num_nodes):
        raise IndexError(f"Đỉnh xuất phát {start} nằm ngoài [0, {num_nodes - 1}]")

    # (w, u, v) là khóa sắp xếp của Kruskal, nên khi trọng số bằng nhau hai thuật toán vẫn chọn cùng một cây.
    # Số thứ tư là đỉnh ở đầu bên kia.
    adj: list[list[tuple[float, int, int, int]]] = [[] for _ in range(num_nodes)]
    for e in edges:
        adj[e.u].append((e.weight_km, e.u, e.v, e.v))
        adj[e.v].append((e.weight_km, e.u, e.v, e.u))

    visited = [False] * num_nodes
    visited[start] = True
    visited_count = 1

    pq: list[tuple[float, int, int, int]] = []
    for link in adj[start]:
        heapq.heappush(pq, link)

    mst_edges: list[Edge] = []
    steps: list[StepLog] = []
    total_weight = 0.0
    comparisons = 0
    skipped = 0
    step_idx = 0

    def label(idx: int) -> str:
        return f"{idx}:{provinces[idx].name}" if provinces and idx < len(provinces) else str(idx)

    while pq and len(mst_edges) < num_nodes - 1:
        w, a, b, v = heapq.heappop(pq)
        u = a if v == b else b
        comparisons += 1
        step_idx += 1

        if visited[v]:
            skipped += 1
            steps.append(
                StepLog(
                    step=step_idx,
                    algorithm="prim",
                    action="skip_visited",
                    u=u,
                    v=v,
                    weight_km=w,
                    mst_edges_count=len(mst_edges),
                    mst_weight_km=total_weight,
                    detail=f"Bỏ cạnh ({label(u)} -> {label(v)}) vì đỉnh đích đã thuộc cây.",
                )
            )
            continue

        visited[v] = True
        visited_count += 1
        a, b = (u, v) if u < v else (v, u)
        edge = Edge(u=a, v=b, weight_km=w)
        mst_edges.append(edge)
        total_weight += w

        steps.append(
            StepLog(
                step=step_idx,
                algorithm="prim",
                action="accept",
                u=a,
                v=b,
                weight_km=w,
                mst_edges_count=len(mst_edges),
                mst_weight_km=total_weight,
                detail=f"Thêm đỉnh {label(v)} qua cạnh ({label(u)} - {label(v)}).",
            )
        )

        for link in adj[v]:
            if not visited[link[3]]:
                heapq.heappush(pq, link)

    if visited_count != num_nodes:
        raise ValueError("Đồ thị không liên thông, không tồn tại cây khung bao trùm.")

    return MstResult(
        algorithm="prim",
        num_nodes=num_nodes,
        edges=mst_edges,
        total_weight_km=total_weight,
        steps=steps,
        comparisons=comparisons,
        skipped_edges=skipped,
    )


def prim_dense(num_nodes: int, edges: list[Edge], start: int = 0) -> list[Edge]:
    """Prim giữ mảng khoảng cách nhỏ nhất từ cây tới từng đỉnh, mỗi bước quét mảng để chọn đỉnh kế tiếp.

    Dành cho đồ thị đầy đủ: thời gian O(n² + m), bộ nhớ O(n²), không ghi nhật ký từng bước.
    Trả các cạnh (u < v) theo thứ tự được chọn. Khi có trọng số bằng nhau, cây có thể khác cây của `prim_mst`
    nhưng cùng tổng.
    """
    if num_nodes <= 0:
        raise ValueError("num_nodes phải > 0")
    if not (0 <= start < num_nodes):
        raise IndexError(f"Đỉnh xuất phát {start} nằm ngoài [0, {num_nodes - 1}]")

    weight = [[math.inf] * num_nodes for _ in range(num_nodes)]  # vô cùng nghĩa là không có cạnh
    for e in edges:
        if e.weight_km < weight[e.u][e.v]:
            weight[e.u][e.v] = weight[e.v][e.u] = e.weight_km

    outside = [v for v in range(num_nodes) if v != start]
    distance = weight[start][:]
    nearest = [start] * num_nodes  # đỉnh trong cây cho giá trị distance tương ứng
    tree: list[Edge] = []
    while outside:
        v = min(outside, key=distance.__getitem__)
        if distance[v] == math.inf:
            raise ValueError("Đồ thị không liên thông, không tồn tại cây khung bao trùm.")
        outside.remove(v)
        tree.append(Edge(min(nearest[v], v), max(nearest[v], v), distance[v]))
        for x in outside:
            if weight[v][x] < distance[x]:
                distance[x], nearest[x] = weight[v][x], v
    return tree
