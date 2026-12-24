"""Kiểm thử thuộc tính (Hypothesis) cho mọi bổ đề, mệnh đề của báo cáo và các định lý hợp–tìm chứng minh bằng Lean.

Tên bài mang số của mệnh đề (`test_4_7_…`) hoặc tên định lý trong `lean/UnionFind.lean` (`test_lean_union_same_…`).

networkx và vét cạn là bên đối chứng độc lập. Trọng số nguyên nhỏ để có nhiều tuyến hòa giá và giá 0.
"""
from __future__ import annotations

import copy
import math
import random
from collections.abc import Iterable
from itertools import combinations, pairwise, permutations
from pathlib import Path

import networkx as nx
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from fibernet.dsu import DisjointSetUnion
from fibernet.geo import Province, haversine_km, load_provinces_json
from fibernet.mst import (
    Edge,
    build_complete_graph_edges,
    kruskal_mst,
    prim_dense,
    prim_mst,
)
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
def graphs_near_the_f5_counterexample(draw: st.DrawFn) -> tuple[int, list[Edge]]:
    """Phản ví dụ 14 điểm của bản F5 đầu (trung tâm 0), đổi giá, thêm tới 1 lá và 2 tuyến."""
    n = draw(st.integers(14, 15))
    tree = [(0, 1), (0, 2), (1, 6), (1, 9), (2, 3), (2, 7), (2, 12), (3, 4), (4, 5), (4, 8), (7, 10), (10, 11), (12, 13)]
    tree += [(draw(st.integers(0, v - 1)), v) for v in range(14, n)]
    low, high = st.integers(1, 3), st.integers(2, 6)
    same = draw(low)  # 4-12 và 5-11 phải cùng giá thì lỗi mới lộ
    weights = {(4, 12): same, (5, 11): same, (6, 11): draw(low), (0, 3): draw(high)}
    others = [p for p in combinations(range(n), 2) if p not in tree and p not in weights]
    weights |= {p: draw(high) for p in draw(st.sets(st.sampled_from(others), max_size=2))}
    return n, [Edge(u, v, 0.0) for u, v in tree] + [Edge(u, v, float(w)) for (u, v), w in weights.items()]


@st.composite
def point_graphs(draw: st.DrawFn, min_n: int = 3, max_n: int = 12) -> tuple[int, list[Edge]]:
    """Đồ thị đầy đủ trên các điểm ngẫu nhiên: trọng số thỏa bất đẳng thức tam giác."""
    coordinate = st.integers(0, 100)
    points = draw(st.lists(st.tuples(coordinate, coordinate), min_size=min_n, max_size=max_n))
    return len(points), [Edge(u, v, math.dist(points[u], points[v])) for u, v in combinations(range(len(points)), 2)]


@st.composite
def union_sequences(draw: st.DrawFn, max_n: int = 16) -> tuple[int, list[tuple[int, int]]]:
    """n phần tử và một dãy cặp bất kỳ để hợp: được lặp lại, được trùng hai đầu, không cần nối hết.

    Bốc độ dài dãy trước: để mặc định thì Hypothesis sinh dãy ngắn, cây hợp–tìm hiếm khi sâu quá một tầng.
    """
    n = draw(st.integers(1, max_n))
    length = draw(st.integers(0, 2 * n))
    element = st.integers(0, n - 1)
    return n, draw(st.lists(st.tuples(element, element), min_size=length, max_size=length))


@st.composite
def link_sets(draw: st.DrawFn, min_n: int, max_n: int = 5) -> tuple[int, set[tuple[int, int]]]:
    """n và một tập cạnh bất kỳ trên n đỉnh (đồ thị có thể rời)."""
    n = draw(st.integers(min_n, max_n))
    return n, draw(st.sets(st.sampled_from(list(combinations(range(n), 2)))))


def plain_graph(n: int, pairs: Iterable[tuple[int, int]]) -> nx.Graph:
    graph = nx.empty_graph(n)
    graph.add_edges_from(pairs)
    return graph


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


