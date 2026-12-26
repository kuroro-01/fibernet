"""Kiểm thử giao diện: chạy cả trang với API thật (qua TestClient, không cần mạng) và so với số API trả về."""

from __future__ import annotations

import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
import threading
import tomllib
from collections.abc import Callable, Iterable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

import fibernet_ui.app
from fibernet_api.main import app
from fibernet_ui import api, files, maps, wording

ROOT = Path(__file__).resolve().parents[1]
POINTS = "code,name,lat,lon\nHN,Hà Nội,21.03,105.85\nHP,Hải Phòng,20.86,106.68\nHUE,Huế,16.46,107.59\nDN,Đà Nẵng,16.05,108.21\n"


@pytest.fixture
def page(monkeypatch: pytest.MonkeyPatch) -> AppTest:
    monkeypatch.setattr(api, "open_client", lambda: TestClient(app))
    return ok(AppTest.from_file(fibernet_ui.app.__file__, default_timeout=60).run())


def ok(at: AppTest) -> AppTest:
    assert not at.exception, at.exception
    return at


def raw(path: str, body: dict[str, Any]) -> Any:
    """Câu trả lời nguyên gốc của API, để so với chữ và số trên trang."""
    return TestClient(app).post(path, json=body).json()


def widget(widgets: Iterable[Any], label: str) -> Any:
    return next(w for w in widgets if w.label == label)


def terrain_factor(at: AppTest) -> Any:
    return widget(at.number_input, "Hệ số địa hình k (1 đến 10)")


def open_section(at: AppTest, name: str) -> AppTest:
    at.session_state["section"] = name
    return ok(at.run())


def upload(at: AppTest, label: str, content: str | bytes | None) -> AppTest:
    """Tải tệp lên; None là gỡ tệp."""
    data = content.encode() if isinstance(content, str) else content
    return ok(widget(at.file_uploader, label).set_value(None if data is None else ("tep.csv", data, "text/csv")).run())


def with_own_points(at: AppTest, content: str | bytes) -> AppTest:
    ok(widget(at.radio, "Nguồn điểm").set_value("Tệp CSV của tôi").run())
    return upload(at, "Tệp điểm", content)


def map_args(at: AppTest) -> dict[str, Any]:
    (component,) = at.get("component_instance")
    args: dict[str, Any] = json.loads(component.proto.json_args)
    return args


def drawn(at: AppTest, shape: str) -> int:
    """Số lần một ký hiệu của maps.py xuất hiện trên bản đồ."""
    code: str = map_args(at)["feature_group"]
    return code.count(json.dumps(shape)[1:-1].replace("<", r"\u003c").replace(">", r"\u003e"))


def ringed(at: AppTest, color: str) -> list[list[float]]:
    """Tọa độ các điểm đang được khoanh vòng bằng một màu."""
    code: str = map_args(at)["feature_group"]
    marks = re.findall(r'L\.marker\(\s*(\[.*?\]).*?"html": (".*?(?<!\\)")', code, re.DOTALL)
    return [json.loads(place) for place, icon in marks if maps._ring(color) in json.loads(icon)]


def lines(at: AppTest, color: str) -> int:
    """Số tuyến vẽ bằng một màu."""
    code: str = map_args(at)["feature_group"]
    return code.count(f'"color": "{color}"')


def text(at: AppTest) -> str:
    return "\n".join(block.value for block in [*at.main.subheader, *at.main.markdown, *at.main.caption])


def problems(at: AppTest) -> list[tuple[str, str]]:
    """Bảng lỗi trên trang; đồng thời khẳng định không còn kết quả nào nằm cạnh nó."""
    assert len(at.error) == 1
    assert not at.subheader and not at.tabs and not at.dataframe and not at.get("component_instance")
    rows = at.table[0].value.itertuples(index=False)
    return [(re.sub(r"\\(.)", r"\1", place), re.sub(r"\\(.)", r"\1", message)) for place, message in rows]


def test_page_without_a_server_shows_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bản chạy trong trình duyệt gọi thẳng các hàm của API; mọi mục phải ra đúng chữ, bảng và số tuyến như qua HTTP."""

    def shown() -> list[tuple[str, list[Any], list[int]]]:
        at = ok(AppTest.from_file(fibernet_ui.app.__file__, default_timeout=60).run())
        sections = []
        for name in fibernet_ui.app.SECTIONS:
            open_section(at, name)
            tables = [frame.value.to_dict() for frame in (*at.dataframe, *at.table)]
            maps_drawn = [json.loads(m.proto.json_args)["feature_group"] for m in at.get("component_instance")]
            sections.append((text(at), tables, [code.count("L.polyline(") for code in maps_drawn]))
        return sections

    monkeypatch.setattr(api, "URL", api.IN_PROCESS)
    alone = shown()
    assert "33 tuyến cáp, tổng chiều dài 2718,86 km" in alone[0][0] and alone[0][2] == [33]
    monkeypatch.setattr(api, "open_client", lambda: TestClient(app))
    assert alone == shown()


# --- Mạng rẻ nhất ---


def test_network_shows_the_numbers_of_the_api(page: AppTest) -> None:
    mst = raw("/mst", {})
    assert page.subheader[0].value == "33 tuyến cáp, tổng chiều dài 2718,86 km, nối đủ 34 tỉnh, thành"
    assert f"{mst['total_weight']:.2f}" == "2718.86" and len(mst["edges"]) == 33

    names = [point["name"] for point in mst["points"]]
    table = page.dataframe[0].value
    assert list(table.itertuples(index=False, name=None)) == [
        (names[edge["u"]], names[edge["v"]], edge["weight"]) for edge in mst["edges"]
    ]
    assert map_args(page)["feature_group"].count("L.polyline(") == 33
    assert drawn(page, maps.SOLID) == 34


def test_page_is_declared_vietnamese(page: AppTest) -> None:
    (script,) = [html.proto for html in page.get("html") if "<script>" in html.proto.body]
    assert "documentElement.lang = 'vi'" in script.body and script.unsafe_allow_javascript


def test_map_has_its_own_labels_and_no_outside_tiles(page: AppTest) -> None:
    args = map_args(page)
    base = args["script"]
    for name in ("Quần đảo Hoàng Sa (Việt Nam)", "Quần đảo Trường Sa (Việt Nam)", "Cà Mau"):
        assert json.dumps(name)[1:-1] in base
    assert "tileLayer" not in base
    # Trình duyệt không phải tải gì từ Internet, nên mất mạng vẫn có bản đồ.
    assert len(args["js_links"]) == len(args["css_links"]) == 1
    assert all(link.startswith("data:text/") for link in args["js_links"] + args["css_links"])
    with pytest.raises(RuntimeError, match="khong-co.js .*git restore"):  # thiếu tệp thì chỉ cách lấy lại
        maps._bundled("khong-co.js")


def test_leaflet_is_the_published_build() -> None:
    notice = (maps.HERE / "LICENSE-leaflet.txt").read_text(encoding="utf-8")
    recorded = dict(re.findall(r"^([0-9a-f]{64})  (\S+)$", notice, re.MULTILINE))
    found = {hashlib.sha256(path.read_bytes()).hexdigest(): path.name for path in maps.HERE.glob("leaflet.*")}
    assert found == recorded and "BSD 2-Clause License" in notice


def test_every_bundled_file_is_listed_for_a_normal_install() -> None:
    """Không kê trong pyproject.toml thì chỉ bản cài -e mới có tệp, bản cài thường mất bản đồ."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    globs = project["tool"]["setuptools"]["package-data"]["fibernet_ui"]
    listed = {path.name for glob in globs for path in maps.HERE.glob(glob)}
    assert listed == {path.name for path in maps.HERE.glob("[!._]*.*") if path.suffix != ".py"}


