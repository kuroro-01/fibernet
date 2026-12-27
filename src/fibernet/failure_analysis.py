"""Phân tích sự cố đứt cáp bằng BFS và DFS low-link.

Đồ thị vô hướng, đỉnh đánh số 0..num_nodes-1. Cạnh dùng lại Edge của mst.py.
"""
from __future__ import annotations

from dataclasses import dataclass

from .mst import Edge


def _validate_graph(num_nodes: int, edges: list[Edge], center: int) -> None:
    if num_nodes <= 0:
        raise ValueError("num_nodes phải > 0")
    if not 0 <= center < num_nodes:
        raise IndexError("Đỉnh trung tâm nằm ngoài phạm vi đồ thị")
    seen: set[tuple[int, int]] = set()
    for e in edges:
        if not (0 <= e.u < num_nodes and 0 <= e.v < num_nodes):
            raise IndexError(f"Cạnh ({e.u}, {e.v}) có đỉnh ngoài phạm vi")
        if e.u == e.v:
            raise ValueError("Không hỗ trợ khuyên (self-loop)")
        if e.weight_km < 0:
            raise ValueError("Trọng số cạnh phải không âm")
        key = (min(e.u, e.v), max(e.u, e.v))
        if key in seen:
            raise ValueError(f"Cạnh trùng lặp: {key}")
        seen.add(key)


def _adjacency(num_nodes: int, edges: list[Edge]) -> list[list[tuple[int, float]]]:
    adj: list[list[tuple[int, float]]] = [[] for _ in range(num_nodes)]
    for e in edges:
        adj[e.u].append((e.v, e.weight_km))
        adj[e.v].append((e.u, e.weight_km))
    return adj


def bfs_after_failure(
    num_nodes: int,
    edges: list[Edge],
    center: int,
    failed_edge: Edge | tuple[int, int],
) -> set[int]:
    """Bản cơ sở: bỏ một cạnh rồi BFS; trả về tập đỉnh còn tới được từ center."""
    _validate_graph(num_nodes, edges, center)
    u, v = (failed_edge.u, failed_edge.v) if isinstance(failed_edge, Edge) else failed_edge
    key = (min(u, v), max(u, v))
    if not any((min(e.u, e.v), max(e.u, e.v)) == key for e in edges):
        raise ValueError(f"Cạnh cần cắt không tồn tại: {key}")

    adj: list[list[int]] = [[] for _ in range(num_nodes)]
    for e in edges:
        if (min(e.u, e.v), max(e.u, e.v)) != key:
            adj[e.u].append(e.v)
            adj[e.v].append(e.u)

    visited = {center}
    queue = [center]
    head = 0
    while head < len(queue):
        node = queue[head]
        head += 1
        for nxt in adj[node]:
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)
    return visited


def disconnected_after_failure(
    num_nodes: int,
    edges: list[Edge],
    center: int,
    failed_edge: Edge | tuple[int, int],
) -> set[int]:
    """Trả về các đỉnh mất kết nối tới trung tâm sau khi cắt cạnh."""
    return set(range(num_nodes)) - bfs_after_failure(num_nodes, edges, center, failed_edge)


@dataclass(frozen=True)
class FailureImpact:
    """Kết quả thiệt hại của một cạnh."""
    edge: Edge
    disconnected_nodes: frozenset[int]

    @property
    def damage(self) -> int:
        return len(self.disconnected_nodes)


def find_bridges(
    num_nodes: int,
    edges: list[Edge],
    center: int = 0,
) -> dict[tuple[int, int], int]:
    """DFS low-link từ center; trả {cạnh_cầu_đã_chuẩn_hóa: số đỉnh mất kết nối}.

    Với đồ thị liên thông, số đỉnh ở cây con phía dưới cạnh cầu chính là thiệt hại
    khi cắt cạnh đó (do DFS được gốc tại trung tâm).
    """
    _validate_graph(num_nodes, edges, center)
    adj = _adjacency(num_nodes, edges)
    tin = [-1] * num_nodes
    low = [0] * num_nodes
    subtree = [1] * num_nodes
    timer = 0
    bridges: dict[tuple[int, int], int] = {}

    # DFS dùng ngăn xếp riêng để không vượt giới hạn đệ quy của Python.
    tin[center] = low[center] = timer
    timer += 1
    stack = [(center, -1, iter(adj[center]))]
    while stack:
        u, parent, neighbours = stack[-1]
        for v, _ in neighbours:
            if v == parent:
                continue
            if tin[v] != -1:
                low[u] = min(low[u], tin[v])
            else:
                tin[v] = low[v] = timer
                timer += 1
                stack.append((v, u, iter(adj[v])))
                break
        else:  # đã duyệt hết láng giềng của u
            stack.pop()
            if stack:
                subtree[parent] += subtree[u]
                low[parent] = min(low[parent], low[u])
                if low[u] > tin[parent]:
                    bridges[(min(parent, u), max(parent, u))] = subtree[u]

    if any(t == -1 for t in tin):
        raise ValueError("Đồ thị phải liên thông để phân tích thiệt hại từ trung tâm")
    return bridges


def analyze_failure(
    num_nodes: int,
    edges: list[Edge],
    center: int,
    failed_edge: Edge | tuple[int, int],
) -> FailureImpact:
    """Phân tích một sự cố bằng low-link; cạnh không phải cầu gây thiệt hại 0."""
    key = (min(failed_edge.u, failed_edge.v), max(failed_edge.u, failed_edge.v)) if isinstance(failed_edge, Edge) else (min(failed_edge), max(failed_edge))
    bridge_damage = find_bridges(num_nodes, edges, center)
    edge_by_key = {(min(e.u, e.v), max(e.u, e.v)): e for e in edges}
    if key not in edge_by_key:
        raise ValueError(f"Cạnh cần cắt không tồn tại: {key}")
    if key not in bridge_damage:
        return FailureImpact(edge_by_key[key], frozenset())
    lost = disconnected_after_failure(num_nodes, edges, center, key)
    return FailureImpact(edge_by_key[key], frozenset(lost))


def analyze_all_failures(
    num_nodes: int,
    edges: list[Edge],
    center: int,
) -> dict[tuple[int, int], int]:
    """Thiệt hại của mọi cạnh; cạnh không phải cầu có thiệt hại 0."""
    bridges = find_bridges(num_nodes, edges, center)
    result = {(min(e.u, e.v), max(e.u, e.v)): 0 for e in edges}
    result.update(bridges)
    return result
