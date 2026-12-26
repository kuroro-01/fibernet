"""Hai bản cài của F3, F4, F5 và giới hạn cổng, chạy trên cùng dữ liệu.

Bản thứ nhất là `resilience.py`, `ports.py`: API, trang, thực nghiệm và báo cáo dùng bản này. Bản thứ hai là
`failure_analysis.py`, `backup_network.py`, `resilience_greedy.py`, `degree_limited.py`: ứng dụng không gọi tới, ở đây
nó làm bên đối chứng. Hai bản chỉ dùng chung `Edge` và hợp–tìm.

F4 có đúng một đáp án, giới hạn cổng dùng cùng một quy tắc chọn, nên ở hai phần này kết quả phải giống hệt. F3 và F5 là
heuristic, hai mạng được phép khác nhau: chỉ kiểm những điều cả hai cùng phải giữ.
"""
from __future__ import annotations

import random
from itertools import pairwise
from pathlib import Path

import networkx as nx
import pytest
from hypothesis import given
from hypothesis import strategies as st
from test_core_properties import graphs, is_2ec, nx_graph, total, worst

from fibernet.backup_network import build_backup_network
from fibernet.degree_limited import degree_limited_kruskal
from fibernet.failure_analysis import (
    analyze_all_failures,
    analyze_failure,
    disconnected_after_failure,
)
from fibernet.geo import load_provinces_json
from fibernet.mst import Edge, build_complete_graph_edges, kruskal_mst
from fibernet.ports import PortLimitError, limited_tree
from fibernet.resilience import (
    NoBackupError,
    add_backup_edges,
    edge_failures,
    two_edge_connected,
    worst_loss_floor,
)
from fibernet.resilience_greedy import improve_network_resilience

Graph = tuple[int, list[Edge]]
POINTS = Path(__file__).parents[1] / "data/processed/provinces_points.json"


def both_f5(n: int, edges: list[Edge], tree: list[Edge], r: int, center: int) -> tuple[list[Edge], list[Edge]]:
    """Các tuyến mà bản thứ nhất, bản thứ hai thêm vào cây."""
    second = improve_network_resilience(n, tree, edges, r, center)
    assert second.final_worst_damage == worst(n, second.edges, center)  # số bản thứ hai tự báo, F4 của bản thứ nhất đếm
    return add_backup_edges(n, edges, tree, r, center), second.added_edges


@given(graphs(), st.randoms(use_true_random=False), st.data())
def test_f4_every_cut_loses_the_same_points(graph: Graph, rng: random.Random, data: st.DataObject) -> None:
    n, edges = graph
    edges = [Edge(e.v, e.u, e.weight_km) if rng.random() < 0.5 else e for e in rng.sample(edges, len(edges))]
    center = data.draw(st.integers(0, n - 1))
    lost = edge_failures(n, edges, center)
    assert analyze_all_failures(n, edges, center) == {
        (min(e.u, e.v), max(e.u, e.v)): len(points) for e, points in zip(edges, lost)
    }
    for edge, points in zip(edges, lost):
        assert sorted(analyze_failure(n, edges, center, edge).disconnected_nodes) == points
        assert sorted(disconnected_after_failure(n, edges, center, edge)) == points  # bản BFS


@given(graphs(), st.integers(1, 5))
def test_port_limit_gives_the_same_tree_or_both_refuse(graph: Graph, ports: int) -> None:
    n, edges = graph
    try:
        tree = limited_tree(n, edges, ports)
    except PortLimitError:
        with pytest.raises(ValueError):
            degree_limited_kruskal(n, edges, ports)
        return
    assert degree_limited_kruskal(n, edges, ports).edges == tree


