"""Vẽ bốn biểu đồ của báo cáo từ `ket-qua.json` do `scripts/experiments.py` ghi.

    python -m pip install -e ".[exp]"
    python scripts/plot_experiments.py                               # đọc outputs/experiments/ket-qua.json
    python scripts/plot_experiments.py thu-muc/ket-qua.json --out hinh

Mỗi biểu đồ có một tệp PNG và một tệp SVG, mặc định nằm cạnh tệp kết quả:

    f-danh-doi    chiều dài thêm và số điểm mất nhiều nhất của từng phương án, trung tâm Hà Nội (E2, E4)
    f-ty-so-f3    mạng dự phòng so với tối ưu và với cận dưới, theo số điểm (E3)
    f-thoi-gian   thời gian Kruskal và Prim theo số tuyến (E6)
    f-low-link    thời gian hai cách tìm điểm mất kết nối (E7)

Mỗi chuỗi số liệu khác nhau cả kiểu nét, hình điểm và tô đặc hay rỗng, để in đen trắng vẫn đọc được.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter
except ImportError as error:
    sys.exit(f'Không nạp được matplotlib ({error}). Cài bằng: python -m pip install -e ".[exp]"')

RESULTS = Path(__file__).resolve().parents[1] / "outputs/experiments/ket-qua.json"
BLUE, ORANGE, INK, MUTED = "#257de0", "#d95f16", "#191919", "#666666"
Style = dict[str, Any]
FIRST: Style = {"color": BLUE, "marker": "o", "linestyle": "-", "markerfacecolor": BLUE}
SECOND: Style = {"color": ORANGE, "marker": "s", "linestyle": "--", "markerfacecolor": "white"}
THIRD: Style = {"color": INK, "marker": "^", "linestyle": ":", "markerfacecolor": "white"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": "#bbbbbb", "axes.grid": True,
    "grid.color": "#e6e6e6", "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 1.8, "lines.markersize": 6.5, "legend.frameon": False, "svg.fonttype": "none",
})


def vietnamese_number(value: float) -> str:
    """Dấu phẩy thập phân, không ngăn hàng nghìn, như trong báo cáo."""
    return f"{value:.6g}".replace(".", ",")


NUMBERS = FuncFormatter(lambda value, _: vietnamese_number(value))


def save_figure(figure: Figure, folder: Path, name: str) -> None:
    """Ghi PNG và SVG qua tệp tạm rồi đổi tên, để không bao giờ còn hình ghi dở."""
    for suffix in ("png", "svg"):
        path = folder / f"{name}.{suffix}"
        temporary = path.with_name(path.name + ".tmp")
        try:
            folder.mkdir(parents=True, exist_ok=True)
            figure.savefig(temporary, format=suffix, dpi=200, bbox_inches="tight")
            temporary.replace(path)
        except OSError as error:
            with suppress(OSError):  # thư mục hỏng thì cũng không có tệp tạm nào để xóa
                temporary.unlink()
            sys.exit(f"Không ghi được {path}: {error}. Kiểm tra quyền ghi hoặc chọn thư mục khác bằng --out.")
    plt.close(figure)


def draw_trade_off(data: dict[str, Any]) -> Figure:
    plans = {r["plan"]: r for r in data["results"]["e2_plans"] if r["center"] == "Hà Nội"}
    exact = [r for r in data["results"]["e4_provinces"] if r["center"] == "Hà Nội" and "optimum_km" in r]
    figure, axes = plt.subplots(figsize=(6.4, 3.8))
    groups: dict[tuple[float, int], list[int]] = {}
    for r in range(1, 7):
        row = plans[f"thêm r = {r}"]
        groups.setdefault((row["extra_km"], row["worst_lost"]), []).append(r)
    ours = sorted(groups)
    axes.plot([x for x, _ in ours], [y for _, y in ours], label="Thêm r tuyến (FiberNet)", **FIRST)
    if exact:
        best = sorted({(r["optimum_km"], r["optimum_lost"]) for r in exact})
        axes.plot([x for x, _ in best], [y for _, y in best], label="Thêm r tuyến (tối ưu, đối chứng)",
                  **{**SECOND, "markersize": 9, "markerfacecolor": "none"})
    for (x, y), rs in groups.items():
        text = f"r = {rs[0]}" if len(rs) == 1 else f"r = {rs[0]}…{rs[-1]}"
        axes.annotate(text, (x, y), xytext=(6, 6), textcoords="offset points")
    tree, spare = plans["cây khung"], plans["mạng dự phòng"]
    axes.plot(0, tree["worst_lost"], **{**THIRD, "linestyle": "none"}, label="Cây khung nhỏ nhất")
    axes.plot(spare["extra_km"], spare["worst_lost"], color=INK, marker="D", linestyle="none",
              label="Mạng dự phòng (được bỏ tuyến của cây)")
    axes.annotate(f"+{vietnamese_number(round(spare['extra_km']))} km", (spare["extra_km"], 0), xytext=(0, -14),
                  textcoords="offset points", ha="center")
    axes.set_xlabel("Chiều dài thêm so với cây khung (km)")
    axes.set_ylabel("Mất kết nối nhiều nhất (điểm)")
    axes.xaxis.set_major_formatter(NUMBERS)
    axes.set_ylim(-2.8, tree["worst_lost"] + 2)
    axes.set_xlim(left=-80)
    axes.legend(loc="upper right")
    return figure


def draw_f3_ratio(data: dict[str, Any]) -> Figure:
    results = data["results"]
    by_n: dict[int, tuple[float, float, float]] = {}
    for row in results["e3_small"]:
        if row["kind"] == "điểm trên mặt phẳng":
            by_n[row["n"]] = (row["ub_over_opt_mean"], row["ub_over_opt_max"], row["ub_over_lb_mean"])
    solved = [r for r in results["e3_medium"] if "ub_over_opt" in r]  # rỗng khi chạy thiếu scipy
    medium = [r for r in solved if r["data"].startswith("ngẫu nhiên")]
    for n in sorted({r["n"] for r in medium}):
        own = [r for r in medium if r["n"] == n]
        by_n[n] = (statistics.fmean(r["ub_over_opt"] for r in own), max(r["ub_over_opt"] for r in own),
                   statistics.fmean(r["ub_over_lb"] for r in own))
    ns = sorted(by_n)
    figure, axes = plt.subplots(figsize=(6.4, 3.6))
    for column, label, style in ((2, "UB / cận dưới LB (trung bình)", THIRD), (1, "UB / tối ưu (lớn nhất)", SECOND),
                                 (0, "UB / tối ưu (trung bình)", FIRST)):
        axes.plot(ns, [by_n[n][column] for n in ns], label=label, **style)
    for real in (r for r in solved if r["data"].startswith("34")):
        axes.plot(real["n"], real["ub_over_opt"], marker="*", markersize=13, color=INK, linestyle="none",
                  label="34 tỉnh, thành: UB / tối ưu")
    axes.set_xlabel("Số điểm n (điểm ngẫu nhiên trên mặt phẳng)")
    axes.set_ylabel("Tỷ số chiều dài")
    axes.set_xticks([5, 7, 10, 20, 30, 40])
    axes.yaxis.set_major_formatter(NUMBERS)
    axes.set_ylim(0.98, None)
    axes.legend(ncols=2, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    return figure


def draw_timing(data: dict[str, Any]) -> Figure:
    runs = data["timing"]["e6_runs"]
    lines = (("kruskal", "Kruskal", FIRST), ("prim", "Prim (đống nhị phân)", SECOND),
             ("prim_dense", "Prim (mảng)", THIRD))
    figure, panels = plt.subplots(1, 2, figsize=(6.6, 3.2), sharey=True)
    for axes, graph, title in zip(panels, ("đầy đủ", "thưa m = 4n"), ("Đồ thị đầy đủ", "Đồ thị thưa, m = 4n")):
        for algorithm, label, style in lines:
            own = [r for r in runs if r["graph"] == graph and r["algorithm"] == algorithm]
            if not own:  # bản mảng chỉ đo trên đồ thị đầy đủ
                continue
            middle = [r["median_ms"] for r in own]
            error = [[r["median_ms"] - r["q1_ms"] for r in own], [r["q3_ms"] - r["median_ms"] for r in own]]
            axes.errorbar([r["m"] for r in own], middle, yerr=error, capsize=2, label=label, **style)
        axes.set_xscale("log")
        axes.set_yscale("log")
        axes.set_title(title, fontsize=9)
        axes.set_xlabel("Số tuyến m (thang log)")
        axes.xaxis.set_major_formatter(NUMBERS)
        axes.yaxis.set_major_formatter(NUMBERS)
    panels[0].set_ylabel("Thời gian trung vị (ms, thang log)")
    figure.legend(*panels[0].get_legend_handles_labels(), ncols=3, loc="lower center", bbox_to_anchor=(0.5, 0.98))
    return figure


def draw_low_link(data: dict[str, Any]) -> Figure:
    rows = sorted(data["timing"]["e7_bridges"], key=lambda r: (r["n"], r["links"]))
    labels = [f"{r['network']}, n = {r['n']}, {vietnamese_number(r['links'])} tuyến" for r in rows]
    figure, axes = plt.subplots(figsize=(6.6, 0.3 * len(rows) + 1.2))
    for prefix, label, style in (("bfs", "Duyệt BFS cho từng tuyến", SECOND), ("lowlink", "Low-link một lượt", FIRST)):
        middle = [r[f"{prefix}_median_ms"] for r in rows]
        error = [[r[f"{prefix}_median_ms"] - r[f"{prefix}_q1_ms"] for r in rows],
                 [r[f"{prefix}_q3_ms"] - r[f"{prefix}_median_ms"] for r in rows]]
        axes.errorbar(middle, range(len(rows)), xerr=error, label=label, **{**style, "linestyle": "none"})
    axes.set_yticks(range(len(rows)), labels)
    axes.invert_yaxis()
    axes.set_xscale("log")
    axes.xaxis.set_major_formatter(NUMBERS)
    axes.set_xlabel("Thời gian trung vị (ms, thang log)")
    axes.legend(ncols=2, loc="lower center", bbox_to_anchor=(0.4, 1.0))
    return figure


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Vẽ bốn biểu đồ của báo cáo từ kết quả thực nghiệm.")
    parser.add_argument("results", type=Path, nargs="?", default=RESULTS,
                        help="ket-qua.json của scripts/experiments.py")
    parser.add_argument("--out", type=Path, help="thư mục ghi hình (mặc định: cùng thư mục với tệp kết quả)")
    options = parser.parse_args(argv)
    source: Path = options.results
    folder: Path = options.out or source.parent
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        sys.exit(f"Không đọc được {source}: {error}. Chạy python scripts/experiments.py trước.")
    charts = {"f-danh-doi": draw_trade_off, "f-ty-so-f3": draw_f3_ratio,
              "f-thoi-gian": draw_timing, "f-low-link": draw_low_link}
    try:  # vẽ đủ bốn hình rồi mới ghi: thiếu số liệu thì hình mới không nằm lẫn với hình cũ
        figures = {name: draw(data) for name, draw in charts.items()}
        for figure in figures.values():
            figure.draw_without_rendering()  # bảng rỗng thì tới lúc dựng hình mới lộ lỗi
    except (KeyError, TypeError, ValueError) as error:
        sys.exit(f"{source} thiếu số liệu để vẽ: {error!r}. Chạy lại python scripts/experiments.py.")
    for name, figure in figures.items():
        save_figure(figure, folder, name)
    print(f"Đã ghi 4 biểu đồ, mỗi hình một PNG và một SVG, vào {folder}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Windows, trước Python 3.15: xem run_app.py
        stream.reconfigure(encoding="utf-8")
    main()
