"""Gọi API FiberNet và đổi lỗi thành ngoại lệ mà trang hiểu được."""

from __future__ import annotations

import os
from typing import Any, TypedDict

import httpx

URL = os.environ.get("FIBERNET_API_URL", "http://127.0.0.1:8000")


class Point(TypedDict):
    code: str
    name: str
    lat: float
    lon: float


class PointSet(TypedDict):
    source: str
    method: str
    center: int
    points: list[Point]


class Edge(TypedDict):
    u: int
    v: int
    weight: float


class Step(Edge):
    step: int
    action: str
    mst_edges_count: int
    mst_weight: float
    detail: str


class Mst(TypedDict):
    algorithm: str
    unit: str
    points: list[Point]
    edges: list[Edge]
    total_weight: float
    comparisons: int
    skipped_edges: int
    steps: list[Step]


class Failure(TypedDict):
    u: int
    v: int
    lost_count: int
    lost: list[int]


class Failures(TypedDict):
    center: int
    worst_lost_count: int
    failures: list[Failure]


class Plan(TypedDict):
    id: str
    edges: list[Edge]
    total_weight: float
    worst_lost_count: int
    worst_edge: int | None
    bridges: int
    max_ports_used: int
    problem: str | None


class Plans(TypedDict):
    unit: str
    points: list[Point]
    center: int
    extra_links: int
    max_ports: int
    worst_lost_floor: int
    plans: list[Plan]


class FieldError(TypedDict):
    field: str
    message: str


class Unavailable(Exception):
    """Không nhận được câu trả lời dùng được từ API."""


class Rejected(Exception):
    """API từ chối dữ liệu vào; `errors` giữ đủ các lỗi nó trả về."""

    def __init__(self, errors: list[FieldError]) -> None:
        super().__init__(errors)
        self.errors = errors


def open_client() -> httpx.Client:
    """Hàm riêng để kiểm thử thay được bằng TestClient, không cần mạng.

    trust_env=False: API chạy tại chỗ, không được đi vòng qua proxy khai báo trên máy.
    """
    return httpx.Client(base_url=URL, timeout=30, trust_env=False)


def _call(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    try:
        with open_client() as client:
            response = client.request(method, path, json=body)
        answer = response.json()
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as error:
        raise Unavailable from error
    if response.status_code == 422:
        raise Rejected(answer["errors"])
    if response.status_code != 200:
        raise Unavailable
    return answer


def get_points() -> PointSet:
    points: PointSet = _call("GET", "/points")
    return points


def find_mst(body: dict[str, Any]) -> Mst:
    mst: Mst = _call("POST", "/mst", body)
    return mst


def find_plans(body: dict[str, Any]) -> Plans:
    plans: Plans = _call("POST", "/plans", body)
    return plans


def find_failures(num_points: int, edges: list[Edge], center: int) -> Failures:
    body = {"num_points": num_points, "edges": edges, "center": center}
    failures: Failures = _call("POST", "/failures", body)
    return failures
