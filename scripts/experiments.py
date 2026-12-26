"""Chạy lại toàn bộ thực nghiệm của báo cáo bằng một lệnh (R4).

    python -m pip install -e ".[dev,exp]"
    python scripts/experiments.py                # đủ, khoảng 18 phút trên máy 12 lõi
    python scripts/experiments.py --quick        # thử nhanh script, không dùng số này cho báo cáo

Kết quả nằm trong `outputs/experiments/`: mỗi bảng một tệp CSV và `ket-qua.json` gồm `meta` (máy, phiên bản,
commit, ngày giờ), `results` (chạy lại phải giống hệt) và `timing` (phụ thuộc máy). Bảng của `timing` trùng tên
với bảng của `results` thì tệp CSV có thêm đuôi `_ms`.

E1 tổng cây khung đối chứng (N1); E2 bảng phương án (N2); E3 chất lượng F3 (T4, M4); E4 F5 so cận dưới và tối
ưu; E5 giới hạn cổng; E9 độ nhạy khi cấm tuyến đi ngoài ranh giới tỉnh; E8 kiểm thử đột biến (R3); E6 thời gian
Kruskal, Prim, Prim dạng mảng trên đồ thị đầy đủ, và networkx làm cài đặt tham chiếu ở các cỡ lớn nhất (T2);
E7 điểm nóng và trước/sau (R8). E3, E4, E5 ghi cả thời gian chạy và điều kiện dừng trên 34 điểm (M4). Vẽ biểu đồ
từ kết quả: `python scripts/plot_experiments.py`.

Thiếu scipy thì bỏ các cột nghiệm tối ưu; thiếu networkx hoặc mutmut thì bỏ phần cần tới nó. Phần bị bỏ được
ghi trong `meta.skipped`.

Kiểm thử đột biến chạy lại riêng: `python scripts/experiments.py` chép mã, kiểm thử và dữ liệu vào thư mục tạm,
viết cấu hình `[tool.mutmut]` ở đó rồi gọi `python -m mutmut run`, hai lần (không có và có
`tests/test_mutants.py`). Cây mã đang làm việc không bị sửa. mutmut cần `fork`, nên không chạy trên Windows.
"""
# ruff: noqa: B023  (mọi lambda được gọi ngay trong lượt lặp tạo ra nó)
from __future__ import annotations

import argparse
import cProfile
import csv
import gc
import heapq
import importlib.util
import io
import json
import math
import os
import platform
import pstats
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Iterable
from contextlib import contextmanager, suppress
from functools import partial
from importlib import metadata
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fibernet import mst, resilience
from fibernet.dsu import DisjointSetUnion
from fibernet.geo import EARTH_RADIUS_KM, Province, load_provinces_json
from fibernet.mst import (
    Edge,
    build_complete_graph_edges,
    kruskal_mst,
    prim_dense,
    prim_mst,
)
from fibernet.ports import PortLimitError, limited_tree
from fibernet.resilience import (
    NoBackupError,
    add_backup_edges,
    edge_failures,
    edge_failures_bfs,
    two_edge_connected,
    worst_loss_floor,
)

POINTS = ROOT / "data/processed/provinces_points.json"
BORDERS = ROOT / "src/fibernet_ui/provinces.geojson"
CENTERS = ("Hà Nội", "Đà Nẵng", "TP. Hồ Chí Minh")
SOLVER_LIMIT_S = 120
BORDER_BAND = 0.05  # độ rộng dải vĩ độ (độ) của bộ chỉ mục ranh giới
MUTATED = ("resilience", "ports", "dsu", "mst")
MUTATION_TESTS = (
    "tests/test_resilience.py",
    "tests/test_ports.py",
    "tests/test_core_properties.py",
    "tests/test_core_errors.py",
    "tests/test_core_scripts.py",
)
# Đột biến sống sót đã xem tay: lý do nó không đổi kết quả (mutmut 3.10.0).
EQUIVALENT = {
    "resilience._check_input#1": "giá trị mặc định của center không nơi gọi nào dùng",
    "resilience.edge_failures#14": "tin chỉ được xét dấu âm, -2 cũng như -1",
    "resilience.edge_failures#17": "low được gán lại khi thăm; low của trung tâm không bao giờ đem so",
    "resilience.edge_failures#23": "số tuyến giả của gốc, -2 cũng không trùng tuyến nào",
    "resilience.edge_failures#29": "break chỉ làm vòng ngoài quay thêm một lượt rồi duyệt tiếp",
    "resilience.edge_failures_bfs#20": "chỉ mất việc dừng sớm, chậm hơn",
    "resilience.edge_failures_bfs#26": "chỉ mất việc dừng sớm, chậm hơn",
    "resilience.edge_failures_bfs#27": "chỉ mất việc dừng sớm, chậm hơn",
    "resilience.edge_failures_bfs#32": "không tuyến nào mang số None",
    "resilience.edge_failures_bfs#34": "không tuyến nào mang số -2",
    "resilience._rooted_tree#14": "cha của gốc chỉ cần khác mọi điểm",
    "resilience._rooted_tree#21": "cây đúng thì ngăn xếp đã rỗng; cây sai vẫn bị báo lỗi",
    "resilience._rooted_tree#44": "chỉ bỏ cộng vào cỡ của gốc, không nơi nào đọc",
    "resilience._greedy_cover#3": "khóa đầu vẫn là cận dưới của tỷ số thật, đống tính lại trước khi chọn",
    "resilience._greedy_cover#4": "khóa đầu vẫn là cận dưới của tỷ số thật, đống tính lại trước khi chọn",
    "resilience.two_edge_connected#17": "bit 0 không ứng với cạnh cây nào",
    "resilience.two_edge_connected#42": "không có tuyến ngoài cây thì đơn vị λ không được dùng",
    "resilience._is_two_edge_connected#4": "tin chỉ được xét dấu âm",
    "resilience._is_two_edge_connected#7": "low được gán lại khi thăm; low của gốc không đem so",
    "resilience._is_two_edge_connected#15": "tuyến từ gốc tới điểm 1 được xét như cạnh ngược, kết luận không đổi",
    "resilience._is_two_edge_connected#16": "cha giả của gốc, -2 cũng không trùng điểm nào",
    "resilience._is_two_edge_connected#31": "break chỉ làm vòng ngoài quay thêm một lượt rồi duyệt tiếp",
    "resilience._prune_spare_edges#11": "tuyến thêm vào danh sách xét vẫn bị chặn ở điều kiện bậc phía sau",
    "resilience._prune_spare_edges#13": "tuyến thêm vào danh sách xét vẫn bị chặn ở điều kiện bậc phía sau",
    "resilience._prune_spare_edges#20": "chỉ làm dừng sớm ít hơn",
    "resilience._prune_spare_edges#24": "chỉ làm dừng sớm ít hơn",
    "resilience._prune_spare_edges#27": "chỉ làm dừng sớm ít hơn",
    "resilience._prune_spare_edges#30": "bỏ tuyến ở đỉnh bậc 2 luôn bị phép kiểm 2-liên thông cạnh từ chối",
    "resilience._prune_spare_edges#32": "bỏ tuyến ở đỉnh bậc 2 luôn bị phép kiểm 2-liên thông cạnh từ chối",
    "resilience._exchange_edges#21": "None cũng là giá trị sai như False",
    "resilience._closed_tour#5": "giá tuyến cấm vẫn lớn hơn mọi tổng thật",
    "resilience._closed_tour#7": "giá tuyến cấm vẫn lớn hơn mọi tổng thật",
    "resilience._closed_tour#19": "None cũng là giá trị sai như False",
    "resilience._closed_tour#22": "các lượt i thừa có khoảng j rỗng",
    "resilience._closed_tour#23": "lượt i = n-2 vốn có khoảng j rỗng",
    "resilience._closed_tour#26": "cặp j <= i + 1 không bao giờ cải thiện hoặc đảo đoạn rỗng",
    "resilience._leximin_greedy#18": "cộng thêm một hằng số, triệt tiêu trong hiệu",
    "resilience._leximin_greedy#28": "mọi mức che được đều lớn hơn 1",
    "resilience._swap_for_cheaper#8": "None cũng là giá trị sai như False",
    "resilience.add_backup_edges#38": "không có tuyến ngoài cây thì đơn vị λ không được dùng",
    "resilience.add_backup_edges#42": "mặt nạ chỉ khác ở các bit không điểm nào dùng",
    "resilience.add_backup_edges#43": "mặt nạ chỉ khác ở các bit không điểm nào dùng",
    "dsu.DisjointSetUnion.union#9": "chỉ đổi gốc được chọn khi hai tập bằng cỡ; hợp đồng không quy định",
    "mst.kruskal_mst#29": "còn một cụm khi và chỉ khi đã đủ n - 1 cạnh, nên hai điều kiện dừng là một",
    "mst.kruskal_mst#33": "điều kiện còn một cụm đã đủ để dừng",
    "mst.prim_mst#98": "hai đầu của tuyến được chọn luôn khác nhau",
    "mst.prim_dense#17": "tuyến song song cùng giá: chỉ ghi lại đúng giá đang có",
}

