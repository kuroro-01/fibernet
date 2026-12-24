"""Chạy `scripts/experiments.py --quick` hai lần: số không phụ thuộc máy phải giống nhau và khớp vài mốc."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts/experiments.py"


@pytest.fixture(scope="module")
def runs(tmp_path_factory: pytest.TempPathFactory) -> list[dict[str, Any]]:
    module = load_script()
    documents = []
    for name in ("a", "b"):
        out = tmp_path_factory.mktemp(name)
        module.main(["--quick", "--out", str(out)])
        assert (out / "e2_plans.csv").is_file()
        documents.append(json.loads((out / "ket-qua.json").read_text(encoding="utf-8")))
    return documents


def test_results_are_reproducible(runs: list[dict[str, Any]]) -> None:
    assert runs[0]["results"] == runs[1]["results"]


def test_totals_and_plans_of_the_34_points(runs: list[dict[str, Any]]) -> None:
    results = runs[0]["results"]
    assert results["e1_tree_totals"]["same_edge_set"]
    assert results["e1_tree_totals"]["totals_km"]["kruskal"] == pytest.approx(2718.8588, abs=1e-3)
    hanoi = {row["plan"]: row for row in results["e2_plans"] if row["center"] == "Hà Nội"}
    expected = {
        "cây khung": (2718.8588, 21), "thêm r = 1": (2718.8588 + 1263.61, 2), "thêm r = 2": (2718.8588 + 1391.07, 1),
        "thêm r = 3": (2718.8588 + 1827.70, 0), "mạng dự phòng": (4216.91, 0),
        "giới hạn cổng b = 2": (2983.56, 21), "giới hạn cổng b = 3": (2731.91, 21),
    }
    for plan, (length, worst) in expected.items():
        assert hanoi[plan]["total_km"] == pytest.approx(length, abs=0.01), plan
        assert hanoi[plan]["worst_lost"] == worst, plan


def test_border_thresholds(runs: list[dict[str, Any]]) -> None:
    # Bản chạy nhanh lấy 50 điểm mỗi tuyến, nên chỉ kiểm mức không cấm tuyến nào.
    rows = {(row["threshold"], row["plan"]): row for row in runs[0]["results"]["e9_borders"]}
    assert rows[0.0, "cây khung"]["allowed"] == 561
    assert rows[0.0, "cây khung"]["total_km"] == pytest.approx(2718.8588, abs=1e-3)
    assert runs[0]["results"]["e9_info"]["son_la_an_giang_inside"] < 0.3


def test_array_prim_only_adds_rows_to_the_timing_tables(runs: list[dict[str, Any]]) -> None:
    timing = runs[0]["timing"]
    for table in ("e6_runs", "e6_slopes"):  # bản mảng chỉ đo trên đồ thị đầy đủ
        assert {row["graph"] for row in timing[table] if row["algorithm"] == "prim_dense"} == {"đầy đủ"}
    assert timing["e7_union_find"][-1]["workload"].startswith("Prim trên đồ thị đầy đủ")
    for table in ("e6_runs", "e6_slopes", "e7_profile", "e7_union_find"):
        assert len({tuple(row) for row in timing[table]}) == 1, f"{table}: các dòng phải cùng tên cột"


def load_script() -> Any:
    spec = importlib.util.spec_from_file_location("experiments", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_unwritable_output_and_missing_inputs_are_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    module = load_script()
    not_a_folder = tmp_path / "tep"
    not_a_folder.write_text("", encoding="utf-8")
    with pytest.raises(SystemExit, match="Không ghi được"):
        module.write_text(not_a_folder / "ket-qua.json", "{}")
    assert not list(tmp_path.glob("*.tmp"))
    monkeypatch.setattr(module, "POINTS", tmp_path / "thieu.json")
    monkeypatch.setattr(module, "BORDERS", tmp_path / "thieu.geojson")
    with pytest.raises(SystemExit, match="Không đọc được bộ điểm"):
        module.load_points()
    with pytest.raises(SystemExit, match="Không đọc được ranh giới tỉnh"):
        module.border_index()


def test_solvers_on_the_smallest_inputs() -> None:
    module = load_script()
    assert module.brute_port_cost(1, [], 2) == 0.0
    assert module.brute_port_cost(3, [], 2) == float("inf")
    assert module.longest([]) == 0.0
