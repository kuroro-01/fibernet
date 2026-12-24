"""Cây khung có giới hạn số cổng: ví dụ tính tay được và đối chứng vét cạn."""
from __future__ import annotations

from itertools import combinations

import networkx as nx
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from test_core_properties import graphs, nx_graph, total

from fibernet.mst import Edge, kruskal_mst
from fibernet.ports import PortLimitError, limited_tree

STAR_CHEAP = [Edge(0, v, 1.0) for v in range(1, 4)] + [Edge(u, v, 5.0 + u) for u, v in combinations(range(1, 4), 2)]


def test_star_is_broken_up_by_the_port_limit() -> None:
    assert [(e.u, e.v) for e in limited_tree(4, STAR_CHEAP, 3)] == [(0, 1), (0, 2), (0, 3)]
    assert [(e.u, e.v) for e in limited_tree(4, STAR_CHEAP, 2)] == [(0, 1), (0, 2), (1, 3)]


def test_one_port_only_connects_two_points() -> None:
    assert limited_tree(1, [], 1) == []
    assert limited_tree(2, [Edge(0, 1, 2.0)], 1) == [Edge(0, 1, 2.0)]
    with pytest.raises(PortLimitError, match="điểm 2"):
        limited_tree(3, [Edge(0, 1, 1.0), Edge(1, 2, 1.0), Edge(0, 2, 1.0)], 1)


def test_forbidden_links_can_make_the_limit_impossible() -> None:
    with pytest.raises(PortLimitError, match="2 cổng mỗi điểm: điểm 3 không tới được điểm 0") as caught:
        limited_tree(4, STAR_CHEAP[:3], 2)
    assert caught.value.points == (3, 0)
    assert issubclass(PortLimitError, ValueError)


@pytest.mark.parametrize(("n", "ports", "message"), [(0, 2, "Số điểm"), (2, 0, "Số cổng")])
def test_rejects_bad_arguments(n: int, ports: int, message: str) -> None:
    with pytest.raises(ValueError, match=message) as caught:
        limited_tree(n, [], ports)
    assert not isinstance(caught.value, PortLimitError)


@settings(max_examples=150)
@given(graphs(min_n=1, max_n=6), st.integers(1, 4))
def test_limited_tree_against_brute_force(graph: tuple[int, list[Edge]], ports: int) -> None:
    n, edges = graph
    feasible = [
        total(list(t))
        for t in combinations(edges, n - 1)
        if nx.is_tree(built := nx_graph(n, list(t))) and all(d <= ports for _, d in built.degree())
    ]
    try:
        tree = limited_tree(n, edges, ports)
    except PortLimitError:
        return  # tham lam có thể không thấy cây dù có; trên đồ thị đầy đủ với b >= 2 thì mệnh đề 4.12 cấm điều đó
    assert total(tree) >= min(feasible)
    if ports >= n - 1:  # không bị giới hạn thì phải là cây khung nhỏ nhất
        assert total(tree) == total(kruskal_mst(n, edges).edges)
