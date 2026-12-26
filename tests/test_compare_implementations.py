"""Bảng của scripts/compare_implementations.py: chạy từ thư mục nào cũng được, đủ sáu dòng, đúng số."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts/compare_implementations.py"


def test_prints_both_versions_side_by_side(tmp_path: Path) -> None:
    done = subprocess.run([sys.executable, "-B", str(SCRIPT)], cwd=tmp_path, text=True, capture_output=True,
                          encoding="utf-8", check=False, env=os.environ | {"PYTHONIOENCODING": "utf-8"})
    assert done.returncode == 0, done.stderr
    assert not list(tmp_path.iterdir())
    assert [re.split(r"\s{2,}", line) for line in done.stdout.splitlines()[-6:]] == [
        ["F4, cắt cây khung", "2718,86 km, mất 21/34", "2718,86 km, mất 21/34", "giống hệt"],
        ["F3, mạng dự phòng", "4216,91 km, mất 0/34", "4689,66 km, mất 0/34",
         "cùng mức thiệt hại, bản 2 dài hơn 472,75 km"],
        ["F5, thêm 1 tuyến", "3982,47 km, mất 2/34", "4198,95 km, mất 2/34",
         "cùng mức thiệt hại, bản 2 dài hơn 216,48 km"],
        ["F5, thêm 2 tuyến", "4109,93 km, mất 1/34", "4413,04 km, mất 1/34",
         "cùng mức thiệt hại, bản 2 dài hơn 303,11 km"],
        ["F5, thêm 3 tuyến", "4546,56 km, mất 0/34", "4546,56 km, mất 0/34", "giống hệt"],
        ["Giới hạn 2 cổng", "2983,56 km, mất 21/34", "2983,56 km, mất 21/34", "giống hệt"],
    ]
