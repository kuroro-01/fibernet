"""Ví dụ tính tay được và đối chứng vét cạn cho F3, F4, F5."""
from __future__ import annotations

import math
from collections.abc import Callable
from itertools import combinations

import networkx as nx
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from test_core_properties import (
    cheapest_2ec,
    graphs,
    nx_graph,
    point_graphs,
    total,
    worst,
)

from fibernet.mst import Edge, kruskal_mst
from fibernet.resilience import (
    NoBackupError,
    _closed_tour,
    _drop_redundant_links,
    _exchange_edges,
    _greedy_cover,
    _is_two_edge_connected,
    _leximin_greedy,
    add_backup_edges,
    edge_failures,
    edge_failures_bfs,
    two_edge_connected,
    worst_loss_floor,
)


def links(*pairs: tuple[int, int]) -> list[Edge]:
    return [Edge(u, v, 1.0) for u, v in pairs]


def pairs_of(edges: list[Edge]) -> set[tuple[int, int]]:
    return {(e.u, e.v) for e in edges}


def complete(n: int, weight: Callable[[int, int], float] = lambda u, v: float(v - u)) -> list[Edge]:
    return [Edge(u, v, weight(u, v)) for u, v in combinations(range(n), 2)]


PATH = links((0, 1), (1, 2), (2, 3))
CYCLE = links((0, 1), (1, 2), (2, 3), (0, 3))
TWO_CYCLES = links((0, 1), (1, 2), (0, 2), (2, 3), (3, 4), (2, 4))
STAR = links((0, 1), (0, 2), (0, 3))
BRIDGED = links((0, 1), (1, 2), (0, 2), (2, 3), (3, 4), (4, 5), (3, 5))


@pytest.mark.parametrize("failures", [edge_failures, edge_failures_bfs])
@pytest.mark.parametrize(
    ("n", "edges", "center", "expected"),
    [
        (1, [], 0, []),
        (4, PATH, 0, [[1, 2, 3], [2, 3], [3]]),
        (4, PATH, 2, [[0], [0, 1], [3]]),
        (4, CYCLE, 0, [[], [], [], []]),
        (5, TWO_CYCLES, 0, [[]] * 6),
        (4, STAR, 0, [[1], [2], [3]]),
        (4, STAR, 1, [[0, 2, 3], [2], [3]]),
        (6, BRIDGED, 0, [[], [], [], [3, 4, 5], [], [], []]),
        (6, BRIDGED, 4, [[], [], [], [0, 1, 2], [], [], []]),
        (2, links((0, 1), (0, 1)), 0, [[], []]),  # hai tuyến trùng đầu mút thì không tuyến nào là cầu
    ],
)
def test_failures_on_small_networks(failures, n: int, edges: list[Edge], center: int, expected: list[list[int]]) -> None:  # type: ignore[no-untyped-def]
    assert failures(n, edges, center) == expected


def test_failures_do_not_recurse_on_a_long_path() -> None:
    n = 3000
    lost = edge_failures(n, links(*((v, v + 1) for v in range(n - 1))), 0)
    assert lost[0] == list(range(1, n)) and lost[-1] == [n - 1]


