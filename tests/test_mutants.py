"""Các bài thêm sau khi xem đột biến sống sót của resilience.py và dsu.py (R3, `scripts/experiments.py`).

Mỗi bài nhắm vào một chỗ mà trước đó đổi mã không làm bài nào hỏng.
"""
from __future__ import annotations

import math
import random
import re

import pytest

from fibernet.dsu import DisjointSetUnion
from fibernet.mst import Edge, kruskal_mst
from fibernet.resilience import (
    NoBackupError,
    _leximin_greedy,
    _links_outside_tree,
    _rooted_tree,
    add_backup_edges,
    edge_failures,
    edge_failures_bfs,
    two_edge_connected,
    worst_loss_floor,
)


def exact(message: str) -> str:
    return f"^{re.escape(message)}$"


def random_instance(seed: int) -> tuple[int, list[Edge], int, int]:
    """(n, các tuyến, trung tâm, r): điểm trên mặt phẳng, trọng số nguyên nhỏ, hoặc đồ thị thưa."""
    rng = random.Random(seed)
    n = rng.randint(3, 12)
    kind = rng.choice(["plane", "int", "sparse"])
    points = [(rng.random() * 100, rng.random() * 100) for _ in range(n)]
    edges = []
    for u in range(n):
        for v in range(u + 1, n):
            if kind == "plane":
                edges.append(Edge(u, v, math.dist(points[u], points[v])))
            elif kind == "int":
                edges.append(Edge(u, v, float(rng.randint(1, 5))))
            elif rng.random() < 0.5:
                edges.append(Edge(u, v, float(rng.randint(1, 30))))
    return n, edges, rng.randrange(n), rng.randint(1, 4)


def test_dsu_accepts_zero_elements() -> None:
    assert DisjointSetUnion(0).components == 0


def test_dsu_error_messages() -> None:
    with pytest.raises(ValueError, match=exact("Số đỉnh n phải >= 0")):
        DisjointSetUnion(-1)
    with pytest.raises(IndexError, match=exact("Đỉnh 3 nằm ngoài phạm vi [0, 2]")):
        DisjointSetUnion(3).find(3)


def test_input_error_messages() -> None:
    with pytest.raises(ValueError, match=exact("Số điểm phải từ 1 trở lên.")):
        edge_failures(0, [], 0)
    with pytest.raises(ValueError, match=exact("Trung tâm phải nằm trong khoảng 0 đến 1.")):
        edge_failures(2, [Edge(0, 1, 1.0)], 2)
    with pytest.raises(ValueError, match=exact("Cây khung không hợp lệ: phải có n - 1 tuyến và nối mọi điểm.")):
        worst_loss_floor(3, [Edge(0, 1, 1.0)], 1, 0)
    for call in (
        lambda: add_backup_edges(2, [], [Edge(0, 1, 1.0)], -1, 0),
        lambda: worst_loss_floor(2, [Edge(0, 1, 1.0)], -1, 0),
    ):
        with pytest.raises(ValueError, match=exact("Số tuyến thêm r không được âm.")):
            call()


@pytest.mark.parametrize("failures", [edge_failures, edge_failures_bfs])
def test_disconnected_network_with_center_on_a_cycle(failures) -> None:  # type: ignore[no-untyped-def]
    triangle = [Edge(0, 1, 1.0), Edge(1, 2, 1.0), Edge(0, 2, 1.0)]
    with pytest.raises(ValueError, match=exact("Mạng không liên thông: có điểm không nối tới trung tâm.")):
        failures(4, triangle, 0)


@pytest.mark.parametrize("center", [-1, 2])
def test_bfs_baseline_rejects_a_bad_center(center: int) -> None:
    with pytest.raises(ValueError, match="Trung tâm"):
        edge_failures_bfs(2, [Edge(0, 1, 1.0)], center)


def test_bridge_whose_child_has_the_smaller_index() -> None:
    cycle = [Edge(0, 2, 1.0), Edge(2, 3, 1.0), Edge(0, 3, 2.0)]
    bridge = Edge(1, 2, 1.0)
    with pytest.raises(NoBackupError) as caught:
        two_edge_connected(4, [*cycle, bridge], [cycle[0], bridge, cycle[1]])
    assert caught.value.edge == bridge


