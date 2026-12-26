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

from fibernet_api import service
from fibernet_api.local import Transport
from fibernet_api.main import app
from test_api import BAD_BODIES, FAILURES_RULES, JSON_HEADERS, MST_RULES, NETWORK, A, B, C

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


def test_a_bug_is_raised_not_hidden(monkeypatch: pytest.MonkeyPatch) -> None:
    """Không có log máy chủ để xem lại, nên lỗi lập trình phải hiện ra chứ không thành một câu trả lời 500."""
    monkeypatch.setattr(service, "solve_mst", lambda request: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        local.post("/mst", json={})


# --- Trang tĩnh của bản online ---


def online_page(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments], capture_output=True, text=True, encoding="utf-8", check=False
    )


def online_values() -> tuple[str, list[str], list[str]]:
    """Địa chỉ gốc, danh sách tệp và danh sách thư viện mà trang đưa cho stlite."""
    page = online_page(COMMIT)
    assert page.returncode == 0, page.stderr
    (source,) = re.findall(r'^const source = "(.*)";$', page.stdout, re.MULTILINE)
    (paths,) = re.findall(r"^const paths = (\[.*?\]);$", page.stdout, re.MULTILINE | re.DOTALL)
    (requirements,) = re.findall(r"^ *requirements: (\[.*\]),$", page.stdout, re.MULTILINE)
    assert 'path.replace(/^src\\//, "")' in page.stdout  # ba gói phải nằm ở gốc thì `import fibernet_ui` mới chạy
    return source, json.loads(paths), json.loads(requirements)


def test_online_page_lists_every_file_of_the_app() -> None:
    source, paths, _ = online_values()
    assert source == f"https://cdn.jsdelivr.net/gh/kuroro-01/fibernet@{COMMIT}/"
    in_packages = {
        path.relative_to(ROOT).as_posix()
        for package in ("fibernet", "fibernet_api", "fibernet_ui")
        for path in (ROOT / "src" / package).iterdir()
        if path.is_file() and not path.name.startswith(".")
    }
    assert sorted(paths) == sorted(in_packages | {"data/processed/provinces_points.json"})
    assert "src/fibernet_ui/app.py" in paths and "src/fibernet_api/local.py" in paths


def test_online_page_installs_what_pyproject_pins() -> None:
    """Trang cài đúng các bản ghim trong pyproject.toml; riêng thư viện có phần biên dịch thì lấy bản của Pyodide."""
    wanted = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["dependencies"]
    _, _, installed = online_values()
    assert {"pydantic", "pandas"} <= set(installed)
    pinned = [line for line in installed if "==" in line]
    assert pinned and set(pinned) <= set(wanted)
    by_name = {re.split(r"[=<>]", line)[0] for line in wanted}
    assert {re.split(r"[=<>]", line)[0] for line in installed} == by_name - {"uvicorn", "streamlit"}
    streamlit = next(line for line in wanted if line.startswith("streamlit=="))
    assert f"streamlit {streamlit.split('==')[1]}" in SCRIPT.read_text(encoding="utf-8")  # bản mà stlite kèm theo


@pytest.mark.parametrize("arguments", [(), ("main",), ("v1.0",), (COMMIT[:7],), (COMMIT, COMMIT)])
def test_online_page_needs_one_full_commit(arguments: tuple[str, ...]) -> None:
    """Tên nhánh hay thẻ thì jsDelivr giữ bản cũ trong bộ đệm; chỉ mã commit đủ 40 ký tự mới cố định."""
    page = online_page(*arguments)
    assert page.returncode == 2 and not page.stdout and "40 ký tự" in page.stderr