@given(graphs(min_n=2))
def test_f3_both_networks_survive_any_cut_or_both_refuse(graph: Graph) -> None:
    n, edges = graph
    tree = kruskal_mst(n, edges).edges
    if nx.has_bridges(nx_graph(n, edges)):
        with pytest.raises(NoBackupError):
            two_edge_connected(n, edges, tree)
        with pytest.raises(ValueError, match="Không thể"):
            build_backup_network(n, tree, edges)
        return
    for network in (two_edge_connected(n, edges, tree), build_backup_network(n, tree, edges).edges):
        assert is_2ec(n, network) and set(network) <= set(edges)


@given(graphs(min_n=2), st.data())
def test_f5_more_links_never_hurt_in_either_version(graph: Graph, data: st.DataObject) -> None:
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    tree = kruskal_mst(n, edges).edges
    runs = [both_f5(n, edges, tree, r, center) for r in range(5)]
    for version in zip(*runs):
        losses = [worst(n, tree + added, center) for added in version]
        assert losses[0] == worst(n, tree, center) and all(more <= fewer for fewer, more in pairwise(losses))
        for r, added in enumerate(version):
            assert len(added) <= r and set(added) <= set(edges)
            assert losses[r] >= worst_loss_floor(n, tree, r, center)
    # Một tuyến: cả hai đều xét mọi tuyến nên cùng đạt mức thấp nhất; bản thứ nhất lấy tuyến rẻ nhất đạt mức đó.
    first, second = runs[1]
    assert worst(n, tree + first, center) == worst(n, tree + second, center) and total(first) <= total(second)


@pytest.mark.parametrize(("n", "center", "links", "losses"), [
    (5, 1, {(0, 1): 2, (0, 2): 2, (0, 3): 1, (1, 2): 1, (1, 3): 3, (1, 4): 1, (2, 4): 2}, (0, 1)),
    (10, 2, {(0, 2): 1, (0, 4): 5, (1, 3): 0, (1, 5): 0, (1, 8): 0, (2, 8): 0, (2, 9): 5, (3, 4): 0, (3, 7): 2,
             (4, 6): 3, (5, 9): 0, (6, 7): 4, (6, 9): 1, (7, 9): 2}, (1, 0)),
])
def test_f5_neither_version_always_wins(
    n: int, center: int, links: dict[tuple[int, int], int], losses: tuple[int, int]
) -> None:
    """Từ hai tuyến trở lên, mỗi bản có đồ thị mà nó để lại thiệt hại thấp hơn bản kia."""
    edges = [Edge(u, v, float(w)) for (u, v), w in links.items()]
    tree = kruskal_mst(n, edges).edges
    assert tuple(worst(n, tree + added, center) for added in both_f5(n, edges, tree, 2, center)) == losses


def test_34_points_give_the_published_numbers() -> None:
    """Các số so hai bản mà README và báo cáo ghi."""
    points = load_provinces_json(POINTS)
    n, edges = len(points), build_complete_graph_edges(points)
    tree = kruskal_mst(n, edges).edges

    def km(links: list[Edge]) -> float:
        return round(total(links), 2)

    networks = two_edge_connected(n, edges, tree), build_backup_network(n, tree, edges).edges
    assert all(is_2ec(n, network) for network in networks)
    assert [km(network) for network in networks] == [4216.91, 4689.66]
    for ports in range(2, 6):
        assert limited_tree(n, edges, ports) == degree_limited_kruskal(n, edges, ports).edges
    for name, start in (("Hà Nội", 21), ("Đà Nẵng", 20), ("TP. Hồ Chí Minh", 27)):
        center = [p.name for p in points].index(name)
        first, second = zip(*(both_f5(n, edges, tree, r, center) for r in range(5)))
        for version in (first, second):
            assert [worst(n, tree + added, center) for added in version] == [start, 2, 1, 0, 0]
        assert [km(tree + added) for added in first] == [2718.86, 3982.47, 4109.93, 4546.56, 4546.56]
        assert [km(tree + added) for added in second] == [2718.86, 4198.95, 4413.04, 4546.56, 4546.56]
        assert set(first[3]) == set(second[3])