def test_terrain_factor_changes_the_total(page: AppTest) -> None:
    k = terrain_factor(page)
    assert (k.min, k.max) == (1.0, 10.0)  # ngoài khoảng này API từ chối, nên ô nhập không cho gõ
    ok(k.set_value(1.4).run())
    total = raw("/mst", {"terrain_factor": 1.4})["total_weight"]
    assert f"tổng chiều dài {wording.number(total)} km" in page.subheader[0].value
    assert "k = 1,40" in text(page)


@pytest.mark.parametrize(("typed", "shown"), [(1.234, 1.23), (1.125, 1.13), (1.005, 1.0)])  # ô nhập làm tròn nửa lên
def test_terrain_factor_is_used_exactly_as_shown(page: AppTest, typed: float, shown: float) -> None:
    ok(terrain_factor(page).set_value(typed).run())
    total = raw("/mst", {"terrain_factor": shown})["total_weight"]
    assert wording.number(total) in page.subheader[0].value and f"k = {wording.number(shown)}" in text(page)


def test_map_puts_points_and_links_at_their_coordinates(page: AppTest) -> None:
    with_own_points(page, "\n".join(POINTS.splitlines()[:3]))
    args = map_args(page)
    marks = re.findall(r"L\.marker\(\s*(\[.*?\])", args["feature_group"])
    lines = re.findall(r"L\.polyline\(\s*(\[\[.*?\]\])", args["feature_group"])
    assert marks == ["[21.03, 105.85]", "[20.86, 106.68]"]
    assert lines == ["[[21.03, 105.85], [20.86, 106.68]]"]
    assert f'[{json.dumps("Hải Phòng")}, 20.86, 106.68]' in args["script"]


def test_forbidden_link_disappears_from_the_network(page: AppTest) -> None:
    picker = widget(page.multiselect, "Tuyến bị cấm")
    ok(picker.select("Quảng Ninh – Hải Phòng").run())
    pairs = page.dataframe[0].value[["Từ", "Đến"]].itertuples(index=False, name=None)
    assert ("Quảng Ninh", "Hải Phòng") not in list(pairs)
    total = raw("/mst", {"forbidden_edges": [[2, 3]]})["total_weight"]
    assert wording.number(total) in page.subheader[0].value


def test_forbidding_every_link_of_a_point_names_that_point(page: AppTest) -> None:
    picker = widget(page.multiselect, "Tuyến bị cấm")
    ok(picker.set_value([pair for pair in picker.options if "Cà Mau" in pair]).run())
    ((place, message),) = problems(page)
    assert place == "Tuyến bị cấm" and "Cà Mau" in message


# --- Từng bước ---


@pytest.mark.parametrize("algorithm", ["Kruskal", "Prim"])
def test_each_kind_of_step_is_explained_by_name(page: AppTest, algorithm: str) -> None:
    ok(widget(page.radio, "Thuật toán").set_value(algorithm).run())
    if algorithm == "Prim":
        ok(widget(page.selectbox, "Điểm xuất phát").set_value("Cà Mau").run())
    mst = raw("/mst", {"algorithm": algorithm.lower(), "start": 32 if algorithm == "Prim" else 0})
    names = [point["name"] for point in mst["points"]]
    open_section(page, "Từng bước")

    first_of_kind = {step["action"]: step for step in reversed(mst["steps"])}
    assert len(first_of_kind) == (3 if algorithm == "Kruskal" else 2)
    for action, step in first_of_kind.items():
        ok(page.slider[0].set_value(step["step"]).run())
        sentence = page.main.markdown[0].value
        assert sentence.startswith(f"**Bước {step['step']}/{len(mst['steps'])}.** ")
        if action != "stop_early":
            verb = "Chọn" if action == "accept" else "Bỏ"
            assert f"{verb} tuyến {names[step['u']]} – {names[step['v']]} (" in sentence
        assert step["detail"] not in sentence  # câu của lõi đánh số điểm, không dùng cho người đọc
        assert page.metric[0].value == f"{step['mst_edges_count']}/33"
        assert page.metric[1].value == f"{step['mst_weight']:.2f} km".replace(".", ",")
        rejected = action.startswith("skip")
        assert map_args(page)["feature_group"].count("L.polyline(") == step["mst_edges_count"] + rejected
        assert drawn(page, maps.CROSS) == lines(page, maps.RED) == rejected
        assert lines(page, maps.ORANGE) == (action == "accept")
        ends = [[mst["points"][i]["lat"], mst["points"][i]["lon"]] for i in sorted((step["u"], step["v"]))]
        assert ringed(page, maps.ORANGE) == (ends if action == "accept" else [])
        assert ringed(page, maps.RED) == (ends if rejected else [])