def cheapest_tree_with_ports(n: int, edges: list[Edge], ports: int) -> float:
    """Vét cạn: tổng nhỏ nhất của một cây khung mà mỗi đỉnh có bậc không quá `ports` (vô cùng nếu không có)."""
    trees = (nx_graph(n, list(chosen)) for chosen in combinations(edges, n - 1))
    return min((tree.size(weight="weight") for tree in trees
                if nx.is_tree(tree) and max(d for _, d in tree.degree()) <= ports), default=math.inf)


def has_hamiltonian_path(graph: nx.Graph) -> bool:
    return any(all(graph.has_edge(a, b) for a, b in pairwise(order)) for order in permutations(graph))


def united(n: int, pairs: list[tuple[int, int]]) -> DisjointSetUnion:
    dsu = DisjointSetUnion(n)
    for a, b in pairs:
        dsu.union(a, b)
    return dsu


def classes(dsu: DisjointSetUnion) -> set[frozenset[int]]:
    """Các lớp theo gốc. Hỏi trên bản sao, vì `find` nén đường đi nên làm đổi chính cây đang được kiểm."""
    probe = copy.deepcopy(dsu)
    members: dict[int, set[int]] = {}
    for x in range(len(dsu.parent)):
        members.setdefault(probe.find(x), set()).add(x)
    return {frozenset(group) for group in members.values()}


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


@given(st.integers(2, 8), st.data())
def test_2_1_edge_exchange(n: int, data: st.DataObject) -> None:
    """Với cây T, e thuộc T, f ngoài T: f nối hai phần của T - e ⇔ e nằm trên đường nối hai đầu f ⇔ T - e + f là cây."""
    tree = [Edge(data.draw(st.integers(0, v - 1)), v, 1.0) for v in range(1, n)]
    whole = nx_graph(n, tree)
    outside = [Edge(x, y, 1.0) for x, y in combinations(range(n), 2) if not whole.has_edge(x, y)]
    for e in tree:
        rest = [other for other in tree if other != e]
        side = nx.node_connected_component(nx_graph(n, rest), e.u)
        for f in outside:
            crosses = (f.u in side) != (f.v in side)
            on_path = {e.u, e.v} in map(set, pairwise(nx.shortest_path(whole, f.u, f.v)))
            is_tree = len(kruskal_mst(n, [*rest, f]).edges) == n - 1
            assert crosses == on_path == is_tree


# Gần điểm đối tâm, arcsin mất nửa số chữ số có nghĩa: sai số làm tròn đo được tới 0,24 m, nên trên cả mặt cầu nới 1 m.
@pytest.mark.parametrize(("latitude", "longitude", "slack_km"), [
    ((8, 24), (102, 110.5), 1e-9),
    ((-90, 90), (-180, 180), 1e-3),
])
@settings(max_examples=300)
@given(data=st.data(), k=st.floats(1, 5))
def test_2_2_triangle_inequality(
    latitude: tuple[float, float], longitude: tuple[float, float], slack_km: float, data: st.DataObject, k: float,
) -> None:
    point = st.builds(Province, st.just(""), st.just(""), st.floats(*latitude), st.floats(*longitude), st.just("thử"))
    a, b, c = data.draw(st.tuples(point, point, point))
    assert haversine_km(a, c, k) <= haversine_km(a, b, k) + haversine_km(b, c, k) + slack_km * k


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
    start = data.draw(st.integers(0, n - 1))
    expected = nx.minimum_spanning_tree(nx_graph(n, edges)).size(weight="weight")
    for tree in (kruskal_mst(n, edges).edges, prim_mst(n, edges, start).edges, prim_dense(n, edges, start)):
        assert len(tree) == n - 1 and nx.is_tree(nx_graph(n, tree))
        assert total(tree) == expected


@given(graphs(), st.randoms(use_true_random=False))
def test_4_4_each_prim_step_takes_a_lightest_link_out_of_the_tree(
    graph: tuple[int, list[Edge]], rng: random.Random,
) -> None:
    """Bất biến của 4.4 cho cả hai bản Prim, kể cả khi có tuyến song song và hai đầu ghi ngược."""
    n, edges = graph
    links = edges + [Edge(e.v, e.u, float(rng.randint(0, 5))) for e in edges]
    rng.shuffle(links)
    start = rng.randrange(n)
    for tree in (prim_mst(n, links, start).edges, prim_dense(n, links, start)):
        inside = {start}
        for e in tree:
            assert e.u < e.v and (e.u in inside) != (e.v in inside)
            assert e in links or Edge(e.v, e.u, e.weight_km) in links
            assert e.weight_km == min(f.weight_km for f in links if (f.u in inside) != (f.v in inside))
            inside |= {e.u, e.v}
        assert len(inside) == n


