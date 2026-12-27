"""Ví dụ tính tay cho bản cài thứ hai của F3, F4, F5 (backup_network, failure_analysis, resilience_greedy)."""
from fibernet.backup_network import build_backup_network
from fibernet.failure_analysis import (
    analyze_all_failures,
    analyze_failure,
    disconnected_after_failure,
)
from fibernet.mst import Edge
from fibernet.resilience_greedy import improve_network_resilience

PATH = [Edge(0, 1, 1), Edge(1, 2, 1), Edge(2, 3, 1)]
STAR = [Edge(0, 1, 1), Edge(0, 2, 1), Edge(0, 3, 1)]


def pairs(edges):
    return sorted((e.u, e.v) for e in edges)


def test_f3_buys_the_cheapest_cover():
    result = build_backup_network(4, PATH, [Edge(0, 3, 2), Edge(0, 2, 3), Edge(1, 3, 4)])
    assert (pairs(result.added_edges), result.total_weight_km) == ([(0, 3)], 5)
    # Cạnh 0-3 che cả ba cầu nhưng giá 10, mỗi cầu 3,33. Cạnh 0-2 che hai cầu, mỗi cầu 1,5 nên được chọn trước; còn cầu
    # 2-3 thì 1-3 (4) rẻ hơn 0-3 (10). Sau đó 1-2 thành thừa và bị bỏ: 0-1, 2-3, 0-2, 1-3 dài 1 + 1 + 3 + 4.
    result = build_backup_network(4, PATH, [Edge(0, 3, 10), Edge(0, 2, 3), Edge(1, 3, 4)])
    assert (pairs(result.added_edges), result.total_weight_km) == ([(0, 2), (1, 3)], 9)


def test_f3_drops_the_link_that_became_spare():
    result = build_backup_network(4, STAR, [Edge(1, 3, 1), Edge(2, 3, 1)])
    assert pairs(result.removed_edges) == [(0, 3)] and pairs(result.edges) == [(0, 1), (0, 2), (1, 3), (2, 3)]


def test_f4_damage_on_a_network_that_has_bridges():
    network = [*PATH, Edge(0, 2, 5), Edge(3, 4, 1)]  # tam giác 0-1-2, cầu 2-3 rồi cầu 3-4
    assert analyze_all_failures(5, network, 0) == {(0, 1): 0, (1, 2): 0, (2, 3): 2, (0, 2): 0, (3, 4): 1}
    assert analyze_failure(5, network, 0, (2, 3)).disconnected_nodes == {3, 4}
    assert disconnected_after_failure(5, network, 0, (2, 3)) == {3, 4}


def test_f5_takes_the_cheaper_of_two_equal_links():
    tree = [Edge(0, 1, 1), Edge(1, 2, 1), Edge(1, 3, 1)]
    assert pairs(improve_network_resilience(4, tree, [Edge(0, 2, 7), Edge(0, 3, 4)], 1).added_edges) == [(0, 3)]


def test_f5_gets_past_three_links_tied_at_the_worst_level():
    # Ba nhánh, mỗi nhánh mất 1 điểm: mức xấu nhất 1, tổng 3. Thêm cạnh nào cũng che hai nhánh, nhánh thứ ba vẫn mất 1:
    # mức xấu nhất 1, tổng 1. Hòa nhau thì lấy cạnh rẻ nhất, 1-3. Lượt hai che nốt nhánh 2 bằng 1-2 (9) hay 2-3 (5), cả
    # hai đều đưa mức xấu nhất và tổng về 0, nên lấy 2-3.
    result = improve_network_resilience(4, STAR, [Edge(1, 2, 9), Edge(1, 3, 4), Edge(2, 3, 5)], 2)
    assert (result.final_worst_damage, pairs(result.added_edges)) == (0, [(1, 3), (2, 3)])
    # Chỉ có một lượt: cạnh 1-3 vẫn được chọn vì hạ tổng từ 3 xuống 1, nhưng mức xấu nhất vẫn là 1. Bản cài chỉ giữ các
    # cạnh tới lần cuối mức xấu nhất hạ xuống; ở đây chưa hạ lần nào, nên đáp án đúng là không thêm cạnh nào.
    assert improve_network_resilience(4, STAR, [Edge(1, 2, 9), Edge(1, 3, 4)], 1).added_edges == []
