"""Tham lam bổ sung tối đa r cạnh vào cây khung để giảm thiệt hại xấu nhất (F5)."""
from __future__ import annotations

from dataclasses import dataclass

from .failure_analysis import analyze_all_failures
from .mst import Edge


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
    """Chọn cạnh cải thiện nhất theo (thiệt hại lớn nhất, tổng thiệt hại, chi phí).

    Tổng thiệt hại giúp vẫn tiến được khi nhiều nhánh cùng đạt giá trị lớn nhất:
    một cạnh chưa hạ được giá trị đó nhưng cạnh tiếp theo thì có thể.
    """
    def score(links: list[Edge]) -> tuple[int, int]:
        values = calculate_edge_damage(num_nodes, links, center).values()
        return max(values, default=0), sum(values)

    current = score(edges)
    existing = {_key(e) for e in edges}
    improving = [
        (trial, candidate.weight_km, _key(candidate), candidate)
        for candidate in candidates
        if _key(candidate) not in existing
        and (trial := score(edges + [candidate])) < current
    ]
    return min(improving, key=lambda item: item[:3])[3] if improving else None


def improve_network_resilience(
    num_nodes: int,
    tree_edges: list[Edge],
    candidate_edges: list[Edge],
    r: int,
    center: int = 0,
) -> ResilienceResult:
    """Bổ sung tối đa r cạnh vào một cây khung; dừng nếu không cạnh nào cải thiện được.

    Chỉ giữ các cạnh tới lần hạ thiệt hại xấu nhất cuối cùng: cạnh sau đó tốn cáp mà mức xấu nhất vẫn vậy.
    """
    if r < 0:
        raise ValueError("r phải >= 0")
    if num_nodes <= 0 or not 0 <= center < num_nodes:
        raise ValueError("num_nodes hoặc center không hợp lệ")
    initial = calculate_worst_damage(num_nodes, tree_edges, center)
    if len(tree_edges) != num_nodes - 1:
        raise ValueError(
            f"tree_edges phải là cây khung có {num_nodes - 1} cạnh, đang nhận {len(tree_edges)} cạnh; "
            "kiểm lại thứ tự: tree_edges trước, candidate_edges sau"
        )
    current = list(tree_edges)
    candidates = list(candidate_edges)
    added: list[Edge] = []
    worst, useful = initial, 0
    for _ in range(r):
        chosen = select_best_backup_edge(num_nodes, current, candidates, center)
        if chosen is None:
            break
        current.append(chosen)
        added.append(chosen)
        candidates = [e for e in candidates if _key(e) != _key(chosen)]
        if (damage := calculate_worst_damage(num_nodes, current, center)) < worst:
            worst, useful = damage, len(added)
    added = added[:useful]
    current = list(tree_edges) + added
    damages = calculate_edge_damage(num_nodes, current, center)
    return ResilienceResult(
        edges=current,
        added_edges=added,
        initial_worst_damage=initial,
        final_worst_damage=max(damages.values(), default=0),
        damage_by_edge=damages,
        total_weight_km=sum(e.weight_km for e in current),
    )
