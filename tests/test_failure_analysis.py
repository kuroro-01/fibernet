import pytest

from fibernet.failure_analysis import (
    analyze_all_failures,
    analyze_failure,
    bfs_after_failure,
    disconnected_after_failure,
    find_bridges,
)
from fibernet.mst import Edge


def path():
    return [Edge(0, 1, 1), Edge(1, 2, 1), Edge(2, 3, 1)]


def test_bfs_after_cut_path():
    assert bfs_after_failure(4, path(), 0, (1, 2)) == {0, 1}
    assert disconnected_after_failure(4, path(), 0, (1, 2)) == {2, 3}


def test_low_link_path_damage():
    assert find_bridges(4, path(), 0) == {(0, 1): 3, (1, 2): 2, (2, 3): 1}


def test_cycle_has_no_bridges():
    edges = [Edge(0, 1, 1), Edge(1, 2, 1), Edge(2, 3, 1), Edge(3, 0, 1)]
    assert find_bridges(4, edges, 0) == {}
    assert analyze_failure(4, edges, 0, (0, 1)).damage == 0


def test_low_link_matches_bfs_for_every_edge():
    edges = path() + [Edge(0, 3, 10)]
    impacts = analyze_all_failures(4, edges, 0)
    for edge in edges:
        lost = disconnected_after_failure(4, edges, 0, edge)
        assert impacts[(min(edge.u, edge.v), max(edge.u, edge.v))] == len(lost)


def test_invalid_center_and_disconnected_graph():
    with pytest.raises(IndexError):
        find_bridges(3, [Edge(0, 1, 1)], 3)
    with pytest.raises(ValueError, match="liên thông"):
        find_bridges(3, [Edge(0, 1, 1)], 0)


def test_missing_edge_and_invalid_edge():
    with pytest.raises(ValueError, match="không tồn tại"):
        bfs_after_failure(2, [Edge(0, 1, 1)], 0, (0, 0))
    with pytest.raises(IndexError):
        find_bridges(2, [Edge(0, 2, 1)], 0)


def test_negative_weight_and_duplicate_edge():
    with pytest.raises(ValueError, match="không âm"):
        find_bridges(2, [Edge(0, 1, -1)], 0)
    with pytest.raises(ValueError, match="trùng lặp"):
        find_bridges(2, [Edge(0, 1, 1), Edge(1, 0, 2)], 0)


def test_long_path_does_not_hit_recursion_limit():
    edges = [Edge(i, i + 1, 1) for i in range(4999)]
    assert find_bridges(5000, edges, 0)[(0, 1)] == 4999
