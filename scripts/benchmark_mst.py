# ruff: noqa: B023  (mọi lambda được gọi ngay trong lượt lặp tạo ra nó)
from __future__ import annotations

import csv
import json
import statistics
import sys
import time
from pathlib import Path

from fibernet.geo import load_provinces_json
from fibernet.mst import build_complete_graph_edges, kruskal_mst, prim_mst


def measure_runs(fn, repeats: int = 20) -> tuple[float, float, object]:
    durations_ms: list[float] = []
    last_res = None
    for _ in range(repeats):
        t0 = time.perf_counter()
        last_res = fn()
        durations_ms.append((time.perf_counter() - t0) * 1000.0)
    return statistics.median(durations_ms), statistics.mean(durations_ms), last_res


def main() -> None:
    try:
        provinces = load_provinces_json()
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Không đọc được bộ 34 điểm: {error!r}. Hãy chạy lệnh này ở thư mục gốc của repo.")
    n = len(provinces)
    factors = [1.0, 1.2, 1.4, 1.6, 2.0]

    out_dir = Path("outputs/step4")
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        sys.exit(f"Không tạo được thư mục {out_dir}: {error}. Kiểm tra quyền ghi.")

    rows: list[dict[str, object]] = []
    sample_traces: dict[str, list[dict[str, object]]] = {}

    for k in factors:
        edges = build_complete_graph_edges(provinces, terrain_factor=k)

        k_med, k_mean, res_k = measure_runs(lambda: kruskal_mst(n, edges, provinces=provinces))
        p_med, p_mean, res_p = measure_runs(
            lambda: prim_mst(n, edges, start=0, provinces=provinces)
        )

        assert abs(res_k.total_weight_km - res_p.total_weight_km) < 1e-6
        assert {(e.u, e.v) for e in res_k.edges} == {(e.u, e.v) for e in res_p.edges}

        for algo, med, mean, res in (
            ("kruskal", k_med, k_mean, res_k),
            ("prim", p_med, p_mean, res_p),
        ):
            rows.append(
                {
                    "terrain_k": k,
                    "algorithm": algo,
                    "nodes": n,
                    "edges_total": len(edges),
                    "mst_edges": len(res.edges),
                    "total_weight_km": round(res.total_weight_km, 4),
                    "steps": len(res.steps),
                    "comparisons": res.comparisons,
                    "skipped_edges": res.skipped_edges,
                    "median_ms": round(med, 4),
                    "mean_ms": round(mean, 4),
                }
            )

        if k == 1.0:
            sample_traces["kruskal_first_10"] = [s.__dict__ for s in res_k.steps[:10]]
            sample_traces["prim_first_10"] = [s.__dict__ for s in res_p.steps[:10]]

    csv_path = out_dir / "mst_benchmark.csv"
    try:
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        (out_dir / "trace_sample_k1.json").write_text(
            json.dumps(sample_traces, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError as error:
        sys.exit(f"Không ghi được kết quả vào {out_dir}: {error}. Kiểm tra quyền ghi và dung lượng đĩa.")
    print(f"OK - Đã ghi {csv_path} cho {len(factors)} mức k, và trace mẫu ở k = 1.")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Windows, trước Python 3.15: xem run_app.py
        stream.reconfigure(encoding="utf-8")
    main()