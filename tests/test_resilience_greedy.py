import pytest
from fibernet.mst import Edge
from fibernet.resilience_greedy import (
    calculate_edge_damage, calculate_worst_damage,
    select_best_backup_edge, improve_network_resilience,
)


def tree():
    return [Edge(0, 1, 1), Edge(1, 2, 1), Edge(2, 3, 1)]


def test_damage_and_worst_damage():
    assert calculate_edge_damage(4, tree(), 0) == {
        (0, 1): 3, (1, 2): 2, (2, 3): 1
    }
    assert calculate_worst_damage(4, tree(), 0) == 3


def test_select_edge_that_improves_worst_damage():
    candidate = Edge(0, 3, 2)
    assert select_best_backup_edge(4, tree(), [candidate], 0) == candidate


def test_add_up_to_r_edges_and_reduce_damage():
    result = improve_network_resilience(
        4, tree(), [Edge(0, 3, 2), Edge(0, 2, 3)], 1, 0
    )
    assert len(result.added_edges) == 1
    assert result.final_worst_damage < result.initial_worst_damage


def test_zero_r_and_invalid_r():
    result = improve_network_resilience(4, tree(), [Edge(0, 3, 2)], 0)
    assert result.added_edges == []
    assert result.final_worst_damage == result.initial_worst_damage
    with pytest.raises(ValueError, match="r"):
        improve_network_resilience(4, tree(), [], -1)


def test_no_candidate_and_invalid_center():
    result = improve_network_resilience(4, tree(), [], 3)
    assert result.added_edges == []
    with pytest.raises(ValueError):
        improve_network_resilience(4, tree(), [], 1, 9)


def test_candidate_already_present_is_ignored():
    result = improve_network_resilience(4, tree(), [tree()[0]], 2)
    assert result.added_edges == []


def test_two_equal_branches_are_both_protected():
    branches = [Edge(0, 1, 1), Edge(1, 2, 1), Edge(0, 3, 1), Edge(3, 4, 1)]
    result = improve_network_resilience(
        5, branches, [Edge(0, 2, 5), Edge(0, 4, 5)], 2, 0
    )
    assert len(result.added_edges) == 2
    assert result.final_worst_damage == 0
