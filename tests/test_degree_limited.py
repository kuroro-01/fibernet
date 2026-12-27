import pytest

from fibernet.degree_limited import (
    check_degree_limit,
    degree_limited_kruskal,
    validate_degree_limited_tree,
)
from fibernet.mst import Edge


def test_degree_limited_kruskal_on_complete_graph():
    edges = [
        Edge(0, 1, 1), Edge(0, 2, 2), Edge(0, 3, 3),
        Edge(1, 2, 4), Edge(1, 3, 5), Edge(2, 3, 6),
    ]
    result = degree_limited_kruskal(4, edges, 2)
    assert len(result.edges) == 3
    assert max(result.degrees) <= 2
    assert validate_degree_limited_tree(4, result.edges, 2)


def test_degree_limit_checks():
    edges = [Edge(0, 1, 1), Edge(0, 2, 1)]
    assert check_degree_limit(3, edges, 2)
    assert not check_degree_limit(3, edges, 1)
    with pytest.raises(ValueError):
        check_degree_limit(3, edges, -1)


def test_impossible_due_to_missing_edges():
    with pytest.raises(ValueError, match="không tìm được"):
        degree_limited_kruskal(4, [Edge(0, 1, 1), Edge(2, 3, 1)], 2)


def test_invalid_limits_and_graph():
    with pytest.raises(ValueError):
        degree_limited_kruskal(3, [], 1)
    with pytest.raises(ValueError):
        degree_limited_kruskal(0, [], 2)
    with pytest.raises(IndexError):
        degree_limited_kruskal(2, [Edge(0, 2, 1)], 2)


def test_validator_rejects_cycle_and_wrong_edge_count():
    assert not validate_degree_limited_tree(
        3, [Edge(0, 1, 1), Edge(1, 2, 1), Edge(0, 2, 1)], 2
    )
    assert not validate_degree_limited_tree(3, [Edge(0, 1, 1)], 2)


def test_two_nodes_need_only_one_port():
    assert len(degree_limited_kruskal(2, [Edge(0, 1, 1)], 1).edges) == 1
