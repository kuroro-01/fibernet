"""Chạy ba tệp kiểm thử viết theo kiểu main() như các bài kiểm thử pytest."""
from __future__ import annotations

import importlib
from pathlib import Path

import pytest


@pytest.mark.parametrize("module", ["test_dsu", "test_geo", "test_mst"])
def test_main(module: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(Path(__file__).parents[1])  # lõi tìm dữ liệu theo thư mục đang đứng
    importlib.import_module(module).main()