@given(graphs(), st.randoms(use_true_random=False))
def test_4_5_distinct_weights_give_a_unique_tree(graph: tuple[int, list[Edge]], rng: random.Random) -> None:
    n, edges = graph
    weights = rng.sample(range(10 * len(edges) + 1), len(edges))
    distinct = [Edge(e.u, e.v, float(w)) for e, w in zip(edges, weights)]
    assert set(kruskal_mst(n, distinct).edges) == set(prim_mst(n, distinct).edges) == set(prim_dense(n, distinct))


@given(graphs(), st.data())
def test_kruskal_and_prim_choose_the_same_tree_even_with_ties(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    """Hai thuật toán so cùng khóa (w, u, v), nên mục Phương án và mục Cắt cáp trên trang luôn nói về cùng một cây."""
    n, edges = graph
    start = data.draw(st.integers(0, n - 1))
    assert set(prim_mst(n, edges, start).edges) == set(kruskal_mst(n, edges).edges)


def test_4_5_prim_dense_picks_the_same_33_links_on_the_34_points() -> None:
    path = Path(__file__).parents[1] / "data/processed/provinces_points.json"
    try:
        points = load_provinces_json(path)
    except (OSError, ValueError) as error:
        pytest.fail(f"Không đọc được bộ 34 điểm {path}: {error}. Lấy lại tệp từ Git.")
    edges = build_complete_graph_edges(points)
    expected = set(kruskal_mst(34, edges).edges)
    assert len(expected) == 33
    assert all(set(prim_dense(34, edges, start)) == expected for start in range(34))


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
    tree = kruskal_mst(n, edges).edges
    network = total(two_edge_connected(n, edges, tree))
    harmonic = math.fsum(1 / k for k in range(1, n))
    best = cheapest_2ec(n, edges)
    two_cheapest = [w for v in range(n) for w in sorted(e.weight_km for e in edges if v in (e.u, e.v))[:2]]
    assert max(total(tree), math.fsum(two_cheapest) / 2) <= best <= network + 1e-9  # vế trái là cận dưới LB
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


@settings(max_examples=60, deadline=None)
@given(link_sets(min_n=2))
@example((4, {(0, 1), (0, 2), (0, 3)}))  # hình sao: cây bậc 3 chỉ tốn n - 1 nhưng không có đường Hamilton
def test_4_12_reduction_from_hamiltonian_path(case: tuple[int, set[tuple[int, int]]]) -> None:
    """Giá 1 cho cạnh của đồ thị cho trước, giá 2 cho cặp còn lại: cây bậc ≤ 2 rẻ nhất = n - 1 ⇔ có đường Hamilton."""
    n, links = case
    priced = [Edge(u, v, 1.0 if (u, v) in links else 2.0) for u, v in combinations(range(n), 2)]
    assert (cheapest_tree_with_ports(n, priced, 2) == n - 1) == has_hamiltonian_path(plain_graph(n, links))


@settings(max_examples=60, deadline=None)
@given(link_sets(min_n=3), st.integers(0, 2))
@example((4, {(0, 1), (1, 2), (2, 3)}), 1)  # đường thẳng: có đường Hamilton nhưng không có chu trình
def test_4_12_reduction_from_hamiltonian_cycle_to_path(case: tuple[int, set[tuple[int, int]]], v: int) -> None:
    """Thêm v' kề mọi láng giềng của v, s chỉ kề v, t chỉ kề v': có chu trình Hamilton ⇔ đồ thị mới có đường Hamilton."""
    n, links = case
    graph = plain_graph(n, links)
    grown = graph.copy()
    grown.add_edges_from([("s", v), ("t", "v'"), *(("v'", x) for x in graph[v])])
    assert has_hamiltonian_path(grown) == any(len(cycle) == n for cycle in nx.simple_cycles(graph))


@given(st.integers(3, 8), st.data())
def test_4_13_one_unread_weight_can_spoil_any_answer(n: int, data: st.DataObject) -> None:
    """Đổi trọng số của bất kỳ một tuyến nào cũng có thể làm cây đang đúng thành sai, nên thuật toán phải đọc đủ."""
    edges = [Edge(u, v, float(data.draw(st.integers(1, 9)))) for u, v in combinations(range(n), 2)]
    answer = prim_dense(n, edges)
    for i, e in enumerate(edges):
        changed = Edge(e.u, e.v, 10.0 if e in answer else 0.0)
        kept = [changed if f == e else f for f in answer]
        assert total(kept) > total(kruskal_mst(n, [*edges[:i], changed, *edges[i + 1:]]).edges)


@given(union_sequences())
def test_lean_union_same_merges_exactly_two_classes(case: tuple[int, list[tuple[int, int]]]) -> None:
    """Cùng `union_false_iff`, `union_components`; cỡ lớp là phần Lean chưa chứng minh, chỉ kiểm ở đây."""
    n, pairs = case
    dsu = DisjointSetUnion(n)
    partition = {frozenset({x}) for x in range(n)}
    for a, b in pairs:
        touched = {group for group in partition if a in group or b in group}
        partition = (partition - touched) | {frozenset().union(*touched)}
        assert dsu.union(a, b) == (len(touched) == 2)
        assert classes(dsu) == partition
        assert dsu.components == len(partition)
    assert all(dsu.component_size(x) == len(group) for group in partition for x in group)


@given(union_sequences())
def test_lean_find_spec_and_find_parent(case: tuple[int, list[tuple[int, int]]]) -> None:
    n, pairs = case
    dsu = united(n, pairs)
    before = classes(dsu)
    for x in range(n):
        probe = copy.deepcopy(dsu)
        root = probe.find(x)
        assert probe.parent[root] == root == probe.parent[x]
        assert any({x, root} <= group for group in before)
        assert classes(probe) == before


@given(union_sequences())
def test_lean_kruskal_connected_same_root_iff_reachable(case: tuple[int, list[tuple[int, int]]]) -> None:
    n, pairs = case
    dsu, graph = united(n, pairs), plain_graph(n, pairs)
    for x, y in combinations(range(n), 2):
        assert dsu.connected(x, y) == nx.has_path(graph, x, y)


@given(union_sequences(), st.data())
def test_lean_kruskal_forest_even_when_links_leave_parts_apart(
    case: tuple[int, list[tuple[int, int]]], data: st.DataObject,
) -> None:
    n, pairs = case
    edges = [Edge(min(pair), max(pair), data.draw(SMALL)) for pair in pairs]
    chosen = kruskal_mst(n, edges).edges
    parts = {frozenset(part) for part in nx.connected_components(nx_graph(n, edges))}
    assert nx.is_forest(nx_graph(n, chosen))
    assert {frozenset(part) for part in nx.connected_components(nx_graph(n, chosen))} == parts
    assert len(parts) + len(chosen) == n


@given(graphs(min_n=2), st.data())
@settings(max_examples=300, deadline=None)
def test_f5_more_links_never_make_the_worst_loss_bigger(graph: tuple[int, list[Edge]], data: st.DataObject) -> None:
    """Tăng r thì thiệt hại lớn nhất không tăng; thiệt hại giữ nguyên thì phần thêm không dài hơn."""
    n, edges = graph
    center = data.draw(st.integers(0, n - 1))
    if data.draw(st.booleans()):  # đồ thị bất kỳ hầu như không bao giờ chạm lỗi của bản đầu, nên thử cả quanh phản ví dụ
        (n, edges), center = data.draw(graphs_near_the_f5_counterexample()), 0
    tree = kruskal_mst(n, edges).edges
    previous = (n, 0.0)
    for r in range(n + 1):
        added = add_backup_edges(n, edges, tree, r, center)
        assert len(added) <= r and set(added) <= set(edges) - set(tree)
        current = (worst(n, tree + added, center), total(added))
        assert worst_loss_floor(n, tree, r, center) <= current[0]
        assert current <= previous
        previous = current
