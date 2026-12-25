"""Trang FiberNet: nhập dữ liệu ở thanh bên, xem kết quả ở bốn mục."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import combinations
from typing import Any

import folium
import httpx
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from fibernet_ui import api, files, maps, wording

BUILTIN, OWN = "34 tỉnh, thành có sẵn", "Tệp CSV của tôi"
KRUSKAL, PRIM = "Kruskal", "Prim"
RULES = {
    KRUSKAL: "Kruskal xét các tuyến từ rẻ đến đắt. Tuyến nào nối hai phần còn rời nhau thì chọn, "
    "tuyến nào có hai đầu đã nối với nhau thì bỏ.",
    PRIM: "Prim bắt đầu từ một điểm. Mỗi lần, thuật toán xét tuyến rẻ nhất đi ra từ mạng đang có; "
    "tuyến nào dẫn tới điểm chưa có trong mạng thì chọn.",
}
MAX_POINTS = 200
MAP_HEIGHT = 600
SIDE_BY_SIDE = [2, 3]
# Bớt lề để cả bản đồ nằm trọn trong một màn hình; trên điện thoại thì bản đồ đứng trước bảng tuyến
# và thấp lại (chiều cao này phải khớp với chiều cao đặt bên trong khung bản đồ, ở maps.py).
STYLE = """<style>
  [data-testid="stMainBlockContainer"] { padding: 2rem 3rem 1rem; }
  @media (max-width: 640px) {
    [data-testid="stMainBlockContainer"] { padding: 3rem 1rem 1rem; }
    [data-testid="stMainBlockContainer"] h1 { font-size: 1.6rem; }
    .st-key-network [data-testid="stHorizontalBlock"] { flex-direction: column-reverse; }
  }
  @media (max-device-width: 640px) { iframe { height: 400px !important; } }
