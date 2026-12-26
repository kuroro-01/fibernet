"""Trả lời yêu cầu ngay trong tiến trình, không qua mạng.

Bản chạy trong trình duyệt không có máy chủ, nên trang gọi thẳng các hàm mà API gắn vào từng địa chỉ.
Lớp vận chuyển này trả về cùng mã trạng thái và cùng thân JSON với API thật, để trang không phải biết
mình đang chạy kiểu nào. tests/test_local.py so hai bên trên cùng một loạt yêu cầu.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
from pydantic import BaseModel

from fibernet_api import main, schemas
from fibernet_api.validation import InputErrors

ROUTES: dict[str, tuple[str, Callable[[Any], BaseModel]]] = {
    "/health": ("GET", lambda _: main.health()),
    "/points": ("GET", lambda _: main.points()),
    "/mst": ("POST", main.mst),
    "/plans": ("POST", main.plans),
    "/failures": ("POST", main.failures),
}


def _errors(status: int, errors: list[schemas.FieldError]) -> httpx.Response:
    return httpx.Response(status, json=schemas.ErrorResponse(errors=errors).model_dump())


def _not_served(status: int) -> httpx.Response:
    return _errors(status, [schemas.FieldError(field="url", message=main.HTTP_MESSAGES[status])])


class Transport(httpx.BaseTransport):
    """Lỗi lập trình trong phần tính không bị đổi thành mã 500 như ở máy chủ mà ném thẳng ra trang:
    ở đây không có log máy chủ nào giữ lại dấu vết."""

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        route = ROUTES.get(request.url.path)
        if route is None:
            return _not_served(404)
        method, handler = route
        if request.method != method:
            return _not_served(405)
        body = None
        if method == "POST":
            try:
                body = json.loads(request.content)
            except (ValueError, RecursionError):  # thân rỗng, JSON hỏng, sai bảng mã, số quá dài, lồng quá sâu
                return _errors(422, [main.BAD_BODY])
        try:
            return httpx.Response(200, json=handler(body).model_dump(mode="json"))
        except InputErrors as errors:
            return _errors(422, errors.items)
