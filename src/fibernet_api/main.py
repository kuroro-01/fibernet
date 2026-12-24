"""Ứng dụng FastAPI của FiberNet. Chạy: `uvicorn fibernet_api.main:app`."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Any

from fastapi import Body, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from fibernet_api import schemas, service
from fibernet_api.validation import InputErrors, parse_failures, parse_mst, parse_plans

BAD_BODY = schemas.FieldError(field="body", message="Thân yêu cầu rỗng hoặc không phải JSON hợp lệ.")
HTTP_MESSAGES = {404: "API không có địa chỉ này.", 405: "Địa chỉ này không nhận phương thức vừa gọi."}

# Yêu cầu không khai báo bằng pydantic (xem validation.py), nên trang /docs cần ví dụ để biết gửi gì.
MST_EXAMPLE = {
    "points": None, "terrain_factor": 1.0, "cost_matrix": None,
    "forbidden_edges": [[0, 3]], "algorithm": "kruskal", "start": 0,
}
PLANS_EXAMPLE: dict[str, Any] = {
    "points": None, "terrain_factor": 1.0, "cost_matrix": None, "forbidden_edges": [],
    "center": None, "extra_links": 2, "max_ports": 2,
}
FAILURES_EXAMPLE = {
    "num_points": 3, "center": 0,
    "edges": [{"u": 0, "v": 1, "weight": 48.3}, {"u": 1, "v": 2, "weight": 60.5}],
}

app = FastAPI(title="FiberNet API", version="1.0.0", responses={422: {"model": schemas.ErrorResponse}})


def _error_response(
    status: int, errors: list[schemas.FieldError], headers: Mapping[str, str] | None = None
) -> JSONResponse:
    body = schemas.ErrorResponse(errors=errors).model_dump()
    return JSONResponse(body, status_code=status, headers=headers)


@app.exception_handler(InputErrors)
def on_input_errors(_: Request, exc: InputErrors) -> JSONResponse:
    return _error_response(422, exc.items)


@app.exception_handler(RequestValidationError)
def on_bad_body(_: Request, exc: RequestValidationError) -> JSONResponse:
    return _error_response(422, [BAD_BODY])


@app.exception_handler(HTTPException)
def on_http_error(_: Request, exc: HTTPException) -> JSONResponse:
    if exc.status_code == 400:  # FastAPI trả 400 khi thân sai bảng mã, lồng quá sâu hoặc có số quá dài
        return _error_response(422, [BAD_BODY])
    message = HTTP_MESSAGES.get(exc.status_code, "Yêu cầu không hợp lệ.")
    return _error_response(exc.status_code, [schemas.FieldError(field="url", message=message)], exc.headers)


@app.exception_handler(Exception)
def on_crash(_: Request, exc: Exception) -> JSONResponse:
    # Starlette vẫn ném tiếp ngoại lệ sau khi trả lời, nên log của uvicorn còn đủ dấu vết.
    return _error_response(500, [schemas.FieldError(field="server", message="Lỗi bên trong máy chủ API.")])


@app.get("/health")
def health() -> schemas.Health:
    return schemas.Health(status="ok")


@app.get("/points")
def points() -> schemas.PointsResponse:
    """34 tỉnh, thành có sẵn."""
    return service.built_in_points()


@app.post("/mst")
def mst(body: Annotated[Any, Body(examples=[MST_EXAMPLE])]) -> schemas.MstResponse:
    """Cây khung nhỏ nhất bằng Kruskal hoặc Prim, kèm log từng bước."""
    return service.solve_mst(parse_mst(body, service.PROVINCES))


@app.post("/plans")
def plans(body: Annotated[Any, Body(examples=[PLANS_EXAMPLE])]) -> schemas.PlansResponse:
    """Bốn phương án: cây khung, thêm r tuyến, mạng dự phòng, giới hạn cổng."""
    return service.solve_plans(parse_plans(body, service.PROVINCES, service.CENTER))


@app.post("/failures")
def failures(body: Annotated[Any, Body(examples=[FAILURES_EXAMPLE])]) -> schemas.FailuresResponse:
    """Các điểm mất đường tới trung tâm khi đứt từng tuyến."""
    return service.simulate_failures(parse_failures(body))