def test_slider_follows_a_change_in_the_number_of_steps(page: AppTest) -> None:
    open_section(page, "Từng bước")
    kruskal = page.slider[0].max
    ok(page.slider[0].set_value(kruskal).run())
    ok(widget(page.radio, "Thuật toán").set_value("Prim").run())
    assert page.slider[0].value == page.slider[0].max < kruskal

    # Streamlit còn nhớ riêng vị trí lúc rời mục; lấy nhầm số đó thì vượt quá số bước của Prim và trang sập.
    ok(widget(page.radio, "Thuật toán").set_value("Kruskal").run())
    ok(page.slider[0].set_value(kruskal).run())
    open_section(page, "Cắt cáp")
    open_section(page, "Từng bước")
    ok(page.slider[0].set_value(10).run())
    ok(widget(page.radio, "Thuật toán").set_value("Prim").run())
    assert page.slider[0].value == 10


def test_prim_sentence_names_the_newly_joined_point() -> None:
    mst = raw("/mst", {"algorithm": "prim", "start": 10})
    inside = {10}
    for i, step in enumerate(mst["steps"], 1):
        if step["action"] == "accept":
            (new,) = {step["u"], step["v"]} - inside
            sentence = wording.explain(mst["points"], mst["steps"][:i], mst["unit"], 10)
            assert sentence.endswith(f"để nối thêm {mst['points'][new]['name']}.")
            inside.add(new)
    assert len(inside) == 34


# --- Cắt cáp ---


def test_cutting_a_link_lists_who_is_lost(page: AppTest) -> None:
    mst = raw("/mst", {})
    names = [point["name"] for point in mst["points"]]
    open_section(page, "Cắt cáp")
    assert widget(page.selectbox, "Trung tâm").value == "Hà Nội"

    for center in ("Hà Nội", "Đà Nẵng"):
        ok(widget(page.selectbox, "Trung tâm").set_value(center).run())
        ok(widget(page.selectbox, "Tuyến bị đứt").set_value("Hà Tĩnh – Quảng Trị").run())
        answer = raw("/failures", {"num_points": 34, "edges": mst["edges"], "center": names.index(center)})
        cut = next(f for f in answer["failures"] if {names[f["u"]], names[f["v"]]} == {"Hà Tĩnh", "Quảng Trị"})
        worst = next(f for f in answer["failures"] if f["lost_count"] == answer["worst_lost_count"])

        assert page.subheader[0].value == f"{cut['lost_count']}/34 tỉnh, thành mất kết nối với {center}"
        assert "Mất kết nối: " + ", ".join(names[i] for i in cut["lost"]) + "." in text(page)
        assert f"đứt tuyến {names[worst['u']]} – {names[worst['v']]}" in text(page)
        assert f"mất {worst['lost_count']}/34 tỉnh, thành." in text(page)
        assert drawn(page, maps.SQUARE) == cut["lost_count"]
        assert (drawn(page, maps.STAR), drawn(page, maps.CROSS)) == (1, 1)
        assert drawn(page, maps.SOLID) == 34 - cut["lost_count"] - 1
        inside = cut["lost_count"] - 1  # phần bị mất cũng là một cây
        assert (lines(page, maps.RED), lines(page, maps.GREY), lines(page, maps.BLUE)) == (1, inside, 32 - inside)


def test_choices_survive_switching_sections(page: AppTest) -> None:
    open_section(page, "Từng bước")
    ok(page.slider[0].set_value(20).run())
    open_section(page, "Cắt cáp")
    ok(widget(page.selectbox, "Trung tâm").set_value("Huế").run())
    ok(widget(page.selectbox, "Tuyến bị đứt").set_value("Hà Tĩnh – Quảng Trị").run())
    open_section(page, "Từng bước")
    assert page.slider[0].value == 20
    open_section(page, "Cắt cáp")
    assert widget(page.selectbox, "Trung tâm").value == "Huế"
    assert widget(page.selectbox, "Tuyến bị đứt").value == "Hà Tĩnh – Quảng Trị"


# --- Dữ liệu ---


def test_data_section_says_what_the_coordinates_are(page: AppTest) -> None:
    open_section(page, "Dữ liệu")
    assert "trụ sở cấp tỉnh" in text(page)
    assert "OpenStreetMap" in text(page)
    assert list(page.dataframe[0].value["Tên"])[:2] == ["Hà Nội", "Bắc Ninh"]


def test_own_points_from_excel_replace_the_provinces(page: AppTest) -> None:
    picker = widget(page.multiselect, "Tuyến bị cấm")
    ok(picker.select("Hà Nội – Hải Phòng").run())
    with_own_points(page, b"\xef\xbb\xbf" + POINTS.replace("\n", "\r\n").encode())

    # Tuyến cấm chọn cho 34 tỉnh không được đi theo sang tệp mới.
    assert widget(page.multiselect, "Tuyến bị cấm").value == []
    points = [dict(zip(files.COLUMNS, ["HN", "Hà Nội", 21.03, 105.85]))]
    assert "nối đủ 4 điểm" in page.subheader[0].value
    open_section(page, "Dữ liệu")
    assert "trụ sở" not in text(page)
    row = page.dataframe[0].value.iloc[0]
    assert [row["Mã"], row["Tên"], row["Vĩ độ"], row["Kinh độ"]] == list(points[0].values())
    open_section(page, "Cắt cáp")
    assert "điểm mất kết nối với Hà Nội" in page.subheader[0].value


def test_two_points_need_no_slider(page: AppTest) -> None:
    with_own_points(page, "\n".join(POINTS.splitlines()[:3]))
    open_section(page, "Từng bước")
    assert not page.slider and "Bước 1/1" in page.main.markdown[0].value


def test_cost_matrix_overrides_the_terrain_factor(page: AppTest) -> None:
    with_own_points(page, "\n".join(POINTS.splitlines()[:4]))
    upload(page, "Tệp ma trận (không bắt buộc)", "0,5,9\n5,0,2.5\n9,2.5,0\n")
    assert page.subheader[0].value == "2 tuyến cáp, tổng chi phí 7,50, nối đủ 3 điểm"
    assert terrain_factor(page).disabled
    assert "hệ số k không áp dụng" in "\n".join(caption.value for caption in page.sidebar.caption)
    assert "km" not in page.dataframe[0].value.columns[2]


