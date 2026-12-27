"""Các phát biểu kiểm đúng ở dạng đã chứng minh trong báo cáo (R3): cây khung, hợp–tìm, Prim, F3 và F5.

`test_core_properties.py` và `test_resilience.py` chỉ kiểm hệ quả hay một phần của chúng; ở đây kiểm nguyên phát
biểu. Tệp để riêng vì `scripts/experiments.py` đo đột biến bằng hai tệp đó: thêm bài, hay thêm một dòng vào bài
`@given` có sẵn (hạt giống lấy từ chữ của bài), sẽ đổi số ở bảng E8.
"""
from __future__ import annotations

import heapq
from itertools import combinations

import networkx as nx
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st
from test_core_properties import graphs, nx_graph, total, union_sequences, worst
from test_resilience import brute_force

from fibernet import mst
from fibernet.dsu import DisjointSetUnion
from fibernet.mst import Edge, kruskal_mst
from fibernet.resilience import (
    NoBackupError,
    _leximin_greedy,
    _links_outside_tree,
    _rooted_tree,
    add_backup_edges,
    two_edge_connected,
    worst_loss_floor,
)


def minimal_trees(n: int, edges: list[Edge]) -> list[set[Edge]]:
    """Mọi cây khung nhỏ nhất, bằng vét cạn."""
    trees = [set(some) for some in combinations(edges, n - 1) if nx.is_connected(nx_graph(n, list(some)))]
    smallest = min(total(list(tree)) for tree in trees)
    return [tree for tree in trees if total(list(tree)) == smallest]


