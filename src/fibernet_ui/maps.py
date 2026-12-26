"""Dựng bản đồ: nền và nhãn tên đứng yên, tuyến cáp và điểm nằm ở một lớp thay được.

Nền là ranh giới tỉnh đi kèm mã nguồn chứ không phải ảnh nền trên mạng: CartoDB.PositronNoLabels
nay đòi khóa truy cập và in chữ "API KEY REQUIRED" đè lên bản đồ.

Trạng thái luôn khác nhau cả về hình (nét, cỡ, ký hiệu), vì ảnh có thể in đen trắng.
"""

from __future__ import annotations

from base64 import b64encode
from collections.abc import Sequence
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import quote

import folium
from folium.template import Template

from fibernet_ui.api import Edge, Point, Step
from fibernet_ui.wording import cost, joined, link

HERE = Path(__file__).parent
# Vừa đủ đất liền, Hoàng Sa và Trường Sa.
VIETNAM = ((7.3, 102.0), (23.5, 117.9))
ISLANDS = [
    ["Quần đảo Hoàng Sa (Việt Nam)", 16.5, 112.0],
    ["Quần đảo Trường Sa (Việt Nam)", 10.0, 114.0],
]

INK, BLUE, ORANGE, RED, GREY = "#191919", "#1c6dd0", "#d4500c", "#dc3c3d", "#767676"

USED: dict[str, Any] = {"color": BLUE, "weight": 3.5}
TAKEN: dict[str, Any] = {"color": ORANGE, "weight": 8}
CUT: dict[str, Any] = {"color": RED, "weight": 3.5, "dash_array": "6 6"}
CUT_OFF: dict[str, Any] = {"color": GREY, "weight": 1.5}
ADDED: dict[str, Any] = {"color": ORANGE, "weight": 5.5, "dash_array": "13 8"}
DROPPED: dict[str, Any] = {"color": GREY, "weight": 5, "dash_array": "1 10", "line_cap": "round"}

SOLID = f'<circle r="5" fill="{INK}" stroke="#fff" stroke-width="2"/>'
HOLLOW = f'<circle r="4.5" fill="#fff" stroke="{INK}" stroke-width="2"/>'
SQUARE = f'<path d="M-5-5H5V5H-5Z" fill="#fff" stroke="{RED}" stroke-width="2.5"/>'
STAR = (
    '<path d="M0-10 2.6-3.6 9.5-3.1 4.2 1.4 5.9 8.1 0 4.4-5.9 8.1-4.2 1.4-9.5-3.1-2.6-3.6Z" '
    f'fill="{INK}" stroke="#fff" stroke-width="1.5"/>'
)
CROSS = (
    '<path d="M-6-6 6 6M-6 6 6-6" stroke="#fff" stroke-width="7"/>'
    f'<path d="M-6-6 6 6M-6 6 6-6" stroke="{RED}" stroke-width="3.5"/>'
)


def _ring(color: str) -> str:
    """Vòng quanh một điểm, vẽ chồng lên ký hiệu của điểm đó."""
    return f'<circle r="8.5" stroke="{color}" stroke-width="2.5"/>'


def _bundled(name: str) -> str:
    """Nội dung một tệp đi kèm mã nguồn."""
    try:
        return (HERE / name).read_text(encoding="utf-8")
    except OSError as error:
        advice = f"Lấy lại tệp này từ fibernet.zip, hoặc chạy `git restore src/fibernet_ui/{name}` nếu tải bằng Git, rồi khởi động lại."
        raise RuntimeError(f"Không đọc được tệp {name} đi kèm mã nguồn. {advice}") from error


def _embedded(name: str, kind: str) -> list[tuple[str, str]]:
    """Tệp viết thẳng vào địa chỉ data:, để trình duyệt không phải tải từ Internet."""
    return [(name, f"data:text/{kind};base64,{b64encode(_bundled(name).encode()).decode()}")]


# Leaflet 1.9.4 bản gốc; nguồn, SHA-256 và giấy phép ở LICENSE-leaflet.txt.
LEAFLET_JS = _embedded("leaflet.js", "javascript")
LEAFLET_CSS = _embedded("leaflet.css", "css")


