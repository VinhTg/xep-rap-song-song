"""Phía Linux của web/bolt.py: chạy BOLT đóng băng và gửi các bố trí tạm mà nó ghi ra đĩa.

Đọc một dòng JSON đề từ stdin, in mỗi sự kiện thành một dòng JSON. stdin đóng sớm nghĩa là web đã dừng lượt xếp.
"""

import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from tempfile import TemporaryDirectory

import psutil

ENTRY = "/opt/bolt/repo/experiments/hybrid_v1/run.py"
# Tệp kết quả tạm trong thư mục làm việc của BOLT (xem frozen/compare.py) và nhánh đã ghi ra nó.
SNAPSHOTS = {"tile.json": "bolt_tiles", "H_base/g2.json": "bolt_blocks", "H_base/H_base.json": "bolt_blocks",
             "H_ext.json": "bolt_blocks"}


def emit(**event):
    print(json.dumps(event, ensure_ascii=False, separators=(",", ":")), flush=True)


def pick_cores():
    """BOLT lấy ba CPU đầu tiên được cấp; chọn mỗi nhân thật một luồng để chúng không chen nhau."""
    threads = sorted(os.sched_getaffinity(0))
    cores = {}
    for cpu in threads:
        topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        try:
            key = (topology / "physical_package_id").read_text(), (topology / "core_id").read_text()
        except OSError:
            return
        cores.setdefault(key, cpu)
    if len(cores) >= 3:
        os.sched_setaffinity(0, sorted(cores.values())[:3])


def stop_when_abandoned(solver, done):
    sys.stdin.buffer.read()
    if done.is_set():
        return
    try:
        children = psutil.Process(solver.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        children = []
    for process in [solver, *children]:
        try:
            process.kill()
        except (psutil.NoSuchProcess, ProcessLookupError):
            pass


def read_json(path):
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError):  # Chưa có, hoặc BOLT đang ghi dở.
        return None


def main():
    problem = sys.stdin.buffer.readline()
    pick_cores()
    with TemporaryDirectory(prefix="bolt-web-") as folder:
        home = Path(folder)
        (home / "input.json").write_bytes(problem)
        # compare.py in mọi thứ vào stdout; chuyển sang stderr để stdout chỉ có sự kiện.
        solver = subprocess.Popen([sys.executable, "-B", ENTRY, "--input", str(home / "input.json"), "--output", str(home / "output.json")],
                                  stdin=subprocess.DEVNULL, stdout=sys.stderr, env={**os.environ, "TMPDIR": folder, "TILE_DEBUG": "1"})
        done = threading.Event()
        threading.Thread(target=stop_when_abandoned, args=(solver, done), daemon=True).start()

        seen, position = {}, 0
        while True:
            try:
                solver.wait(0.5)
            except subprocess.TimeoutExpired:
                pass
            for work in home.glob("bolt-hybrid-*"):
                for name, step in SNAPSHOTS.items():
                    path = work / name
                    try:
                        stamp = path.stat().st_mtime_ns
                    except OSError:
                        continue
                    if seen.get(name) == stamp or (solution := read_json(path)) is None:
                        continue
                    seen[name] = stamp
                    emit(solution=solution, step=step)
                try:
                    with (work / "out/tile.log").open("rb") as source:
                        source.seek(position)
                        chunk = source.read()
                except OSError:
                    continue
                complete = chunk.rfind(b"\n") + 1
                position += complete
                for line in chunk[:complete].decode("utf-8", "replace").splitlines():
                    emit(log=line)
            if solver.poll() is not None:
                break
        done.set()
        if solver.returncode:
            return solver.returncode
        final = read_json(home / "output.json")
        metrics = read_json(home / "output.metrics.json") or {}
        winner = "bolt_tiles" if metrics.get("details", {}).get("winner") == "tile" else "bolt_blocks"
        emit(final=final, step=winner, seconds=metrics.get("wall_s"))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    code = main()
    sys.stdout.flush()
    os._exit(code)  # Luồng canh stdin còn đang chờ đọc; thoát bình thường sẽ treo ở đó.