@settings(max_examples=200)
@given(graphs(min_n=1, max_n=14), st.data())
def test_failures_match_bfs_and_networkx(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    shuffled = data.draw(st.permutations(edges))
    lost = edge_failures(n, shuffled, center)
    assert lost == edge_failures_bfs(n, shuffled, center)
    bridges = {frozenset(b) for b in nx.bridges(nx_graph(n, edges))}
    assert [bool(points) for points in lost] == [frozenset((e.u, e.v)) in bridges for e in shuffled]


def test_backup_network_on_hand_examples() -> None:
    assert two_edge_connected(1, [], []) == []
    triangle = complete(3)
    assert two_edge_connected(3, triangle, kruskal_mst(3, triangle).edges) == sorted(triangle, key=lambda e: e.weight_km)
    # Đường thẳng cộng tuyến đóng vòng: chỉ có đúng một mạng 2-liên thông cạnh.
    assert pairs_of(two_edge_connected(4, CYCLE, PATH)) == pairs_of(CYCLE)
    assert pairs_of(two_edge_connected(5, TWO_CYCLES, kruskal_mst(5, TWO_CYCLES).edges)) == pairs_of(TWO_CYCLES)


def test_backup_network_drops_a_tree_edge_when_the_ring_is_cheaper() -> None:
    """Bốn góc hình vuông có thêm điểm giữa: cây là hình sao, mạng dự phòng là vòng năm tuyến."""
    points = [(1.0, 1.0), (0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]
    edges = complete(5, lambda u, v: math.dist(points[u], points[v]))
    tree = kruskal_mst(5, edges).edges
    network = two_edge_connected(5, edges, tree)
    assert len(network) == 5
    assert total(network) == pytest.approx(6 + 2 * math.sqrt(2))
    assert not set(tree) <= set(network)


def test_backup_network_without_a_ring_still_exists() -> None:
    """Hai tam giác chung một điểm: không có vòng qua mọi điểm, vì vòng cần tuyến bị cấm."""
    tree = kruskal_mst(5, TWO_CYCLES).edges
    assert pairs_of(two_edge_connected(5, TWO_CYCLES, tree)) == pairs_of(TWO_CYCLES)


@pytest.mark.parametrize(
    ("n", "edges", "bridge"),
    [(2, links((0, 1)), (0, 1)), (4, PATH, (0, 1)), (6, BRIDGED, (2, 3))],
)
def test_backup_network_names_the_bridge(n: int, edges: list[Edge], bridge: tuple[int, int]) -> None:
    with pytest.raises(NoBackupError, match=f"tuyến {bridge[0]} - {bridge[1]}") as caught:
        two_edge_connected(n, edges, kruskal_mst(n, edges).edges)
    assert (caught.value.edge.u, caught.value.edge.v) == bridge
    assert isinstance(caught.value, ValueError)


@settings(max_examples=150)
@given(graphs(min_n=2, max_n=12))
def test_backup_network_matches_networkx_and_has_no_spare_edge(graph: tuple[int, list[Edge]]) -> None:
    n, edges = graph
    whole = nx_graph(n, edges)
    if nx.has_bridges(whole):
        with pytest.raises(NoBackupError):
            two_edge_connected(n, edges, kruskal_mst(n, edges).edges)
        return
    network = two_edge_connected(n, edges, kruskal_mst(n, edges).edges)
    built = nx_graph(n, network)
    assert nx.is_k_edge_connected(built, 2)
    for e in network:  # không tuyến nào tốn tiền mà bỏ được
        if e.weight_km > 0:
            built.remove_edge(e.u, e.v)
            assert not nx.is_connected(built) or nx.has_bridges(built)
            built.add_edge(e.u, e.v)


@settings(max_examples=80, deadline=None)
@given(point_graphs(max_n=6))
def test_backup_network_near_optimum_on_small_point_sets(graph: tuple[int, list[Edge]]) -> None:
    """Đối chứng vét cạn trên n <= 6. Tỷ số lớn nhất đo được ghi trong báo cáo, ngưỡng này chỉ để bắt hỏng."""
    n, edges = graph
    ours = total(two_edge_connected(n, edges, kruskal_mst(n, edges).edges))
    best = cheapest_2ec(n, edges)
    assert best - 1e-9 <= ours <= 1.2 * best + 1e-9


def test_exchange_improves_the_cover() -> None:
    """Ca mà bước đổi tuyến là cần thiết: phủ cây rồi bỏ thừa cho 11, đổi tuyến xuống được 10 (bằng tối ưu)."""
    weights = {(0, 1): 1.0, (0, 2): 4.0, (0, 3): 3.0, (1, 2): 2.0, (1, 4): 3.0, (2, 3): 1.0, (3, 4): 2.0}
    edges = [Edge(u, v, w) for (u, v), w in weights.items()]
    assert total(two_edge_connected(5, edges, kruskal_mst(5, edges).edges)) == cheapest_2ec(5, edges)


def weighted(*rows: tuple[int, int, float]) -> list[Edge]:
    return [Edge(u, v, float(w)) for u, v, w in rows]


def test_cheaper_of_the_covers_wins() -> None:
    """Các giá trị λ cho những cách phủ khác nhau; phải lấy cách rẻ nhất, không phải cách ít tuyến nhất."""
    edges = weighted((0, 1, 3), (0, 3, 9), (0, 4, 3), (1, 2, 8), (1, 3, 5), (1, 4, 2), (2, 4, 9), (3, 4, 2))
    assert total(two_edge_connected(5, edges, kruskal_mst(5, edges).edges)) == 30


@pytest.mark.parametrize(
    ("n", "edges", "expected"),
    [
        # Ứng viên tham lam không phải rẻ nhất: phải thử COVER với các λ rồi lấy ứng viên rẻ nhất.
        (4, weighted((0, 1, 1), (0, 2, 6), (0, 3, 1), (1, 2, 9), (1, 3, 1), (2, 3, 3)), 7),
        # Ca cần bước đổi một tuyến lấy tuyến rẻ hơn.
        (5, weighted((0, 1, 3), (0, 2, 7), (0, 3, 1), (0, 4, 2), (1, 2, 1), (2, 3, 8), (3, 4, 8)), 15),
    ],
)
def test_backup_edges_cheapest_candidate(n: int, edges: list[Edge], expected: float) -> None:
    assert total(add_backup_edges(n, edges, kruskal_mst(n, edges).edges, 2, 0)) == expected


def test_backup_edges_take_less_damage_before_lower_cost() -> None:
    """Che mức tham lam đạt được (mất 1 điểm) thì {3-4} giá 4 là rẻ nhất, nhưng {0-1, 2-4} giá 5 không để mất điểm nào."""
    edges = weighted((0, 1, 3), (0, 2, 1), (0, 3, 2), (0, 4, 1), (1, 3, 2), (2, 4, 2), (3, 4, 4))
    tree = kruskal_mst(5, edges).edges
    added = add_backup_edges(5, edges, tree, 2, 4)
    assert pairs_of(added) == {(0, 1), (2, 4)} and worst(5, tree + added, 4) == 0


def test_backup_edges_stay_out_when_the_worst_case_cannot_improve() -> None:
    # 0-1 là cầu duy nhất nối trung tâm; thêm 1-3 chỉ đỡ các tuyến khác, mức tệ nhất vẫn là 3 điểm.
    edges = weighted((0, 1, 1), (1, 2, 1), (2, 3, 1), (1, 3, 2))
    assert add_backup_edges(4, edges, kruskal_mst(4, edges).edges, 1, 0) == []


@pytest.mark.parametrize(
    ("tree", "extra", "expected"),
    [
        pytest.param(
            links((0, 1), (0, 2), (1, 6), (1, 9), (2, 3), (2, 7), (2, 12), (3, 4), (4, 5), (4, 8), (7, 10), (10, 11), (12, 13)),
            weighted((0, 3, 4), (4, 12, 2), (5, 11, 2), (6, 11, 2)),
            [(10, 0), (3, 4), (1, 4), (1, 4), (1, 4)],  # bản đầu: r = 2 mất 1 điểm, r = 3 lại mất 2
            id="14-points",
        ),
        pytest.param(
            links((0, 1), (0, 2), (0, 3), (0, 6), (1, 4), (2, 5), (4, 7), (5, 8)),
            weighted((1, 8, 8), (2, 4, 2), (2, 7, 3), (4, 5, 8), (6, 7, 4)),
            [(3, 0), (1, 8), (1, 8), (1, 8), (1, 8)],  # bản đầu: từ r = 3 vẫn mất 1 điểm mà phần thêm dài 10
            id="9-points",
        ),
    ],
)
def test_backup_edges_do_not_get_worse_when_more_are_allowed(
    tree: list[Edge], extra: list[Edge], expected: list[tuple[int, float]]
) -> None:
    """Hai đồ thị mà bản đầu của F5 cho kết quả tệ hơn khi tăng r: (thiệt hại lớn nhất, phần thêm) theo r = 0, 1, …

    Các giá trị mong đợi đều là tối ưu, tìm bằng vét cạn.
    """
    n = len(tree) + 1
    for r, best in enumerate(expected):
        added = add_backup_edges(n, tree + extra, tree, r, 0)
        assert (worst(n, tree + added, 0), total(added)) == best == brute_force(n, tree + extra, tree, r, 0)


def test_backup_edges_may_miss_a_fix_when_links_are_banned() -> None:
    """Giới hạn đã biết của F5 (F5 tốt lên thì sửa bài này): không thêm tuyến nào chưa chắc là không có cách.

    Hình sao bốn lá, chỉ được thêm bốn tuyến. 1-2 và 3-4 là đủ để không điểm nào mất kết nối. Nhưng tham lam lấy 1-3
    trước vì rẻ hơn 1-2; hai lá còn lại, 2 và 4, không được nối với nhau nên phải thêm hai tuyến nữa.
    """
    star = links((0, 1), (0, 2), (0, 3), (0, 4))
    edges = star + weighted((1, 2, 9), (1, 3, 4), (1, 4, 4), (3, 4, 4))
    assert brute_force(5, edges, star, 2, 0) == (0, 13)
    assert add_backup_edges(5, edges, star, 2, 0) == []
    assert pairs_of(add_backup_edges(5, edges, star, 3, 0)) == {(1, 2), (1, 3), (1, 4)}


@st.composite
def cover_cases(draw: st.DrawFn) -> tuple[list[tuple[Edge, int]], int, float]:
    masks = draw(st.lists(st.tuples(st.integers(0, 9), st.integers(1, 255)), min_size=1, max_size=20))
    pool = [(Edge(i, i + 1, float(w)), mask) for i, (w, mask) in enumerate(sorted(masks, key=lambda m: m[0]))]
    reachable = 0
    for _, mask in pool:
        reachable |= mask
    return pool, reachable & draw(st.integers(0, 255)), draw(st.sampled_from([0.0, 1.0, 20.0]))


@settings(max_examples=300)
@given(cover_cases())
def test_cover_picks_the_same_links_as_a_full_scan(case: tuple[list[tuple[Edge, int]], int, float]) -> None:
    pool, need, penalty = case
    expected, left = [], need
    while left:
        best = min(
            (link for link in pool if link[1] & left),
            key=lambda link: ((link[0].weight_km + penalty) / (link[1] & left).bit_count(), link[0].weight_km, link[0].u),
        )
        expected.append(best)
        left &= ~best[1]
    assert _greedy_cover(pool, need, penalty) == expected


def test_redundant_links_are_dropped_dearest_first() -> None:
    cheap, middle, dear = (Edge(0, 1, 1.0), 0b01), (Edge(1, 2, 2.0), 0b10), (Edge(2, 3, 9.0), 0b11)
    assert _drop_redundant_links([cheap, dear, middle], 0b11) == [middle, cheap]


def test_leximin_takes_the_cheaper_link_on_a_tie() -> None:
    first, second = (Edge(0, 2, 1.0), 0b110), (Edge(2, 0, 2.0), 0b110)
    assert _leximin_greedy([first, second], 1, [0, 1, 2], [-1, 0, 1], [3, 2, 1], [0, 0b010, 0b110]) == ([first], 0)


def test_two_triangles_apart_are_not_2_edge_connected() -> None:
    adj = [{1, 2}, {0, 2}, {0, 1}, {4, 5}, {3, 5}, {3, 4}]
    assert not _is_two_edge_connected(adj)


@settings(max_examples=200, deadline=None)
@given(graphs(min_n=3, max_n=8, weights=st.integers(0, 9).map(float)))
def test_exchange_stops_only_when_no_single_swap_helps(graph: tuple[int, list[Edge]]) -> None:
    """Bước 4 của F3, kiểm độc lập bằng networkx: kết quả không còn tuyến thừa, và thêm tuyến nào rồi bỏ thừa
    (đắt trước) cũng không rẻ hơn.
    """
    n, edges = graph
    if nx.has_bridges(nx_graph(n, edges)):
        return
    network = _exchange_edges(n, edges, edges)
    assert nx.is_k_edge_connected(nx_graph(n, network), 2)

    def order(e: Edge) -> tuple[float, int, int]:
        return e.weight_km, e.u, e.v

    for new in [None, *(e for e in edges if e not in network)]:
        trial = nx_graph(n, network + ([new] if new else []))
        kept = network + ([new] if new else [])
        for e in sorted(network, key=order, reverse=True):
            trial.remove_edge(e.u, e.v)
            if nx.is_connected(trial) and not nx.has_bridges(trial):
                kept.remove(e)
            else:
                trial.add_edge(e.u, e.v)
        assert total(kept) >= total(network) if new else len(kept) == len(network)


@settings(max_examples=100)
@given(point_graphs(max_n=14))
def test_closed_tour_has_no_improving_2_opt_move(graph: tuple[int, list[Edge]]) -> None:
    n, edges = graph
    tour = _closed_tour(n, edges, list(range(n)))
    assert nx.is_k_edge_connected(nx_graph(n, tour), 2) and len(tour) == n
    weight = {frozenset((e.u, e.v)): e.weight_km for e in edges}
    cycle = [a for a, _ in nx.find_cycle(nx_graph(n, tour), 0)]
    for i, j in combinations(range(n), 2):
        a, b, c, d = cycle[i], cycle[i + 1 - n], cycle[j], cycle[j + 1 - n]
        if len({a, b, c, d}) == 4:
            assert weight[frozenset((a, c))] + weight[frozenset((b, d))] >= weight[frozenset((a, b))] + weight[frozenset((c, d))] - 1e-9


def test_closed_tour_needs_three_points() -> None:
    assert _closed_tour(2, links((0, 1)), [0, 1]) == []


def test_backup_edges_on_hand_examples() -> None:
    edges = complete(4)
    assert add_backup_edges(4, edges, PATH, 0, 0) == []
    assert pairs_of(add_backup_edges(4, edges, PATH, 1, 0)) == {(0, 3)}
    assert add_backup_edges(1, [], [], 3, 0) == []
    assert add_backup_edges(4, PATH, PATH, 3, 0) == []  # không còn tuyến nào ngoài cây
    star = complete(4, lambda u, v: 1.0 if u == 0 else float(u + v))
    # Hình sao: một tuyến không hạ được thiệt hại lớn nhất (vẫn 1 điểm), nên không thêm gì.
    assert add_backup_edges(4, star, STAR, 1, 0) == []
    assert pairs_of(add_backup_edges(4, star, STAR, 2, 0)) == {(1, 2), (1, 3)}


def test_backup_edges_cut_the_biggest_branch_first() -> None:
    # Gốc 0 có hai nhánh: nhánh 1-2-3 (ba điểm) và nhánh 4 (một điểm). Một tuyến phải lo nhánh dài.
    tree = links((0, 1), (1, 2), (2, 3), (0, 4))
    edges = tree + [Edge(0, 3, 50.0), Edge(0, 2, 1.0), Edge(3, 4, 90.0)]
    assert pairs_of(add_backup_edges(5, edges, tree, 1, 0)) == {(3, 4)}


def test_backup_edge_is_swapped_for_a_cheaper_one_covering_the_same_need() -> None:
    # Một tuyến không lo hết ba nhánh, nên chỉ cần che nhánh dài: tuyến rẻ (0, 2) đủ, không cần (3, 4) đắt.
    tree = links((0, 1), (1, 2), (2, 3), (0, 4), (0, 5))
    edges = tree + [Edge(3, 4, 90.0), Edge(0, 2, 1.0), Edge(0, 3, 50.0)]
    assert pairs_of(add_backup_edges(6, edges, tree, 1, 0)) == {(0, 2)}


def brute_force(n: int, edges: list[Edge], tree: list[Edge], r: int, center: int) -> tuple[int, float]:
    others = [e for e in edges if e not in tree]
    return min(
        (worst(n, tree + list(a), center), total(list(a)))
        for k in range(min(r, len(others)) + 1)
        for a in combinations(others, k)
    )


@settings(max_examples=150, deadline=None)
@given(graphs(min_n=2, max_n=6), st.integers(0, 2), st.data())
def test_backup_edges_against_brute_force(graph: tuple[int, list[Edge]], r: int, data: st.DataObject) -> None:
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    tree = kruskal_mst(n, edges).edges
    added = add_backup_edges(n, edges, tree, r, center)
    best_worst, best_cost = brute_force(n, edges, tree, r, center)
    ours = worst(n, tree + added, center)
    assert len(added) <= r and ours >= best_worst
    if r <= 1:  # một tuyến thì tham lam leximin đạt đúng mức xấu nhất tối ưu
        assert ours == best_worst
    if ours == best_worst:
        assert total(added) >= best_cost - 1e-9


@pytest.mark.parametrize(
    ("n", "tree", "center", "floors"),
    [
        (1, [], 0, [0, 0, 0]),
        (4, PATH, 0, [3, 0, 0]),       # hai lá (kể cả trung tâm): một tuyến là đủ
        (4, STAR, 0, [1, 1, 0]),       # ba lá cần hai tuyến
        (4, STAR, 1, [3, 1, 0]),       # D = 0 còn ba lá 2, 3, 1; D = 1 chỉ còn đường 1 - 0
        (7, links((0, 1), (1, 2), (0, 3), (3, 4), (0, 5), (5, 6)), 0, [2, 2, 0]),  # ba nhánh dài 2: một tuyến không đủ
    ],
)
def test_floor_on_hand_examples(n: int, tree: list[Edge], center: int, floors: list[int]) -> None:
    assert [worst_loss_floor(n, tree, r, center) for r in range(3)] == floors


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda: edge_failures(0, [], 0), "Số điểm"),
        (lambda: edge_failures_bfs(0, [], 0), "Số điểm"),
        (lambda: edge_failures(2, links((0, 1)), 2), "Trung tâm"),
        (lambda: edge_failures(2, links((0, 1)), -1), "Trung tâm"),
        (lambda: edge_failures(3, links((0, 1)), 0), "không liên thông"),
        (lambda: edge_failures_bfs(3, links((0, 1)), 0), "không liên thông"),
        (lambda: two_edge_connected(0, [], []), "Số điểm"),
        (lambda: two_edge_connected(3, links((0, 1)), links((0, 1))), "Cây khung không hợp lệ"),
        (lambda: two_edge_connected(3, complete(3), complete(3)), "Cây khung không hợp lệ"),
        (lambda: two_edge_connected(4, complete(4), links((0, 1), (1, 2), (0, 2))), "Cây khung không hợp lệ"),
        (lambda: add_backup_edges(2, links((0, 1)), links((0, 1)), -1, 0), "không được âm"),
        (lambda: add_backup_edges(2, links((0, 1)), links((0, 1)), 1, 2), "Trung tâm"),
        (lambda: worst_loss_floor(2, links((0, 1)), -1, 0), "không được âm"),
        (lambda: worst_loss_floor(2, links((0, 1)), 1, 5), "Trung tâm"),
        (lambda: worst_loss_floor(0, [], 1, 0), "Số điểm"),
    ],
)
def test_rejects_bad_arguments(call: Callable[[], object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        call()
