"""Câu chữ dựng từ kết quả của API: số kiểu Việt Nam, tên tuyến, lời giải thích từng bước."""

from __future__ import annotations

import re
from collections.abc import Sequence

from fibernet_ui.api import Point, Step


def number(value: float) -> str:
    return f"{value:.2f}".replace(".", ",")


def cost(value: float, unit: str) -> str:
    return f"{number(value)} km" if unit == "km" else f"{unit} {number(value)}"


def link(points: Sequence[Point], u: int, v: int) -> str:
    return f"{points[u]['name']} – {points[v]['name']}"


def links(points: Sequence[Point], pairs: Sequence[tuple[int, int]]) -> list[str]:
    """Tên các tuyến để chọn. Tên điểm có sẵn " – " có thể làm hai tuyến trùng chữ, khi đó kèm số thứ tự điểm."""
    names = [link(points, u, v) for u, v in pairs]
    if len(set(names)) == len(names):
        return names
    return [f"{name} (điểm {u + 1} và {v + 1})" for name, (u, v) in zip(names, pairs)]


def plain(text: str) -> str:
    """Vô hiệu ký tự Markdown trong tên do người dùng nhập; xuống dòng cũng tạo được tiêu đề nên thành dấu cách."""
    return re.sub(r"([\\`*_\[\]<>~$:#!|&+-])", r"\\\1", " ".join(text.split()))


def tree_change(total: float, tree_total: float, unit: str) -> str:
    """Phần tăng thêm so với cây khung, theo đơn vị và phần trăm."""
    more = total - tree_total
    if not round(more, 2):
        return "0"
    amount = f"+{number(more)}" + (" km" if unit == "km" else "")
    if not tree_total:
        return amount
    percent = f"{100 * more / tree_total:.1f}".replace(".", ",")
    return f"{amount} (+{percent} %)"


def joined(steps: Sequence[Step], start: int | None) -> set[int]:
    """Các điểm đã nằm trong mạng sau những bước này; Prim có sẵn điểm xuất phát."""
    inside = {end for step in steps if step["action"] == "accept" for end in (step["u"], step["v"])}
    return inside if start is None else inside | {start}


def explain(points: Sequence[Point], steps: Sequence[Step], unit: str, start: int | None) -> str:
    """Giải thích bước cuối của `steps`; `start` là None khi chạy Kruskal."""
    step = steps[-1]
    this_link = f"{link(points, step['u'], step['v'])} ({cost(step['weight'], unit)})"
    if step["action"] == "stop_early":
        return f"Dừng lại: {step['mst_edges_count']} tuyến đã chọn nối đủ {len(points)} điểm."
    if step["action"] == "skip_cycle":
        return f"Bỏ tuyến {this_link}, vì hai đầu đã nối với nhau qua các tuyến đã chọn."
    if step["action"] == "skip_visited":
        return f"Bỏ tuyến {this_link}, vì cả hai đầu đã nằm trong mạng."
    if start is None:
        return f"Chọn tuyến {this_link}, vì hai đầu chưa nối với nhau."
    new = step["u"] if step["v"] in joined(steps[:-1], start) else step["v"]
    return f"Chọn tuyến {this_link}, tuyến rẻ nhất đi ra từ mạng đang có, để nối thêm {points[new]['name']}."
