"""Kiểm tra dữ liệu vào theo hợp đồng, gom mọi lỗi trong một lần.

Viết tay thay vì khai báo kiểu pydantic cho yêu cầu: khi một phần tử con sai, pydantic bỏ qua
các luật phụ thuộc cả danh sách (trùng mã, chỉ số so với n, cỡ ma trận), còn hợp đồng đòi báo đủ.
"""
from __future__ import annotations

import math
import sys
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Literal, cast

from fibernet.dsu import DisjointSetUnion
from fibernet.geo import Province
from fibernet_api.schemas import FieldError

MIN_POINTS, MAX_POINTS = 2, 200
MAX_ERRORS = 50
MAX_EXTRA_LINKS = 20

Pair = tuple[int, int]


@dataclass(frozen=True)
class NetworkRequest:
    """Bốn trường dữ liệu mà POST /mst và POST /plans cùng nhận."""

    points: list[Province]
    terrain_factor: float
    cost_matrix: list[list[float]] | None
    forbidden: set[Pair]    # mỗi cặp có u < v


@dataclass(frozen=True)
class MstRequest(NetworkRequest):
    algorithm: Literal["kruskal", "prim"]
    start: int


@dataclass(frozen=True)
class PlansRequest(NetworkRequest):
    center: int
    extra_links: int
    max_ports: int


@dataclass(frozen=True)
class FailuresRequest:
    num_points: int
    edges: list[Pair]       # giữ thứ tự và chiều của yêu cầu
    center: int


class InputErrors(Exception):
    """Các lỗi dữ liệu vào đã gom được; main.py đổi thành HTTP 422.

    Mỗi hàm kiểm tra trả về giá trị hợp lệ, hoặc None sau khi đã ghi lỗi.
    """

    def __init__(self) -> None:
        super().__init__()
        self.items: list[FieldError] = []

    def add(self, field: str, message: str) -> None:
        if len(self.items) < MAX_ERRORS:
            # Tên trường lạ do người gọi đặt: có thể rỗng, rất dài hoặc không mã hóa được sang UTF-8.
            safe_field = field[:100].encode("utf-8", "replace").decode("utf-8") or "body"
            self.items.append(FieldError(field=safe_field, message=message))

    def mapping(self, value: Any, field: str, allowed: tuple[str, ...]) -> dict[str, Any] | None:
        if not isinstance(value, dict):
            # FastAPI đưa nguyên bytes khi yêu cầu không khai báo Content-Type là JSON.
            hint = " Cần gửi kèm Content-Type: application/json." if isinstance(value, bytes) else ""
            self.add(field, f"Phải là một đối tượng JSON.{hint}")
            return None
        for key in value:
            if key not in allowed:
                self.add(f"{field}.{key}" if field else key, f"Trường lạ. Chỉ nhận: {', '.join(allowed)}.")
        return value

    def sequence(
        self, value: Any, field: str, label: str, length: int | None = None, unit: str = ""
    ) -> list[Any] | None:
        """`unit` là tên một phần tử, để lời báo sai số lượng nói bằng từ người dùng thấy trong tệp."""
        if not isinstance(value, list):
            self.add(field, f"{label} bị thiếu hoặc không phải là danh sách.")
            return None
        if length is not None and len(value) != length:
            self.add(field, f"{label} phải có đúng {length} {unit}, nhận {len(value)}.")
        return value

    def text(self, value: Any, field: str, label: str, max_length: int) -> str | None:
        if not isinstance(value, str):
            self.add(field, f"{label} bị thiếu hoặc không phải là chuỗi ký tự.")
            return None
        # NFC: "Hà" dựng sẵn và "Hà" ghép từ dấu rời trông giống hệt nhau nên phải tính là trùng.
        text = unicodedata.normalize("NFC", value).strip()
        if not text:
            self.add(field, f"{label} không được để trống.")
        elif len(text) > max_length:
            self.add(field, f"{label} dài tối đa {max_length} ký tự, nhận {len(text)}.")
        elif any("\ud800" <= char <= "\udfff" for char in text):
            self.add(field, f"{label} chứa ký tự không hợp lệ.")
        else:
            return text
        return None

    def integer(self, value: Any, field: str, label: str, low: int, high: int | None) -> int | None:
        """`high` là None khi chưa biết số điểm: chỉ kiểm tra kiểu."""
        if isinstance(value, bool) or not isinstance(value, int):
            self.add(field, f"{label} bị thiếu hoặc không phải là số nguyên.")
        elif high is not None and not low <= value <= high:
            self.add(field, f"{label} phải nằm trong [{low}, {high}], nhận {_shown(value)}.")
        else:
            return value
        return None

    def number(
        self, value: Any, field: str, label: str, low: float = -math.inf, high: float = math.inf
    ) -> float | None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            self.add(field, f"{label} bị thiếu hoặc không phải là số.")
        elif not abs(value) <= sys.float_info.max:  # sai với NaN, Infinity và cả số nguyên quá lớn
            self.add(field, f"{label} phải là số hữu hạn.")
        elif not low <= value <= high:
            allowed = f"nằm trong [{low:g}, {high:g}]" if high < math.inf else f"lớn hơn hoặc bằng {low:g}"
            swapped = label == "Vĩ độ" and abs(value) <= 180
            hint = " Có thể đã đảo vĩ độ và kinh độ." if swapped else ""
            self.add(field, f"{label} phải {allowed}, nhận {_shown(value)}.{hint}")
        else:
            return float(value)
        return None