Rows = list[dict[str, Any]]


# --- Tiện ích ---------------------------------------------------------------------------------------------------

def total(edges: Iterable[Edge]) -> float:
    return math.fsum(e.weight_km for e in edges)


def round4(value: float) -> float:
    return round(value, 4)


def longest(edges: list[Edge]) -> float:
    return round4(max((e.weight_km for e in edges), default=0.0))


def have(*modules: str) -> bool:
    return all(importlib.util.find_spec(m) is not None for m in modules)


def note(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def write_text(path: Path, text: str) -> None:
    """Ghi qua tệp tạm rồi đổi tên, để không bao giờ còn tệp ghi dở."""
    temporary = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(path)
    except OSError as error:
        with suppress(OSError):  # thư mục cha hỏng thì cũng không có tệp tạm nào để xóa
            temporary.unlink()
        sys.exit(f"Không ghi được {path}: {error}. Kiểm tra quyền ghi hoặc chọn thư mục khác bằng --out.")


def check_writable(folder: Path) -> None:
    """Ghi thử một tệp rồi xóa, để thư mục hỏng được báo ngay chứ không phải sau khi đã chạy hết thực nghiệm."""
    probe = folder / "ghi-thu"
    write_text(probe, "")
    with suppress(OSError):  # còn sót một tệp rỗng cũng không làm hỏng kết quả
        probe.unlink()


def write_csv(path: Path, rows: Rows) -> None:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(dict.fromkeys(k for row in rows for k in row)), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    write_text(path, buffer.getvalue())


def spread(samples: list[float]) -> dict[str, float]:
    """Trung vị và hai tứ phân vị, đơn vị mili giây."""
    q1, median, q3 = statistics.quantiles(samples, n=4, method="inclusive")
    return {"median_ms": round(median, 4), "q1_ms": round(q1, 4), "q3_ms": round(q3, 4), "runs": len(samples)}


def once_ms(call: Callable[[], Any]) -> float:
    gc.collect()
    started = time.perf_counter()
    call()
    return (time.perf_counter() - started) * 1000.0


def measure(call: Callable[[], Any], repeats: int) -> dict[str, float]:
    return spread([once_ms(call) for _ in range(repeats)])


# --- Dữ liệu ----------------------------------------------------------------------------------------------------

def load_points() -> list[Province]:
    try:
        return load_provinces_json(POINTS)
    except (OSError, ValueError, KeyError, TypeError) as error:  # TypeError: tọa độ để trống (null)
        sys.exit(f"Không đọc được bộ điểm {POINTS}: {error}. Tạo lại bằng scripts/prepare_data.py (lệnh ở README).")


def plane_graph(n: int, seed: str) -> list[Edge]:
    """Đồ thị đầy đủ trên n điểm ngẫu nhiên trong hình vuông 1000 x 1000."""
    rng = random.Random(seed)
    points = [(rng.uniform(0, 1000), rng.uniform(0, 1000)) for _ in range(n)]
    return [Edge(u, v, math.dist(points[u], points[v])) for u in range(n) for v in range(u + 1, n)]


def weight_graph(n: int, seed: str) -> list[Edge]:
    """Đồ thị đầy đủ, trọng số đều trên [1, 100], không theo bất đẳng thức tam giác."""
    rng = random.Random(seed)
    return [Edge(u, v, rng.uniform(1, 100)) for u in range(n) for v in range(u + 1, n)]


def sparse_graph(n: int, seed: str) -> list[Edge]:
    """Mỗi cặp được phép với xác suất 0,5; rút lại tới khi đồ thị liên thông và không có cầu."""
    rng = random.Random(seed)
    while True:
        edges = [
            Edge(u, v, rng.uniform(1, 100)) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.5
        ]
        if two_edge_by_removal(n, edges):
            return edges


def connected_sparse(n: int, m: int, seed: str) -> list[Edge]:
    """Cây khung ngẫu nhiên cộng tuyến ngẫu nhiên cho đủ m tuyến."""
    rng = random.Random(seed)
    pairs = {(rng.randrange(v), v) for v in range(1, n)}
    while len(pairs) < m:
        u, v = rng.randrange(n), rng.randrange(n)
        if u != v:
            pairs.add((min(u, v), max(u, v)))
    return [Edge(u, v, rng.uniform(1, 1000)) for u, v in sorted(pairs)]


def connected(n: int, pairs: list[tuple[int, int]]) -> bool:
    dsu = DisjointSetUnion(n)
    for u, v in pairs:
        dsu.union(u, v)
    return dsu.components == 1


def two_edge_by_removal(n: int, edges: list[Edge]) -> bool:
    """Định nghĩa trực tiếp: liên thông và bỏ tuyến nào cũng vẫn liên thông. Không dùng mã đang được kiểm."""
    pairs = [(e.u, e.v) for e in edges]
    return connected(n, pairs) and all(connected(n, pairs[:i] + pairs[i + 1:]) for i in range(len(pairs)))


# --- Lời giải đối chứng -----------------------------------------------------------------------------------------

def brute_redundant_cost(n: int, edges: list[Edge]) -> float:
    """Tổng nhỏ nhất của mạng 2-liên thông cạnh, vét cạn nhánh cận trên từng tuyến bỏ hay giữ (n <= 7)."""
    order = sorted(edges, key=lambda e: -e.weight_km)
    best = math.inf

    def degree_bound(present: list[Edge]) -> float:
        at: list[list[float]] = [[] for _ in range(n)]
        for e in present:
            at[e.u].append(e.weight_km)
            at[e.v].append(e.weight_km)
        return sum(sum(sorted(w)[:2]) for w in at) / 2

    def search(i: int, present: list[Edge], kept: float) -> None:
        nonlocal best
        if max(kept, degree_bound(present)) >= best - 1e-9:
            return
        if i == len(order):
            best = total(present)
            return
        without = [e for e in present if e is not order[i]]
        if two_edge_by_removal(n, without):
            search(i + 1, without, kept)
        search(i + 1, present, kept + order[i].weight_km)

    search(0, order, 0.0)
    return best


def solve(weights: list[float], rows: list[list[float]], lower: list[float]) -> tuple[list[int] | None, str]:
    """Quy hoạch 0-1: cực tiểu weights·x với rows·x >= lower. Trả (chỉ số chọn hoặc None, điều kiện dừng)."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp

    result = milp(
        np.array(weights),
        constraints=LinearConstraint(np.array(rows), lb=np.array(lower)),
        integrality=np.ones(len(weights)),
        bounds=Bounds(0, 1),
        options={"mip_rel_gap": 0.0, "time_limit": SOLVER_LIMIT_S},
    )
    if result.status == 2:
        return None, "vô nghiệm"
    if result.status != 0:
        return None, f"dừng chưa chứng nhận: {result.message}"
    return [i for i, x in enumerate(result.x) if x > 0.5], "tối ưu đã chứng nhận"


def optimal_redundant(n: int, edges: list[Edge]) -> tuple[float | None, int, int, str]:
    """F3 chính xác bằng cắt dần: (tổng, số tuyến, số vòng giải, điều kiện dừng)."""
    import networkx as nx

    def cut(group: set[int]) -> list[float]:
        return [float((e.u in group) != (e.v in group)) for e in edges]

    rows = [cut({v}) for v in range(n)]
    rounds = 0
    while True:
        rounds += 1
        chosen, status = solve([e.weight_km for e in edges], rows, [2.0] * len(rows))
        if chosen is None:
            return None, 0, rounds, status
        graph = nx.Graph()
        graph.add_nodes_from(range(n))
        graph.add_edges_from((edges[i].u, edges[i].v) for i in chosen)
        violated = list(nx.connected_components(graph))
        if len(violated) == 1:
            violated = []
            for u, v in list(nx.bridges(graph)):
                without = graph.copy()
                without.remove_edge(u, v)
                violated.append(nx.node_connected_component(without, u))
        if not violated:
            return total(edges[i] for i in chosen), len(chosen), rounds, status
        rows += [cut(group) for group in violated]


def optimal_extra(n: int, edges: list[Edge], tree: list[Edge], r: int, center: int) -> tuple[int, float] | None:
    """F5 chính xác: thiệt hại lớn nhất nhỏ nhất với không quá r tuyến, rồi tổng nhỏ nhất ở mức đó."""
    _, _, size, up = resilience._rooted_tree(n, tree, center)
    links = resilience._links_outside_tree(edges, tree, up)
    for level in sorted({0, *(size[v] for v in range(n) if v != center)}):
        must = [v for v in range(n) if v != center and size[v] > level]
        if not must:
            return level, 0.0
        if not links:
            continue
        rows = [[float(mask >> v & 1) for _, mask in links] for v in must] + [[-1.0] * len(links)]
        chosen, status = solve([e.weight_km for e, _ in links], rows, [1.0] * len(must) + [-float(r)])
        if chosen is not None:
            return level, total(links[i][0] for i in chosen)
        if status != "vô nghiệm":
            return None
    raise AssertionError("Mức thiệt hại của chính cây khung luôn đạt được.")


def brute_port_cost(n: int, edges: list[Edge], limit: int) -> float:
    """Tổng nhỏ nhất của cây khung bậc không quá `limit`, vét cạn nhánh cận (n <= 8). inf nếu không có."""
    order = sorted(edges, key=lambda e: e.weight_km)
    best = math.inf

    def search(start: int, groups: list[int], ports: list[int], need: int, cost: float) -> None:
        nonlocal best
        if need == 0:
            best = min(best, cost)
            return
        for i in range(start, len(order) - need + 1):
            e = order[i]
            if cost + need * e.weight_km >= best:
                break
            a, b = groups[e.u], groups[e.v]
            if a != b and ports[e.u] < limit and ports[e.v] < limit:
                ports[e.u] += 1
                ports[e.v] += 1
                search(i + 1, [a if g == b else g for g in groups], ports, need - 1, cost + e.weight_km)
                ports[e.u] -= 1
                ports[e.v] -= 1

    search(0, list(range(n)), [0] * n, n - 1, 0.0)
    return best


# --- E1, E2: 34 tỉnh --------------------------------------------------------------------------------------------

def great_circle_atan2(a: Province, b: Province) -> float:
    """Góc ở tâm tính bằng atan2 (công thức Vincenty cho hình cầu), không dùng haversine."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    d = math.radians(b.lon - a.lon)
    x = math.cos(lat2) * math.sin(d)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(d)
    z = math.sin(lat1) * math.sin(lat2) + math.cos(lat1) * math.cos(lat2) * math.cos(d)
    return EARTH_RADIUS_KM * math.atan2(math.hypot(x, y), z)


def e1_tree_totals(points: list[Province], skipped: list[str]) -> dict[str, Any]:
    n = len(points)
    edges = build_complete_graph_edges(points)
    other = {(e.u, e.v): great_circle_atan2(points[e.u], points[e.v]) for e in edges}
    kruskal, prim = kruskal_mst(n, edges), prim_mst(n, edges)
    totals = {"kruskal": kruskal.total_weight_km, "prim": prim.total_weight_km}
    same = {(e.u, e.v) for e in kruskal.edges} == {(e.u, e.v) for e in prim.edges}
    if have("networkx"):
        import networkx as nx

        graph = nx.Graph()
        graph.add_weighted_edges_from((u, v, w) for (u, v), w in other.items())
        found = nx.minimum_spanning_tree(graph)
        totals["networkx_atan2"] = math.fsum(w for _, _, w in found.edges(data="weight"))
        same = same and {tuple(sorted(e)) for e in found.edges()} == {(e.u, e.v) for e in kruskal.edges}
    else:
        skipped.append("E1: cột networkx (thiếu networkx)")
    return {
        "points": n,
        "edges": len(edges),
        "totals_km": {k: round4(v) for k, v in totals.items()},
        "max_total_difference_km": float(f"{max(totals.values()) - min(totals.values()):.3g}"),
        "max_distance_formula_difference_km": float(
            f"{max(abs(e.weight_km - other[e.u, e.v]) for e in edges):.3g}"
        ),
        "same_edge_set": same,
    }


def plan_row(names: list[str], center: int, links: list[Edge], tree_total: float) -> dict[str, Any]:
    n = len(names)
    lost = edge_failures(n, links, center)
    worst = max(map(len, lost), default=0)
    culprits = [e for e, gone in zip(links, lost) if len(gone) == worst and worst]
    degree = Counter(v for e in links for v in (e.u, e.v))
    return {
        "links": len(links),
        "total_km": round4(total(links)),
        "extra_km": round4(total(links) - tree_total),
        "extra_pct": round(100 * (total(links) - tree_total) / tree_total, 2),
        "worst_lost": worst,
        "worst_edge": f"{names[culprits[0].u]} – {names[culprits[0].v]}" if culprits else "",
        "edges_at_worst": len(culprits),
        "bridges": sum(1 for gone in lost if gone),
        "max_degree": max(degree.values()),
        "longest_km": longest(links),
    }


def e2_plans(points: list[Province]) -> Rows:
    n = len(points)
    names = [p.name for p in points]
    edges = build_complete_graph_edges(points)
    tree = kruskal_mst(n, edges).edges
    base = total(tree)
    rows: Rows = []
    for center_name in CENTERS:
        center = names.index(center_name)
        plans: list[tuple[str, list[Edge], int | None]] = [("cây khung", tree, worst_loss_floor(n, tree, 0, center))]
        for r in range(1, 7):
            extra = add_backup_edges(n, edges, tree, r, center)
            plans.append((f"thêm r = {r}", tree + extra, worst_loss_floor(n, tree, r, center)))
        plans.append(("mạng dự phòng", two_edge_connected(n, edges, tree), None))
        plans += [(f"giới hạn cổng b = {b}", limited_tree(n, edges, b), None) for b in (2, 3)]
        for plan, links, floor in plans:
            rows.append({"center": center_name, "plan": plan, **plan_row(names, center, links, base),
                         "loss_floor": "" if floor is None else floor})
    return rows


# --- E3: chất lượng F3 ------------------------------------------------------------------------------------------

def degree_floor(n: int, edges: list[Edge]) -> float:
    at: list[list[float]] = [[] for _ in range(n)]
    for e in edges:
        at[e.u].append(e.weight_km)
        at[e.v].append(e.weight_km)
    return math.fsum(math.fsum(sorted(w)[:2]) for w in at) / 2


def quality(n: int, edges: list[Edge], best: float | None) -> dict[str, float]:
    """UB của F3 cùng các cận dưới và tỷ số (T4, M4; bài toán cực tiểu: gap = (UB - LB) / UB)."""
    tree = kruskal_mst(n, edges).edges
    ub = total(two_edge_connected(n, edges, tree))
    w_tree, by_degree = total(tree), degree_floor(n, edges)
    lb = max(w_tree, by_degree)
    row = {
        "ub": round4(ub), "w_tree": round4(w_tree), "lb_degree": round4(by_degree), "lb": round4(lb),
        "ub_over_tree": round(ub / w_tree, 4), "ub_over_degree": round(ub / by_degree, 4),
        "ub_over_lb": round(ub / lb, 4), "gap": round((ub - lb) / max(1e-9, abs(ub)), 4),
    }
    if best is not None:
        row["optimum"] = round4(best)
        row["ub_over_opt"] = round(ub / best, 4)
    return row


def e3_small(quick: bool) -> tuple[Rows, dict[str, Any]]:
    makers = {"điểm trên mặt phẳng": plane_graph, "trọng số ngẫu nhiên": weight_graph, "đồ thị thưa": sparse_graph}
    count = 3 if quick else 30
    rows: Rows = []
    largest_gap_to_solver = 0.0
    solver = have("scipy", "networkx")
    for n in (5, 6, 7):
        for kind, make in makers.items():
            found = []
            for i in range(count):
                edges = make(n, f"e3-{kind}-{n}-{i}")
                best = brute_redundant_cost(n, edges)
                if solver:
                    other = optimal_redundant(n, edges)[0]
                    assert other is not None
                    largest_gap_to_solver = max(largest_gap_to_solver, abs(other - best))
                found.append(quality(n, edges, best))
            row: dict[str, Any] = {
                "n": n, "kind": kind, "graphs": count,
                "optimal_hits": sum(q["ub_over_opt"] <= 1.0 for q in found),
            }
            for key in ("ub_over_opt", "ub_over_tree", "ub_over_degree", "ub_over_lb", "gap"):
                row[f"{key}_mean"] = round(statistics.fmean(q[key] for q in found), 4)
                row[f"{key}_max"] = max(q[key] for q in found)
            rows.append(row)
    check = {"brute_vs_solver_max_difference": float(f"{largest_gap_to_solver:.3g}") if solver else None}
    return rows, check


def two_opt_counts(n: int, edges: list[Edge], preorder: list[int]) -> tuple[int, int]:
    """Đếm (số lượt quét, số lần đảo đoạn) của `resilience._closed_tour`: cùng vòng lặp, thêm bộ đếm."""
    banned = 1.0 + 2.0 * total(edges)
    weight = [[banned] * n for _ in range(n)]
    for e in edges:
        weight[e.u][e.v] = weight[e.v][e.u] = e.weight_km
    tour = list(preorder)
    sweeps = moves = 0
    improved = n >= 3
    while improved:
        improved = False
        sweeps += 1
        for i in range(n - 1):
            for j in range(i + 2, n - (i == 0)):
                a, b, c, d = tour[i], tour[i + 1], tour[j], tour[(j + 1) % n]
                if weight[a][c] + weight[b][d] < weight[a][b] + weight[c][d]:
                    tour[i + 1:j + 1] = tour[i + 1:j + 1][::-1]
                    improved = True
                    moves += 1
    counted = {frozenset((tour[i - 1], tour[i])) for i in range(n)}
    real = {frozenset((e.u, e.v)) for e in resilience._closed_tour(n, edges, preorder)}
    assert not real or real == counted, "Bản đếm 2-opt không còn khớp resilience._closed_tour."
    return sweeps, moves


@contextmanager
def recorded_exchanges(log: list[tuple[Edge, float]]):
    """Ghi lại mỗi lần bước 4 thử một tuyến: (tuyến thêm, tổng các tuyến bỏ được)."""
    original = resilience._prune_spare_edges

    def spy(adj: list[set[int]], network: set[Edge], new: Edge | None = None) -> list[Edge]:
        removed = original(adj, network, new)
        if new is not None:
            log.append((new, total(removed)))
        return removed

    resilience._prune_spare_edges = spy
    try:
        yield
    finally:
        resilience._prune_spare_edges = original


def f3_stages(n: int, edges: list[Edge]) -> dict[str, Any]:
    """Tổng sau từng bước của F3 (các hàm riêng của lõi) và số lượt của hai vòng lặp không có cận đa thức."""
    tree = kruskal_mst(n, edges).edges
    order, _, _, up = resilience._rooted_tree(n, tree, 0)
    links = resilience._links_outside_tree(edges, tree, up)
    every = (1 << n) - 2
    unit = statistics.median(e.weight_km for e, _ in links)
    covers = [resilience._greedy_cover(links, every, lam * unit) for lam in resilience._LAMBDAS]
    trimmed = [resilience._drop_redundant_links(c, every) for c in covers]
    added = min(trimmed, key=resilience._total_weight)

    network = set(tree + [e for e, _ in added])
    adj: list[set[int]] = [set() for _ in range(n)]
    for e in network:
        adj[e.u].add(e.v)
        adj[e.v].add(e.u)
    pruned = total(network.difference(resilience._prune_spare_edges(adj, network)))

    log: list[tuple[Edge, float]] = []
    with recorded_exchanges(log):
        exchanged = total(resilience._exchange_edges(n, edges, tree + [e for e, _ in added]))
    keys = [(new.weight_km, new.u, new.v) for new, _ in log]
    tour = resilience._closed_tour(n, edges, order)
    sweeps, moves = two_opt_counts(n, edges, order)
    final = total(two_edge_connected(n, edges, tree))
    assert math.isclose(final, min(exchanged, total(tour) if tour else math.inf)), "Các bước không khớp F3."
    return {
        "greedy": round4(total(tree) + resilience._total_weight(covers[0])),
        "greedy_drop": round4(total(tree) + resilience._total_weight(added)),
        "prune": round4(pruned),
        "exchange": round4(exchanged),
        "tour_2opt": round4(total(tour)) if tour else "",
        "final": round4(final),
        "winner": "vòng 2-opt" if tour and total(tour) < exchanged else "đổi cạnh",
        "exchange_passes": 1 + sum(b <= a for a, b in pairwise(keys)),
        "exchanges_accepted": sum(gain > new.weight_km for new, gain in log),
        "two_opt_sweeps": sweeps,
        "two_opt_moves": moves,
    }


def e3_medium(points: list[Province], quick: bool, skipped: list[str]) -> tuple[Rows, Rows]:
    solver = have("scipy", "networkx")
    if not solver:
        skipped.append("E3, E4, E9: nghiệm tối ưu bằng quy hoạch nguyên (thiếu scipy hoặc networkx)")
    count = 1 if quick else 10
    cases = [(f"ngẫu nhiên {n}", i, n, plane_graph(n, f"e3m-{n}-{i}"))
             for n in ((10, 20) if quick else (10, 20, 30, 40)) for i in range(count)]
    cases.append(("34 tỉnh, thành", 0, len(points), build_complete_graph_edges(points)))
    rows: Rows = []
    times: Rows = []
    for name, i, n, edges in cases:
        row: dict[str, Any] = {"data": name, "instance": i, "n": n}
        timing: dict[str, Any] = dict(row)
        spent = measure(lambda: two_edge_connected(n, edges, kruskal_mst(n, edges).edges), 3 if quick else 30)
        timing.update(f3_ms=spent["median_ms"], f3_q1_ms=spent["q1_ms"], f3_q3_ms=spent["q3_ms"], f3_runs=spent["runs"])
        best = None
        if solver:
            started = time.perf_counter()
            best, links, rounds, status = optimal_redundant(n, edges)
            timing["solver_ms"] = round((time.perf_counter() - started) * 1000, 3)
            row.update(stop=status, solver_rounds=rounds, optimum_links=links)
        row.update(quality(n, edges, best))
        row.update(f3_stages(n, edges))
        rows.append(row)
        times.append(timing)
    return rows, times


def e3_loop_counts(quick: bool) -> tuple[Rows, Rows]:
    """Số lượt đổi cạnh và 2-opt theo n, không cần nghiệm tối ưu."""
    rows: Rows = []
    times: Rows = []
    for n in (10, 20) if quick else (10, 20, 34, 50, 100, 150, 200):
        count = 1 if quick else 10
        found, spent = [], []
        for i in range(count):
            edges = plane_graph(n, f"e3c-{n}-{i}")
            found.append(f3_stages(n, edges))
            spent.append(once_ms(lambda: two_edge_connected(n, edges, kruskal_mst(n, edges).edges)))
        row: dict[str, Any] = {"n": n, "graphs": count}
        for key in ("exchange_passes", "exchanges_accepted", "two_opt_sweeps", "two_opt_moves"):
            row[f"{key}_median"] = statistics.median(f[key] for f in found)
            row[f"{key}_max"] = max(f[key] for f in found)
        row["tour_wins"] = sum(f["winner"] == "vòng 2-opt" for f in found)
        rows.append(row)
        times.append({"n": n, "f3_median_ms": round(statistics.median(spent), 3), "f3_max_ms": round(max(spent), 3)})
    return rows, times


# --- E4: F5 -----------------------------------------------------------------------------------------------------

F5_STOP = "đã xét hết các mức thiệt hại; ở mỗi mức, một lượt đổi tuyến không còn tìm được tuyến rẻ hơn"


def f5_case(n: int, edges: list[Edge], tree: list[Edge], r: int, center: int) -> dict[str, Any]:
    extra = add_backup_edges(n, edges, tree, r, center)
    row: dict[str, Any] = {
        "r": r,
        "added": len(extra),
        "extra_km": round4(total(extra)),
        "worst_lost": max(map(len, edge_failures(n, tree + extra, center))),
        "floor": worst_loss_floor(n, tree, r, center),
    }
    if have("scipy", "networkx"):
        best = optimal_extra(n, edges, tree, r, center)
        if best is not None:
            row["optimum_lost"], row["optimum_km"] = best[0], round4(best[1])
            if best[0] == row["worst_lost"] and best[1] > 0:
                row["length_ratio"] = round(total(extra) / best[1], 4)
    return row


def e4_extra_links(points: list[Province], quick: bool) -> tuple[Rows, Rows, Rows]:
    full34 = len(points)
    names = [p.name for p in points]
    edges = build_complete_graph_edges(points)
    tree = kruskal_mst(full34, edges).edges
    provinces: Rows = []
    times: Rows = []
    for name in CENTERS:
        center = names.index(name)
        for r in range(1, 7):
            provinces.append({"center": name, **f5_case(full34, edges, tree, r, center), "stop": F5_STOP})
            # Tính cả việc dựng cây khung, như f3_ms ở E3.
            times.append({"center": name, "r": r, **measure(
                lambda: add_backup_edges(full34, edges, kruskal_mst(full34, edges).edges, r, center),
                3 if quick else 30)})
    rows: Rows = []
    count = 2 if quick else 30
    for n in (10, 20) if quick else (10, 20, 30, 40):
        graphs = [plane_graph(n, f"e4-{n}-{i}") for i in range(count)]
        trees = [kruskal_mst(n, g).edges for g in graphs]
        for r in (1, 2, 3):
            found = [f5_case(n, g, t, r, 0) for g, t in zip(graphs, trees)]
            ratios = [f["length_ratio"] for f in found if "length_ratio" in f]
            row: dict[str, Any] = {"n": n, "r": r, "graphs": count,
                                   "at_floor": sum(f["worst_lost"] == f["floor"] for f in found)}
            if all("optimum_lost" in f for f in found):
                row["at_optimum_lost"] = sum(f["worst_lost"] == f["optimum_lost"] for f in found)
                row["floor_is_optimum"] = sum(f["floor"] == f["optimum_lost"] for f in found)
                row["compared_lengths"] = len(ratios)
                row["length_ratio_mean"] = round(statistics.fmean(ratios), 4) if ratios else ""
                row["length_ratio_max"] = max(ratios, default="")
            rows.append(row)
    return provinces, rows, times


# --- E5: giới hạn cổng ------------------------------------------------------------------------------------------

PORTS_STOP = "đã xét hết các tuyến từ rẻ đến đắt, mỗi tuyến một lần"


def kruskal_ports(n: int, edges: list[Edge], limit: int) -> float:
    try:
        return total(limited_tree(n, edges, limit))
    except PortLimitError:
        return math.inf


def forbid(n: int, edges: list[Edge], fraction: float, seed: str) -> list[Edge]:
    """Cấm ngẫu nhiên một phần tuyến; rút lại tới khi phần còn lại còn liên thông."""
    rng = random.Random(seed)
    while True:
        kept = [e for e in edges if rng.random() >= fraction]
        if connected(n, [(e.u, e.v) for e in kept]):
            return kept


def e5_ports(points: list[Province], quick: bool) -> tuple[Rows, Rows, Rows, Rows]:
    count = 3 if quick else 30
    small: Rows = []
    for n in (5, 6) if quick else (5, 6, 7, 8):
        for limit in (2, 3):
            for fraction in (0.0, 0.2, 0.4, 0.6):
                feasible = failed = 0
                ratios = []
                for i in range(count):
                    edges = forbid(n, plane_graph(n, f"e5-{n}-{i}"), fraction, f"e5f-{n}-{i}-{fraction}")
                    best, ours = brute_port_cost(n, edges, limit), kruskal_ports(n, edges, limit)
                    assert ours >= best - 1e-9, "Kruskal có giới hạn cổng rẻ hơn vét cạn: một trong hai sai."
                    if best < math.inf:
                        feasible += 1
                        if ours == math.inf:
                            failed += 1
                        else:
                            ratios.append(ours / best)
                small.append({
                    "n": n, "b": limit, "forbidden": fraction, "graphs": count, "feasible": feasible,
                    "kruskal_failed": failed,
                    "optimal_hits": sum(x <= 1 + 1e-9 for x in ratios),
                    "ratio_mean": round(statistics.fmean(ratios), 4) if ratios else "",
                    "ratio_max": round(max(ratios), 4) if ratios else "",
                })
    n = len(points)
    edges = build_complete_graph_edges(points)
    base = total(kruskal_mst(n, edges).edges)
    provinces: Rows = []
    times: Rows = []
    for limit in (2, 3, 4):
        links = limited_tree(n, edges, limit)
        provinces.append({"b": limit, "total_km": round4(total(links)),
                          "over_tree_pct": round(100 * (total(links) / base - 1), 2), "longest_km": longest(links),
                          "stop": PORTS_STOP})
        times.append({"b": limit, **measure(lambda: limited_tree(n, edges, limit), 3 if quick else 30)})
    trials = 10 if quick else 200
    failures: Rows = []
    for limit in (2, 3):
        for fraction in (0.2, 0.5, 0.8):
            failed = sum(
                kruskal_ports(n, forbid(n, edges, fraction, f"e5p-{i}-{fraction}"), limit) == math.inf
                for i in range(trials)
            )
            failures.append({"b": limit, "forbidden": fraction, "trials": trials, "kruskal_failed": failed})
    return small, provinces, failures, times


# --- E9: độ nhạy theo tỷ lệ tuyến nằm trong ranh giới tỉnh ------------------------------------------------------

def border_index() -> dict[int, list[tuple[int, float, float, float, float]]]:
    """Cạnh đa giác xếp theo dải vĩ độ, để phép thử điểm trong đa giác chỉ xét cạnh cắt đúng dải đó."""
    try:
        features = json.loads(BORDERS.read_text(encoding="utf-8"))["features"]
        index: dict[int, list[tuple[int, float, float, float, float]]] = {}
        polygon = 0
        for feature in features:
            geometry = feature["geometry"]
            parts = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
            for rings in parts:
                polygon += 1
                for ring in rings:
                    for (x1, y1, *_), (x2, y2, *_) in pairwise(ring):
                        for row in range(int(min(y1, y2) // BORDER_BAND), int(max(y1, y2) // BORDER_BAND) + 1):
                            index.setdefault(row, []).append((polygon, x1, y1, x2, y2))
        return index
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Không đọc được ranh giới tỉnh {BORDERS}: {error}. Lấy lại tệp từ Git.")


def inside_any(index: dict[int, list[tuple[int, float, float, float, float]]], lon: float, lat: float) -> bool:
    """Tia ngang sang phải, đếm chẵn lẻ riêng cho từng đa giác."""
    odd: set[int] = set()
    for polygon, x1, y1, x2, y2 in index.get(int(lat // BORDER_BAND), ()):
        if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
            odd ^= {polygon}
    return bool(odd)


def inside_fraction(index: dict, a: Province, b: Province, samples: int) -> float:
    """Tỷ lệ điểm cách đều trên cung tròn lớn a - b nằm trong một tỉnh, thành."""
    def vector(p: Province) -> tuple[float, float, float]:
        lat, lon = math.radians(p.lat), math.radians(p.lon)
        return math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)

    u, v = vector(a), vector(b)
    angle = great_circle_atan2(a, b) / EARTH_RADIUS_KM
    hits = 0
    for i in range(samples):
        t = (i + 0.5) / samples
        p, q = math.sin((1 - t) * angle) / math.sin(angle), math.sin(t * angle) / math.sin(angle)
        x, y, z = (p * s + q * e for s, e in zip(u, v))
        hits += inside_any(index, math.degrees(math.atan2(y, x)), math.degrees(math.atan2(z, math.hypot(x, y))))
    return hits / samples


def e9_borders(points: list[Province], quick: bool) -> tuple[Rows, dict[str, Any]]:
    n = len(points)
    names = [p.name for p in points]
    center = names.index("Hà Nội")
    edges = build_complete_graph_edges(points)
    index = border_index()
    samples = 50 if quick else 400
    share = {(e.u, e.v): inside_fraction(index, points[e.u], points[e.v], samples) for e in edges}
    rows: Rows = []
    for threshold in (0.0, 0.5, 0.8):
        allowed = [e for e in edges if share[e.u, e.v] >= threshold]
        row_base = {"threshold": threshold, "allowed": len(allowed)}
        if not connected(n, [(e.u, e.v) for e in allowed]):
            rows.append({**row_base, "plan": "không liên thông"})
            continue
        tree = kruskal_mst(n, allowed).edges
        plans = [("cây khung", tree)]
        plans += [(f"thêm r = {r}", tree + add_backup_edges(n, allowed, tree, r, center)) for r in (1, 2, 3, 6)]
        try:
            plans.append(("mạng dự phòng", two_edge_connected(n, allowed, tree)))
        except NoBackupError as error:
            rows.append({**row_base, "plan": "mạng dự phòng",
                         "worst_edge": f"không dựng được: cầu {names[error.edge.u]} – {names[error.edge.v]}"})
        for plan, links in plans:
            rows.append({**row_base, "plan": plan, **plan_row(names, center, links, total(tree))})
    pair = tuple(sorted((names.index("Sơn La"), names.index("An Giang"))))
    tree = kruskal_mst(n, edges).edges
    weakest = min(tree, key=lambda e: share[e.u, e.v])
    # Thử hết các tuyến ngoài cây: thêm đúng một tuyến thì mức tệ nhất thấp nhất là bao nhiêu, tuyến nào đạt.
    worst = {e: max(map(len, edge_failures(n, [*tree, e], center))) for e in edges if e not in tree}
    least = min(worst.values())
    best = [e for e, lost in worst.items() if lost == least]
    info = {
        "samples_per_link": samples, "links": len(edges), "son_la_an_giang_inside": round(share[pair], 3),
        "tree_least_inside_link": f"{names[weakest.u]} – {names[weakest.v]}",
        "tree_least_inside": round(share[weakest.u, weakest.v], 3),
        "r1_worst_lost": least, "r1_links_at_worst": len(best),
        "r1_inside_min": round(min(share[e.u, e.v] for e in best), 3),
        "r1_inside_max": round(max(share[e.u, e.v] for e in best), 3),
        "r1_km_min": round4(min(e.weight_km for e in best)), "r1_km_max": longest(best),
    }
    return rows, info


# --- E8: kiểm thử đột biến --------------------------------------------------------------------------------------

def mutant_id(key: str) -> str:
    """`fibernet.dsu.xǁDisjointSetUnionǁunion__mutmut_9` thành `dsu.DisjointSetUnion.union#9`."""
    module, function = key.removeprefix("fibernet.").split(".", 1)
    name, number = function.rsplit("__mutmut_", 1)
    name = name[2:].replace("ǁ", ".") if name.startswith("xǁ") else name.removeprefix("x_")
    return f"{module}.{name}#{number}"


def run_mutmut(tests: tuple[str, ...]) -> dict[str, str]:
    """Chạy mutmut trên một bản sao của repo; trả {đột biến: trạng thái}."""
    with tempfile.TemporaryDirectory(prefix="fibernet-mutmut-") as folder:
        copy = Path(folder)
        ignore = shutil.ignore_patterns("__pycache__")
        for part in ("src", "tests", "data", "scripts"):
            shutil.copytree(ROOT / part, copy / part, ignore=ignore)
        only = json.dumps([f"src/fibernet/{m}.py" for m in MUTATED])
        write_text(copy / "pyproject.toml", (
            '[tool.pytest.ini_options]\ntestpaths = ["tests"]\n\n[tool.mutmut]\n'
            f'source_paths = ["src/fibernet"]\nonly_mutate = {only}\n'
            f"pytest_add_cli_args_test_selection = {json.dumps(list(tests))}\n"
            'also_copy = ["data", "scripts", "tests"]\n'
        ))
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "COVERAGE_FILE")}
        workers = str(max(1, (os.cpu_count() or 2) // 3))  # ít tiến trình để máy bận không sinh quá thời gian giả
        for command in (["run", "--max-children", workers], ["results", "--all", "true"]):
            done = subprocess.run([sys.executable, "-B", "-m", "mutmut", *command], cwd=copy, env=env,
                                  capture_output=True, text=True, encoding="utf-8", check=False)
            if done.returncode:
                raise RuntimeError(f"mutmut {command[0]} lỗi:\n{(done.stdout + done.stderr)[-2000:]}")
    statuses = {}
    for line in done.stdout.splitlines():
        key, _, status = line.strip().rpartition(": ")
        if "__mutmut_" in key:
            statuses[mutant_id(key)] = status
    if not statuses:
        raise RuntimeError(f"mutmut không trả đột biến nào:\n{done.stdout[-2000:]}")
    return statuses


def e8_mutation(skipped: list[str]) -> tuple[Rows, Rows]:
    if not have("mutmut") or not hasattr(os, "fork"):
        skipped.append("E8: kiểm thử đột biến (thiếu mutmut, hoặc hệ điều hành không có fork)")
        return [], []
    rows: Rows = []
    survivors: Rows = []
    for stage, tests in (("trước khi thêm bài", MUTATION_TESTS),
                         ("sau khi thêm test_mutants.py", (*MUTATION_TESTS, "tests/test_mutants.py"))):
        note(f"  mutmut: {stage}")
        try:
            statuses = run_mutmut(tests)
        except (OSError, RuntimeError) as error:
            skipped.append(f"E8: kiểm thử đột biến dừng ({stage}): {error}. Chạy lại python -m mutmut để xem lỗi.")
            return [], []
        for module in (*MUTATED, "tổng"):
            own = [s for k, s in statuses.items() if module == "tổng" or k.startswith(module + ".")]
            seen = Counter(own)
            detected = seen["killed"] + seen["timeout"]  # quá thời gian là vòng lặp không dừng, tính là phát hiện
            rows.append({"stage": stage, "module": module, "mutants": len(own), "detected": detected,
                         "survived": seen["survived"], "other": len(own) - detected - seen["survived"],
                         "detected_pct": round(100 * detected / max(1, len(own)), 1)})
    for key, status in sorted(statuses.items()):
        if status == "survived":
            survivors.append({"mutant": key, "verdict": "tương đương" if key in EQUIVALENT else "chưa xem",
                              "reason": EQUIVALENT.get(key, "")})
    return rows, survivors


# --- E6, E7: thời gian ------------------------------------------------------------------------------------------

def slope(xs: list[float], ys: list[float]) -> float:
    """Độ dốc bình phương tối thiểu của log y theo log x."""
    return round(statistics.linear_regression([math.log(x) for x in xs], [math.log(y) for y in ys]).slope, 3)


def networkx_calls(n: int, edges: list[Edge]) -> dict[str, Callable[[], Any]]:
    """Hai lời gọi networkx trên một đồ thị dựng sẵn, đã kiểm là cho cùng tổng với Kruskal của FiberNet."""
    import networkx as nx

    graph = nx.Graph()
    graph.add_weighted_edges_from((e.u, e.v, e.weight_km) for e in edges)
    calls = {f"networkx {name}": partial(nx.minimum_spanning_tree, graph, algorithm=name)
             for name in ("kruskal", "prim")}
    ours = total(kruskal_mst(n, edges).edges)
    for name, call in calls.items():
        theirs = math.fsum(w for _, _, w in call().edges(data="weight"))
        assert theirs == ours, f"{name} cho tổng {theirs}, Kruskal của FiberNet cho {ours}."
    return calls


def e6_timing(quick: bool, skipped: list[str]) -> tuple[Rows, Rows]:
    """Thời gian Kruskal, Prim (đống nhị phân), Prim (mảng, chỉ trên đồ thị đầy đủ), và networkx làm tham chiếu.

    networkx chỉ đo ở hai cỡ lớn nhất của mỗi loại đồ thị, nên không có độ dốc. Đồ thị networkx được dựng trước:
    số đo chỉ gồm lời gọi `minimum_spanning_tree` (kể cả việc hàm đó dựng đồ thị kết quả), không gồm việc chuyển
    danh sách tuyến thành `nx.Graph`. Các bản của FiberNet nhận thẳng danh sách tuyến; Kruskal và Prim (đống nhị
    phân) còn ghi nhật ký từng bước cho giao diện, networkx thì không.
    """
    repeats = 3 if quick else 30
    dense = (10, 20, 40) if quick else (50, 100, 200, 400, 800)
    sparse = (50, 100, 200) if quick else (250, 500, 1000, 2000, 4000, 8000)
    cases = [("đầy đủ", n, weight_graph(n, f"e6-{n}")) for n in dense]
    cases += [("thưa m = 4n", n, connected_sparse(n, 4 * n, f"e6s-{n}")) for n in sparse]
    everywhere = (("kruskal", kruskal_mst), ("prim", prim_mst))
    algorithms = {"đầy đủ": (*everywhere, ("prim_dense", prim_dense)), "thưa m = 4n": everywhere}
    reference: dict[tuple[str, int], dict[str, Callable[[], Any]]] = {}
    if have("networkx"):
        reference = {(kind, n): networkx_calls(n, edges) for kind, n, edges in cases
                     if n in (dense if kind == "đầy đủ" else sparse)[-2:]}
    else:
        skipped.append("E6: networkx làm cài đặt tham chiếu (thiếu networkx)")
    samples: dict[tuple[str, int, str], list[float]] = {}
    # Xen kẽ mọi cấu hình trong mỗi vòng, để tải máy thay đổi chia đều cho các cấu hình.
    for _ in range(repeats):
        for kind, n, edges in cases:
            for name, algorithm in algorithms[kind]:
                samples.setdefault((kind, n, name), []).append(once_ms(lambda: algorithm(n, edges)))
            for name, call in reference.get((kind, n), {}).items():
                samples.setdefault((kind, n, name), []).append(once_ms(call))
    sizes = {(kind, n): len(edges) for kind, n, edges in cases}
    rows = [{"graph": kind, "n": n, "m": sizes[kind, n], "algorithm": name, **spread(values)}
            for (kind, n, name), values in samples.items()]
    slopes: Rows = []
    for kind, measured in algorithms.items():
        for name, _ in measured:
            own = [r for r in rows if r["graph"] == kind and r["algorithm"] == name]
            ms = [r["median_ms"] for r in own]
            slopes.append({
                "graph": kind, "algorithm": name,
                "slope_vs_m": slope([r["m"] for r in own], ms),
                "theory_m_log_m": slope([r["m"] for r in own], [r["m"] * math.log(r["m"]) for r in own]),
            })
    return rows, slopes


def profile_top(call: Callable[[], Any], label: str, top: int = 6) -> Rows:
    profiler = cProfile.Profile()
    profiler.runcall(call)
    stats = pstats.Stats(profiler).stats  # type: ignore[attr-defined]
    whole = sum(s[2] for s in stats.values()) or 1e-9
    rows = []
    for (file, _, function), (_, calls, own, cumulative, _) in sorted(stats.items(), key=lambda kv: -kv[1][2])[:top]:
        where = Path(file).name if file != "~" else "dựng sẵn"
        rows.append({"workload": label, "function": f"{where}:{function}", "calls": calls,
                     "own_share_pct": round(100 * own / whole, 1), "cumulative_s": round(cumulative, 4)})
    return rows


class PlainUnionFind(DisjointSetUnion):
    """Bản cơ sở để đo: không nén đường đi, không hợp theo kích thước. Chỉ dùng trong thực nghiệm."""

    def find(self, x: int) -> int:
        self._check_node(x)
        while self.parent[x] != x:
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> bool:
        root_a, root_b = self.find(a), self.find(b)
        if root_a == root_b:
            return False
        self.parent[root_b] = root_a
        self.components -= 1
        return True


def chain_unions(kind: type[DisjointSetUnion], n: int) -> list[bool]:
    """Ca xấu cho bản cơ sở: hợp(i, 0) lần lượt làm cây thành một đường thẳng."""
    dsu = kind(n)
    return [dsu.union(i, 0) for i in range(1, n)] + [dsu.connected(0, i) for i in range(n)]


def kruskal_with(kind: type[DisjointSetUnion], n: int, edges: list[Edge]) -> list[Edge]:
    original = mst.DisjointSetUnion
    mst.DisjointSetUnion = kind  # type: ignore[misc]
    try:
        return kruskal_mst(n, edges).edges
    finally:
        mst.DisjointSetUnion = original  # type: ignore[misc]


def scan_pop(waiting: list[Any]) -> Any:
    """Lấy phần tử nhỏ nhất bằng cách quét hết danh sách chờ."""
    best = min(range(len(waiting)), key=waiting.__getitem__)
    waiting[best], waiting[-1] = waiting[-1], waiting[best]
    return waiting.pop()


# Bản cơ sở để đo: danh sách chờ không giữ thứ tự, thay cho mô-đun heapq trong `prim_mst`.
WAITING_LIST = SimpleNamespace(heappush=list.append, heappop=scan_pop)


def prim_with(queue: Any, n: int, edges: list[Edge]) -> list[Edge]:
    """Chính `prim_mst`, chỉ đổi cấu trúc dữ liệu giữ các tuyến đang chờ."""
    original = mst.heapq
    mst.heapq = queue
    try:
        return prim_mst(n, edges).edges
    finally:
        mst.heapq = original


def scan_row(row: list[Edge | None]) -> list[Edge]:
    """Láng giềng của một đỉnh, tìm bằng cách xem đủ n ô trong hàng của nó ở ma trận kề."""
    return [link for link in row if link is not None]


def prim_quiet(n: int, edges: list[Edge], matrix: bool) -> list[Edge]:
    """Prim với đống nhị phân nhưng không ghi nhật ký, để đo riêng cách tìm láng giềng.

    Bản cơ sở (`matrix`) quét cả hàng của ma trận kề n × n, bản sau dùng danh sách kề như `prim_mst`; phần còn lại
    là cùng một đoạn mã. Dành cho đồ thị liên thông, mỗi cặp đỉnh có nhiều nhất một tuyến.
    """
    rows: list[list[Any]] = [[None] * n if matrix else [] for _ in range(n)]
    for e in edges:
        if matrix:
            rows[e.u][e.v] = rows[e.v][e.u] = e
        else:
            rows[e.u].append(e)
            rows[e.v].append(e)
    v, visited = 0, [True] + [False] * (n - 1)
    queue: list[tuple[float, int, int, int]] = []
    tree: list[Edge] = []
    while len(tree) < n - 1:
        for link in scan_row(rows[v]) if matrix else rows[v]:
            other = link.u + link.v - v
            if not visited[other]:
                heapq.heappush(queue, (link.weight_km, link.u, link.v, other))
        while visited[v]:
            weight, a, b, v = heapq.heappop(queue)
        visited[v] = True
        tree.append(Edge(a, b, weight))
    return tree


def e7_before_after(points: list[Province], quick: bool) -> tuple[Rows, Rows, Rows]:
    repeats = 3 if quick else 30
    big = 60 if quick else 200
    edges = weight_graph(big, "e7-full")
    profiles = profile_top(lambda: edge_failures_bfs(big, connected_sparse(big, 2 * big, "e7-p"), 0),
                           f"F4 bản BFS, mạng thưa n = {big}")
    chain_tree = connected_sparse(1000 if not quick else 100, 2 * (1000 if not quick else 100), "e7-t")
    profiles += profile_top(lambda: edge_failures_bfs(1000 if not quick else 100, chain_tree, 0),
                            f"F4 bản BFS, mạng thưa n = {1000 if not quick else 100}")
    large = 100 if quick else 400
    dense = weight_graph(large, "e7-k")
    profiles += profile_top(lambda: kruskal_mst(large, dense), f"Kruskal, đồ thị đầy đủ n = {large}")
    profiles += profile_top(lambda: prim_mst(large, dense), f"Prim (đống nhị phân), đồ thị đầy đủ n = {large}")
    # Ba bản cơ sở còn lại của vòng tối ưu, trên đúng các đồ thị đem đo trước và sau ở dưới.
    sparse_n = 200 if quick else 8000
    sparse_edges = connected_sparse(sparse_n, 4 * sparse_n, "e7-d")
    middle = 100 if quick else 1000
    middle_edges = connected_sparse(middle, 4 * middle, "e7-m")
    profiles += profile_top(lambda: kruskal_with(PlainUnionFind, sparse_n, sparse_edges),
                            f"Kruskal với hợp–tìm thường, đồ thị thưa n = {sparse_n}")
    profiles += profile_top(lambda: prim_with(WAITING_LIST, big, edges),
                            f"Prim quét danh sách chờ, đồ thị đầy đủ n = {big}")
    profiles += profile_top(lambda: prim_quiet(middle, middle_edges, matrix=True),
                            f"Prim quét ma trận kề, đồ thị thưa n = {middle}")

    bridges: Rows = []
    provinces = build_complete_graph_edges(points)
    full34 = len(points)
    for n, graph in ((full34, provinces), (big // 2, weight_graph(big // 2, "e7-100")), (big, edges)):
        tree = kruskal_mst(n, graph).edges
        networks = [("cây khung", tree), ("mạng dự phòng", two_edge_connected(n, graph, tree)),
                    ("đồ thị đầy đủ", graph)]
        if n != full34:
            networks.insert(2, ("thưa m = 2n", connected_sparse(n, 2 * n, f"e7-s{n}")))
        for name, links in networks:
            assert edge_failures(n, links, 0) == edge_failures_bfs(n, links, 0), "Hai bản F4 cho kết quả khác nhau."
            before = measure(lambda: edge_failures_bfs(n, links, 0), repeats)
            after = measure(lambda: edge_failures(n, links, 0), repeats)
            bridges.append({"network": name, "n": n, "links": len(links), "bfs_median_ms": before["median_ms"],
                            "bfs_q1_ms": before["q1_ms"], "bfs_q3_ms": before["q3_ms"],
                            "lowlink_median_ms": after["median_ms"], "lowlink_q1_ms": after["q1_ms"],
                            "lowlink_q3_ms": after["q3_ms"],
                            "speedup": round(before["median_ms"] / after["median_ms"], 2), "runs": repeats})

    def compared(workload: str, n: int, old: Callable[[], Any], new: Callable[[], Any]) -> dict[str, Any]:
        before, after = measure(old, repeats), measure(new, repeats)
        return {"workload": workload, "n": n, "plain_median_ms": before["median_ms"],
                "plain_q1_ms": before["q1_ms"], "plain_q3_ms": before["q3_ms"],
                "current_median_ms": after["median_ms"], "current_q1_ms": after["q1_ms"],
                "current_q3_ms": after["q3_ms"],
                "speedup": round(before["median_ms"] / after["median_ms"], 2), "runs": repeats}

    unions: Rows = []
    chain = 300 if quick else 3000
    workloads: list[tuple[str, int, Callable[[type[DisjointSetUnion]], Any]]] = [
        (f"chuỗi hợp(i, 0), n = {chain}", chain, lambda kind: chain_unions(kind, chain)),
        (f"Kruskal, đầy đủ n = {large}", large, lambda kind: kruskal_with(kind, large, dense)),
        ("Kruskal, thưa n = 8000, m = 32000" if not quick else "Kruskal, thưa n = 200", 200 if quick else 8000,
         None),  # type: ignore[list-item]
    ]
    workloads[2] = (workloads[2][0], sparse_n, lambda kind: kruskal_with(kind, sparse_n, sparse_edges))
    for name, n, work in workloads:
        assert work(PlainUnionFind) == work(DisjointSetUnion), "Hai bản hợp–tìm cho kết quả khác nhau."
        unions.append(compared(name, n, lambda: work(PlainUnionFind), lambda: work(DisjointSetUnion)))
    # Ba cặp Prim cùng bảng với hợp–tìm: "plain" là bản trước, "current" là bản sau.
    assert prim_with(WAITING_LIST, big, edges) == prim_mst(big, edges).edges, "Hai cách giữ tuyến chờ khác nhau."
    unions.append(compared(f"Prim, đầy đủ n = {big}: quét danh sách chờ → đống nhị phân", big,
                           lambda: prim_with(WAITING_LIST, big, edges), lambda: prim_mst(big, edges)))
    by_matrix, by_lists = (partial(prim_quiet, middle, middle_edges, matrix=matrix) for matrix in (True, False))
    assert by_matrix() == by_lists() == prim_mst(middle, middle_edges).edges, "Hai cách tìm láng giềng khác nhau."
    unions.append(compared(f"Prim không nhật ký, thưa n = {middle}, m = {4 * middle}: quét ma trận kề → danh sách kề",
                           middle, by_matrix, by_lists))
    assert total(prim_mst(large, dense).edges) == total(prim_dense(large, dense)), "Hai bản Prim cho tổng khác nhau."
    unions.append(compared(f"Prim trên đồ thị đầy đủ n = {large}: đống nhị phân → mảng khoảng cách", large,
                           lambda: prim_mst(large, dense), lambda: prim_dense(large, dense)))
    return profiles, bridges, unions


# --- Chạy -------------------------------------------------------------------------------------------------------

def command_output(*command: str) -> str:
    try:
        return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def machine() -> dict[str, Any]:
    versions = {}
    for package in ("scipy", "numpy", "networkx", "mutmut"):
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = None
    ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") if hasattr(os, "sysconf") else 0
    return {
        "date": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "commit": command_output("git", "rev-parse", "HEAD"),
        "uncommitted_files": len(command_output("git", "status", "--porcelain").splitlines()),
        "python": platform.python_version(),
        "system": platform.platform(),
        "cpu": command_output("sysctl", "-n", "machdep.cpu.brand_string") or platform.processor(),
        "cores": os.cpu_count(),
        "ram_gib": round(ram / 2**30, 1),
        "packages": versions,
    }


def load_average() -> list[float]:
    return [round(x, 2) for x in os.getloadavg()] if hasattr(os, "getloadavg") else []


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Chạy lại toàn bộ thực nghiệm của FiberNet.")
    parser.add_argument("--quick", action="store_true", help="cỡ nhỏ, bỏ kiểm thử đột biến: chỉ để thử script")
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/experiments", help="thư mục kết quả")
    options = parser.parse_args(argv)
    quick: bool = options.quick
    check_writable(options.out)

    started = time.perf_counter()
    skipped: list[str] = []
    meta = {**machine(), "quick": quick, "skipped": skipped}
    points = load_points()
    results: dict[str, Any] = {}
    timing: dict[str, Any] = {}

    note("E1, E2: 34 tỉnh, thành")
    results["e1_tree_totals"] = e1_tree_totals(points, skipped)
    results["e2_plans"] = e2_plans(points)
    note("E3: chất lượng F3")
    results["e3_small"], results["e3_check"] = e3_small(quick)
    results["e3_medium"], timing["e3_medium"] = e3_medium(points, quick, skipped)
    results["e3_loops"], timing["e3_loops"] = e3_loop_counts(quick)
    note("E4: F5")
    results["e4_provinces"], results["e4_random"], timing["e4_provinces"] = e4_extra_links(points, quick)
    note("E5: giới hạn cổng")
    (results["e5_small"], results["e5_provinces"], results["e5_failures"],
     timing["e5_provinces"]) = e5_ports(points, quick)
    note("E9: tuyến trong ranh giới tỉnh")
    results["e9_borders"], results["e9_info"] = e9_borders(points, quick)
    note("E8: kiểm thử đột biến")
    if quick:
        skipped.append("E8: kiểm thử đột biến (--quick)")
        results["e8_mutation"], results["e8_survivors"] = [], []
    else:
        results["e8_mutation"], results["e8_survivors"] = e8_mutation(skipped)

    note("E6, E7: đo thời gian")
    meta["load_before_timing"] = load_average()
    timing["e6_runs"], timing["e6_slopes"] = e6_timing(quick, skipped)
    timing["e7_profile"], timing["e7_bridges"], timing["e7_union_find"] = e7_before_after(points, quick)
    meta["load_after_timing"] = load_average()
    meta["total_seconds"] = round(time.perf_counter() - started, 1)

    # Bảng giờ trùng tên bảng số (như e3_medium) thêm đuôi _ms, để hai bảng không ghi đè nhau.
    tables = {**results, **{f"{name}_ms" if name in results else name: rows for name, rows in timing.items()}}
    for name, rows in tables.items():
        if isinstance(rows, list) and rows:
            write_csv(options.out / f"{name}.csv", rows)
        elif isinstance(rows, list):  # bảng bị bỏ lần này: không để bản của lần chạy trước nằm cạnh ket-qua.json mới
            try:
                (options.out / f"{name}.csv").unlink(missing_ok=True)
            except OSError as error:  # ví dụ tệp đang mở trên Windows: báo rồi chạy tiếp, để ket-qua.json vẫn được ghi
                note(f"Không xóa được bảng cũ {name}.csv: {error}")
    document = {"meta": meta, "results": results, "timing": timing}
    write_text(options.out / "ket-qua.json", json.dumps(document, ensure_ascii=False, indent=1) + "\n")
    print(f"Xong sau {meta['total_seconds']} s. Kết quả: {options.out / 'ket-qua.json'}")
    for item in skipped:
        print(f"Đã bỏ: {item}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Windows, trước Python 3.15: xem run_app.py
        stream.reconfigure(encoding="utf-8")
    main()
