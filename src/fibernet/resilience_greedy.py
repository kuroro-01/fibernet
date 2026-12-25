"""Tham lam bổ sung tối đa r cạnh vào cây khung để giảm thiệt hại xấu nhất (F5)."""
from __future__ import annotations

from dataclasses import dataclass
from .mst import Edge
from .failure_analysis import analyze_all_failures


@dataclass(frozen=True)
class ResilienceResult:
    edges: list[Edge]
    added_edges: list[Edge]
    initial_worst_damage: int
    final_worst_damage: int
    damage_by_edge: dict[tuple[int, int], int]
    total_weight_km: float


def _key(e: Edge) -> tuple[int, int]:
    return min(e.u, e.v), max(e.u, e.v)


def calculate_edge_damage(
    num_nodes: int,
    edges: list[Edge],
    center: int,
) -> dict[tuple[int, int], int]:
    """Tính thiệt hại của từng cạnh bằng một lượt DFS low-link."""
    return analyze_all_failures(num_nodes, edges, center)


def calculate_worst_damage(
    num_nodes: int,
    edges: list[Edge],
    center: int,
) -> int:
    """Thiệt hại lớn nhất khi xét đứt từng cạnh."""
    damages = calculate_edge_damage(num_nodes, edges, center)
    return max(damages.values(), default=0)


def select_best_backup_edge(
    num_nodes: int,
    edges: list[Edge],
    candidates: list[Edge],
    center: int,
) -> Edge | None:
    """Chọn cạnh làm giảm thiệt hại xấu nhất nhiều nhất; hòa thì chọn cạnh rẻ hơn."""
    current_worst = calculate_worst_damage(num_nodes, edges, center)
    existing = {_key(e) for e in edges}
    best: Edge | None = None
    best_worst = current_worst
    for candidate in candidates:
        if _key(candidate) in existing:
            continue
        trial_worst = calculate_worst_damage(num_nodes, edges + [candidate], center)
        if trial_worst < best_worst or (
            trial_worst == best_worst
            and trial_worst < current_worst
            and best is not None
            and candidate.weight_km < best.weight_km
        ):
            best, best_worst = candidate, trial_worst
    return best


def improve_network_resilience(
    num_nodes: int,
    tree_edges: list[Edge],
    candidate_edges: list[Edge],
    r: int,
    center: int = 0,
) -> ResilienceResult:
    """Bổ sung tối đa r cạnh; dừng nếu không còn cạnh giúp giảm thiệt hại xấu nhất."""
    if r < 0:
        raise ValueError("r phải >= 0")
    if num_nodes <= 0 or not 0 <= center < num_nodes:
        raise ValueError("num_nodes hoặc center không hợp lệ")
    initial = calculate_worst_damage(num_nodes, tree_edges, center)
    current = list(tree_edges)
    candidates = list(candidate_edges)
    added: list[Edge] = []
    for _ in range(r):
        chosen = select_best_backup_edge(num_nodes, current, candidates, center)
        if chosen is None:
            break
        current.append(chosen)
        added.append(chosen)
        candidates = [e for e in candidates if _key(e) != _key(chosen)]
    damages = calculate_edge_damage(num_nodes, current, center)
    return ResilienceResult(
        edges=current,
        added_edges=added,
        initial_worst_damage=initial,
        final_worst_damage=max(damages.values(), default=0),
        damage_by_edge=damages,
        total_weight_km=sum(e.weight_km for e in current),
    )