class Backdrop(folium.MacroElement):
    """Ranh giới tỉnh, tên hai quần đảo và tên các điểm; phần vẽ nằm ở backdrop.js."""

    _template = Template("""
        {% macro header(this, kwargs) %}
        <style>
          .leaflet-container { background: #fff; }
          @media (max-device-width: 640px) { .leaflet-container { height: 400px !important; } }
          .leaflet-container .leaflet-control-attribution { font-size: 11px; }
          .name { font: 600 12px/14px system-ui, sans-serif; color: #191919;
                  text-shadow: -1px -1px #fff, 1px -1px #fff, -1px 1px #fff, 1px 1px #fff, 0 0 3px #fff; }
          .name span { position: absolute; white-space: nowrap; }
          .sea span { transform: translate(-50%, -50%); width: 76px; white-space: normal;
                      text-align: center; font-style: italic; font-weight: 500; }
        </style>
        {% endmacro %}

        {% macro script(this, kwargs) %}
        ({{ this.draw }})({{ this._parent.get_name() }}, {{ this.provinces }},
                          {{ this.islands|tojson }}, {{ this.names|tojson|replace("{", "\\\\u007b") }});
        {% endmacro %}
    """)

    draw = _bundled("backdrop.js")
    provinces = _bundled("provinces.geojson")
    islands = ISLANDS

    def __init__(self, points: Sequence[Point]) -> None:
        super().__init__()
        self._name = "Backdrop"
        self.names = [[point["name"], point["lat"], point["lon"]] for point in points]


def base_map(points: Sequence[Point], whole_country: bool) -> folium.Map:
    """Nền và tên các điểm. Lăn chuột không thu phóng, để trang vẫn cuộn được."""
    view = folium.Map(tiles=None, zoom_control=False, scroll_wheel_zoom=False, zoom_snap=0.1)
    # Mặc định folium tải Leaflet, jQuery, Bootstrap, Font Awesome từ Internet. Trang chỉ cần Leaflet, đã có sẵn.
    view.default_js, view.default_css = LEAFLET_JS, LEAFLET_CSS
    if whole_country:
        view.fit_bounds(VIETNAM)
    else:
        lats, lons = [point["lat"] for point in points], [point["lon"] for point in points]
        corners = ((min(lats), min(lons)), (max(lats), max(lons)))
        view.fit_bounds(corners, padding=(70, 50), max_zoom=12)
    view.add_child(Backdrop(points))
    return view


def _tooltip(text: str) -> folium.Tooltip:
    """Tên do người dùng nhập; folium chèn thẳng vào mã trang nên phải vô hiệu các ký tự đặc biệt.

    Dấu { cũng vậy: folium đọc lại phần đã dựng như một mẫu Jinja, nên {{...}} trong tên sẽ chạy thành mã Python
    trên máy chủ (tên các nhãn ở Backdrop xử lý cùng cách).
    """
    safe = escape(text)
    for char in "\\`${":
        safe = safe.replace(char, f"&#{ord(char)};")
    return folium.Tooltip(safe)


def _svg(shape: str, width: int = 22) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="22" '
        f'viewBox="{-width / 2} -11 {width} 22" fill="none">{shape}</svg>'
    )


def _mark(layer: folium.FeatureGroup, place: tuple[float, float], shape: str, name: str = "") -> None:
    icon = folium.DivIcon(html=_svg(shape), icon_size=(22, 22), icon_anchor=(11, 11))
    above = 3000 if shape == CROSS else 0
    tooltip = _tooltip(name) if name else None
    folium.Marker(place, icon=icon, tooltip=tooltip, keyboard=False, z_index_offset=above).add_to(layer)


def _draw(
    layer: folium.FeatureGroup, points: Sequence[Point], edge: Edge, unit: str, style: dict[str, Any]
) -> None:
    ends = [(points[i]["lat"], points[i]["lon"]) for i in (edge["u"], edge["v"])]
    label = f"{link(points, edge['u'], edge['v'])}: {cost(edge['weight'], unit)}"
    folium.PolyLine(ends, tooltip=_tooltip(label), opacity=1, **style).add_to(layer)
    if style is CUT:
        (lat1, lon1), (lat2, lon2) = ends
        _mark(layer, ((lat1 + lat2) / 2, (lon1 + lon2) / 2), CROSS)


def _mark_points(layer: folium.FeatureGroup, points: Sequence[Point], shapes: dict[int, str]) -> None:
    for i, point in enumerate(points):
        _mark(layer, (point["lat"], point["lon"]), shapes.get(i, SOLID), point["name"])


def network_layer(points: Sequence[Point], edges: Sequence[Edge], unit: str) -> folium.FeatureGroup:
    layer = folium.FeatureGroup()
    for edge in edges:
        _draw(layer, points, edge, unit, USED)
    _mark_points(layer, points, {})
    return layer


