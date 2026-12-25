"""Chạy ba tệp kiểm thử viết theo kiểu main(), và thử hai script của vai trò 1 với tệp hỏng."""
from __future__ import annotations

import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
CAPITALS = ROOT / "data/raw/Provincial_capitals.geojson"


@pytest.mark.parametrize("module", ["test_dsu", "test_geo", "test_mst"])
def test_main(module: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)  # lõi tìm dữ liệu theo thư mục đang đứng
    importlib.import_module(module).main()


def run_script(name: str, folder: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(ROOT / "scripts" / name), *arguments], cwd=folder, text=True,
                          capture_output=True, encoding="utf-8", check=False,
                          env=os.environ | {"PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8"})


@pytest.mark.parametrize("content", [None, "không phải JSON", "[]", '{"type": "FeatureCollection", "features": [{}]}'])
def test_prepare_data_explains_a_bad_source(content: str | None, tmp_path: Path) -> None:
    if content is not None:
        (tmp_path / "nguon.geojson").write_text(content, encoding="utf-8")
    done = run_script("prepare_data.py", tmp_path, "nguon.geojson", "ra.json")
    assert done.returncode == 1 and "Traceback" not in done.stderr
    assert "Không đọc được nguon.geojson" in done.stderr
    assert not (tmp_path / "ra.json").exists()


def test_prepare_data_leaves_no_partial_file(tmp_path: Path) -> None:
    (tmp_path / "ra.json").mkdir()  # đích là thư mục nên bước đổi tên thất bại, trên mọi hệ điều hành
    done = run_script("prepare_data.py", tmp_path, str(CAPITALS), "ra.json")
    assert done.returncode == 1 and "Traceback" not in done.stderr
    assert "Không ghi được ra.json" in done.stderr
    assert [path.name for path in tmp_path.iterdir()] == ["ra.json"]


def test_benchmark_explains_a_missing_point_file(tmp_path: Path) -> None:
    done = run_script("benchmark_mst.py", tmp_path)
    assert done.returncode == 1 and "Traceback" not in done.stderr
    assert "thư mục gốc của repo" in done.stderr
