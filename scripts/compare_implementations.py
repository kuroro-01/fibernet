"""In kết quả của hai bản cài F3, F4, F5 và giới hạn cổng cạnh nhau, trên 34 điểm có sẵn.

    python scripts/compare_implementations.py

Trung tâm là Hà Nội, hệ số địa hình là 1. Mỗi bản dựng mạng của mình rồi tự đếm số điểm mất kết nối. Lệnh không ghi tệp
nào. Những điều hai bản phải giữ được kiểm ở tests/test_two_implementations.py.
"""
from __future__ import annotations

import math
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fibernet.backup_network import build_backup_network
from fibernet.degree_limited import degree_limited_kruskal
from fibernet.failure_analysis import analyze_all_failures
from fibernet.geo import load_provinces_json
from fibernet.mst import Edge, build_complete_graph_edges, kruskal_mst
from fibernet.ports import limited_tree
from fibernet.resilience import add_backup_edges, edge_failures, two_edge_connected
from fibernet.resilience_greedy import improve_network_resilience


def length(links: Iterable[Edge]) -> float:
    return math.fsum(e.weight_km for e in links)


def km(value: float) -> str:
    return f"{value:.2f} km".replace(".", ",")


def main() -> None:
    try:
        points = load_provinces_json(ROOT / "data/processed/provinces_points.json")
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Không đọc được bộ 34 điểm: {error!r}.")
    n, center = len(points), [p.name for p in points].index("Hà Nội")
    edges = build_complete_graph_edges(points)
    tree = kruskal_mst(n, edges).edges

    networks = [
        ("F4, cắt cây khung", tree, tree),
        ("F3, mạng dự phòng", two_edge_connected(n, edges, tree), build_backup_network(n, tree, edges).edges),
        *((f"F5, thêm {r} tuyến", tree + add_backup_edges(n, edges, tree, r, center),
           improve_network_resilience(n, tree, edges, r, center).edges) for r in (1, 2, 3)),
        ("Giới hạn 2 cổng", limited_tree(n, edges, 2), degree_limited_kruskal(n, edges, 2).edges),
    ]
    rows = [("Phần", "Bản 1", "Bản 2", "So sánh")]
    for name, first, second in networks:
        lost_1 = dict(zip(first, map(len, edge_failures(n, first, center))))
        damage = analyze_all_failures(n, second, center)
        lost_2 = {e: damage[e.u, e.v] for e in second}
        gap = length(second) - length(first)
        level = "cùng" if max(lost_1.values()) == max(lost_2.values()) else "khác"
        rows.append((
            name,
            *(f"{km(length(lost))}, mất {max(lost.values())}/{n}" for lost in (lost_1, lost_2)),
            "giống hệt" if lost_1 == lost_2
            else f"{level} mức thiệt hại, bản {2 if gap > 0 else 1} dài hơn {km(abs(gap))}",
        ))

    print("Bản 1: resilience.py, ports.py (ứng dụng, thực nghiệm và báo cáo dùng bản này).")
    print("Bản 2: failure_analysis.py, backup_network.py, resilience_greedy.py, degree_limited.py.")
    print("Mỗi ô: tổng chiều dài, số điểm mất kết nối nhiều nhất khi đứt một tuyến.")
    print("Giống hệt: cùng các tuyến, và đứt tuyến nào cũng mất cùng số điểm.\n")
    widths = [max(map(len, column)) for column in zip(*rows)]
    for row in rows:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Windows, trước Python 3.15: xem run_app.py
        stream.reconfigure(encoding="utf-8")
    main()