def test_other_choices_survive_a_bad_file(page: AppTest) -> None:
    three = "\n".join(POINTS.splitlines()[:4])
    with_own_points(page, three)
    upload(page, "Tệp ma trận (không bắt buộc)", "0,5,9\n5,0,2.5\n9,2.5,0\n")
    ok(widget(page.radio, "Thuật toán").set_value("Prim").run())
    upload(page, "Tệp điểm", three.replace(",", ";"))
    assert problems(page)
    upload(page, "Tệp điểm", three)
    assert "tổng chi phí 7,50" in page.subheader[0].value
    assert widget(page.radio, "Thuật toán").value == "Prim"


def test_replacing_the_file_resends_every_choice(page: AppTest) -> None:
    """Thay tệp gây hai lượt chạy liền nhau, lượt đầu chưa có tệp nên các ô biến mất. Trình duyệt gửi lượt sau trước
    khi biết điều đó, rồi vẽ lại các ô ở giá trị mặc định: máy chủ phải gửi lại giá trị đang dùng để tính."""
    with_own_points(page, POINTS)
    ok(terrain_factor(page).set_value(2.0).run())
    ok(widget(page.multiselect, "Tuyến bị cấm").select("Hà Nội – Hải Phòng").run())
    ok(widget(page.radio, "Thuật toán").set_value("Prim").run())
    ok(widget(page.selectbox, "Điểm xuất phát").set_value("Huế").run())
    open_section(page, "Từng bước")
    ok(page.slider[0].set_value(3).run())

    seen_by_browser = page._tree
    upload(page, "Tệp điểm", None)
    assert not page.number_input and not page.slider
    page._tree = seen_by_browser  # lượt sau vẫn gửi kèm giá trị của mọi ô ở trên
    upload(page, "Tệp điểm", POINTS.replace("21.03", "21.13"))

    choices = [
        (terrain_factor(page), 2.0),
        (widget(page.multiselect, "Tuyến bị cấm"), ["Hà Nội – Hải Phòng"]),
        (widget(page.radio, "Thuật toán"), "Prim"),
        (widget(page.selectbox, "Điểm xuất phát"), "Huế"),
        (page.slider[0], 3),
    ]
    for shown, value in choices:
        assert shown.value == value and shown.proto.set_value, shown.label
    ok(page.run())  # lượt bình thường thì không gửi, để không giật khi người dùng đang bấm
    assert not terrain_factor(page).proto.set_value and not page.slider[0].proto.set_value


def test_start_point_is_resent_after_a_quick_switch(page: AppTest) -> None:
    """Bấm Kruskal rồi bấm lại Prim trước khi trình duyệt biết ô Điểm xuất phát đã biến mất."""
    ok(widget(page.radio, "Thuật toán").set_value("Prim").run())
    ok(widget(page.selectbox, "Điểm xuất phát").set_value("Cà Mau").run())
    seen_by_browser = page._tree
    ok(widget(page.radio, "Thuật toán").set_value("Kruskal").run())
    page._tree = seen_by_browser
    ok(widget(page.radio, "Thuật toán").set_value("Prim").run())
    start = widget(page.selectbox, "Điểm xuất phát")
    assert start.value == "Cà Mau" and start.proto.set_value


def test_open_section_survives_a_bad_file(page: AppTest) -> None:
    with_own_points(page, POINTS)
    open_section(page, "Cắt cáp")
    ok(widget(page.selectbox, "Trung tâm").set_value("Huế").run())
    upload(page, "Tệp điểm", POINTS.replace("16.46", "abc"))
    assert problems(page)
    upload(page, "Tệp điểm", POINTS)
    assert widget(page.selectbox, "Trung tâm").value == "Huế"


def test_choices_missing_from_a_new_file_fall_back(page: AppTest) -> None:
    with_own_points(page, POINTS)
    ok(widget(page.radio, "Thuật toán").set_value("Prim").run())
    ok(widget(page.selectbox, "Điểm xuất phát").set_value("Huế").run())
    open_section(page, "Cắt cáp")
    ok(widget(page.selectbox, "Trung tâm").set_value("Huế").run())
    upload(page, "Tệp điểm", None)
    upload(page, "Tệp điểm", POINTS.replace("Huế", "Vinh"))
    assert widget(page.selectbox, "Điểm xuất phát").value == widget(page.selectbox, "Trung tâm").value == "Hà Nội"


def test_links_that_read_the_same_can_be_told_apart(page: AppTest) -> None:
    with_own_points(page, "code,name,lat,lon\n1,A – B,21,105\n2,C,20,106\n3,A,16,107\n4,B – C,15,108\n")
    same = ["A – B – C (điểm 1 và 2)", "A – B – C (điểm 3 và 4)"]
    picker = widget(page.multiselect, "Tuyến bị cấm")
    assert len(picker.options) == 6 and set(same) <= set(picker.options)
    open_section(page, "Cắt cáp")
    for label, lost in zip(same, (3, 1)):
        ok(widget(page.selectbox, "Tuyến bị đứt").set_value(label).run())
        assert page.subheader[0].value.startswith(f"{lost}/4 điểm mất kết nối")


def test_plain_disarms_every_markdown_character() -> None:
    special = "\\`*_[]<>~$:#!|&+-"
    assert wording.plain(special) == "".join(f"\\{char}" for char in special)
    assert wording.plain("A\n1. B\n===") == "A 1. B ==="


def test_names_show_exactly_as_typed(page: AppTest) -> None:
    """Streamlit đọc chữ như Markdown: không thoát thì `*A*` thành chữ nghiêng, `$d$` thành công thức."""
    shown = r"\*A\* \[b\](c) \$d\$ \:red\[e\]"
    name = shown.replace("\\", "")
    with_own_points(page, "\n".join(POINTS.splitlines()[:3]).replace("Hải Phòng", name))
    open_section(page, "Từng bước")
    assert shown in page.main.markdown[0].value
    open_section(page, "Cắt cáp")
    assert f"Mất kết nối: {shown}." in text(page) and f"Hà Nội – {shown}" in text(page)
    ok(widget(page.selectbox, "Trung tâm").set_value(name).run())
    assert page.subheader[0].value.endswith(shown)

    # Lời báo lỗi có tên điểm cũng vậy.
    ok(widget(page.multiselect, "Tuyến bị cấm").set_value([f"Hà Nội – {name}"]).run())
    assert shown in page.table[0].value["Lỗi"][0]


