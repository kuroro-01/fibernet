"""Bản chạy trong trình duyệt: lớp gọi tại chỗ phải trả lời y như API thật, và trang tĩnh phải kê đủ tệp."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from test_api import (
    BAD_BODIES,
    FAILURES_RULES,
    JSON_HEADERS,
    MST_RULES,
    NETWORK,
    A,
    B,
    C,
)
from test_experiments import load_script

from fibernet_api import service
from fibernet_api.local import Transport
from fibernet_api.main import app
from fibernet_ui import api

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "make_online_page.py"
COMMIT = "0123456789abcdef0123456789abcdef01234567"

server = TestClient(app)
local = httpx.Client(base_url="http://fibernet.invalid", transport=Transport())


def same(method: str, path: str, content: bytes | None = None) -> httpx.Response:
    """Gửi cùng một yêu cầu cho hai bên; mã trạng thái và thân JSON phải trùng nhau."""
    sent: dict[str, Any] = {} if content is None else {"content": content, "headers": JSON_HEADERS}
    here, there = local.request(method, path, **sent), server.request(method, path, **sent)
    assert (here.status_code, here.json()) == (there.status_code, there.json())
    return here


VALID: list[tuple[str, dict[str, Any]]] = [
    ("/mst", {}),
    ("/mst", {"algorithm": "prim", "start": 5, "terrain_factor": 1.3, "forbidden_edges": [[0, 1]]}),
    ("/mst", {"points": [A, B, C], "cost_matrix": [[0, 2, 9], [2, 0, 4], [9, 4, 0]]}),
    ("/plans", {}),
    ("/plans", {"extra_links": 1, "max_ports": 3, "center": 5}),
    ("/plans", {"points": [A, B]}),  # hai điểm: có phương án không dựng được, vẫn là 200
    ("/failures", NETWORK),
]
REFUSED: list[tuple[str, dict[str, Any]]] = [
    *(("/mst", body) for body, _, _ in MST_RULES),
    *(("/failures", body) for body, _, _ in FAILURES_RULES),
    ("/plans", {"terrain_factor": 0, "center": 34, "extra_links": 21, "max_ports": 1, "algorithm": "prim"}),
]


@pytest.mark.parametrize("path", ["/health", "/points"])
def test_fixed_answers_are_the_same(path: str) -> None:
    assert same("GET", path).status_code == 200


@pytest.mark.parametrize(("path", "body"), VALID, ids=lambda value: str(value)[:40])
def test_results_are_the_same(path: str, body: dict[str, Any]) -> None:
    assert same("POST", path, json.dumps(body).encode()).status_code == 200


@pytest.mark.parametrize(("path", "body"), REFUSED, ids=lambda value: str(value)[:40])
def test_refusals_are_the_same(path: str, body: dict[str, Any]) -> None:
    assert same("POST", path, json.dumps(body).encode()).status_code == 422


@pytest.mark.parametrize("path", ["/mst", "/plans", "/failures"])
@pytest.mark.parametrize("content", BAD_BODIES.values(), ids=BAD_BODIES.keys())
def test_unreadable_bodies_are_refused_the_same(path: str, content: bytes) -> None:
    assert same("POST", path, content).status_code == 422


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [("GET", "/khong-co", 404), ("POST", "/khong-co", 404), ("GET", "/mst", 405), ("POST", "/points", 405)],
)
def test_other_addresses_are_refused_the_same(method: str, path: str, status: int) -> None:
    assert same(method, path, b"{}" if method == "POST" else None).status_code == status


@pytest.mark.parametrize("bug", [ZeroDivisionError, ValueError])
def test_a_bug_is_raised_not_hidden(monkeypatch: pytest.MonkeyPatch, bug: type[Exception]) -> None:
    """Không có log máy chủ để xem lại, nên lỗi lập trình phải hiện ra: không thành câu trả lời 500,
    và trang cũng không được báo nhầm là mất kết nối (ValueError là lớp lỗi mà lõi hay ném nhất)."""

    def broken(request: Any) -> Any:
        raise bug("lỗi cố ý")

    monkeypatch.setattr(service, "solve_mst", broken)
    with pytest.raises(bug):
        local.post("/mst", json={})
    monkeypatch.setattr(api, "URL", api.IN_PROCESS)
    with pytest.raises(bug):
        api.find_mst({})


# --- Trang tĩnh của bản online ---


def online_page(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments], capture_output=True, text=True, encoding="utf-8", check=False
    )


def online_values(folder: Path) -> tuple[str, list[str], list[str]]:
    """Địa chỉ gốc, danh sách tệp và danh sách thư viện mà trang đưa cho stlite."""
    target = folder / "index.html"
    made = online_page(COMMIT, str(target))
    assert made.returncode == 0 and COMMIT[:7] in made.stdout, made.stderr
    page = target.read_bytes().decode("utf-8")
    assert "\r" not in page and "FiberNet – mạng cáp quang nối 34 tỉnh, thành" in page
    (source,) = re.findall(r'^const source = "(.*)";$', page, re.MULTILINE)
    (paths,) = re.findall(r"^const paths = (\[.*?\]);$", page, re.MULTILINE | re.DOTALL)
    (requirements,) = re.findall(r"^ *requirements: (\[.*\]),$", page, re.MULTILINE)
    assert 'path.replace(/^src\\//, "")' in page  # ba gói phải nằm ở gốc thì `import fibernet_ui` mới chạy
    # Trang bật chế độ gọi tại chỗ bằng đúng chữ mà giao diện chờ.
    assert json.dumps(f'os.environ["FIBERNET_API_URL"] = "{api.IN_PROCESS}"')[1:-1] in page
    return source, json.loads(paths), json.loads(requirements)


def test_online_page_lists_the_files_of_the_app_and_nothing_else(tmp_path: Path) -> None:
    stray = [ROOT / "src/fibernet_ui/app.py.orig", ROOT / "src/fibernet_ui/Thumbs.db"]
    try:
        for path in stray:  # tệp rác của trình soạn thảo không có trên GitHub, kê vào thì trang hỏng
            path.touch()
        source, paths, _ = online_values(tmp_path)
    finally:
        for path in stray:
            path.unlink(missing_ok=True)
    assert source == f"https://cdn.jsdelivr.net/gh/kuroro-01/fibernet@{COMMIT}/"
    in_packages = {
        path.relative_to(ROOT).as_posix()
        for package in ("fibernet", "fibernet_api", "fibernet_ui")
        for path in (ROOT / "src" / package).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and not path.name.startswith(".")
    }
    assert sorted(paths) == sorted(in_packages | {"data/processed/provinces_points.json"})
    assert "src/fibernet_ui/app.py" in paths and "src/fibernet_ui/provinces.geojson" in paths


def test_online_page_installs_what_pyproject_pins(tmp_path: Path) -> None:
    """Trang cài đúng các bản ghim trong pyproject.toml; riêng thư viện có phần biên dịch thì lấy bản của Pyodide."""
    wanted = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    _, _, installed = online_values(tmp_path)
    assert {"pydantic", "pandas"} <= set(installed)
    pinned = [line for line in installed if "==" in line]
    assert pinned and set(pinned) <= set(wanted)
    assert not [line for line in installed if line.startswith(("uvicorn", "streamlit=="))]
    assert len(installed) == len(wanted) - 2  # mọi thư viện còn lại đều có mặt


def test_requirement_names_ignore_extras_versions_and_markers() -> None:
    script = load_script("make_online_page")
    lines = ["uvicorn[standard]==0.58.0", "Streamlit ~= 1.69", "pandas>=3; python_version > '3.12'", "httpx @ https://x/y.whl"]
    assert [script.name_of(line) for line in lines] == ["uvicorn", "streamlit", "pandas", "httpx"]


def test_online_page_refuses_a_streamlit_that_stlite_does_not_carry(monkeypatch: pytest.MonkeyPatch) -> None:
    script = load_script("make_online_page")
    assert script.requirements()  # bản ghim hiện tại khớp với stlite
    monkeypatch.setattr(script, "STREAMLIT_IN_STLITE", "0.0.1")
    with pytest.raises(SystemExit, match="stlite"):
        script.requirements()


@pytest.mark.parametrize(
    "arguments", [(), (COMMIT,), ("main", "index.html"), ("v1.0", "index.html"), (COMMIT[:7], "index.html")]
)
def test_online_page_needs_a_full_commit_and_a_target(arguments: tuple[str, ...], tmp_path: Path) -> None:
    """Tên nhánh hay thẻ thì jsDelivr giữ bản cũ trong bộ đệm; chỉ mã commit đủ 40 ký tự mới cố định."""
    page = online_page(*arguments[:1], *(str(tmp_path / name) for name in arguments[1:]))
    assert page.returncode == 2 and not page.stdout and "40 ký tự" in page.stderr
    assert not list(tmp_path.iterdir())


def test_online_page_says_when_it_cannot_write(tmp_path: Path) -> None:
    page = online_page(COMMIT, str(tmp_path / "khong-co" / "index.html"))
    assert page.returncode == 1 and "Không ghi được" in page.stderr and "Traceback" not in page.stderr