def _shown(value: float) -> str:
    text = str(value)
    return text if len(text) <= 30 else f"{text[:30]}…"


def _outside_main_cluster(n: int, pairs: Iterable[Pair]) -> list[int]:
    """Các điểm nằm ngoài cụm liên thông lớn nhất; rỗng khi mạng liên thông."""
    dsu = DisjointSetUnion(n)
    for u, v in pairs:
        dsu.union(u, v)
    main = max(range(n), key=dsu.component_size)
    return [i for i in range(n) if not dsu.connected(i, main)]


def _listed(names: list[str]) -> str:
    more = f" và {len(names) - 5} điểm khác" if len(names) > 5 else ""
    return ", ".join(names[:5]) + more


def _points(errors: InputErrors, raw: Any) -> tuple[list[Province], int | None]:
    """Trả về các điểm đọc được và số điểm; số điểm là None khi nằm ngoài giới hạn."""
    items = errors.sequence(raw, "points", "Danh sách điểm")
    if items is None:
        return [], None
    n = errors.integer(len(items), "points", "Số điểm", MIN_POINTS, MAX_POINTS)
    points: list[Province] = []
    first_seen: dict[tuple[str, object], int] = {}
    for i, item in enumerate(items):
        field = f"points[{i}]"
        point = errors.mapping(item, field, ("code", "name", "lat", "lon"))
        if point is None:
            continue
        code = errors.text(point.get("code"), f"{field}.code", "Mã điểm", 20)
        name = errors.text(point.get("name"), f"{field}.name", "Tên điểm", 80)
        lat = errors.number(point.get("lat"), f"{field}.lat", "Vĩ độ", -90, 90)
        lon = errors.number(point.get("lon"), f"{field}.lon", "Kinh độ", -180, 180)
        # Kinh độ 180 và -180 là một; ở hai cực thì mọi kinh độ là một.
        coords = None if lat is None or lon is None else (
            round(lat, 5), 0.0 if abs(round(lat, 5)) == 90 else round(lon, 5) % 360)
        for suffix, label, value in (
            (".code", "Mã điểm", code), (".name", "Tên điểm", name), ("", "Tọa độ", coords)
        ):
            if value is not None and (first := first_seen.setdefault((label, value), i)) != i:
                errors.add(field + suffix, f"{label} trùng với points[{first}].")
        if code is not None and name is not None and lat is not None and lon is not None:
            points.append(Province(code=code, name=name, lat=lat, lon=lon, method="người dùng nhập"))
    return points, n


