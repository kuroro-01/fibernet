"""Kiểu dữ liệu API trả về. Yêu cầu được kiểm tra riêng trong validation.py."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class Health(BaseModel):
    status: Literal["ok"]


class Point(BaseModel):
    code: str
    name: str
    lat: float
    lon: float


class PointsResponse(BaseModel):
    source: str
    method: str
    center: int
    points: list[Point]


class Edge(BaseModel):
    u: int
    v: int
    weight: float


class Step(BaseModel):
    step: int
    action: str         # "accept" | "skip_cycle" | "skip_visited" | "stop_early", giữ nguyên từ lõi
    u: int
    v: int
    weight: float
    mst_edges_count: int
    mst_weight: float
    detail: str


class MstResponse(BaseModel):
    algorithm: Literal["kruskal", "prim"]
    unit: Literal["km", "chi phí"]
    points: list[Point]
    edges: list[Edge]
    total_weight: float
    comparisons: int
    skipped_edges: int
    steps: list[Step]


class Failure(BaseModel):
    u: int
    v: int
    lost_count: int
    lost: list[int]


class FailuresResponse(BaseModel):
    center: int
    worst_lost_count: int
    failures: list[Failure]


class FieldError(BaseModel):
    field: str
    message: str


class ErrorResponse(BaseModel):
    errors: list[FieldError]
