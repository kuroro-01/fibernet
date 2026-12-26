"""Heuristic tham lam xây dựng mạng 2-liên thông cạnh (F3)."""
from __future__ import annotations

from dataclasses import dataclass

from .failure_analysis import find_bridges
from .mst import Edge


@dataclass(frozen=True)
class BackupNetworkResult:
    edges: list[Edge]
    total_weight_km: float
    added_edges: list[Edge]
    removed_edges: list[Edge]
    bridges_remaining: dict[tuple[int, int], int]
    is_two_edge_connected: bool


def _connected(num_nodes: int, edges: list[Edge]) -> bool:
    if num_nodes == 0:
        return False
    adj: list[list[int]] = [[] for _ in range(num_nodes)]
    for e in edges:
        adj[e.u].append(e.v)
        adj[e.v].append(e.u)
    seen = {0}
    stack = [0]
    while stack:
        u = stack.pop()
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return len(seen) == num_nodes


def _key(e: Edge) -> tuple[int, int]:
    return min(e.u, e.v), max(e.u, e.v)


def validate_two_edge_connectivity(num_nodes: int, edges: list[Edge]) -> bool:
    """Đồ thị 2-liên thông cạnh khi liên thông và không có cầu."""
    if num_nodes < 2 or not _connected(num_nodes, edges):
        return False
    return not find_bridges(num_nodes, edges, 0)


def find_candidate_edges(
    current_edges: list[Edge],
    all_edges: list[Edge],
) -> list[Edge]:
    """Lọc cạnh chưa xuất hiện trong mạng hiện tại."""
    existing = {_key(e) for e in current_edges}
    return [e for e in all_edges if _key(e) not in existing]


def build_backup_network(
    num_nodes: int,
    base_edges: list[Edge],
    candidate_edges: list[Edge],
) -> BackupNetworkResult:
    """Thêm cạnh theo tỷ số trọng số/số cầu được loại bỏ nhỏ nhất.

    Sau khi hết cầu, thử loại các cạnh nặng trước nếu mạng vẫn 2-liên thông.
    Đây là heuristic đa thức, không cam kết tối ưu toàn cục.
    Mỗi lượt tìm lại cầu cho từng cạnh ứng viên nên chậm khi mạng lớn: trên máy thử, đồ thị đầy đủ 34 điểm mất khoảng
    0,15 giây, 100 điểm mất 4 đến 5 giây.
    """
    if num_nodes < 2:
        raise ValueError("Mạng cần ít nhất 2 đỉnh")
    if not _connected(num_nodes, base_edges):
        raise ValueError("Mạng ban đầu phải liên thông")
    current = list(base_edges)
    if len({_key(e) for e in current}) != len(current):
        raise ValueError("Mạng ban đầu có cạnh trùng")
    candidates = find_candidate_edges(current, candidate_edges)
    added: list[Edge] = []

    while True:
        bridges = find_bridges(num_nodes, current, 0)
        if not bridges:
            break
        best: Edge | None = None
        best_score = float("inf")
        for candidate in candidates:
            trial = current + [candidate]
            remaining = find_bridges(num_nodes, trial, 0)
            gain = len(bridges) - len(remaining)
            if gain <= 0:
                continue
            score = candidate.weight_km / gain
            if (score, candidate.weight_km, _key(candidate)) < (
                best_score,
                best.weight_km if best else float("inf"),
                _key(best) if best else (float("inf"), float("inf")),
            ):
                best, best_score = candidate, score
        if best is None:
            break
        current.append(best)
        added.append(best)
        candidates = [e for e in candidates if _key(e) != _key(best)]

    if find_bridges(num_nodes, current, 0):
        raise ValueError("Không thể tạo mạng 2-liên thông cạnh từ các cạnh ứng viên")

    removed: list[Edge] = []
    # Bỏ cạnh đắt nhất nếu việc bỏ không làm mạng mất tính 2-liên thông.
    for edge in sorted(current, key=lambda e: e.weight_km, reverse=True):
        if edge not in current or len(current) <= num_nodes:
            continue
        trial = [e for e in current if e is not edge]
        if validate_two_edge_connectivity(num_nodes, trial):
            current = trial
            removed.append(edge)

    bridges_left = find_bridges(num_nodes, current, 0)
    return BackupNetworkResult(
        edges=current,
        total_weight_km=sum(e.weight_km for e in current),
        added_edges=added,
        removed_edges=removed,
        bridges_remaining=bridges_left,
        is_two_edge_connected=not bridges_left and _connected(num_nodes, current),
    )
