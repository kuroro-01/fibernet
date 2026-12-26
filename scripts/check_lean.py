"""Thử xem chứng minh Lean có bắt được mã sai không: cố ý viết sai hợp–tìm rồi đòi Lean từ chối.

    python scripts/check_lean.py                         # dùng lệnh lean trong PATH
    python scripts/check_lean.py <đường dẫn tới lean>

Biên dịch `lean/UnionFind.lean`, rồi từng bản sửa ở thư mục tạm; tệp trong kho không bị đụng tới. Sáu bản sai phải
bị từ chối. Bản thứ bảy đổi chiều so sánh size, chỉ ảnh hưởng tốc độ chứ không sai, nên phải biên dịch được. Nhờ
bản này mới biết các bản kia bị từ chối là do chỗ viết sai, không phải do cách thử.

Mã thoát 0 khi mọi bản cho đúng kết quả phải có, khác 0 khi có bản cho kết quả khác.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

SOURCE = Path(__file__).resolve().parents[1] / "lean" / "UnionFind.lean"
LEAN_VERSION = "4.37.1"  # đúng bản trong .github/workflows/ci.yml; tests/test_check_lean.py so hai nơi


class Variant(NamedTuple):
    """Một chỗ sửa trong tệp Lean; compiles là kết quả phải có."""

    name: str
    original: str
    changed: str
    compiles: bool = False


ATTACH_ROOT = "parent := s.parent.set small.val big small.isLt"
VARIANTS = [
    Variant("gắn nhầm gốc", ATTACH_ROOT, "parent := s.parent.set small.val small small.isLt"),
    Variant("gắn ngược chiều", ATTACH_ROOT, "parent := s.parent.set big.val small big.isLt"),
    Variant("quên cộng size", "(s.size[big] + s.size[small]) big.isLt", "(s.size[big]) big.isLt"),
    Variant("hợp đỉnh thay vì gốc", "else (fb.1.link fa.2 fb.2 ", "else (fb.1.link a fb.2 "),
    Variant("quên giảm components", "components := s.components - 1", "components := s.components"),
    Variant("bỏ nén đường đi", "(s.compress (s.root x) x rfl, s.root x)", "(s, s.root x)"),
    Variant("đổi chiều so sánh size", "fb.1.size[fa.2] < fb.1.size[fb.2] then",
            "fb.1.size[fb.2] < fb.1.size[fa.2] then", compiles=True),
]


def change_source(source: str, variant: Variant) -> str:
    """Thay đúng một chỗ. Không khớp đúng một chỗ thì bản sửa không còn như tên gọi của nó, nên dừng."""
    count = source.count(variant.original)
    if count != 1:
        sys.exit(
            f"Bản '{variant.name}': đoạn cần thay xuất hiện {count} lần trong {SOURCE}, phải đúng 1 lần:\n"
            f"  {variant.original}\n"
            "Tệp Lean đã đổi thì sửa lại VARIANTS trong scripts/check_lean.py."
        )
    return source.replace(variant.original, variant.changed)


def error_lines(lean: str, path: Path) -> list[str]:
    """Biên dịch một tệp, cảnh báo cũng tính là lỗi. Trả về số dòng của từng lỗi; rỗng là biên dịch được."""
    try:
        done = subprocess.run([lean, "-DwarningAsError=true", str(path)], capture_output=True, text=True,
                              encoding="utf-8", check=False)
    except OSError as error:
        sys.exit(f"Không chạy được {lean}: {error}. Kiểm tra lại đường dẫn tới lệnh lean.")
    if done.returncode == 0:
        return []
    lines = re.findall(r"^.+:(\d+):\d+: error", done.stdout, re.MULTILINE)
    if not lines:  # Lean cũng thoát mã 1 khi không đọc được tệp: như vậy chưa phải là bác bỏ bản sai
        sys.exit(f"{lean} dừng với mã {done.returncode} mà không chỉ ra lỗi ở dòng nào:\n{done.stdout}{done.stderr}")
    return lines


def main(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Đòi Lean từ chối các bản hợp–tìm cố ý viết sai.")
    parser.add_argument("lean", nargs="?", default="lean", help="đường dẫn tới lệnh lean; bỏ trống thì tìm trong PATH")
    command: str = parser.parse_args(arguments).lean
    lean = shutil.which(command)
    if lean is None:
        sys.exit(
            f"Không tìm thấy lệnh {command}. Cần Lean {LEAN_VERSION}, đúng bản mà CI dùng:\n"
            f"1. Tải tệp cho máy của bạn ở https://github.com/leanprover/lean4/releases/tag/v{LEAN_VERSION} rồi giải nén.\n"
            "2. Chạy lại: python scripts/check_lean.py <thư mục vừa giải nén>/bin/lean"
        )
    try:
        source = SOURCE.read_text(encoding="utf-8")
    except (OSError, ValueError) as error:
        sys.exit(f"Không đọc được {SOURCE}: {error}. Lấy lại tệp này từ fibernet.zip, hoặc chạy "
                 f"`git restore lean/{SOURCE.name}` nếu tải bằng Git.")
    changed = [change_source(source, variant) for variant in VARIANTS]  # soát đủ các bản rồi mới biên dịch

    if lines := error_lines(lean, SOURCE):
        sys.exit(
            f"bản đúng: Lean báo lỗi ở dòng {', '.join(lines)} của {SOURCE}.\n"
            f"Chứng minh viết cho Lean {LEAN_VERSION}. Xem bản đang dùng bằng lệnh: {lean} --version"
        )
    print("bản đúng: biên dịch được", flush=True)

    unexpected = 0
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / SOURCE.name
            for variant, text in zip(VARIANTS, changed):
                path.write_text(text, encoding="utf-8")
                lines = error_lines(lean, path)
                result = f"bị từ chối, lỗi ở dòng {', '.join(lines)}" if lines else "biên dịch được"
                as_expected = variant.compiles == (not lines)
                unexpected += not as_expected
                print(f"{variant.name}: {result}{'' if as_expected else ' (KHÁC KẾT QUẢ PHẢI CÓ)'}", flush=True)
    except OSError as error:
        sys.exit(f"Không ghi được bản sửa vào thư mục tạm: {error}. Kiểm tra quyền ghi và dung lượng đĩa.")
    print(f"CHƯA ĐẠT: {unexpected} bản cho kết quả khác." if unexpected else "ĐẠT: mọi bản cho đúng kết quả phải có.")
    return 1 if unexpected else 0


if __name__ == "__main__":
    # Trước Python 3.15, Windows dùng bảng mã cũ khi đầu ra không phải cửa sổ lệnh: in dấu là sập (như run_app.py).
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
