"""Phần của scripts/check_lean.py không cần Lean. Việc `Lean` của CI chạy tập lệnh này với Lean thật."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_lean

HARMLESS = "đổi chiều so sánh size"
# Cờ -DwarningAsError của CI bắt `sorry`, nhưng một `axiom` thêm vào thì Lean không cảnh báo: CI chỉ in danh sách tiên đề.
# Không neo vào đầu dòng: Lean còn nhận `private axiom` và `@[simp] axiom`.
TAKEN_ON_TRUST = re.compile(r"\b(axiom|opaque|unsafe|partial|sorry|admit|native_decide|implemented_by|extern)\b")


@pytest.mark.parametrize("path", sorted((ROOT / "lean").glob("*.lean")), ids=lambda path: path.name)
def test_lean_files_prove_everything_they_state(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    assert not TAKEN_ON_TRUST.findall(source)
    for added in ("axiom a : False", "private axiom a : False", "@[simp] axiom a : 1 = 2", "theorem a : False := by sorry"):
        assert TAKEN_ON_TRUST.findall(f"{source}\n{added}\n"), added


def test_missing_lean_says_how_to_install_the_version_ci_uses(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match=f"Không tìm thấy lệnh .*\n.*/releases/tag/v{check_lean.LEAN_VERSION} "):
        check_lean.main([str(tmp_path / "lean")])
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert f"/releases/download/v{check_lean.LEAN_VERSION}/" in workflow


def test_missing_lean_file_says_how_to_get_it_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(check_lean, "SOURCE", tmp_path / "UnionFind.lean")
    with pytest.raises(SystemExit, match=r"Không đọc được .*fibernet\.zip.*git restore lean/UnionFind\.lean"):
        check_lean.main([sys.executable])


@pytest.mark.parametrize("copies", [0, 2])
def test_text_not_found_exactly_once_stops_the_run(copies: int) -> None:
    variant = check_lean.VARIANTS[0]
    with pytest.raises(SystemExit, match=f"{variant.name}.*xuất hiện {copies} lần"):
        check_lean.change_source(variant.original * copies, variant)


def test_failure_without_an_error_line_is_not_a_rejection() -> None:
    # Python không hiểu cờ của Lean nên thoát mã khác 0, giống một Lean hỏng: không được coi là đã bác bỏ bản sai.
    with pytest.raises(SystemExit, match="không chỉ ra lỗi ở dòng nào"):
        check_lean.error_lines(sys.executable, check_lean.SOURCE)


@pytest.mark.parametrize(
    ("accepted", "exit_code"),
    [({HARMLESS}, 0), ({HARMLESS, "quên cộng size"}, 1), (set(), 1)],
    ids=["đúng dự kiến", "một bản sai lọt qua", "bản vô hại bị từ chối"],
)
def test_exit_code(accepted: set[str], exit_code: int, monkeypatch: pytest.MonkeyPatch,
                   capsys: pytest.CaptureFixture[str]) -> None:
    source = check_lean.SOURCE.read_text(encoding="utf-8")
    # Sáu bản sai và một bản vô hại, mỗi bản thay được đúng một chỗ trong tệp Lean hiện có.
    names = {check_lean.change_source(source, variant): variant.name for variant in check_lean.VARIANTS}
    assert len(names) == 7 and source not in names

    def errors_instead_of_lean(_: str, path: Path) -> list[str]:
        text = path.read_text(encoding="utf-8")
        return [] if text == source or names[text] in accepted else ["1"]

    monkeypatch.setattr(check_lean, "error_lines", errors_instead_of_lean)
    assert check_lean.main([sys.executable]) == exit_code
    printed = capsys.readouterr().out.splitlines()
    assert [line.split(":")[0] for line in printed[:-1]] == ["bản đúng", *names.values()]