def _cost_matrix(errors: InputErrors, raw: Any, n: int | None) -> list[list[float]]:
    matrix: list[list[float | None]] = []
    for i, raw_row in enumerate(errors.sequence(raw, "cost_matrix", "Ma trận chi phí", n, "dòng") or []):
        field = f"cost_matrix[{i}]"
        row = errors.sequence(raw_row, field, "Dòng này của ma trận", n, "ô") or []
        matrix.append([errors.number(cost, f"{field}[{j}]", "Chi phí", 0) for j, cost in enumerate(row)])
    for i, costs in enumerate(matrix):
        for j, cost in enumerate(costs):
            field = f"cost_matrix[{i}][{j}]"
            if i == j and cost:
                errors.add(field, f"Đường chéo của ma trận phải bằng 0, nhận {_shown(cost)}.")
            mirror = matrix[j][i] if i < j < len(matrix) and i < len(matrix[j]) else None
            if cost is not None and mirror is not None and cost != mirror:
                values = f"ở đây là {_shown(cost)}, ô [{j}][{i}] là {_shown(mirror)}"
                errors.add(field, f"Ma trận phải đối xứng: {values}.")
    return cast("list[list[float]]", matrix)  # còn None thì đã có lỗi và ma trận không được dùng


def _forbidden_edges(errors: InputErrors, raw: Any, last: int | None) -> set[Pair]:
    forbidden: set[Pair] = set()
    for i, pair in enumerate(errors.sequence(raw, "forbidden_edges", "Danh sách tuyến cấm") or []):
        field = f"forbidden_edges[{i}]"
        if not isinstance(pair, list) or len(pair) != 2:
            errors.add(field, "Mỗi tuyến cấm phải là một cặp chỉ số [u, v].")
            continue
        u, v = (errors.integer(end, field, "Chỉ số điểm", 0, last) for end in pair)
        if u is None or v is None:
            continue
        if u == v:
            errors.add(field, "Hai đầu của tuyến phải là hai điểm khác nhau.")
        forbidden.add((min(u, v), max(u, v)))
    return forbidden


NETWORK_FIELDS = ("points", "terrain_factor", "cost_matrix", "forbidden_edges")


def _network(
    errors: InputErrors, data: dict[str, Any], built_in: list[Province]
) -> tuple[list[Province], int | None, float | None, list[list[float]] | None]:
    """Điểm, số điểm, hệ số địa hình và ma trận chi phí của yêu cầu."""
    raw_points = data.get("points")
    points, n = (built_in, len(built_in)) if raw_points is None else _points(errors, raw_points)
    terrain_factor = errors.number(data.get("terrain_factor", 1.0), "terrain_factor", "Hệ số địa hình", 1, 10)
    raw_matrix = data.get("cost_matrix")
    cost_matrix = None if raw_matrix is None else _cost_matrix(errors, raw_matrix, n)
    return points, n, terrain_factor, cost_matrix


def _allowed_network(errors: InputErrors, data: dict[str, Any], points: list[Province], n: int | None) -> set[Pair]:
    """Các tuyến cấm; báo lỗi khi chúng làm mạng mất liên thông."""
    forbidden = _forbidden_edges(errors, data.get("forbidden_edges", []), None if n is None else n - 1)
    if forbidden and n == len(points):
        allowed = ((u, v) for u in range(n) for v in range(u + 1, n) if (u, v) not in forbidden)
        if isolated := _outside_main_cluster(n, allowed):
            names = _listed([points[i].name for i in isolated])
            advice = "Hãy bỏ bớt tuyến bị cấm của điểm vừa nêu."
            errors.add("forbidden_edges", f"Các tuyến cấm làm mạng mất liên thông. Điểm bị cô lập: {names}. {advice}")
    return forbidden