@given(graphs(min_n=2, max_n=5), st.data())
def test_4_1_cut_property_with_links_already_chosen(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    """F nằm trong một cây khung nhỏ nhất và không qua lát cắt: thêm tuyến nhẹ nhất qua lát cắt thì vẫn thế."""
    n, edges = graph
    side = data.draw(st.sets(st.integers(0, n - 1), min_size=1, max_size=n - 1))
    crossing = {e for e in edges if (e.u in side) != (e.v in side)}
    lightest = {e for e in crossing if e.weight_km == min(f.weight_km for f in crossing)}
    minimal = minimal_trees(n, edges)
    for tree in minimal:
        chosen = tree - crossing  # F lớn nhất có thể; F nhỏ hơn thì điều cần kiểm càng dễ đúng
        assert all(any(chosen | {e} <= other for other in minimal) for e in lightest)
    if len(lightest) == 1:
        assert all(lightest <= tree for tree in minimal)


@given(graphs(min_n=2))
def test_4_3_invariants_hold_at_every_kruskal_step(graph: tuple[int, list[Edge]]) -> None:
    """I1, I2, I3 trong chứng minh Kruskal, đọc từ nhật ký từng bước mà giao diện đang chiếu."""
    n, edges = graph
    result = kruskal_mst(n, edges)
    chosen: list[Edge] = []
    seen: list[Edge] = []
    for step in result.steps:
        if step.action == "stop_early":
            break
        link = Edge(step.u, step.v, step.weight_km)
        assert not seen or seen[-1].weight_km <= link.weight_km
        apart = not nx.has_path(nx_graph(n, chosen), link.u, link.v)
        assert (step.action == "accept") == apart  # I2: hợp–tìm và mạng (V, F) luôn nói cùng một điều
        chosen += [link] if apart else []
        seen.append(link)
        now = nx_graph(n, chosen)
        assert all(nx.has_path(now, e.u, e.v) for e in seen)  # I3
        assert (step.mst_edges_count, step.mst_weight_km) == (len(chosen), total(chosen))
    # I1: F ở mọi bước là phần đầu của kết quả cuối, và kết quả cuối là cây khung nhỏ nhất
    assert chosen == result.edges and nx.is_tree(nx_graph(n, chosen))
    assert total(chosen) == nx.minimum_spanning_tree(nx_graph(n, edges)).size(weight="weight")


@given(graphs(min_n=2, max_n=5), st.data())
def test_4_5_only_one_spanning_tree_is_minimal(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    n, edges = graph
    weights = data.draw(st.permutations(range(len(edges))))
    distinct = [Edge(e.u, e.v, float(w)) for e, w in zip(edges, weights)]
    assert minimal_trees(n, distinct) == [set(kruskal_mst(n, distinct).edges)]


@given(graphs(min_n=2, max_n=6), st.data())
def test_f5_with_one_link_is_optimal(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    """r = 1: thiệt hại lớn nhất thấp nhất có thể, và ngắn nhất trong các cách đạt mức đó (so với vét cạn)."""
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    tree = kruskal_mst(n, edges).edges
    added = add_backup_edges(n, edges, tree, 1, center)
    best_worst, best_cost = brute_force(n, edges, tree, 1, center)
    assert worst(n, tree + added, center) == best_worst
    assert total(added) == pytest.approx(best_cost)


@given(graphs(min_n=3, max_n=5))
def test_4_2_cycle_property_as_stated(graph: tuple[int, list[Edge]]) -> None:
    """Tuyến nặng nhất của một chu trình vắng mặt ở ít nhất một cây khung nhỏ nhất; nặng nhất duy nhất thì vắng ở mọi cây."""
    n, edges = graph
    minimal = minimal_trees(n, edges)
    by_pair = {frozenset((e.u, e.v)): e for e in edges}
    for cycle in nx.simple_cycles(nx_graph(n, edges)):
        ring = [by_pair[frozenset((cycle[i - 1], cycle[i]))] for i in range(len(cycle))]
        heaviest = [e for e in ring if e.weight_km == max(f.weight_km for f in ring)]
        assert all(any(e not in tree for tree in minimal) for e in heaviest)
        if len(heaviest) == 1:
            assert not any(heaviest[0] in tree for tree in minimal)


@given(graphs(min_n=2), st.data())
def test_4_4_prim_heap_holds_every_link_of_the_cut(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    """I2 của Prim: trước mỗi lần lấy ra, đống chứa mọi tuyến đi qua lát cắt giữa phần đã nối và phần còn lại."""
    n, edges = graph
    start = data.draw(st.integers(0, n - 1))
    inside, pop, held_the_cut = {start}, heapq.heappop, []

    def watching_pop(queue: list[tuple[float, int, int, int]]) -> tuple[float, int, int, int]:
        cut = {(e.weight_km, e.u, e.v) for e in edges if (e.u in inside) != (e.v in inside)}
        held_the_cut.append(cut <= {(w, u, v) for w, u, v, _ in queue})
        item = pop(queue)
        inside.add(item[3])
        return item

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(mst.heapq, "heappop", watching_pop)
        mst.prim_mst(n, edges, start)
    assert held_the_cut and all(held_the_cut)


@given(union_sequences())
def test_union_find_sizes_stay_positive_and_grow_towards_the_root(sequence: tuple[int, list[tuple[int, int]]]) -> None:
    """Hai bất biến của mô hình Lean (mục 4.11), đọc trên bản Python sau từng phép hợp."""
    n, pairs = sequence
    dsu = DisjointSetUnion(n)
    for a, b in [(0, 0), *pairs]:
        dsu.union(a, b)
        assert all(size > 0 for size in dsu.size)
        assert all(dsu.size[x] < dsu.size[parent] for x, parent in enumerate(dsu.parent) if parent != x)


@given(graphs(min_n=3))
def test_4_7_backup_network_has_at_most_2n_minus_2_links(graph: tuple[int, list[Edge]]) -> None:
    """Mục 4.7: mạng dự phòng có nhiều nhất 2(n - 1) tuyến. Số 4.7 ở tên bài là số mục; mệnh đề 4.7 có bài riêng."""
    n, edges = graph
    try:
        network = two_edge_connected(n, edges, kruskal_mst(n, edges).edges)
    except NoBackupError:  # đồ thị có cầu: mệnh đề 4.8, đã có bài riêng
        return
    assert len(network) <= 2 * (n - 1)


@given(graphs(min_n=2), st.data())
def test_4_11_never_worse_than_the_first_links_of_step_one(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    """Vế sau của mệnh đề 4.11: worst(T ∪ A_r) ≤ D_i với i = min(r, |L|), L là dãy tuyến của bước 1."""
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    tree = kruskal_mst(n, edges).edges
    order, parent, size, up = _rooted_tree(n, tree, center)
    greedy, _ = _leximin_greedy(_links_outside_tree(edges, tree, up), n, order, parent, size, up)
    level = [worst(n, tree + [e for e, _ in greedy[:i]], center) for i in range(len(greedy) + 1)]
    for r in range(n + 1):
        assert worst(n, tree + add_backup_edges(n, edges, tree, r, center), center) <= level[min(r, len(greedy))]


@given(graphs(min_n=3, max_n=9), st.data())
def test_f5_adds_nothing_on_a_complete_graph_only_when_r_is_too_small(
    graph: tuple[int, list[Edge]], data: st.DataObject
) -> None:
    """Mục 4.8: p cạnh cây có s lớn nhất thì cần ⌈p/2⌉ tuyến; F5 không thêm gì khi và chỉ khi r nhỏ hơn số đó."""
    n, edges = graph
    assume(len(edges) == n * (n - 1) // 2)
    center = data.draw(st.integers(0, n - 1))
    tree = kruskal_mst(n, edges).edges
    order, _, size, _ = _rooted_tree(n, tree, center)
    largest = sum(size[v] == max(size[u] for u in order[1:]) for v in order[1:])
    for r in range(n + 1):
        assert (not add_backup_edges(n, edges, tree, r, center)) == (r < (largest + 1) // 2)


@given(graphs(min_n=3, max_n=6), st.data())
def test_4_12_floor_is_reached_on_complete_graphs(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    """Mục 4.8: trên đồ thị đầy đủ, n ≥ 3, có r tuyến đạt đúng cận dưới của mệnh đề 4.12 (so với vét cạn)."""
    n, edges = graph
    assume(len(edges) == n * (n - 1) // 2)
    center = data.draw(st.integers(0, n - 1))
    tree = kruskal_mst(n, edges).edges
    others = [e for e in edges if e not in tree]
    for r in range(3):
        best = min(worst(n, tree + list(some), center) for k in range(r + 1) for some in combinations(others, k))
        assert best == worst_loss_floor(n, tree, r, center)
