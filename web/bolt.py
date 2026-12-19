"""Gọi BOLT HYBRID V1 time-guard từ web. BOLT chỉ chạy trên Linux, nên trên Windows nó nằm trong WSL.

Cài bằng scripts/setup_bolt.sh. Mã BOLT ở repo riêng tư của nhóm, không chép vào repo này.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

DISTRO = "Ubuntu-24.04"
PYTHON = "/opt/bolt/venv/bin/python"  # Cùng đường dẫn trong scripts/setup_bolt.sh.
READY = "/opt/bolt/ready-time-guard"  # Bản cài cũ chưa có time-guard nên không tính là sẵn sàng.
RUNNER = Path(__file__).resolve().with_name("bolt_linux.py")
MISSING = ("Chưa cài BOLT bản mới nhất. Cài theo mục \"Chạy web bằng BOLT\" trong README, "
           "hoặc mở web bằng thuật toán cũ: python web/server.py --solver cu")


def command(*args):
    return ["wsl.exe", "-d", DISTRO, "--exec", *args] if os.name == "nt" else list(args)


def ready():
    try:
        return subprocess.run(command("test", "-f", READY), capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def linux_path(path):
    return f"/mnt/{path.drive[0].lower()}{path.as_posix()[2:]}" if os.name == "nt" else str(path)


def solve(problem):
    """Trả các sự kiện của bolt_linux.py: start, log, solution kèm branch, branch_a và cuối cùng là final kèm choice."""
    process = subprocess.Popen(command(PYTHON, linux_path(RUNNER)), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               start_new_session=os.name != "nt")
    # stdin để mở suốt lượt chạy: web bị dừng thì stdin đóng, và phía Linux tự dọn mọi tiến trình con.
    process.stdin.write(json.dumps(problem).encode() + b"\n")
    process.stdin.flush()
    finished = False
    for line in process.stdout:
        event = json.loads(line)
        finished = finished or "final" in event
        yield event
    process.stdin.close()
    if process.wait() or not finished:
        raise RuntimeError(f"BOLT dừng với mã {process.returncode}. {'' if ready() else MISSING}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("BOLT đã sẵn sàng." if ready() else MISSING)