def test_names_cannot_break_out_of_the_map_script(page: AppTest) -> None:
    nasty = "a`${alert(1)}<b>\\"
    with_own_points(page, POINTS.replace("Hải Phòng", nasty))
    layer = map_args(page)["feature_group"]
    assert nasty not in layer and "${" not in layer and "<b>" not in layer
    assert "a&#96;&#36;&#123;alert(1)}&lt;b&gt;&#92;" in layer


@pytest.mark.parametrize("name", ["{{7*7}}", "{% raw %}", "Trạm {#1}"])
def test_names_are_never_run_as_templates(page: AppTest, name: str) -> None:
    """folium đọc lại phần đã dựng như một mẫu Jinja, nên tên lọt vào đó sẽ chạy thành lệnh trên máy chủ."""
    with_own_points(page, POINTS.replace("Hải Phòng", name))
    args = map_args(page)
    assert json.dumps(name).replace("{", r"\u007b") in args["script"]
    assert name.replace("{", "&#123;") in args["feature_group"]


# --- Lỗi dữ liệu ---


def test_every_bad_value_is_reported_at_its_line(page: AppTest) -> None:
    with_own_points(
        page,
        "code,name,lat,lon\n"
        "HN,Hà Nội,21.03,105.85\n"
        "\n"  # dòng trống vẫn được đếm
        "HP,Hải Phòng,106.68,20.86\n"
        "HN,Huế,16.46,nan\n",  # float() đọc được, nhưng không phải tọa độ
    )
    found = dict(problems(page))
    assert "dữ liệu vào có 3 lỗi." in page.error[0].value and "ma trận" not in text(page)
    assert set(found) == {"Tệp điểm, dòng 4, cột lat", "Tệp điểm, dòng 5, cột lon", "Tệp điểm, dòng 5, cột code"}
    assert "đảo vĩ độ và kinh độ" in found["Tệp điểm, dòng 4, cột lat"]
    assert found["Tệp điểm, dòng 5, cột code"].endswith("trùng với dòng 2.")
    # Tên điểm do người dùng đặt có thể trông như một chỉ số: không có dòng nào ứng với nó thì giữ nguyên chữ.
    assert files.translate("Điểm bị cô lập: points[99]. ô [9][0]", [2, 4], [1]) == "Điểm bị cô lập: points[99]. ô [9][0]"

    # Sửa tệp rồi tải lại thì lỗi biến mất và kết quả hiện ra.
    upload(page, "Tệp điểm", POINTS)
    assert not page.error and "nối đủ 4 điểm" in page.subheader[0].value


def test_matrix_errors_point_at_line_and_column(page: AppTest) -> None:
    with_own_points(page, "\n".join(POINTS.splitlines()[:4]))
    upload(page, "Tệp ma trận (không bắt buộc)", "0,5,9\n5,0,x\n8,2,0\n")
    found = dict(problems(page))
    assert "Ma trận chi phí, dòng 2, cột 3" in found
    assert found["Ma trận chi phí, dòng 1, cột 3"].endswith("ô ở dòng 3, cột 1 là 8.0.")


@pytest.mark.parametrize(
    ("content", "place", "hint"),
    [
        (b"", "Tệp điểm", "không có dòng dữ liệu"),
        ("code,name,lat,lon\nHN,Hà Nội,21,105\n".encode("utf-16"), "Tệp điểm", "UTF-8"),
        ("code;name;lat;lon\nHN;Hà Nội;21,03;105,85\n", "Tệp điểm", "dấu chấm phẩy"),
        ("code,name;lat;lon\nHN,Hà Nội;21;105\n", "Tệp điểm", "dấu chấm phẩy"),
        ("code,name,lat\nHN,Hà Nội,21\n", "Tệp điểm, dòng 1", "Thiếu cột lon"),
        ("code,name,lat,Lat,lon\nHN,Hà Nội,21,16,105\n", "Tệp điểm, dòng 1", "Tên cột bị lặp: lat."),
        (POINTS + "X,Đảo, Bé,10,107\n", "Tệp điểm, dòng 6", "ngoặc kép"),
        ("code,name,lat,lon\nHN,Hà Nội,21,03,105,85\n", "Tệp điểm, dòng 2", "dấu chấm (21.03)"),
        ("code,name,lat,lon\n", "Tệp điểm", "[2, 200]"),
        (POINTS + "".join(f"X{i},Trạm {i},{i / 100},100\n" for i in range(200)), "Tệp điểm", "[2, 200]"),
    ],
)
def test_unusable_files_say_what_to_fix(page: AppTest, content: str | bytes, place: str, hint: str) -> None:
    with_own_points(page, content)
    ((where, message),) = problems(page)
    assert where == place and hint in message


def test_long_list_of_errors_does_not_claim_to_be_complete(page: AppTest) -> None:
    with_own_points(page, "code,name,lat,lon\n" + "".join(f"T{i},Trạm {i},{91 + i},100\n" for i in range(60)))
    assert len(problems(page)) == 50 and "dữ liệu vào có ít nhất 50 lỗi." in page.error[0].value
    # Lỗi do trang tự tìm (số thập phân viết bằng dấu phẩy) cũng phải dừng ở 50 dòng.
    upload(page, "Tệp điểm", "code,name,lat,lon\n" + "".join(f"T{i},Trạm {i},21,0{i % 9},105,8\n" for i in range(60)))
    assert len(problems(page)) == 50


def test_forgotten_matrix_says_how_to_remove_it(page: AppTest) -> None:
    with_own_points(page, "\n".join(POINTS.splitlines()[:4]))
    upload(page, "Tệp ma trận (không bắt buộc)", "0,5,9\n5,0,2.5\n9,2.5,0\n")
    ok(widget(page.radio, "Nguồn điểm").set_value("34 tỉnh, thành có sẵn").run())
    assert problems(page)[:2] == [
        ("Ma trận chi phí", "Ma trận chi phí phải có đúng 34 dòng, nhận 3."),
        ("Ma trận chi phí, dòng 1", "Dòng này của ma trận phải có đúng 34 ô, nhận 3."),
    ]
    assert "mở **Ma trận chi phí riêng** ở thanh bên rồi bấm × cạnh tên tệp" in text(page)


def test_choosing_own_file_without_one_shows_no_old_result(page: AppTest) -> None:
    ok(widget(page.radio, "Nguồn điểm").set_value("Tệp CSV của tôi").run())
    assert not page.subheader and not page.tabs and not page.error
    assert "Hãy tải tệp CSV" in page.info[0].value
    # Tệp sai loại hay quá cỡ bị chặn trong trình duyệt nên cả hai ô phải nói trước.
    assert [caption.value.startswith("Tệp .csv, tối đa 2 MB. ") for caption in page.sidebar.caption] == [True, True]


