"""Chạy `scripts/experiments.py --quick` hai lần: số không phụ thuộc máy phải giống nhau và khớp vài mốc.

Cùng tệp này kiểm `scripts/plot_experiments.py`, script vẽ biểu đồ từ kết quả đó.
"""
from __future__ import annotations

import heapq
import importlib.util
import json
import os
import subprocess
import sys
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from test_core_properties import graphs, union_sequences

from fibernet import mst
from fibernet.dsu import DisjointSetUnion
from fibernet.mst import Edge, prim_mst

SCRIPTS = Path(__file__).parents[1] / "scripts"
CHARTS = ("f-danh-doi", "f-ty-so-f3", "f-thoi-gian", "f-low-link")


@pytest.fixture(scope="module")
def runs(tmp_path_factory: pytest.TempPathFactory) -> list[dict[str, Any]]:
    module, documents, notes = load_script(), [], []
    module.note = notes.append
    for name in ("a", "b"):
        out = tmp_path_factory.mktemp(name)
        (out / "e8_mutation.csv").write_text("lần chạy trước", encoding="utf-8")  # --quick bỏ E8: bảng cũ phải mất
        (out / "e8_survivors.csv").mkdir()  # thư mục thì không xóa như tệp được: phải báo rồi chạy tiếp
        module.main(["--quick", "--out", str(out)])
        assert any("Không xóa được bảng cũ e8_survivors.csv" in line for line in notes)
        (out / "e8_survivors.csv").rmdir()
        assert (out / "e2_plans.csv").is_file()
        assert {path.suffix for path in out.iterdir()} == {".csv", ".json"}  # tệp ghi thử không được sót lại
        document = json.loads((out / "ket-qua.json").read_text(encoding="utf-8"))
        tables = [rows for part in ("results", "timing") for rows in document[part].values() if isinstance(rows, list)]
        assert len(list(out.glob("*.csv"))) == len(list(filter(None, tables)))  # không bảng nào ghi đè bảng nào
        assert "gap" in (out / "e3_medium.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
        documents.append(document)
    return documents


@pytest.fixture(scope="module")
def script() -> Any:
    return load_script()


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


def test_border_info_names_the_weakest_tree_link_and_the_best_single_links(runs: list[dict[str, Any]]) -> None:
    info = runs[0]["results"]["e9_info"]
    assert set(info["tree_least_inside_link"].split(" – ")) == {"Quảng Ninh", "Hải Phòng"}
    assert info["tree_least_inside"] == pytest.approx(0.67, abs=0.03)
    assert (info["r1_worst_lost"], info["r1_links_at_worst"]) == (2, 9)
    assert info["r1_inside_min"] == pytest.approx(0.10, abs=0.03)
    assert info["r1_inside_max"] == pytest.approx(0.24, abs=0.03)
    assert info["r1_km_min"] == pytest.approx(1263.61, abs=0.01)


def test_f5_and_port_limits_have_times_and_a_stopping_rule(runs: list[dict[str, Any]]) -> None:
    """M4: hàng nào của F5 và giới hạn cổng trên 34 điểm cũng có thời gian đo lặp lại và điều kiện dừng."""
    for table, keys in (("e4_provinces", ("center", "r")), ("e5_provinces", ("b",))):
        rows, times = runs[0]["results"][table], runs[0]["timing"][table]
        assert [[row[key] for key in keys] for row in rows] == [[row[key] for key in keys] for row in times], table
        assert all(row["runs"] == 3 and 0 < row["q1_ms"] <= row["median_ms"] <= row["q3_ms"] for row in times), table
        (stop,) = {row["stop"] for row in rows}
        assert stop.startswith("đã xét hết"), table


def test_array_prim_only_adds_rows_to_the_timing_tables(runs: list[dict[str, Any]]) -> None:
    timing = runs[0]["timing"]
    for table in ("e6_runs", "e6_slopes"):  # bản mảng chỉ đo trên đồ thị đầy đủ
        assert {row["graph"] for row in timing[table] if row["algorithm"] == "prim_dense"} == {"đầy đủ"}
    assert timing["e7_union_find"][-1]["workload"].startswith("Prim trên đồ thị đầy đủ")
    for table in ("e6_runs", "e6_slopes", "e7_profile", "e7_union_find"):
        assert len({tuple(row) for row in timing[table]}) == 1, f"{table}: các dòng phải cùng tên cột"


def test_networkx_is_timed_on_the_two_largest_graphs_of_each_kind(runs: list[dict[str, Any]]) -> None:
    pytest.importorskip("networkx")
    timing = runs[0]["timing"]
    sizes: dict[str, set[int]] = {}
    for row in timing["e6_runs"]:
        sizes.setdefault(row["graph"], set()).add(row["n"])
    largest = {(graph, n) for graph, every in sizes.items() for n in sorted(every)[-2:]}
    assert len(largest) == 4 and all(len(every) > 2 for every in sizes.values())
    for name in ("networkx kruskal", "networkx prim"):
        assert {(row["graph"], row["n"]) for row in timing["e6_runs"] if row["algorithm"] == name} == largest
    assert {row["algorithm"] for row in timing["e6_slopes"]} == {"kruskal", "prim", "prim_dense"}


def test_networkx_must_agree_before_it_is_timed(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("networkx")
    module = load_script()
    edges = module.weight_graph(5, "tham-chieu")
    called = {name: call.keywords["algorithm"] for name, call in module.networkx_calls(5, edges).items()}
    assert called == {"networkx kruskal": "kruskal", "networkx prim": "prim"}
    monkeypatch.setattr(module, "total", lambda links: 1.0)
    with pytest.raises(AssertionError, match="networkx kruskal cho tổng"):
        module.networkx_calls(5, edges)


def test_timing_without_networkx_says_what_was_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    module = load_script()
    monkeypatch.setattr(module, "have", lambda *names: "networkx" not in names)
    skipped: list[str] = []
    rows, _ = module.e6_timing(True, skipped)
    assert {row["algorithm"] for row in rows} == {"kruskal", "prim", "prim_dense"}
    assert len(skipped) == 1 and skipped[0].startswith("E6") and "thiếu networkx" in skipped[0]


def load_script(name: str = "experiments") -> Any:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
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
    with pytest.raises(SystemExit, match=r"Không đọc được bộ điểm.*scripts/prepare_data\.py"):
        module.load_points()
    empty = [{"code": str(i), "name": str(i), "lat": None, "lon": 105} for i in range(34)]
    (tmp_path / "thieu.json").write_text(json.dumps(empty), encoding="utf-8")
    with pytest.raises(SystemExit, match="Không đọc được bộ điểm"):
        module.load_points()
    with pytest.raises(SystemExit, match="Không đọc được ranh giới tỉnh"):
        module.border_index()


def test_unwritable_out_stops_before_any_experiment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                    capsys: pytest.CaptureFixture[str]) -> None:
    module = load_script()
    monkeypatch.setattr(module, "load_points", lambda: pytest.fail("đã chạy trước khi thử ghi vào --out"))
    not_a_folder = tmp_path / "tep"
    not_a_folder.write_text("", encoding="utf-8")
    with pytest.raises(SystemExit, match="Không ghi được .*tep.*--out"):
        module.main(["--quick", "--out", str(not_a_folder / "ket-qua")])
    assert capsys.readouterr().err == ""  # chưa phần nào báo bắt đầu


@given(union_sequences(), graphs())
def test_plain_and_compressed_union_find_agree(
    script: Any, sequence: tuple[int, list[tuple[int, int]]], graph: tuple[int, list[Edge]]
) -> None:
    """Hai bản hợp–tìm đem đo trước và sau (E7) phải nói cùng một điều ở từng phép hợp và cho cùng cây Kruskal."""
    n, pairs = sequence
    plain, current = script.PlainUnionFind(n), DisjointSetUnion(n)
    for a, b in pairs:
        assert plain.union(a, b) == current.union(a, b)
        assert plain.components == current.components
    assert all(plain.connected(x, y) == current.connected(x, y) for x, y in combinations(range(n), 2))
    assert script.kruskal_with(script.PlainUnionFind, *graph) == script.kruskal_with(DisjointSetUnion, *graph)


@given(graphs())
def test_prim_baselines_choose_the_links_of_prim(script: Any, graph: tuple[int, list[Edge]]) -> None:
    """Các bản Prim đem đo trước và sau ở E7 phải chọn đúng các tuyến của `prim_mst`, kể cả khi trọng số bằng nhau."""
    n, edges = graph
    expected = prim_mst(n, edges).edges
    assert script.prim_with(script.WAITING_LIST, n, edges) == expected
    assert script.prim_quiet(n, edges, matrix=True) == script.prim_quiet(n, edges, matrix=False) == expected
    assert mst.heapq is heapq  # đo xong phải trả lại đống thật


def test_benchmark_says_what_it_wrote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "data/processed"
    folder.mkdir(parents=True)
    (folder / "provinces_points.json").write_bytes((SCRIPTS.parent / "data/processed/provinces_points.json").read_bytes())
    monkeypatch.chdir(tmp_path)  # script ghi vào outputs/step4 của thư mục đang đứng
    load_script("benchmark_mst").main()
    assert "cho 5 mức k, và trace mẫu ở k = 1." in capsys.readouterr().out
    table, trace = tmp_path / "outputs/step4/mst_benchmark.csv", tmp_path / "outputs/step4/trace_sample_k1.json"
    assert len(table.read_text(encoding="utf-8").splitlines()) == 1 + 5 * 2
    assert set(json.loads(trace.read_text(encoding="utf-8"))) == {"kruskal_first_10", "prim_first_10"}


def test_solvers_on_the_smallest_inputs() -> None:
    module = load_script()
    assert module.brute_port_cost(1, [], 2) == 0.0
    assert module.brute_port_cost(3, [], 2) == float("inf")
    assert module.longest([]) == 0.0


def test_charts_are_drawn_from_the_results(runs: list[dict[str, Any]], tmp_path: Path) -> None:
    pytest.importorskip("matplotlib")
    module = load_script("plot_experiments")
    source = tmp_path / "ket-qua.json"
    source.write_text(json.dumps(runs[0]), encoding="utf-8")
    module.main([str(source)])
    module.main([str(source), "--out", str(tmp_path / "hinh")])
    expected = {f"{name}.{suffix}" for name in CHARTS for suffix in ("png", "svg")}
    assert {path.name for path in tmp_path.iterdir()} == {*expected, "ket-qua.json", "hinh"}
    assert {path.name for path in (tmp_path / "hinh").iterdir()} == expected
    drawn = {name: (tmp_path / f"{name}.svg").read_text(encoding="utf-8") for name in CHARTS}
    assert "Thêm r tuyến (FiberNet)" in drawn["f-danh-doi"]
    assert "Prim (đống nhị phân)" in drawn["f-thoi-gian"] and "Prim (mảng)" in drawn["f-thoi-gian"]
    assert "networkx" not in drawn["f-thoi-gian"]


def test_charts_report_bad_input_and_unwritable_output(runs: list[dict[str, Any]], tmp_path: Path) -> None:
    pytest.importorskip("matplotlib")
    module = load_script("plot_experiments")
    source = tmp_path / "ket-qua.json"
    with pytest.raises(SystemExit, match="Không đọc được"):
        module.main([str(source)])
    timing = {name: rows for name, rows in runs[0]["timing"].items() if name != "e7_bridges"}  # thiếu số của hình cuối
    for damaged in ({"results": {}, "timing": {}}, {**runs[0], "timing": timing},
                    {**runs[0], "timing": {**timing, "e7_bridges": []}}):
        source.write_text(json.dumps(damaged), encoding="utf-8")
        with pytest.raises(SystemExit, match="thiếu số liệu"):
            module.main([str(source)])
        assert [path.name for path in tmp_path.iterdir()] == ["ket-qua.json"]  # ba hình vẽ được cũng chưa được ghi
    source.write_text(json.dumps(runs[0]), encoding="utf-8")
    with pytest.raises(SystemExit, match="Không ghi được .*--out"):
        module.main([str(source), "--out", str(source)])
    assert [path.name for path in tmp_path.iterdir()] == ["ket-qua.json"]


def test_missing_matplotlib_says_how_to_install_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "matplotlib", None)
    with pytest.raises(SystemExit, match=r"matplotlib.*pip install -e.*\[exp\]"):
        load_script("plot_experiments")


def test_make_provinces_explains_a_missing_library_and_a_wrong_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "shapely", None)
    with pytest.raises(SystemExit, match=r"shapely.*pip install shapely=="):
        load_script("make_provinces")
    (tmp_path / "shapely").mkdir()  # tệp sai bị từ chối trước khi dùng tới shapely, nên một gói rỗng trùng tên là đủ
    for name in ("__init__.py", "geometry.py"):
        (tmp_path / "shapely" / name).touch()
    done = subprocess.run(
        [sys.executable, "-B", str(SCRIPTS / "make_provinces.py"), str(SCRIPTS.parent / "data/raw/osm_seats.json"), "ra.geojson"],
        cwd=tmp_path, capture_output=True, encoding="utf-8", check=False, env=os.environ | {"PYTHONPATH": str(tmp_path)},
    )
    assert done.returncode == 1 and "không phải tệp ranh giới tỉnh" in done.stderr and "Traceback" not in done.stderr
    assert not (tmp_path / "ra.geojson").exists()