# Kết quả của mã hiện tại trên những đồ thị mà một bản đột biến cho kết quả khác: (hạt giống, tổng F3, số tuyến F3,
# tuyến F5 thêm). Đây là bài hồi quy giữ nguyên cách chọn, không phải chứng nhận tối ưu.
PINNED = [
    (0, 13.0, 9, [(1, 4), (3, 8), (5, 7)]),
    (4, 12.0, 6, [(1, 3), (4, 5)]),
    (8, 11.0, 6, [(3, 5), (0, 1)]),
    (10, 341.832575, 12, [(0, 3), (6, 8), (4, 10), (5, 9)]),
    (16, 16.0, 8, [(0, 5), (2, 6)]),
    (48, 18.0, 11, [(0, 5), (1, 5)]),
    (116, 122.0, 12, [(2, 3)]),
    (348, 245.879424, 8, [(2, 5), (3, 4)]),
    (711, 23.0, 12, [(5, 11), (3, 6), (2, 9), (4, 7)]),
    (912, 118.0, 12, [(1, 8), (5, 7), (3, 4)]),
    (2350, 139.0, 12, [(8, 10), (9, 11), (1, 4)]),
]


@pytest.mark.parametrize(("seed", "total", "count", "extra"), PINNED)
def test_pinned_results(seed: int, total: float, count: int, extra: list[tuple[int, int]]) -> None:
    n, edges, center, r = random_instance(seed)
    tree = kruskal_mst(n, edges).edges
    network = two_edge_connected(n, edges, tree)
    assert len(network) == count
    assert math.fsum(e.weight_km for e in network) == pytest.approx(total, abs=1e-5)
    assert [(e.u, e.v) for e in add_backup_edges(n, edges, tree, r, center)] == extra


def assert_greedy_matches_scan(n: int, edges: list[Edge], tree: list[Edge], center: int, r: int) -> None:
    """Bước 1 của F5: mỗi lần chọn tuyến làm dãy s(v) còn chưa che, xếp giảm dần, nhỏ nhất theo từ điển."""
    order, parent, size, up = _rooted_tree(n, tree, center)
    links = _links_outside_tree(edges, tree, up)

    def remaining(mask: int) -> list[int]:
        return sorted((size[v] for v in order[1:] if mask >> v & 1), reverse=True)

    left = sum(1 << v for v in order[1:])
    expected = []
    while left and len(expected) < r:
        best = min(links, key=lambda link: remaining(left & ~link[1]), default=None)
        if best is None or not left & best[1]:
            break
        expected.append(best)
        left &= ~best[1]
    assert _leximin_greedy(links, r, order, parent, size, up) == (expected, left)


def test_leximin_greedy_matches_a_direct_scan() -> None:
    for seed in range(600):
        n, edges, center, r = random_instance(seed)
        tree = kruskal_mst(n, edges).edges
        if len(tree) == n - 1:
            assert_greedy_matches_scan(n, edges, tree, center, r)


def test_leximin_greedy_with_uncovered_edges_above_the_common_ancestor() -> None:
    """Đồ thị thưa: tổ tiên chung của tuyến không phải trung tâm, còn cạnh chưa che ở phía trên nó."""
    ends = [(0, 1), (0, 2), (1, 3), (1, 4), (0, 5), (1, 6), (0, 7), (5, 8), (7, 9), (3, 10), (6, 11), (8, 12)]
    tree = [Edge(u, v, 1.0) for u, v in ends]
    assert_greedy_matches_scan(13, [*tree, Edge(3, 9, 2.0), Edge(3, 11, 8.0)], tree, 4, 2)


# Hai đồ thị có nhiều mạng cùng tổng, hoặc mà thứ tự đổi tuyến quyết định kết quả: giữ nguyên đúng các tuyến.
@pytest.mark.parametrize(("seed", "network"), [
    (8, [(0, 5), (2, 4), (3, 4), (3, 5), (1, 2), (0, 1)]),
    (711, [(0, 10), (1, 10), (1, 11), (5, 8), (5, 11), (0, 3), (3, 6), (4, 8), (2, 6), (2, 9), (4, 7), (7, 9)]),
])
def test_pinned_network_edges(seed: int, network: list[tuple[int, int]]) -> None:
    n, edges, _, _ = random_instance(seed)
    assert [(e.u, e.v) for e in two_edge_connected(n, edges, kruskal_mst(n, edges).edges)] == network


def test_backup_links_judge_the_tree_edge_of_point_zero_too() -> None:
    """Trung tâm là điểm 1: cạnh cây phía trên điểm 0 cũng phải được tính khi so thiệt hại thật giữa các cách."""
    n, edges, center, r = random_instance(9249)
    tree = kruskal_mst(n, edges).edges
    assert center == 1
    assert [(e.u, e.v) for e in add_backup_edges(n, edges, tree, r, center)] == [(5, 9), (0, 1)]