def parse_mst(body: Any, built_in: list[Province]) -> MstRequest:
    """Đọc yêu cầu của POST /mst, ném InputErrors chứa mọi lỗi tìm được."""
    errors = InputErrors()
    data = errors.mapping(body, "", (*NETWORK_FIELDS, "algorithm", "start"))
    if data is None:
        raise errors

    points, n, terrain_factor, cost_matrix = _network(errors, data, built_in)
    last = None if n is None else n - 1  # n là None thì bỏ qua các luật cần n, tránh báo lỗi dây chuyền
    algorithm = data.get("algorithm", "kruskal")
    if algorithm not in ("kruskal", "prim"):
        errors.add("algorithm", 'Thuật toán phải là "kruskal" hoặc "prim".')
    start = errors.integer(data.get("start", 0), "start", "Đỉnh xuất phát", 0, last)
    forbidden = _allowed_network(errors, data, points, n)

    if errors.items or terrain_factor is None or start is None:
        raise errors
    return MstRequest(points, terrain_factor, cost_matrix, forbidden, algorithm, start)


def parse_plans(body: Any, built_in: list[Province], built_in_center: int) -> PlansRequest:
    """Đọc yêu cầu của POST /plans, ném InputErrors chứa mọi lỗi tìm được."""
    errors = InputErrors()
    data = errors.mapping(body, "", (*NETWORK_FIELDS, "center", "extra_links", "max_ports"))
    if data is None:
        raise errors

    points, n, terrain_factor, cost_matrix = _network(errors, data, built_in)
    raw_center = data.get("center")
    if raw_center is None:
        raw_center = built_in_center if data.get("points") is None else 0
    center = errors.integer(raw_center, "center", "Trung tâm", 0, None if n is None else n - 1)
    extra_links = errors.integer(
        data.get("extra_links", 2), "extra_links", "Số tuyến thêm r", 0, MAX_EXTRA_LINKS
    )
    max_ports = errors.integer(
        data.get("max_ports", 2), "max_ports", "Số cổng tối đa mỗi điểm b", 2, MAX_POINTS - 1
    )
    forbidden = _allowed_network(errors, data, points, n)

    if errors.items or terrain_factor is None or center is None or extra_links is None or max_ports is None:
        raise errors
    return PlansRequest(points, terrain_factor, cost_matrix, forbidden, center, extra_links, max_ports)


def parse_failures(body: Any) -> FailuresRequest:
    """Đọc yêu cầu của POST /failures, ném InputErrors chứa mọi lỗi tìm được."""
    errors = InputErrors()
    data = errors.mapping(body, "", ("num_points", "edges", "center"))
    if data is None:
        raise errors

    n = errors.integer(data.get("num_points"), "num_points", "Số điểm", MIN_POINTS, MAX_POINTS)
    last = None if n is None else n - 1
    center = errors.integer(data.get("center"), "center", "Trung tâm", 0, last)

    pairs: list[Pair] = []
    first_seen: dict[Pair, int] = {}
    raw_edges = errors.sequence(data.get("edges"), "edges", "Danh sách tuyến")
    for i, item in enumerate(raw_edges or []):
        field = f"edges[{i}]"
        edge = errors.mapping(item, field, ("u", "v", "weight"))
        if edge is None:
            continue
        u = errors.integer(edge.get("u"), f"{field}.u", "Chỉ số điểm", 0, last)
        v = errors.integer(edge.get("v"), f"{field}.v", "Chỉ số điểm", 0, last)
        errors.number(edge.get("weight"), f"{field}.weight", "Trọng số")
        if u is None or v is None:
            continue
        pairs.append((u, v))
        if u == v:
            errors.add(field, "Hai đầu của tuyến phải là hai điểm khác nhau.")
        elif (first := first_seen.setdefault((min(u, v), max(u, v)), i)) != i:
            errors.add(field, f"Tuyến trùng với edges[{first}].")

    # Có tuyến đọc không được thì kết luận về liên thông không đáng tin, nên không báo.
    complete = raw_edges is not None and len(pairs) == len(raw_edges)
    if n is not None and complete and (isolated := _outside_main_cluster(n, pairs)):
        names = _listed([str(i) for i in isolated])
        errors.add("edges", f"Mạng không liên thông. Điểm bị tách rời: {names}.")

    if errors.items or n is None or center is None:
        raise errors
    return FailuresRequest(n, pairs, center)
