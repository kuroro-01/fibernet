"""Kiểm thử thuộc tính (Hypothesis) cho các mệnh đề 4.1–4.12. Mã mệnh đề nằm trong tên bài kiểm thử.

networkx và vét cạn là bên đối chứng độc lập. Trọng số nguyên nhỏ để có nhiều tuyến hòa giá và giá 0.
"""
from __future__ import annotations

import math
from itertools import combinations, pairwise

import networkx as nx
from hypothesis import given, settings
from hypothesis import strategies as st

from fibernet.mst import Edge, kruskal_mst, prim_mst
from fibernet.ports import limited_tree
from fibernet.resilience import (
    NoBackupError,
    add_backup_edges,
    edge_failures,
    edge_failures_bfs,
    two_edge_connected,
    worst_loss_floor,
)

SMALL = st.integers(0, 5).map(float)


@st.composite
def graphs(draw: st.DrawFn, min_n: int = 1, max_n: int = 11, weights: st.SearchStrategy[float] = SMALL) -> tuple[int, list[Edge]]:
    """Đồ thị liên thông: một cây ngẫu nhiên cộng thêm tuyến (từ rất thưa đến đầy đủ, nghĩa là có tuyến cấm)."""
    n = draw(st.integers(min_n, max_n))
    pairs = {(draw(st.integers(0, v - 1)), v) for v in range(1, n)}
    others = [p for p in combinations(range(n), 2) if p not in pairs]
    if others:
        pairs |= set(others) if draw(st.booleans()) else draw(st.sets(st.sampled_from(others)))
    return n, [Edge(u, v, draw(weights)) for u, v in sorted(pairs)]


@st.composite
def point_graphs(draw: st.DrawFn, min_n: int = 3, max_n: int = 12) -> tuple[int, list[Edge]]:
    """Đồ thị đầy đủ trên các điểm ngẫu nhiên: trọng số thỏa bất đẳng thức tam giác."""
    coordinate = st.integers(0, 100)
    points = draw(st.lists(st.tuples(coordinate, coordinate), min_size=min_n, max_size=max_n))
    return len(points), [Edge(u, v, math.dist(points[u], points[v])) for u, v in combinations(range(len(points)), 2)]


def nx_graph(n: int, edges: list[Edge]) -> nx.Graph:
    graph = nx.Graph()
    graph.add_nodes_from(range(n))
    graph.add_weighted_edges_from((e.u, e.v, e.weight_km) for e in edges)
    return graph


def total(edges: list[Edge]) -> float:
    return math.fsum(e.weight_km for e in edges)


def is_2ec(n: int, edges: list[Edge]) -> bool:
    graph = nx_graph(n, edges)
    return nx.is_connected(graph) and not nx.has_bridges(graph)


def cheapest_2ec(n: int, edges: list[Edge]) -> float:
    """Vét cạn: tổng nhỏ nhất của một mạng 2-liên thông cạnh (vô cùng nếu không có)."""
    best = math.inf
    for k in range(n, len(edges) + 1):
        for chosen in combinations(edges, k):
            ends = [v for e in chosen for v in (e.u, e.v)]
            if all(ends.count(v) >= 2 for v in range(n)) and total(list(chosen)) < best and is_2ec(n, list(chosen)):
                best = total(list(chosen))
    return best


def path_children(tree: nx.Graph, center: int, x: int, y: int) -> set[int]:
    """P(x, y): các điểm v mà cạnh (cha của v, v) nằm trên đường x - y trong cây gốc `center`."""
    parent = {v: p for p, v in nx.bfs_edges(tree, center)}
    path = nx.shortest_path(tree, x, y)
    return {a if parent.get(a) == b else b for a, b in pairwise(path)}


def subtree_sizes(tree: nx.Graph, center: int) -> dict[int, int]:
    directed = nx.bfs_tree(tree, center)
    return {v: len(nx.descendants(directed, v)) + 1 for v in tree if v != center}


