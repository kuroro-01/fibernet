"""Mở API và giao diện FiberNet bằng một lệnh: python scripts/run_app.py"""
from __future__ import annotations

import argparse
import http.client
import signal
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
STARTUP_SECONDS = 120
STOP_SECONDS = 5


class Service(NamedTuple):
    """Một dịch vụ cần mở; command là phần đứng sau `python -m`."""

    name: str
    port: int
    health_path: str
    command: list[str]


API = Service(
    "API", 8000, "/health",
    ["uvicorn", "fibernet_api.main:app", "--host", HOST, "--port", "8000"],
)
UI = Service(
    "Giao diện", 8501, "/_stcore/health",
    ["streamlit", "run", "src/fibernet_ui/app.py", "--server.address", HOST, "--server.port", "8501"],
)

Running = list[tuple[Service, subprocess.Popen[bytes]]]


def port_is_busy(port: int) -> bool:
    """Có chương trình nào đang nghe ở cổng này không."""
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex((HOST, port)) == 0


def responds(service: Service) -> bool:
    """Dịch vụ đã trả HTTP 200 ở đường dẫn kiểm tra chưa."""
    connection = http.client.HTTPConnection(HOST, service.port, timeout=2)
    try:
        connection.request("GET", service.health_path)
        return connection.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def find_stopped(running: Running) -> str | None:
    """Trả về lời báo lỗi nếu có tiến trình đã dừng, ngược lại None."""
    for service, process in running:
        if process.poll() is not None:
            return (
                f"{service.name} đã dừng (mã thoát {process.returncode}). Xem lỗi ở các dòng phía trên.\n"
                'Nếu ở đó có chữ "No module named", hãy bật môi trường ảo (cách làm ở README) rồi chạy lại.\n'
                'Vẫn báo như vậy thì cài thư viện: python -m pip install -e ".[dev]"'
            )
    return None


def wait_until_ready(running: Running) -> str | None:
    """Chờ mọi dịch vụ trả lời; trả về lời báo lỗi nếu có tiến trình dừng hoặc quá hạn."""
    deadline = time.monotonic() + STARTUP_SECONDS
    waiting = [service for service, _ in running]
    while waiting:
        if error := find_stopped(running):
            return error
        if time.monotonic() > deadline:
            names = ", ".join(service.name for service in waiting)
            return f"Quá {STARTUP_SECONDS} giây vẫn chưa có trả lời từ: {names}."
        waiting = [service for service in waiting if not responds(service)]
        time.sleep(0.2)
    return None


def stop(running: Running) -> None:
    """Tắt mọi tiến trình con; tiến trình nào không chịu tắt thì buộc dừng."""
    for received in (signal.SIGINT, signal.SIGTERM):
        signal.signal(received, signal.SIG_IGN)  # tín hiệu tới lần nữa không được cắt ngang việc dọn
    for _, process in running:
        process.terminate()
    for _, process in running:
        try:
            process.wait(timeout=STOP_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main() -> int:
    # Trước Python 3.15, Windows dùng bảng mã cũ khi đầu ra không phải cửa sổ lệnh (Git Bash, ghi ra tệp): in dấu là sập.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Mở API và giao diện FiberNet cùng lúc.")
    parser.add_argument("--no-browser", action="store_true", help="không tự mở trình duyệt")
    no_browser: bool = parser.parse_args().no_browser

    busy = [service for service in (API, UI) if port_is_busy(service.port)]
    for service in busy:
        print(
            f"Cổng {service.port} ({service.name}) đang bận, có thể FiberNet đang chạy ở cửa sổ khác. "
            "Hãy tắt chương trình đang dùng cổng này rồi chạy lại.",
            file=sys.stderr,
        )
    if busy:
        return 1

    signal.signal(signal.SIGTERM, signal.default_int_handler)  # bị kill thì cũng dọn như khi nhấn Ctrl+C
    running: Running = []
    error: str | None = None
    try:
        for service in (API, UI):
            command = [sys.executable, "-m", *service.command]
            running.append((service, subprocess.Popen(command, cwd=ROOT)))
        error = wait_until_ready(running)
        if error is None:
            print("\nFiberNet đã sẵn sàng. Nhấn Ctrl+C để tắt cả hai.")
            for service in (UI, API):
                print(f"  {service.name}: http://{HOST}:{service.port}", flush=True)
            if not no_browser:
                webbrowser.open(f"http://{HOST}:{UI.port}")
        while error is None:
            time.sleep(0.5)
            error = find_stopped(running)
    except KeyboardInterrupt:
        print("\nĐang tắt API và giao diện...", flush=True)
    finally:
        stop(running)

    if error is not None:
        print(f"\n{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