def step_layer(
    points: Sequence[Point], steps: Sequence[Step], unit: str, start: int | None
) -> folium.FeatureGroup:
    """Mạng sau bước cuối của `steps`, với tuyến đang xét vẽ khác hẳn các tuyến đã chọn."""
    layer = folium.FeatureGroup()
    for step in steps[:-1]:
        if step["action"] == "accept":
            _draw(layer, points, step, unit, USED)
    now = steps[-1]
    shapes = dict.fromkeys(set(range(len(points))) - joined(steps, start), HOLLOW)
    if now["action"] != "stop_early":
        style = TAKEN if now["action"] == "accept" else CUT
        _draw(layer, points, now, unit, style)
        for end in (now["u"], now["v"]):  # hai điểm sát nhau thì hai chấm che hết đường nối
            shapes[end] = shapes.get(end, SOLID) + _ring(style["color"])
    _mark_points(layer, points, shapes)
    return layer


def plan_layer(
    points: Sequence[Point], edges: Sequence[Edge], tree: Sequence[Edge], unit: str
) -> folium.FeatureGroup:
    """Một phương án so với cây khung: tuyến giữ lại, tuyến không có trong cây, tuyến của cây bị bỏ."""
    layer = folium.FeatureGroup()
    in_tree = {frozenset((edge["u"], edge["v"])) for edge in tree}
    chosen = {frozenset((edge["u"], edge["v"])) for edge in edges}
    for edge in tree:
        if frozenset((edge["u"], edge["v"])) not in chosen:
            _draw(layer, points, edge, unit, DROPPED)
    for edge in edges:
        _draw(layer, points, edge, unit, USED if frozenset((edge["u"], edge["v"])) in in_tree else ADDED)
    _mark_points(layer, points, {})
    return layer


def failure_layer(
    points: Sequence[Point], edges: Sequence[Edge], unit: str, center: int, cut: int, lost: Sequence[int]
) -> folium.FeatureGroup:
    """Mạng khi tuyến thứ `cut` bị đứt; `lost` là các điểm không còn nối với trung tâm."""
    layer = folium.FeatureGroup()
    gone = set(lost)
    for i, edge in enumerate(edges):
        style = CUT if i == cut else CUT_OFF if edge["u"] in gone else USED
        _draw(layer, points, edge, unit, style)
    _mark_points(layer, points, {**dict.fromkeys(gone, SQUARE), center: STAR})
    return layer


def _line_sample(style: dict[str, Any], extra: str = "") -> str:
    dashes = f' stroke-dasharray="{style["dash_array"]}"' if "dash_array" in style else ""
    dashes += f' stroke-linecap="{style["line_cap"]}"' if "line_cap" in style else ""
    line = f'<path d="M-20 0H20" stroke="{style["color"]}" stroke-width="{style["weight"]}"{dashes}/>'
    return _svg(line + extra, 40)


def _legend(*items: tuple[str, str]) -> str:
    """Hàng chú giải: từng cặp (ký hiệu, ý nghĩa), dùng đúng nét vẽ trên bản đồ.

    Ký hiệu phải là ảnh nhúng vì st.html xóa thẻ svg viết thẳng.
    """
    cells = "".join(
        '<span style="display:inline-flex;align-items:center;gap:6px">'
        f'<img alt="" src="data:image/svg+xml,{quote(sample)}">{text}</span>'
        for sample, text in items
    )
    return f'<div style="display:flex;flex-wrap:wrap;gap:0 18px;font-size:14px">{cells}</div>'


NETWORK_LEGEND = _legend((_line_sample(USED), "Tuyến cáp trong mạng rẻ nhất"), (_svg(SOLID), "Điểm cần nối"))
PLAN_LEGEND = _legend(
    (_line_sample(USED), "Tuyến có trong cây khung"),
    (_line_sample(ADDED), "Tuyến không có trong cây khung"),
    (_line_sample(DROPPED), "Tuyến của cây khung bị bỏ"),
    (_svg(SOLID), "Điểm cần nối"),
)
STEP_LEGEND = _legend(
    (_line_sample(USED), "Tuyến đã chọn"),
    (_line_sample(TAKEN), "Đang xét: được chọn"),
    (_line_sample(CUT, CROSS), "Đang xét: bị bỏ"),
    (_svg(SOLID + _ring(ORANGE)), "Hai đầu tuyến đang xét"),
    (_svg(SOLID), "Đã vào mạng"),
    (_svg(HOLLOW), "Chưa vào mạng"),
)
FAILURE_LEGEND = _legend(
    (_line_sample(CUT, CROSS), "Tuyến bị đứt"),
    (_line_sample(USED), "Tuyến còn dùng"),
    (_line_sample(CUT_OFF), "Tuyến trong phần bị mất"),
    (_svg(STAR), "Trung tâm"),
    (_svg(SOLID), "Còn kết nối"),
    (_svg(SQUARE), "Mất kết nối"),
)