</style>"""


@dataclass
class Inputs:
    """Những gì người dùng chọn ở thanh bên."""

    body: dict[str, Any]
    algorithm: str
    start: int | None
    builtin: api.PointSet | None
    point_lines: list[int] = field(default_factory=list)
    matrix_lines: list[int] = field(default_factory=list)

    @property
    def noun(self) -> str:
        return "tỉnh, thành" if self.builtin else "điểm"


def kept(key: str, upper: int | None = None) -> dict[str, Any]:
    """Tham số của một ô phải giữ lựa chọn cả qua những lượt nó không được vẽ: API tắt, tệp lỗi, mục khác đang mở.

    Khi hai lượt chạy sát nhau mà lượt trước không có ô, trình duyệt vẽ lại ô ở giá trị mặc định trong lúc máy chủ
    vẫn tính bằng giá trị cũ. Gán lại chính giá trị đó buộc máy chủ gửi nó đi. Ô đã có ở lượt hoàn tất gần nhất thì
    không gửi, để không giật lùi khi người dùng bấm nhanh.

    `upper` là giới hạn trên của thanh trượt. Nó đổi thì Streamlit coi là ô mới và lấy lại một giá trị cũ hơn, có khi
    vượt quá giới hạn, nên cũng phải gán lại.
    """
    if key in st.session_state and st.session_state.get("drawn", {}).get(key, "vắng") != upper:
        value = st.session_state[key]
        st.session_state[key] = value if upper is None else min(value, upper)
    st.session_state["drawing"][key] = upper
    return {"key": key, "persist_state": "page"}


def read_sidebar() -> Inputs | None:
    """Trả về None khi người dùng chọn tệp riêng mà chưa tải tệp lên."""
    st.header("Dữ liệu và cách tính")
    own = st.radio("Nguồn điểm", [BUILTIN, OWN]) == OWN
    # Vẽ cả hai ô tải tệp trước mọi việc có thể hỏng: ô nào vắng mặt một lượt là mất tệp đã tải.
    points_file = None
    if own:
        points_file = st.file_uploader("Tệp điểm", type="csv")
        st.caption("Dòng đầu là `code,name,lat,lon`. Mỗi dòng sau là một điểm, ví dụ `HN,Hà Nội,21.03,105.85`.")
    with st.expander("Ma trận chi phí riêng"):
        matrix_file = st.file_uploader("Tệp ma trận (không bắt buộc)", type="csv")
        st.caption(
            "Mỗi điểm một dòng và một cột, theo đúng thứ tự các điểm, không có dòng tiêu đề. "
            "Có ma trận thì hệ số k không áp dụng."
        )
    if own and points_file is None:
        return None

    builtin: api.PointSet | None = None
    points: list[Any]
    point_lines: list[int] = []
    if points_file is None:
        builtin = api.get_points()
        points = builtin["points"]
    else:
        points, point_lines = files.read_points(points_file.getvalue())
    matrix = None
    matrix_lines: list[int] = []
    if matrix_file is not None:
        matrix, matrix_lines = files.read_matrix(matrix_file.getvalue())

    k = st.number_input(
        "Hệ số địa hình k",
        min_value=1.0,
        max_value=10.0,
        step=0.1,
        disabled=matrix is not None,
        help="Chiều dài mỗi tuyến là khoảng cách đường chim bay nhân với k.",
        **kept("k"),
    )
    if matrix is not None:
        st.caption("Đang dùng ma trận chi phí riêng, nên hệ số k không áp dụng.")

    names = [point["name"] for point in points]
    # Quá giới hạn thì API sẽ từ chối; dựng hàng triệu cặp ở đây chỉ làm treo trang.
    ends = list(combinations(range(len(points) if len(points) <= MAX_POINTS else 0), 2))
    pairs = dict(zip(wording.links(points, ends), ends))
    forbidden = st.multiselect(
        "Tuyến bị cấm",
        list(pairs),
        placeholder="Gõ tên hai đầu tuyến",
        select_all=False,
        **kept(f"forbidden-{hash(tuple(names))}"),  # đổi danh sách điểm thì tuyến cấm cũ không còn nghĩa
    )

    algorithm = st.radio("Thuật toán", [KRUSKAL, PRIM], horizontal=True, **kept("algorithm"))
    start = None
    if algorithm == PRIM and names:
        start = names.index(st.selectbox("Điểm xuất phát", names, **kept("start")))

    body = {
        "points": None if builtin else points,
        "terrain_factor": round(k, 2),  # ô nhập và trang chỉ hiện hai chữ số
        "cost_matrix": matrix,
        "forbidden_edges": [pairs[pair] for pair in forbidden],
        "algorithm": algorithm.lower(),
        "start": start or 0,
    }
    return Inputs(body, algorithm, start, builtin, point_lines, matrix_lines)


def show_map(inputs: Inputs, mst: api.Mst, layer: folium.FeatureGroup, legend: str) -> None:
    st_folium(
        maps.base_map(mst["points"], whole_country=inputs.builtin is not None),
        height=MAP_HEIGHT,
        use_container_width=True,
        returned_objects=[],
        feature_group_to_add=layer,
    )
    st.html(legend)


def show_network(inputs: Inputs, mst: api.Mst) -> None:
    points, edges, unit = mst["points"], mst["edges"], mst["unit"]
    amount, note = "Chi phí", "Chi phí mỗi tuyến lấy từ ma trận bạn tải lên; hệ số địa hình k không áp dụng."
    if unit == "km":
        k = wording.number(inputs.body["terrain_factor"])
        amount = "Chiều dài (km)"
        note = f"Chiều dài mỗi tuyến là khoảng cách đường chim bay nhân với hệ số địa hình k = {k}."

    total = f"chiều dài {wording.number(mst['total_weight'])} km" if unit == "km" else wording.cost(mst["total_weight"], unit)
    st.subheader(f"{len(edges)} tuyến cáp, tổng {total}, nối đủ {len(points)} {inputs.noun}")
    with st.container(key="network"):
        left, right = st.columns(SIDE_BY_SIDE)
    with right:
        show_map(inputs, mst, maps.network_layer(points, edges, unit), maps.NETWORK_LEGEND)
    with left:
        st.caption(note)
        table = pd.DataFrame(
            [(points[edge["u"]]["name"], points[edge["v"]]["name"], edge["weight"]) for edge in edges],
            columns=["Từ", "Đến", amount],
            index=range(1, len(edges) + 1),
        )
        st.dataframe(table.style.format({amount: wording.number}), height="content" if len(table) < 15 else MAP_HEIGHT - 60)


def show_steps(inputs: Inputs, mst: api.Mst) -> None:
    points, steps, unit = mst["points"], mst["steps"], mst["unit"]
    left, right = st.columns(SIDE_BY_SIDE)
    with left:
        position = 1
        if len(steps) > 1:
            position = st.slider(
                "Bước",
                1,
                len(steps),
                help="Bấm vào nút trượt rồi dùng phím mũi tên để đi từng bước một.",
                **kept("step", upper=len(steps)),
            )
        seen = steps[:position]
        sentence = wording.plain(wording.explain(points, seen, unit, inputs.start))
        st.markdown(f"**Bước {position}/{len(steps)}.** {sentence}")
        count, total = st.columns(2)
        count.metric("Số tuyến đã chọn", f"{seen[-1]['mst_edges_count']}/{len(mst['edges'])}")
        total.metric("Tổng đến bước này", wording.cost(seen[-1]["mst_weight"], unit))
        st.markdown(RULES[inputs.algorithm])
    with right:
        show_map(inputs, mst, maps.step_layer(points, seen, unit, inputs.start), maps.STEP_LEGEND)


def show_failures(inputs: Inputs, mst: api.Mst) -> None:
    points, edges, unit = mst["points"], mst["edges"], mst["unit"]
    names = [point["name"] for point in points]
    links = wording.links(points, [(edge["u"], edge["v"]) for edge in edges])
    left, right = st.columns(SIDE_BY_SIDE)
    with left:
        default = inputs.builtin["center"] if inputs.builtin else 0
        center = names.index(st.selectbox("Trung tâm", names, index=default, **kept("center")))
        answer = api.find_failures(len(points), edges, center)
        counts = [failure["lost_count"] for failure in answer["failures"]]
        worst = [i for i, count in enumerate(counts) if count == answer["worst_lost_count"]]
        cut = links.index(st.selectbox("Tuyến bị đứt", links, index=worst[0], **kept("cut")))
        lost = answer["failures"][cut]["lost"]

        st.subheader(f"{len(lost)}/{len(points)} {inputs.noun} mất kết nối với {wording.plain(names[center])}")
        st.markdown("Mất kết nối: " + wording.plain(", ".join(names[i] for i in lost)) + ".")
        others = f" (và {len(worst) - 1} tuyến khác cũng vậy)" if len(worst) > 1 else ""
        st.markdown(
            f"**Trường hợp xấu nhất trong {len(links)} tuyến:** đứt tuyến {wording.plain(links[worst[0]])}{others}, "
            f"mất {answer['worst_lost_count']}/{len(points)} {inputs.noun}."
        )
    with right:
        layer = maps.failure_layer(points, edges, unit, center, cut, lost)
        show_map(inputs, mst, layer, maps.FAILURE_LEGEND)


def show_data(inputs: Inputs, mst: api.Mst) -> None:
    if inputs.builtin:
        st.markdown(
            "Tọa độ dưới đây là **trụ sở cấp tỉnh** tại trung tâm hành chính của từng tỉnh, thành (từ 1/7/2025)."
        )
        st.caption(f"Nguồn: {inputs.builtin['source']}")
    else:
        st.markdown("Các điểm lấy từ tệp CSV bạn tải lên.")
    points = pd.DataFrame(mst["points"])[list(files.COLUMNS)]
    points.columns = pd.Index(["Mã", "Tên", "Vĩ độ", "Kinh độ"])
    points.index += 1
    st.dataframe(points.style.format(precision=4, decimal=","), height="content" if len(points) < 17 else MAP_HEIGHT)


SECTIONS = {
    "Mạng rẻ nhất": show_network,
    "Từng bước": show_steps,
    "Cắt cáp": show_failures,
    "Dữ liệu": show_data,
}


def show_problems(problems: Sequence[tuple[str, str]]) -> None:
    st.error(f"Chưa tính được: dữ liệu vào có {len(problems)} lỗi. Sửa các chỗ dưới đây, kết quả sẽ hiện lại.")
    # st.table hiểu Markdown, mà lời báo lỗi có thể chứa tên do người dùng nhập.
    safe = [(wording.plain(place), wording.plain(message)) for place, message in problems]
    st.table(pd.DataFrame(safe, columns=["Vị trí", "Lỗi"]), hide_index=True)


def show_unavailable() -> None:
    st.error(f"Không kết nối được với phần tính toán của FiberNet ở địa chỉ {api.URL}.")
    st.markdown("Mở một cửa sổ dòng lệnh ở thư mục dự án, chạy lệnh dưới đây rồi bấm **Thử lại**.")
    st.code(f"python -m uvicorn fibernet_api.main:app --port {httpx.URL(api.URL).port or 8000}", language="bash")
    st.button("Thử lại")


def main() -> None:
    st.set_page_config(page_title="FiberNet", layout="wide")
    st.html(STYLE)
    st.title("FiberNet: mạng cáp quang rẻ nhất")
    st.session_state["drawing"] = {}  # các ô vẽ trong lượt này, xem kept()
    if "section" in st.session_state:  # st.tabs không có persist_state; gán lại thì mục đang mở vẫn được nhớ
        st.session_state["section"] = st.session_state["section"]
    inputs: Inputs | None = None
    try:
        with st.sidebar:
            inputs = read_sidebar()
        if inputs is None:
            st.info("Hãy tải tệp CSV các điểm lên ở thanh bên trái để bắt đầu.")
        else:
            mst = api.find_mst(inputs.body)
            # Chỉ dựng mục đang mở: bản đồ nằm trong mục ẩn có kích thước bằng không nên canh khung sai.
            tabs = st.tabs(list(SECTIONS), key="section", on_change="rerun")
            for tab, show in zip(tabs, SECTIONS.values()):
                if tab.open:
                    with tab:
                        show(inputs, mst)
    except files.FileProblem as problem:
        show_problems(problem.problems)
    except api.Rejected as rejected:
        lines = (inputs.point_lines, inputs.matrix_lines) if inputs else ([], [])
        show_problems(
            [
                (files.locate(error["field"], *lines), files.translate(error["message"], *lines))
                for error in rejected.errors
            ]
        )
    except api.Unavailable:
        show_unavailable()
    st.session_state["drawn"] = st.session_state["drawing"]


if __name__ == "__main__":
    main()
