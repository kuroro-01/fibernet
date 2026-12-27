"""Kruskal heuristic với giới hạn bậc tối đa tại mỗi đỉnh."""
from __future__ import annotations

from dataclasses import dataclass

from .dsu import DisjointSetUnion
from .mst import Edge


@dataclass(frozen=True)
class DegreeLimitedResult:
    num_nodes: int
    edges: list[Edge]
    total_weight_km: float
    degrees: tuple[int, ...]
    degree_limit: int
    comparisons: int
    skipped_cycle: int
    skipped_degree: int


def check_degree_limit(num_nodes: int, edges: list[Edge], b: int) -> bool:
    """Trả True nếu mọi đỉnh có bậc không vượt quá b."""
    if b < 0:
        raise ValueError("b phải >= 0")
    degrees = [0] * num_nodes
    for e in edges:
        if not (0 <= e.u < num_nodes and 0 <= e.v < num_nodes):
            raise IndexError("Cạnh có đỉnh ngoài phạm vi")
        degrees[e.u] += 1
        degrees[e.v] += 1
    return all(degree <= b for degree in degrees)


def degree_limited_kruskal(
    num_nodes: int,
    edges: list[Edge],
    b: int,
) -> DegreeLimitedResult:
    """Kruskal có thêm điều kiện không cho đỉnh nào vượt bậc b.

    Heuristic không bảo đảm tối ưu. Nếu không tìm được cây khung hợp lệ,
    hàm báo ValueError thay vì trả về một rừng.
    """
    if num_nodes <= 0:
        raise ValueError("num_nodes phải > 0")
    if b < 0:
        raise ValueError("b phải >= 0")
    if num_nodes > 2 and b < 2:
        raise ValueError("Cây khung với ít nhất 3 đỉnh cần b >= 2")
    if num_nodes == 2 and b < 1:
        raise ValueError("Hai đỉnh cần b >= 1")

    dsu = DisjointSetUnion(num_nodes)
    degrees = [0] * num_nodes
    chosen: list[Edge] = []
    total = 0.0
    comparisons = skipped_cycle = skipped_degree = 0

    for edge in sorted(edges, key=lambda e: (e.weight_km, e.u, e.v)):
        if not (0 <= edge.u < num_nodes and 0 <= edge.v < num_nodes):
            raise IndexError("Cạnh có đỉnh ngoài phạm vi")
        if edge.u == edge.v:
            continue
        comparisons += 1
        if dsu.connected(edge.u, edge.v):
            skipped_cycle += 1
            continue
        if degrees[edge.u] >= b or degrees[edge.v] >= b:
            skipped_degree += 1
            continue
        dsu.union(edge.u, edge.v)
        chosen.append(edge)
        total += edge.weight_km
        degrees[edge.u] += 1
        degrees[edge.v] += 1
        if len(chosen) == num_nodes - 1:
            break

    if len(chosen) != num_nodes - 1 or dsu.components != 1:
        raise ValueError(
            "Heuristic không tìm được cây khung thỏa giới hạn bậc; "
            "đồ thị có thể không đủ cạnh hoặc thứ tự Kruskal bị kẹt"
        )
    return DegreeLimitedResult(
        num_nodes=num_nodes,
        edges=chosen,
        total_weight_km=total,
        degrees=tuple(degrees),
        degree_limit=b,
        comparisons=comparisons,
        skipped_cycle=skipped_cycle,
        skipped_degree=skipped_degree,
    )


def validate_degree_limited_tree(
    num_nodes: int,
    edges: list[Edge],
    b: int,
) -> bool:
    """Kiểm tra đủ n-1 cạnh, liên thông, không chu trình và bậc <= b."""
    if num_nodes <= 0 or len(edges) != num_nodes - 1:
        return False
    if not check_degree_limit(num_nodes, edges, b):
        return False
    dsu = DisjointSetUnion(num_nodes)
    for edge in edges:
        if not dsu.union(edge.u, edge.v):
            return False
    return dsu.components == 1
