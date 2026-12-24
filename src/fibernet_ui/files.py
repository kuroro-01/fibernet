"""Đọc tệp CSV của người dùng và chỉ ra lỗi nằm ở dòng nào của tệp."""

from __future__ import annotations

import csv
import io
import math
import re
from typing import Any

COLUMNS = ("code", "name", "lat", "lon")
PLACES = {
    "points": "Tệp điểm",
    "cost_matrix": "Ma trận chi phí",
    "terrain_factor": "Hệ số địa hình k",
    "forbidden_edges": "Tuyến bị cấm",
    "start": "Điểm xuất phát",
}


class FileProblem(Exception):
    """Tệp hỏng tới mức chưa gửi được cho API; `problems` là các cặp (vị trí, lỗi)."""

    def __init__(self, *problems: tuple[str, str]) -> None:
        super().__init__(*problems)
        self.problems = list(problems)


def _read_rows(data: bytes, place: str) -> list[tuple[int, list[str]]]:
    """Các dòng có nội dung, kèm số dòng thật trong tệp (dòng trống vẫn được đếm)."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        advice = "Tệp không ở mã UTF-8 nên chữ có dấu bị hỏng. Trong Excel, hãy lưu lại với loại “CSV UTF-8”."
        raise FileProblem((place, advice)) from None

    rows: list[tuple[int, list[str]]] = []
    reader = csv.reader(io.StringIO(text, newline=""))
    line = 1
    try:
        for cells in reader:
            cells = [cell.strip() for cell in cells]
            if any(cells):
                rows.append((line, cells))
            line = reader.line_num + 1
    except csv.Error:
        raise FileProblem((f"{place}, dòng {line}", "Không đọc được. Hãy kiểm tra dấu ngoặc kép.")) from None

    if not rows:
        raise FileProblem((place, "Tệp không có dòng dữ liệu nào."))
    if any(";" in cell for cell in rows[0][1]):
        advice = "Các ô đang cách nhau bằng dấu chấm phẩy. Hãy đổi thành dấu phẩy, số thập phân viết bằng dấu chấm."
        raise FileProblem((place, advice))
    return rows


def _number(cell: str) -> float | str:
    """Số hữu hạn, hoặc nguyên văn ô để API báo lỗi này cùng lúc với các lỗi khác."""
    try:
        value = float(cell)
    except ValueError:
        return cell
    return value if math.isfinite(value) else cell


def read_points(data: bytes) -> tuple[list[Any], list[int]]:
    """Trả về các điểm (tọa độ có thể còn sai kiểu) và số dòng của từng điểm trong tệp."""
    place = PLACES["points"]
    (first, header), *body = _read_rows(data, place)
    columns = [cell.lower() for cell in header]
    missing = [column for column in COLUMNS if column not in columns]
    if missing:
        advice = f"Thiếu cột {', '.join(missing)}. Dòng này phải là tên các cột: {','.join(COLUMNS)}"
        raise FileProblem((f"{place}, dòng {first}", advice))
    repeated = [column for column in COLUMNS if columns.count(column) > 1]
    if repeated:
        raise FileProblem((f"{place}, dòng {first}", f"Tên cột bị lặp: {', '.join(repeated)}. Hãy bỏ cột thừa."))

    width = len(columns)
    advice = "Số thập phân viết bằng dấu chấm (21.03); tên có dấu phẩy đặt trong ngoặc kép."
    too_wide = [
        (f"{place}, dòng {line}", f"Có {len(cells)} ô, nhiều hơn {width} cột ở dòng đầu. {advice}")
        for line, cells in body
        if any(cells[width:])
    ]
    if too_wide:
        raise FileProblem(*too_wide)

    points: list[Any] = []
    for _, cells in body:
        row = dict(zip(columns, cells + [""] * width))
        points.append(
            {"code": row["code"], "name": row["name"], "lat": _number(row["lat"]), "lon": _number(row["lon"])}
        )
    return points, [line for line, _ in body]


def read_matrix(data: bytes) -> tuple[list[list[float | str]], list[int]]:
    """Trả về ma trận và số dòng của từng hàng trong tệp."""
    rows = _read_rows(data, PLACES["cost_matrix"])
    return [[_number(cell) for cell in cells] for _, cells in rows], [line for line, _ in rows]


def locate(field: str, point_lines: list[int], matrix_lines: list[int]) -> str:
    """Đổi tên trường của API, như `points[2].lat`, thành chỗ người dùng mở tệp ra là thấy."""
    name, *rest = re.findall(r"\w+", field)
    place = PLACES.get(name, "Dữ liệu vào")
    if name == "points" and rest:
        place += f", dòng {point_lines[int(rest[0])]}"
        if len(rest) > 1:
            place += f", cột {rest[1]}"
    elif name == "cost_matrix" and rest:
        place += f", dòng {matrix_lines[int(rest[0])]}"
        if len(rest) > 1:
            place += f", cột {int(rest[1]) + 1}"
    return place


def translate(message: str, point_lines: list[int], matrix_lines: list[int]) -> str:
    """Lời báo của API có lúc trỏ tới chỗ khác bằng chỉ số đếm từ 0; đổi sang dòng, cột của tệp."""
    # Tên điểm do người dùng đặt cũng có thể trông như points[99]: chỉ số không có thật thì để nguyên.
    message = re.sub(
        r"points\[(\d+)\]",
        lambda m: f"dòng {point_lines[int(m[1])]}" if int(m[1]) < len(point_lines) else m[0],
        message,
    )
    return re.sub(
        r"ô \[(\d+)\]\[(\d+)\]",
        lambda m: f"ô ở dòng {matrix_lines[int(m[1])]}, cột {int(m[2]) + 1}" if int(m[1]) < len(matrix_lines) else m[0],
        message,
    )
