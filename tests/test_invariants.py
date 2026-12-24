"""Bốn phát biểu, kiểm đúng ở dạng đã chứng minh trong báo cáo (R3): ba về cây khung, một về F5 khi r = 1.

`test_core_properties.py` và `test_resilience.py` chỉ kiểm hệ quả hay một phần của chúng; ở đây kiểm nguyên phát
biểu. Tệp để riêng vì `scripts/experiments.py` đo đột biến bằng hai tệp đó: thêm bài, hay thêm một dòng vào bài
`@given` có sẵn (hạt giống lấy từ chữ của bài), sẽ đổi số ở bảng E8.
"""
from __future__ import annotations

from itertools import combinations

import networkx as nx
import pytest
from hypothesis import given
from hypothesis import strategies as st
from test_core_properties import graphs, nx_graph, total, worst
from test_resilience import brute_force

from fibernet.mst import Edge, kruskal_mst
from fibernet.resilience import add_backup_edges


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
