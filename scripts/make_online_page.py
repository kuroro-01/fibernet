"""Tạo trang tĩnh của bản online: python scripts/make_online_page.py <mã commit đủ 40 ký tự> > index.html

Trang chạy cả giao diện lẫn phần tính ngay trong trình duyệt bằng stlite (Streamlit trên Pyodide), không có máy chủ:
nó tải mã của đúng commit đó từ jsDelivr, và giao diện gọi các hàm của API qua fibernet_api.local.
Đặt index.html lên bất kỳ nơi nào phát được tệp tĩnh là có địa chỉ công khai.
"""
from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STLITE = "https://cdn.jsdelivr.net/npm/@stlite/browser@1.16.0/build"  # bản này kèm sẵn streamlit 1.69.0
SOURCE = "https://cdn.jsdelivr.net/gh/kuroro-01/fibernet@{commit}/"
PACKAGES = ("fibernet", "fibernet_api", "fibernet_ui")
POINTS = "data/processed/provinces_points.json"
NOT_INSTALLED = {"uvicorn", "streamlit"}  # không có máy chủ; streamlit đã nằm trong stlite
FROM_PYODIDE = {"pydantic", "pandas"}  # có phần biên dịch, chỉ dùng được bản Pyodide đóng gói sẵn
# Streamlit chạy lại tệp này mỗi lần người dùng bấm; biến môi trường bảo giao diện gọi API tại chỗ.
START = """import os
import runpy

os.environ["FIBERNET_API_URL"] = "inprocess"
runpy.run_path("fibernet_ui/app.py", run_name="__main__")
"""
PAGE = """<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FiberNet – mạng cáp quang nối 34 tỉnh, thành</title>
<link rel="stylesheet" href="{stlite}/stlite.css">
</head>
<body>
<noscript>Trang này chạy FiberNet ngay trong trình duyệt nên cần bật JavaScript.</noscript>
<div id="root"></div>
<script type="module">
import {{ mount }} from "{stlite}/stlite.js";
const source = "{source}";
const paths = {paths};
// Ba gói nằm ở gốc như khi đã cài; tệp điểm giữ nguyên đường dẫn mà service.py tìm.
const files = Object.fromEntries(paths.map((path) => [path.replace(/^src\\//, ""), {{ url: source + path }}]));
files["start.py"] = {start};
mount(
  {{
    requirements: {requirements},
    entrypoint: "start.py",
    files,
    streamlitConfig: {config},
  }},
  document.getElementById("root"),
);
</script>
</body>
</html>"""


def requirements() -> list[str]:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    names = {line: re.split(r"[=<>]", line)[0] for line in project["dependencies"]}
    return [name if name in FROM_PYODIDE else line for line, name in names.items() if name not in NOT_INSTALLED]


def paths() -> list[str]:
    """Mọi tệp của ba gói và tệp điểm, tính từ gốc kho."""
    sources = sorted(
        path for package in PACKAGES for path in (ROOT / "src" / package).iterdir()
        if path.is_file() and not path.name.startswith(".")
    )
    return [path.relative_to(ROOT).as_posix() for path in sources] + [POINTS]


def streamlit_config() -> dict[str, object]:
    """Cùng cấu hình với bản chạy trên máy, trừ địa chỉ máy chủ là thứ trình duyệt không có."""
    config = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    flat = {f"{section}.{key}": value for section, values in config.items() for key, value in values.items()}
    return {key: value for key, value in flat.items() if key not in {"server.address", "server.headless"}}


def page(commit: str) -> str:
    return PAGE.format(
        stlite=STLITE,
        source=SOURCE.format(commit=commit),
        paths=json.dumps(paths(), indent=1),
        start=json.dumps(START),
        requirements=json.dumps(requirements()),
        config=json.dumps(streamlit_config()),
    )


def main() -> int:
    # Trước Python 3.15, Windows dùng bảng mã cũ khi đầu ra được ghi ra tệp: in dấu là sập (như run_app.py).
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2 or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]):
        print(
            "Cần đúng một tham số là mã commit đủ 40 ký tự (git rev-parse HEAD), không nhận tên nhánh hay thẻ: "
            "jsDelivr giữ bản cũ của chúng trong bộ đệm.",
            file=sys.stderr,
        )
        return 2
    print(page(sys.argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
