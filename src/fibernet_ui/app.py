"""Trang FiberNet: nhập dữ liệu ở thanh bên, xem kết quả ở năm mục."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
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
MAX_EXTRA_LINKS = 20
MAX_ERRORS = 50  # API chỉ gửi về từng này lỗi
PLAN_NAMES = {
    "tree": "Rẻ nhất (cây khung)",
    "extra": "Thêm r tuyến",
    "redundant": "Dự phòng (2-liên thông cạnh)",
    "ports": "Giới hạn cổng",
}
MAP_HEIGHT = 600
SIDE_BY_SIDE = [2, 3]
# Bớt lề để cả bản đồ nằm trọn trong một màn hình; trên điện thoại thì bản đồ đứng trước bảng tuyến
# và thấp lại (chiều cao này phải khớp với chiều cao đặt bên trong khung bản đồ, ở maps.py).
STYLE = """<style>
  [data-testid="stMainBlockContainer"] { padding: 2rem 3rem 1rem; }
  [data-testid="stCaptionContainer"] { opacity: 0.85; }
  @media (max-width: 640px) {
    [data-testid="stMainBlockContainer"] { padding: 3rem 1rem 1rem; }
    [data-testid="stMainBlockContainer"] h1 { font-size: 1.6rem; }
    .st-key-network [data-testid="stHorizontalBlock"] { flex-direction: column-reverse; }
    [data-testid="stTable"] :is(th, td, th *, td *) { font-size: 11px; }
    [data-testid="stTable"] :is(th, td) { padding: 4px 3px; }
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
    # Tệp sai loại hoặc quá cỡ bị chặn ngay trong trình duyệt, lý do chỉ hiện khi rê chuột: phải nói trước.
    accepted = f"Tệp .csv, tối đa {st.get_option('server.maxUploadSize')} MB."
    # Vẽ cả hai ô tải tệp trước mọi việc có thể hỏng: ô nào vắng mặt một lượt là mất tệp đã tải.
    points_file = None
    if own:
        points_file = st.file_uploader("Tệp điểm", type="csv")
        st.caption(
            f"{accepted} Dòng đầu là `code,name,lat,lon`. Mỗi dòng sau là một điểm, ví dụ `HN,Hà Nội,21.03,105.85`."
        )
    with st.expander("Ma trận chi phí riêng"):
        matrix_file = st.file_uploader("Tệp ma trận (không bắt buộc)", type="csv")
        st.caption(
            f"{accepted} Mỗi điểm một dòng và một cột, theo đúng thứ tự các điểm, không có dòng tiêu đề. "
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
        "Hệ số địa hình k (1 đến 10)",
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
        "terrain_factor": float(Decimal(k).quantize(Decimal("0.01"), ROUND_HALF_UP)),  # làm tròn như ô nhập: 1,125 thành 1,13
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


def choose_center(inputs: Inputs, names: list[str]) -> int:
    """Ô dùng chung cho mục Phương án và mục Cắt cáp."""
    default = inputs.builtin["center"] if inputs.builtin else 0
    return names.index(st.selectbox("Trung tâm", names, index=default, **kept("center")))


def find_plans(inputs: Inputs, center: int) -> api.Plans:
    fields = ("points", "terrain_factor", "cost_matrix", "forbidden_edges")
    body = {name: inputs.body[name] for name in fields}
    body |= {"center": center, "extra_links": st.session_state["extra"], "max_ports": st.session_state["ports"]}
    with st.spinner("Đang tính bốn phương án…"):
        return api.find_plans(body)


def plan_name(plan: api.Plan, answer: api.Plans) -> str:
    """Tên trong bảng, với số tuyến thật sự được thêm và số cổng đang chọn."""
    if plan["id"] == "extra":
        return f"Thêm {len(plan['edges']) - len(answer['plans'][0]['edges'])} tuyến"
    if plan["id"] == "ports":
        return f"{PLAN_NAMES['ports']} (b = {answer['max_ports']})"
    return PLAN_NAMES[plan["id"]]


def comparison_table(answer: api.Plans) -> pd.DataFrame:
    n, unit, tree = len(answer["points"]), answer["unit"], answer["plans"][0]
    total = f"Tổng ({unit})"
    rows = []
    for plan in answer["plans"]:
        row = {"Phương án": plan_name(plan, answer)}
        if plan["problem"]:
            row |= dict.fromkeys(
                ("Số tuyến", total, "Thêm so với cây", "Mất kết nối nhiều nhất", "Tuyến là cầu", "Cổng nhiều nhất"), "–"
            )
        else:
            row |= {
                "Số tuyến": str(len(plan["edges"])),
                total: wording.number(plan["total_weight"]),
                "Thêm so với cây": wording.tree_change(plan["total_weight"], tree["total_weight"], unit),
                "Mất kết nối nhiều nhất": f"{plan['worst_lost_count']}/{n}",
                "Tuyến là cầu": str(plan["bridges"]),
                "Cổng nhiều nhất": str(plan["max_ports_used"]),
            }
        if any(other["problem"] for other in answer["plans"]):
            row["Ghi chú"] = wording.plain(plan["problem"] or "")
        rows.append(row)
    return pd.DataFrame(rows)


def only_in(edges: Sequence[api.Edge], others: Sequence[api.Edge]) -> list[tuple[int, int]]:
    """Các tuyến của `edges` không có trong `others`, không kể chiều."""
    known = {frozenset((edge["u"], edge["v"])) for edge in others}
    return [(edge["u"], edge["v"]) for edge in edges if frozenset((edge["u"], edge["v"])) not in known]


def explain_tree_ports(answer: api.Plans, noun: str) -> str:
    """Cây khung rẻ nhất vượt giới hạn cổng ở những điểm nào; nhiều quá thì chỉ kể năm điểm vượt xa nhất."""
    links = Counter(end for edge in answer["plans"][0]["edges"] for end in (edge["u"], edge["v"]))
    over = [(answer["points"][i]["name"], count) for i, count in links.most_common() if count > answer["max_ports"]]
    if not over:
        return "Cây khung rẻ nhất vốn đã nằm trong giới hạn này."
    names = ", ".join(f"{wording.plain(name)} ({count} tuyến)" for name, count in over[:5])
    more = f" và {len(over) - 5} {noun} khác" if len(over) > 5 else ""
    return f"Cây khung rẻ nhất có {len(over)} {noun} vượt giới hạn này: {names}{more}."


def explain_plan(plan: api.Plan, answer: api.Plans, noun: str) -> str:
    """Một, hai câu lời thường về một phương án dựng được."""
    points, tree = answer["points"], answer["plans"][0]
    n, center = len(points), wording.plain(points[answer["center"]]["name"])
    nowhere = f"không {noun.split(',')[0]} nào"
    worst = f"{plan['worst_lost_count']}/{n} {noun}"

    if plan["id"] == "tree":
        edge = plan["edges"][plan["worst_edge"] or 0]
        name = wording.plain(wording.link(points, edge["u"], edge["v"]))
        return (
            f"Rẻ nhất có thể, nhưng cả {plan['bridges']} tuyến đều là cầu: đứt tuyến nào cũng có điểm mất kết nối. "
            f"Xấu nhất là đứt tuyến {name}, {worst} mất kết nối với {center}."
        )
    if plan["id"] == "extra":
        r, added = answer["extra_links"], only_in(plan["edges"], tree["edges"])
        if r == 0:
            return "Chưa cho thêm tuyến nào (r = 0), nên phương án này giống cây khung."
        sentences = ["Giữ nguyên cây khung, không thêm tuyến nào."]
        if added:
            names = wording.plain(", ".join(wording.links(points, added)))
            sentences = [f"Giữ nguyên cây khung và thêm {len(added)} tuyến: {names}."]
        if plan["worst_lost_count"] == 0:
            sentences.append(f"Đứt một tuyến bất kỳ thì {nowhere} mất kết nối với {center}.")
        else:
            sentences.append(f"Đứt một tuyến thì nhiều nhất còn {worst} mất kết nối với {center}.")
            if plan["worst_lost_count"] == answer["worst_lost_floor"]:
                sentences.append(f"Thêm {r} tuyến vào cây khung thì không thể thấp hơn mức này.")
        if len(added) < r:
            if plan["worst_lost_count"] == 0:
                reason = "không còn gì để giảm"
            elif plan["worst_lost_count"] == answer["worst_lost_floor"]:
                reason = "chừng đó đã đạt mức nêu trên"
            else:
                reason = "cách tính này không tìm được cách giảm thêm, nhưng chưa chắc là không có cách"
            sentences.append(f"Chỉ thêm {len(added)} trong {r} tuyến được phép, vì {reason}.")
        return " ".join(sentences)
    if plan["id"] == "redundant":
        ports = [0] * n
        for edge in plan["edges"]:
            ports[edge["u"]] += 1
            ports[edge["v"]] += 1
        if set(ports) == {2}:
            why = (
                f"Đây là một vòng khép kín qua cả {n} {noun}: đứt một tuyến thì vẫn đi vòng theo chiều còn lại, "
                f"nên {nowhere} mất kết nối."
            )
        else:
            why = (
                "Hai đầu của mỗi tuyến vẫn còn một đường khác để tới nhau, "
                f"nên đứt một tuyến bất kỳ thì {nowhere} mất kết nối."
            )
        dropped = only_in(tree["edges"], plan["edges"])
        dropped_note = f" Có {len(dropped)} tuyến của cây khung bị bỏ." if dropped else ""
        return f"{why}{dropped_note} Mạng này không chắc là mạng dự phòng rẻ nhất."
    return (
        f"Phương án này cho mỗi {noun.split(',')[0]} dùng không quá {answer['max_ports']} cổng. "
        "Mạng vẫn là một cây nên đứt tuyến nào cũng có nơi mất kết nối: giới hạn cổng không phải là dự phòng."
    )


def show_plans(inputs: Inputs, mst: api.Mst) -> None:
    points, unit = mst["points"], mst["unit"]
    names = [point["name"] for point in points]
    first, second, third = st.columns(3)
    with first:
        st.slider("Số tuyến thêm r", 0, MAX_EXTRA_LINKS, **kept("extra"))
    with second:
        st.number_input(f"Số cổng tối đa mỗi điểm b (2 đến {MAX_POINTS - 1})", 2, MAX_POINTS - 1, **kept("ports"))
    with third:
        center = choose_center(inputs, names)
    answer = find_plans(inputs, center)
    st.table(comparison_table(answer), hide_index=True)

    view = st.radio("Xem trên bản đồ", list(PLAN_NAMES), format_func=PLAN_NAMES.__getitem__, horizontal=True, **kept("view"))
    shown = next(plan for plan in answer["plans"] if plan["id"] == view)
    with st.container(key="network"):
        left, right = st.columns(SIDE_BY_SIDE)
    with right:
        tree = answer["plans"][0]["edges"]
        layer = maps.plan_layer(points, shown["edges"], tree if shown["edges"] else [], unit)
        show_map(inputs, mst, layer, maps.PLAN_LEGEND)
        st.caption(
            "Đường vẽ là đường thẳng nối hai điểm, có thể chạy ra ngoài lãnh thổ hoặc qua biển. "
            "Tuyến nào không kéo được thì thêm vào ô Tuyến bị cấm ở thanh bên rồi xem lại."
        )
    with left:
        for plan in answer["plans"]:
            text = wording.plain(plan["problem"]) if plan["problem"] else explain_plan(plan, answer, inputs.noun)
            if plan["id"] == "ports":
                text = f"{explain_tree_ports(answer, inputs.noun)} {text}"
            st.markdown(f"**{plan_name(plan, answer)}.** {text}")


def show_failures(inputs: Inputs, mst: api.Mst) -> None:
    points, unit = mst["points"], mst["unit"]
    names = [point["name"] for point in points]
    left, right = st.columns(SIDE_BY_SIDE)
    with left:
        which = st.selectbox("Phương án bị cắt", list(PLAN_NAMES), format_func=PLAN_NAMES.__getitem__, **kept("cut_plan"))
        center = choose_center(inputs, names)
        edges = mst["edges"]  # cây khung: đúng mạng đang hiện ở mục đầu, không cần tính bốn phương án
        if which != "tree":
            plans = find_plans(inputs, center)
            plan = next(plan for plan in plans["plans"] if plan["id"] == which)
            if plan["problem"]:
                st.warning(wording.plain(plan["problem"]))
                return
            edges = plan["edges"]
            st.caption(f"Đang cắt: {plan_name(plan, plans)}. Số r và b chọn ở mục Phương án.")
        links = wording.links(points, [(edge["u"], edge["v"]) for edge in edges])
        answer = api.find_failures(len(points), edges, center)
        counts = [failure["lost_count"] for failure in answer["failures"]]
        worst = [i for i, count in enumerate(counts) if count == answer["worst_lost_count"]]
        cut = links.index(st.selectbox("Tuyến bị đứt", links, index=worst[0], **kept("cut")))
        lost = answer["failures"][cut]["lost"]

        st.subheader(f"{len(lost)}/{len(points)} {inputs.noun} mất kết nối với {wording.plain(names[center])}")
        st.markdown("Mất kết nối: " + (wording.plain(", ".join(names[i] for i in lost)) or "không có") + ".")
        others = f" (và {len(worst) - 1} tuyến khác cũng vậy)" if len(worst) > 1 else ""
        if answer["worst_lost_count"]:
            st.markdown(
                f"**Trường hợp xấu nhất trong {len(links)} tuyến:** đứt tuyến "
                f"{wording.plain(links[worst[0]])}{others}, mất {answer['worst_lost_count']}/{len(points)} {inputs.noun}."
            )
        else:
            st.markdown(f"**Đứt bất kỳ tuyến nào trong {len(links)} tuyến** cũng không làm mất kết nối.")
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
    "Phương án": show_plans,
    "Cắt cáp": show_failures,
    "Dữ liệu": show_data,
}


def show_problems(problems: Sequence[tuple[str, str]]) -> None:
    problems = problems[:MAX_ERRORS]
    count = f"ít nhất {MAX_ERRORS}" if len(problems) == MAX_ERRORS else str(len(problems))
    st.error(f"Chưa tính được: dữ liệu vào có {count} lỗi. Sửa các chỗ dưới đây, kết quả sẽ hiện lại.")
    if any(place.startswith(files.PLACES["cost_matrix"]) for place, _ in problems):
        st.markdown("Không dùng ma trận này nữa thì mở **Ma trận chi phí riêng** ở thanh bên rồi bấm × cạnh tên tệp.")
    # st.table hiểu Markdown, mà lời báo lỗi có thể chứa tên do người dùng nhập.
    safe = [(wording.plain(place), wording.plain(message)) for place, message in problems]
    st.table(pd.DataFrame(safe, columns=["Vị trí", "Lỗi"]), hide_index=True)


def show_unavailable() -> None:
    st.error(f"Không kết nối được với phần tính toán của FiberNet ở địa chỉ {api.URL}.")
    st.markdown("Mở một cửa sổ dòng lệnh ở thư mục dự án, chạy lệnh dưới đây rồi bấm **Thử lại**.")
    try:
        port = httpx.URL(api.URL).port or 8000
    except httpx.InvalidURL:  # FIBERNET_API_URL viết sai
        port = 8000
    st.code(f"python -m uvicorn fibernet_api.main:app --port {port}", language="bash")
    st.markdown("Nếu chạy bằng Docker thì gõ `docker compose up` ở thư mục dự án.")
    st.button("Thử lại")


def main() -> None:
    st.set_page_config(page_title="FiberNet", layout="wide")
    st.html(STYLE)
    st.title("FiberNet: thiết kế mạng cáp quang")
    st.session_state["drawing"] = {}  # các ô vẽ trong lượt này, xem kept()
    # Mặc định đặt ở đây, không ở ô: mục Cắt cáp cần r và b cả khi mục Phương án chưa từng mở.
    for key, value in (("extra", 2), ("ports", 2), ("view", "extra")):
        st.session_state.setdefault(key, value)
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
    except api.TooSlow:
        st.error("Phần tính toán vẫn đang chạy nhưng quá 3 phút chưa xong. Hãy thử với ít điểm hơn.")
    except api.Unavailable:
        show_unavailable()
    st.session_state["drawn"] = st.session_state["drawing"]
    # Streamlit khai báo trang là tiếng Anh nên trình đọc màn hình đọc sai giọng.
    # Thẻ này chiếm một hàng trống, nên để cuối.
    st.html("<script>document.documentElement.lang = 'vi'</script>", unsafe_allow_javascript=True)


if __name__ == "__main__":
    main()
