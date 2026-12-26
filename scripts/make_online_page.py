"""Tạo trang tĩnh của bản online: python scripts/make_online_page.py <mã commit đủ 40 ký tự> index.html

Trang chạy cả giao diện lẫn phần tính ngay trong trình duyệt bằng stlite (Streamlit trên Pyodide), không có máy chủ:
nó tải mã của đúng commit đó từ jsDelivr, và giao diện gọi các hàm của API qua fibernet_api.local.
Đặt index.html lên bất kỳ nơi nào phát được tệp tĩnh là có địa chỉ công khai.

Danh sách tệp, thư viện và cấu hình lấy từ thư mục đang đứng, nên hãy chạy ở đúng commit đó, đã đẩy lên GitHub.
"""
from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STLITE = "https://cdn.jsdelivr.net/npm/@stlite/browser@1.16.0/build"
STREAMLIT_IN_STLITE = "1.69.0"  # bản streamlit mà stlite 1.16.0 kèm sẵn; đổi STLITE thì đổi cả số này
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


def name_of(requirement: str) -> str:
    """Tên gói của một dòng phụ thuộc, bỏ phần chọn thêm, phiên bản và điều kiện."""
    return re.split(r"[\[(<=>!~;@\s]", requirement.strip(), maxsplit=1)[0].lower()


def requirements() -> list[str]:
    wanted: list[str] = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    if f"streamlit=={STREAMLIT_IN_STLITE}" not in wanted:
        sys.exit(
            f"pyproject.toml không ghim streamlit=={STREAMLIT_IN_STLITE}, là bản mà stlite trong trang kèm sẵn. "
            "Đổi STLITE và STREAMLIT_IN_STLITE ở đầu tệp này sang bản stlite kèm đúng bản streamlit đang ghim."
        )
    return [
        name_of(line) if name_of(line) in FROM_PYODIDE else line for line in wanted if name_of(line) not in NOT_INSTALLED
    ]


def paths() -> list[str]:
    """Tệp .py của ba gói, các tệp kèm theo kê trong pyproject.toml, và tệp điểm; tính từ gốc kho."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    extras: dict[str, list[str]] = project["tool"]["setuptools"]["package-data"]
    sources = {
        path
        for package in PACKAGES
        for pattern in ["**/*.py", *extras.get(package, [])]
        for path in (ROOT / "src" / package).glob(pattern)
    }
    return [path.relative_to(ROOT).as_posix() for path in sorted(sources)] + [POINTS]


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
    # Trước Python 3.15, Windows dùng bảng mã cũ khi đầu ra không phải cửa sổ lệnh: in dấu là sập (như run_app.py).
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3 or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]):
        print(
            "Cách dùng: python scripts/make_online_page.py <mã commit> <tệp đích>, ví dụ tệp đích là index.html. "
            "Mã commit phải đủ 40 ký tự (git rev-parse HEAD), không nhận tên nhánh hay thẻ: "
            "jsDelivr giữ bản cũ của chúng trong bộ đệm.",
            file=sys.stderr,
        )
        return 2
    try:
        content = page(sys.argv[1])
    except (OSError, ValueError, KeyError) as error:  # thiếu tệp, TOML hỏng, hoặc thiếu mục cần đọc
        sys.exit(f"Không đọc được pyproject.toml hoặc .streamlit/config.toml của kho: {error!r}. Chạy `git status` xem tệp nào bị sửa.")
    target = Path(sys.argv[2])
    try:  # tự ghi tệp: dấu `>` của PowerShell đổi bảng mã của trang
        target.write_text(content + "\n", encoding="utf-8", newline="\n")
    except OSError as error:
        sys.exit(f"Không ghi được {target}: {error}. Kiểm tra đường dẫn và quyền ghi.")
    print(f"Đã ghi {target}. Trang sẽ tải mã của commit {sys.argv[1][:7]} từ jsDelivr.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
