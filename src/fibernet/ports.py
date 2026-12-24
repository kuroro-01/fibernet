"""Cây khung khi mỗi điểm chỉ có một số cổng cáp (hướng mở rộng của đề tài 31)."""
from __future__ import annotations

from fibernet.dsu import DisjointSetUnion
from fibernet.mst import Edge


class PortLimitError(ValueError):
    """Với số cổng đã cho, Kruskal không nối được hết các điểm: `points` là hai điểm không tới được nhau."""

    def __init__(self, max_ports: int, apart: int, root: int) -> None:
        super().__init__(
            f"Không nối được hết các điểm với {max_ports} cổng mỗi điểm: điểm {apart} không tới được điểm {root}."
        )
        self.points = (apart, root)


def limited_tree(num_nodes: int, edges: list[Edge], max_ports: int) -> list[Edge]:
    """Kruskal kèm mảng đếm bậc: bỏ qua tuyến làm một đầu vượt `max_ports` cổng.

    Trên đồ thị đầy đủ với max_ports >= 2 luôn ra cây khung; trên đồ thị có tuyến cấm có thể thất bại dù vẫn
    tồn tại cây thỏa giới hạn. Kết quả không chắc rẻ nhất. Thời gian O(m log m), bộ nhớ O(n + m).
    """
    if num_nodes < 1:
        raise ValueError("Số điểm phải từ 1 trở lên.")
    if max_ports < 1:
        raise ValueError("Số cổng mỗi điểm phải từ 1 trở lên.")
    dsu = DisjointSetUnion(num_nodes)
    ports = [0] * num_nodes
    tree: list[Edge] = []
    for edge in sorted(edges, key=lambda e: (e.weight_km, e.u, e.v)):
        if ports[edge.u] < max_ports and ports[edge.v] < max_ports and dsu.union(edge.u, edge.v):
            ports[edge.u] += 1
            ports[edge.v] += 1
            tree.append(edge)
    if dsu.components > 1:
        apart = next(v for v in range(num_nodes) if not dsu.connected(0, v))
        raise PortLimitError(max_ports, apart, 0)
    return tree
