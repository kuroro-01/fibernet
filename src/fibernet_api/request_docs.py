"""Mô tả thân yêu cầu cho /docs và /openapi.json.

Phần này chỉ để người gọi API đọc. Dữ liệu được kiểm ở validation.py; tests/test_api.py gửi thử hai đầu của từng
khoảng ghi ở đây để hai nơi không lệch nhau.
"""
from __future__ import annotations

from typing import Any

from fibernet_api.validation import MAX_EXTRA_LINKS, MAX_POINTS, MIN_POINTS

Schema = dict[str, Any]


def _record(required: list[str], fields: dict[str, Schema]) -> Schema:
    """Đối tượng JSON chỉ nhận đúng các trường này."""
    return {"type": "object", "properties": fields, "required": required, "additionalProperties": False}


def _index(meaning: str) -> Schema:
    return {"type": "integer", "minimum": 0, "description": f"{meaning}: số thứ tự đếm từ 0, nhỏ hơn số điểm."}


_POINT = _record(["code", "name", "lat", "lon"], {
    "code": {"type": "string", "minLength": 1, "maxLength": 20, "description": "Mã, mỗi điểm một mã."},
    "name": {"type": "string", "minLength": 1, "maxLength": 80, "description": "Tên, mỗi điểm một tên."},
    "lat": {"type": "number", "minimum": -90, "maximum": 90, "description": "Vĩ độ."},
    "lon": {"type": "number", "minimum": -180, "maximum": 180, "description": "Kinh độ."},
})

_NETWORK: dict[str, Schema] = {
    "points": {
        "type": ["array", "null"], "minItems": MIN_POINTS, "maxItems": MAX_POINTS, "items": _POINT,
        "description": "Các điểm cần nối, không trùng tọa độ. Không gửi hoặc gửi null thì dùng 34 tỉnh, thành có sẵn.",
    },
    "terrain_factor": {
        "type": "number", "minimum": 1, "maximum": 10, "default": 1.0,
        "description": "Hệ số địa hình k: chiều dài mỗi tuyến là khoảng cách đường chim bay nhân với k.",
    },
    "cost_matrix": {
        "type": ["array", "null"], "items": {"type": "array", "items": {"type": "number", "minimum": 0}},
        "description": "Chi phí giữa từng cặp điểm: n dòng, n cột theo thứ tự các điểm, đối xứng, đường chéo bằng 0. "
                       "Có ma trận thì k không áp dụng.",
    },
    "forbidden_edges": {
        "type": "array", "default": [],
        "items": {"type": "array", "minItems": 2, "maxItems": 2, "items": _index("Một đầu của tuyến")},
        "description": "Các tuyến bị cấm, mỗi tuyến là một cặp [u, v]. Các tuyến còn lại phải nối được mọi điểm.",
    },
}

MST_BODY = _record([], _NETWORK | {
    "algorithm": {"type": "string", "enum": ["kruskal", "prim"], "default": "kruskal", "description": "Thuật toán."},
    "start": _index("Điểm xuất phát của Prim") | {"default": 0},
}) | {"examples": [{"terrain_factor": 1.0, "forbidden_edges": [[0, 3]], "algorithm": "kruskal", "start": 0}]}

PLANS_BODY = _record([], _NETWORK | {
    "center": _index("Trung tâm") | {
        "type": ["integer", "null"],
        "description": "Trung tâm: số thứ tự đếm từ 0, nhỏ hơn số điểm. "
                       "Không gửi hoặc gửi null thì là Hà Nội; khi có `points` thì là điểm đầu tiên.",
    },
    "extra_links": {
        "type": "integer", "minimum": 0, "maximum": MAX_EXTRA_LINKS, "default": 2,
        "description": "Số tuyến r được thêm vào cây khung.",
    },
    "max_ports": {
        "type": "integer", "minimum": 2, "maximum": MAX_POINTS - 1, "default": 2,
        "description": "Số cổng tối đa b của mỗi điểm.",
    },
}) | {"examples": [{"terrain_factor": 1.0, "forbidden_edges": [], "center": 0, "extra_links": 2, "max_ports": 2}]}

FAILURES_BODY = _record(["num_points", "edges", "center"], {
    "num_points": {
        "type": "integer", "minimum": MIN_POINTS, "maximum": MAX_POINTS, "description": "Số điểm của mạng.",
    },
    "edges": {
        "type": "array",
        "items": _record(["u", "v", "weight"], {
            "u": _index("Một đầu của tuyến"), "v": _index("Đầu còn lại"),
            "weight": {"type": "number", "description": "Chiều dài hoặc chi phí. Không ảnh hưởng tới kết quả."},
        }),
        "description": "Các tuyến của mạng, không trùng nhau và nối được mọi điểm.",
    },
    "center": _index("Trung tâm"),
}) | {"examples": [{
    "num_points": 3, "center": 0,
    "edges": [{"u": 0, "v": 1, "weight": 48.3}, {"u": 1, "v": 2, "weight": 60.5}],
}]}