def worst(n: int, edges: list[Edge], center: int) -> int:
    return max(map(len, edge_failures(n, edges, center)), default=0)


@given(graphs(min_n=2), st.data())
def test_4_1_cut_property(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    n, edges = graph
    side = data.draw(st.sets(st.integers(0, n - 1), min_size=1, max_size=n - 1))
    crossing = [e for e in edges if (e.u in side) != (e.v in side)]
    lightest = min(e.weight_km for e in crossing)
    assert any(e in crossing and e.weight_km == lightest for e in kruskal_mst(n, edges).edges)


@given(graphs(min_n=2))
def test_4_2_cycle_property(graph: tuple[int, list[Edge]]) -> None:
    n, edges = graph
    tree = kruskal_mst(n, edges).edges
    mst = nx_graph(n, tree)
    for f in edges:
        if f not in tree:
            path = nx.shortest_path(mst, f.u, f.v)
            assert all(mst[a][b]["weight"] <= f.weight_km for a, b in pairwise(path))


@given(graphs(), st.data())
def test_4_3_4_4_kruskal_and_prim_are_minimal(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    n, edges = graph
    expected = nx.minimum_spanning_tree(nx_graph(n, edges)).size(weight="weight")
    for tree in (kruskal_mst(n, edges).edges, prim_mst(n, edges, start=data.draw(st.integers(0, n - 1))).edges):
        assert len(tree) == n - 1 and nx.is_tree(nx_graph(n, tree))
        assert total(tree) == expected


@given(graphs(), st.randoms(use_true_random=False))
def test_4_5_distinct_weights_give_a_unique_tree(graph: tuple[int, list[Edge]], rng) -> None:  # type: ignore[no-untyped-def]
    n, edges = graph
    weights = rng.sample(range(10 * len(edges) + 1), len(edges))
    distinct = [Edge(e.u, e.v, float(w)) for e, w in zip(edges, weights)]
    assert set(kruskal_mst(n, distinct).edges) == set(prim_mst(n, distinct).edges)


@given(graphs(), st.data())
def test_4_6_low_link_finds_bridges_and_lost_points(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    lost = edge_failures(n, edges, center)
    assert lost == edge_failures_bfs(n, edges, center)
    for e, points in zip(edges, lost):
        cut = nx_graph(n, edges)
        cut.remove_edge(e.u, e.v)
        assert points == sorted(set(range(n)) - nx.node_connected_component(cut, center))


@given(graphs(min_n=2), st.data())
def test_4_7_loss_after_adding_edges(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    tree = kruskal_mst(n, edges).edges
    others = [e for e in edges if e not in tree]
    added = data.draw(st.lists(st.sampled_from(others), unique=True)) if others else []
    mst = nx_graph(n, tree)
    covered = set().union(*(path_children(mst, center, f.u, f.v) for f in added)) if added else set()
    size = subtree_sizes(mst, center)
    parent = {v: p for p, v in nx.bfs_edges(mst, center)}
    lost = edge_failures(n, tree + added, center)
    for e, points in zip(tree, lost):
        child = e.u if parent.get(e.u) == e.v else e.v
        assert len(points) == (0 if child in covered else size[child])
    assert not any(lost[len(tree):])


@given(graphs())
def test_4_8_backup_network_is_2_edge_connected_or_graph_has_a_bridge(graph: tuple[int, list[Edge]]) -> None:
    n, edges = graph
    tree = kruskal_mst(n, edges).edges
    bridges = {frozenset(b) for b in nx.bridges(nx_graph(n, edges))}
    try:
        network = two_edge_connected(n, edges, tree)
    except NoBackupError as error:
        assert frozenset((error.edge.u, error.edge.v)) in bridges
        return
    assert not bridges
    assert set(network) <= set(edges) and len(set(network)) == len(network)
    assert network == sorted(network, key=lambda e: (e.weight_km, e.u, e.v))
    assert is_2ec(n, network)


@settings(max_examples=60, deadline=None)
@given(graphs(min_n=3, max_n=6))
def test_4_9_backup_cost_within_harmonic_ratio_of_optimum(graph: tuple[int, list[Edge]]) -> None:
    n, edges = graph
    if nx.has_bridges(nx_graph(n, edges)):
        return
    network = total(two_edge_connected(n, edges, kruskal_mst(n, edges).edges))
    harmonic = math.fsum(1 / k for k in range(1, n))
    best = cheapest_2ec(n, edges)
    assert best <= network + 1e-9
    assert network <= (1 + harmonic) * best + 1e-9


@settings(max_examples=200)
@given(point_graphs())
def test_4_9_backup_cost_at_most_twice_the_tree_on_points(graph: tuple[int, list[Edge]]) -> None:
    n, edges = graph
    tree = kruskal_mst(n, edges).edges
    assert total(two_edge_connected(n, edges, tree)) <= 2 * total(tree) + 1e-9


@settings(max_examples=40, deadline=None)
@given(st.integers(3, 5), st.data())
def test_4_10_reduction_from_hamiltonian_cycle(n: int, data: st.DataObject) -> None:
    """Giá 1 cho cạnh của đồ thị cho trước, giá 2 cho cặp còn lại (thỏa tam giác): tối ưu = n ⇔ có chu trình Hamilton."""
    pairs = list(combinations(range(n), 2))
    given_edges = data.draw(st.sets(st.sampled_from(pairs)))
    priced = [Edge(u, v, 1.0 if (u, v) in given_edges else 2.0) for u, v in pairs]
    hamiltonian = any(len(c) == n for c in nx.simple_cycles(nx.Graph(list(given_edges))))
    assert (cheapest_2ec(n, priced) == n) == hamiltonian


@settings(max_examples=150, deadline=None)
@given(graphs(min_n=2, max_n=6), st.integers(0, 3), st.data())
def test_4_11_floor_is_a_lower_bound(graph: tuple[int, list[Edge]], r: int, data: st.DataObject) -> None:
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    tree = kruskal_mst(n, edges).edges
    every = [Edge(u, v, 1.0) for u, v in combinations(range(n), 2)]  # cận dưới đúng với bất kỳ tuyến nào
    best = min(worst(n, tree + list(a), center) for k in range(r + 1) for a in combinations(every, k))
    assert worst_loss_floor(n, tree, r, center) <= best


@given(graphs(min_n=2), st.integers(0, 6), st.data())
def test_4_11_floor_matches_leaf_count(graph: tuple[int, list[Edge]], r: int, data: st.DataObject) -> None:
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    tree = kruskal_mst(n, edges).edges
    mst = nx_graph(n, tree)
    size = subtree_sizes(mst, center)

    def needed(limit: int) -> int:
        core = mst.subgraph([center] + [v for v, s in size.items() if s > limit])
        return math.ceil(sum(1 for v in core if core.degree(v) == 1) / 2)

    floor = worst_loss_floor(n, tree, r, center)
    assert needed(floor) <= r
    assert floor == 0 or needed(floor - 1) > r


@given(point_graphs(min_n=1), st.integers(2, 5))
def test_4_12_port_limit_on_complete_graph_always_gives_a_tree(graph: tuple[int, list[Edge]], ports: int) -> None:
    n, edges = graph
    tree = limited_tree(n, edges, ports)
    built = nx_graph(n, tree)
    assert nx.is_tree(built)
    assert max(d for _, d in built.degree()) <= ports


@given(graphs(min_n=2), st.data())
def test_f5_more_links_never_make_the_worst_loss_bigger(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    tree = kruskal_mst(n, edges).edges
    previous = n
    for r in range(8):
        added = add_backup_edges(n, edges, tree, r, center)
        assert len(added) <= r and set(added) <= set(edges) - set(tree)
        current = worst(n, tree + added, center)
        assert worst_loss_floor(n, tree, r, center) <= current <= previous
        previous = current
