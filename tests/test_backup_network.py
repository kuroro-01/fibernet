import pytest

from fibernet.backup_network import (
    build_backup_network,
    find_candidate_edges,
    validate_two_edge_connectivity,
)
from fibernet.mst import Edge


def test_candidate_filter_and_cycle_backup():
    base = [Edge(0, 1, 1), Edge(1, 2, 1), Edge(2, 3, 1)]
    all_edges = base + [Edge(0, 3, 2), Edge(0, 2, 3), Edge(1, 3, 4)]
    candidates = find_candidate_edges(base, all_edges)
    assert len(candidates) == 3
    result = build_backup_network(4, base, candidates)
    assert result.is_two_edge_connected
    assert result.bridges_remaining == {}
    assert validate_two_edge_connectivity(4, result.edges)
    assert result.added_edges


def test_already_two_edge_connected_network():
    cycle = [Edge(0, 1, 1), Edge(1, 2, 1), Edge(2, 0, 1)]
    result = build_backup_network(3, cycle, [])
    assert result.is_two_edge_connected
    assert result.added_edges == []


def test_no_candidate_cannot_repair_path():
    base = [Edge(0, 1, 1), Edge(1, 2, 1)]
    with pytest.raises(ValueError, match="Không thể"):
        build_backup_network(3, base, [])


def test_disconnected_base_rejected():
    with pytest.raises(ValueError, match="liên thông"):
        build_backup_network(3, [Edge(0, 1, 1)], [Edge(1, 2, 1)])


def test_single_vertex_not_two_edge_connected():
    assert not validate_two_edge_connectivity(1, [])