# --- API không trả lời được ---


def refuse(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("từ chối kết nối", request=request)


def answer_with(monkeypatch: pytest.MonkeyPatch, answer: Callable[[httpx.Request], httpx.Response]) -> None:
    transport = httpx.MockTransport(answer)
    monkeypatch.setattr(api, "open_client", lambda: httpx.Client(transport=transport, base_url=api.URL))


@pytest.mark.parametrize(
    "answer",
    [
        refuse, lambda _: httpx.Response(500, json={"errors": []}), lambda _: httpx.Response(200, text="<html>"),
        lambda _: httpx.Response(200, json={"message": "Hello World"}), lambda _: httpx.Response(200, json=[]),
        lambda _: httpx.Response(422, json={"detail": []}),
    ],
    ids=["tắt", "lỗi máy chủ", "không phải API", "JSON của chương trình khác", "danh sách", "422 của chương trình khác"],
)
def test_unreachable_api_says_how_to_start_it(
    page: AppTest, monkeypatch: pytest.MonkeyPatch, answer: Callable[[httpx.Request], httpx.Response]
) -> None:
    alive = api.open_client
    monkeypatch.setattr(api, "URL", "http://127.0.0.1:8123")
    answer_with(monkeypatch, answer)
    ok(page.run())
    assert "Không kết nối được" in page.error[0].value and "http://127.0.0.1:8123" in page.error[0].value
    assert page.code[0].value == "python -m uvicorn fibernet_api.main:app --port 8123"
    assert not page.subheader and not page.tabs and not page.dataframe and not page.get("component_instance")

    monkeypatch.setattr(api, "URL", "http://127.0.0.1:abc")  # FIBERNET_API_URL viết sai: lời hướng dẫn vẫn phải hiện
    ok(page.run())
    assert page.code[0].value == "python -m uvicorn fibernet_api.main:app --port 8000"

    monkeypatch.setattr(api, "open_client", alive)
    ok(widget(page.button, "Thử lại").click().run())
    assert not page.error and "2718,86 km" in page.subheader[0].value


def test_slow_api_is_not_called_unreachable(page: AppTest, monkeypatch: pytest.MonkeyPatch) -> None:
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("quá lâu", request=request)

    answer_with(monkeypatch, slow)
    ok(page.run())
    assert "vẫn đang chạy" in page.error[0].value and not page.code


def test_waiting_time_is_the_one_the_page_and_the_guide_name() -> None:
    with api.open_client() as client:
        assert (client.timeout.connect, client.timeout.read) == (5, 180)
    guide = (ROOT / "docs/HUONG_DAN_SU_DUNG.md").read_text(encoding="utf-8")
    assert all("quá 3 phút chưa xong" in place for place in (guide, Path(fibernet_ui.app.__file__).read_text(encoding="utf-8")))


def test_choices_survive_an_outage(page: AppTest, monkeypatch: pytest.MonkeyPatch) -> None:
    ok(terrain_factor(page).set_value(2.0).run())
    ok(widget(page.multiselect, "Tuyến bị cấm").select("Quảng Ninh – Hải Phòng").run())
    ok(widget(page.radio, "Thuật toán").set_value("Prim").run())
    ok(widget(page.selectbox, "Điểm xuất phát").set_value("Cà Mau").run())
    before = page.subheader[0].value

    alive = api.open_client
    answer_with(monkeypatch, refuse)
    assert ok(page.run()).error
    monkeypatch.setattr(api, "open_client", alive)
    ok(widget(page.button, "Thử lại").click().run())
    assert page.subheader[0].value == before
    assert widget(page.multiselect, "Tuyến bị cấm").value == ["Quảng Ninh – Hải Phòng"]
    assert widget(page.selectbox, "Điểm xuất phát").value == "Cà Mau"


def test_cost_matrix_survives_an_outage(page: AppTest, monkeypatch: pytest.MonkeyPatch) -> None:
    in_a_row = "\n".join(",".join(str(abs(i - j)) for j in range(34)) for i in range(34))
    upload(page, "Tệp ma trận (không bắt buộc)", in_a_row)
    assert "tổng chi phí 33,00" in page.subheader[0].value
    alive = api.open_client
    answer_with(monkeypatch, refuse)
    assert ok(page.run()).error
    monkeypatch.setattr(api, "open_client", alive)
    ok(widget(page.button, "Thử lại").click().run())
    assert "tổng chi phí 33,00" in page.subheader[0].value


def test_address_of_the_api_comes_from_the_environment() -> None:
    """Docker Compose dựa vào biến này để giao diện tìm thấy API."""
    show = [sys.executable, "-c", "from fibernet_ui import api; print(api.URL)"]
    env = {**os.environ, "FIBERNET_API_URL": "http://api:8000"}
    assert subprocess.run(show, env=env, capture_output=True, text=True, check=True).stdout.strip() == "http://api:8000"


def test_proxy_of_the_machine_is_not_used(monkeypatch: pytest.MonkeyPatch) -> None:
    server = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    monkeypatch.setattr(api, "URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")  # cổng không ai nghe
    for name in ("NO_PROXY", "no_proxy"):  # có biến này thì httpx vốn đã bỏ qua proxy, bài không thử được gì
        monkeypatch.delenv(name, raising=False)
    with api.open_client() as client, server:
        # Mở máy khách xong mới chạy luồng máy chủ. Lần mở đầu tiên httpx mới nhập httpcore; nếu luồng máy chủ đã chạy,
        # coverage có thể dọn sys.modules từ luồng đó đúng lúc này và làm hỏng lệnh nhập (đã gặp trên Windows của CI).
        threading.Thread(target=server.handle_request, daemon=True).start()
        assert client.get("/").status_code == 501  # máy chủ trống không biết GET, nhưng yêu cầu đã tới nơi


# --- Phương án ---


def rows(at: AppTest) -> list[dict[str, str]]:
    return at.table[0].value.to_dict("records")


def slider(at: AppTest) -> Any:
    return widget(at.slider, "Số tuyến thêm r")


def ports(at: AppTest) -> Any:
    return widget(at.number_input, "Số cổng tối đa mỗi điểm b (2 đến 199)")


def test_plans_table_shows_the_numbers_of_the_api(page: AppTest) -> None:
    open_section(page, "Phương án")
    assert (slider(page).value, slider(page).min, slider(page).max) == (2, 0, 20)
    assert (ports(page).value, ports(page).min, ports(page).max) == (2, 2, 199)
    answer = raw("/plans", {})
    table = rows(page)
    assert [row["Phương án"] for row in table] == [
        "Rẻ nhất (cây khung)", "Thêm 2 tuyến", "Dự phòng (2-liên thông cạnh)", "Giới hạn cổng (b = 2)",
    ]
    for row, plan in zip(table, answer["plans"]):
        assert row["Số tuyến"] == str(len(plan["edges"]))
        assert row["Tổng (km)"] == wording.number(plan["total_weight"])
        assert row["Mất kết nối nhiều nhất"] == f"{plan['worst_lost_count']}/34"
        assert (row["Tuyến là cầu"], row["Cổng nhiều nhất"]) == (str(plan["bridges"]), str(plan["max_ports_used"]))
        assert "Ghi chú" not in row
    assert [row["Thêm so với cây"] for row in table][:2] == ["0", "+1391,07 km (+51,2 %)"]
    assert "vòng khép kín qua cả 34" in text(page) and "6 tuyến của cây khung bị bỏ" in text(page)
    assert "thêm 2 tuyến: Quảng Ninh – Lạng Sơn, Điện Biên – An Giang." in text(page)
    assert "không thể thấp hơn" in text(page)
    assert "đường thẳng nối hai điểm" in text(page) and "Tuyến bị cấm" in text(page)


def test_map_tells_kept_added_and_dropped_links_apart(page: AppTest) -> None:
    open_section(page, "Phương án")
    view = widget(page.radio, "Xem trên bản đồ")
    for plan_id, expected in (("tree", (33, 0, 0)), ("extra", (33, 2, 0)), ("redundant", (27, 7, 6))):
        ok(widget(page.radio, view.label).set_value(plan_id).run())
        assert (lines(page, maps.BLUE), lines(page, maps.ORANGE), lines(page, maps.GREY)) == expected


def test_changing_r_b_and_center(page: AppTest) -> None:
    open_section(page, "Phương án")
    ok(slider(page).set_value(5).run())
    assert rows(page)[1]["Phương án"] == "Thêm 3 tuyến"  # thêm nữa không giảm được gì
    assert "Chỉ thêm 3 trong 5 tuyến" in text(page)
    ok(slider(page).set_value(0).run())
    assert rows(page)[1]["Phương án"] == "Thêm 0 tuyến" and "r = 0" in text(page)
    ok(ports(page).set_value(3).run())
    assert rows(page)[3]["Phương án"] == "Giới hạn cổng (b = 3)" and rows(page)[3]["Tổng (km)"] == "2731,91"
    ok(widget(page.selectbox, "Trung tâm").set_value("Đà Nẵng").run())
    answer = raw("/plans", {"center": 20, "extra_links": 0, "max_ports": 3})
    assert answer["points"][20]["name"] == "Đà Nẵng"
    assert rows(page)[0]["Mất kết nối nhiều nhất"] == f"{answer['plans'][0]['worst_lost_count']}/34"
    assert "mất kết nối với Đà Nẵng" in text(page)


@pytest.mark.parametrize(
    ("worst", "floor", "reason"),
    [
        (0, 0, "không còn gì để giảm"),
        (1, 1, "chừng đó đã đạt mức nêu trên"),
        (1, 0, "cách tính này không tìm được cách giảm thêm, nhưng chưa chắc là không có cách"),
    ],
)
def test_unused_links_are_explained_truthfully(worst: int, floor: int, reason: str) -> None:
    answer = raw("/plans", {"extra_links": 5}) | {"worst_lost_floor": floor}
    sentence = fibernet_ui.app.explain_plan(answer["plans"][1] | {"worst_lost_count": worst}, answer, "điểm")
    assert sentence.endswith(f"Chỉ thêm 3 trong 5 tuyến được phép, vì {reason}.")
    assert ("không thể thấp hơn mức này" in sentence) == (worst == floor > 0)


def star(name: Callable[[int], str]) -> tuple[str, str]:
    """Tệp điểm và ma trận: bốn điểm quanh điểm 0, nối thẳng vào điểm 0 thì rẻ nhất."""
    points = "code,name,lat,lon\n" + "".join(f"{i},{name(i)},{10 + i},106\n" for i in range(5))
    return points, "0,1,1,1,1\n1,0,9,4,4\n1,9,0,5,5\n1,4,5,0,4\n1,4,5,4,0\n"


def test_no_link_added_is_not_called_the_best_possible(page: AppTest) -> None:
    """Thêm Trạm 1 – Trạm 2 và Trạm 3 – Trạm 4 thì không ai mất kết nối, nhưng cách tham lam không tìm ra."""
    points, costs = star(lambda i: f"Trạm {i}")
    with_own_points(page, points)
    upload(page, "Tệp ma trận (không bắt buộc)", costs)
    ok(widget(page.multiselect, "Tuyến bị cấm").set_value(["Trạm 2 – Trạm 3", "Trạm 2 – Trạm 4"]).run())
    open_section(page, "Phương án")
    assert [row["Mất kết nối nhiều nhất"] for row in rows(page)][:3] == ["1/5", "1/5", "0/5"]
    assert (
        "**Thêm 0 tuyến.** Giữ nguyên cây khung, không thêm tuyến nào. "
        "Đứt một tuyến thì nhiều nhất còn 1/5 điểm mất kết nối với Trạm 0. Chỉ thêm 0 trong 2 tuyến được phép, "
        "vì cách tính này không tìm được cách giảm thêm, nhưng chưa chắc là không có cách."
    ) in text(page)


def test_names_in_plan_sentences_show_exactly_as_typed(page: AppTest) -> None:
    points, costs = star(lambda i: f"*{i}*")
    with_own_points(page, points)
    upload(page, "Tệp ma trận (không bắt buộc)", costs)
    open_section(page, "Phương án")
    assert r"thêm 2 tuyến: \*1\* – \*" in text(page) and r"vượt giới hạn này: \*0\* (4 tuyến)." in text(page)
    assert not re.search(r"(?<!\\)\*", text(page).replace("**", ""))


def test_ports_plan_says_where_the_cheapest_tree_goes_over(page: AppTest) -> None:
    open_section(page, "Phương án")
    for limit, sentence in (
        (2, "Cây khung rẻ nhất có 2 tỉnh, thành vượt giới hạn này: Bắc Ninh (4 tuyến), Lâm Đồng (3 tuyến)."),
        (3, "Cây khung rẻ nhất có 1 tỉnh, thành vượt giới hạn này: Bắc Ninh (4 tuyến)."),
        (4, "Cây khung rẻ nhất vốn đã nằm trong giới hạn này."),
    ):
        ok(ports(page).set_value(limit).run())
        assert f"**Giới hạn cổng (b = {limit}).** {sentence} Phương án này cho mỗi tỉnh" in text(page)


def test_ports_of_the_tree_are_named_even_when_the_limit_cannot_be_met(page: AppTest) -> None:
    with_own_points(page, POINTS)
    only_through_ha_noi = ["Hải Phòng – Huế", "Hải Phòng – Đà Nẵng", "Huế – Đà Nẵng"]
    ok(widget(page.multiselect, "Tuyến bị cấm").set_value(only_through_ha_noi).run())
    open_section(page, "Phương án")
    assert r"có 1 điểm vượt giới hạn này: Hà Nội (3 tuyến). Không dựng được\: với 2 cổng" in text(page)


def test_only_five_points_over_the_port_limit_are_named() -> None:
    line = [(i, i + 1) for i in range(8)]
    branches = [(i, 8 + i) for i in range(1, 8)] + [(4, 16)]  # điểm 1 đến 7 có 3 tuyến, riêng điểm 4 có 4
    answer: Any = {
        "points": [{"name": f"T{i}"} for i in range(17)],
        "plans": [{"edges": [{"u": u, "v": v} for u, v in line + branches]}],
        "max_ports": 2,
    }
    assert fibernet_ui.app.explain_tree_ports(answer, "điểm") == (
        "Cây khung rẻ nhất có 7 điểm vượt giới hạn này: "
        "T4 (4 tuyến), T1 (3 tuyến), T2 (3 tuyến), T3 (3 tuyến), T5 (3 tuyến) và 2 điểm khác."
    )


def test_plan_choices_survive_sections_and_are_shared_with_cutting(page: AppTest) -> None:
    open_section(page, "Phương án")
    ok(slider(page).set_value(3).run())
    ok(ports(page).set_value(4).run())
    ok(widget(page.radio, "Xem trên bản đồ").set_value("ports").run())
    ok(widget(page.selectbox, "Trung tâm").set_value("Huế").run())
    open_section(page, "Cắt cáp")
    assert widget(page.selectbox, "Trung tâm").value == "Huế"
    ok(widget(page.selectbox, "Phương án bị cắt").set_value("extra").run())
    assert "Thêm 3 tuyến" in text(page)
    assert page.subheader[0].value == "0/34 tỉnh, thành mất kết nối với Huế"
    open_section(page, "Phương án")
    assert (slider(page).value, ports(page).value) == (3, 4)
    assert widget(page.radio, "Xem trên bản đồ").value == "ports"
    assert widget(page.selectbox, "Trung tâm").value == "Huế"
    open_section(page, "Cắt cáp")
    assert widget(page.selectbox, "Phương án bị cắt").value == "extra"


def test_cutting_the_backup_network_loses_nobody(page: AppTest) -> None:
    open_section(page, "Cắt cáp")
    ok(widget(page.selectbox, "Phương án bị cắt").set_value("redundant").run())
    cut = widget(page.selectbox, "Tuyến bị đứt")
    assert len(cut.options) == 34
    for link in (cut.options[0], cut.options[-1]):
        ok(widget(page.selectbox, "Tuyến bị đứt").set_value(link).run())
        assert page.subheader[0].value == "0/34 tỉnh, thành mất kết nối với Hà Nội"
        assert "Mất kết nối: không có." in text(page) and "cũng không làm mất kết nối" in text(page)
        assert (drawn(page, maps.SQUARE), drawn(page, maps.CROSS)) == (0, 1)


def test_plan_that_cannot_be_built_says_why(page: AppTest) -> None:
    with_own_points(page, "\n".join(POINTS.splitlines()[:3]))
    open_section(page, "Phương án")
    table = rows(page)
    assert table[2]["Số tuyến"] == "–" and "đường nối duy nhất" in table[2]["Ghi chú"]
    assert [row["Số tuyến"] for row in table] == ["1", "1", "–", "1"]
    ok(widget(page.radio, "Xem trên bản đồ").set_value("redundant").run())
    assert map_args(page)["feature_group"].count("L.polyline(") == 0
    open_section(page, "Cắt cáp")
    ok(widget(page.selectbox, "Phương án bị cắt").set_value("redundant").run())
    assert "Hà Nội" in page.warning[0].value and not page.subheader


def test_plans_with_three_own_points_and_a_cost_matrix(page: AppTest) -> None:
    with_own_points(page, "\n".join(POINTS.splitlines()[:4]))
    upload(page, "Tệp ma trận (không bắt buộc)", "0,5,9\n5,0,2.5\n9,2.5,0\n")
    open_section(page, "Phương án")
    table = rows(page)
    assert table[2]["Tổng (chi phí)"] == "16,50" and table[2]["Thêm so với cây"] == "+9,00 (+120,0 %)"
    assert "vòng khép kín qua cả 3 điểm" in text(page)
    upload(page, "Tệp điểm", None)
    upload(page, "Tệp ma trận (không bắt buộc)", None)
    upload(page, "Tệp điểm", POINTS)
    assert rows(page)[0]["Số tuyến"] == "3"


def test_tree_change_without_a_base_has_no_percent() -> None:
    assert wording.tree_change(5, 0, "chi phí") == "+5,00"


# --- Lệnh mở cả API và trang ---


def test_stopped_service_mentions_the_virtual_environment_before_installing() -> None:
    launcher = runpy.run_path(str(ROOT / "scripts/run_app.py"))
    process = subprocess.Popen([sys.executable, "-c", "raise SystemExit(3)"])
    process.wait()
    message = launcher["find_stopped"]([(launcher["API"], process)])
    assert message.startswith("API đã dừng (mã thoát 3).")
    assert message.index("No module named") < message.index("bật môi trường ảo") < message.index("pip install")
