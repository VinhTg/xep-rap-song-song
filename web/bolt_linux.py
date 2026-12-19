"""Phía Linux của web/bolt.py: chạy BOLT đóng băng và gửi các bố trí tạm mà nó ghi ra đĩa.

Đọc một dòng JSON đề từ stdin, in mỗi sự kiện thành một dòng JSON. stdin đóng sớm nghĩa là web đã dừng lượt xếp.
"""

import json
import os
import signal
import subprocess
import sys
import threading
from pathlib import Path
from tempfile import TemporaryDirectory

import psutil

ENTRY = "/opt/bolt/repo/experiments/hybrid_v1/run.py"
# Tệp kết quả tạm trong thư mục làm việc của BOLT (xem frozen/compare.py) và nhánh đã ghi ra nó.
SNAPSHOTS = {"tile.json": "2B", "H_base/g2.json": "2A", "H_base/H_base.json": "2A", "H_ext.json": "2A"}
METRICS = ("H_base/g2.metrics.json", "H_base/H_base.metrics.json")  # 2A ghi một trong hai khi chạy xong.


def emit(**event):
    try:
        print(json.dumps(event, ensure_ascii=False, separators=(",", ":")), flush=True)
    except OSError:
        pass  # Web đã đóng; luồng canh stdin lo việc dọn.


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


def share_cores(problem):
    """Cách frozen/compare.py chia ba lõi cho hai nhánh."""
    pieces = sum(piece["quantity"] for piece in problem["pieces"])
    vertices = sum(len(piece.get("vertices", [])) * piece["quantity"] for piece in problem["pieces"])
    blocks = 2 if vertices > 1800 or pieces <= 8 else 1
    return {"cores": {"2A": blocks, "2B": 3 - blocks}, "pieces": pieces, "vertices": vertices}


def summarize_blocks(metrics):
    """Phần số đo của nhánh 2A mà nhật ký dùng."""
    log = metrics.get("log", {})
    opening, squeeze = log.get("world2") or {}, log.get("m790") or {}
    after = metrics.get("excess_n1_after_c2r1")
    trial = None
    if after is not None:  # Có dải n + 1 bộ để thử.
        trial = {"target": metrics["n_after_c2r1"] + 1, "before": opening.get("excess", after), "after": after,
                 "opened": bool(opening.get("entered")), "squeezed": bool(squeeze.get("activated")),
                 "adopted": bool(squeeze.get("adopted"))}
    return {"n": metrics.get("n_final"), "source": metrics.get("source"), "baseline": log.get("baseline", {}).get("n"),
            "afterJoin": metrics.get("n_after_c2r1"), "trial": trial,
            "blocks": [{"k": block["k"], "length": block["length"]} for block in log.get("blocks", [])]}


def stop(solver):
    """Dừng BOLT cùng nhánh 2B, vốn chạy trong phiên riêng nên không chết theo."""
    try:
        children = psutil.Process(solver.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        return
    for process in [*children, solver]:
        try:
            process.kill()
        except (psutil.NoSuchProcess, ProcessLookupError):
            pass


def stop_when_abandoned(solver, done):
    sys.stdin.buffer.read()
    if not done.is_set():
        stop(solver)


def read_json(path):
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError):  # Chưa có, hoặc BOLT đang ghi dở.
        return None


def main():
    # Web dừng lượt xếp thì WSL gửi SIGHUP; phải sống tiếp để dọn các tiến trình con.
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    problem = sys.stdin.buffer.readline()
    pick_cores()
    with TemporaryDirectory(prefix="bolt-web-", ignore_cleanup_errors=True) as folder:
        home = Path(folder)
        (home / "input.json").write_bytes(problem)
        # compare.py in mọi thứ vào stdout; chuyển sang stderr để stdout chỉ có sự kiện.
        solver = subprocess.Popen([sys.executable, "-B", ENTRY, "--input", str(home / "input.json"), "--output", str(home / "output.json"), "--variant", "time-guard"],
                                  stdin=subprocess.DEVNULL, stdout=sys.stderr, env={**os.environ, "TMPDIR": folder, "TILE_DEBUG": "1"})
        done = threading.Event()
        watcher = threading.Thread(target=stop_when_abandoned, args=(solver, done), daemon=True)
        watcher.start()

        seen, position, started = {}, 0, False
        while True:
            try:
                solver.wait(0.25)
            except subprocess.TimeoutExpired:
                pass
            for work in home.glob("bolt-hybrid-*"):
                # Nhật ký nhánh ô đọc trước bố trí, vì BOLT ghi lý do rồi mới ghi kết quả.
                try:
                    with (work / "out/tile.log").open("rb") as source:
                        source.seek(position)
                        chunk = source.read()
                except OSError:
                    continue
                if not started:  # compare.py tạo tệp này đúng lúc khởi động hai nhánh.
                    started = True
                    emit(start=share_cores(json.loads(problem)))
                complete = chunk.rfind(b"\n") + 1
                position += complete
                for line in chunk[:complete].decode("utf-8", "replace").splitlines():
                    emit(log=line)
                for name, branch in SNAPSHOTS.items():
                    path = work / name
                    try:
                        stamp = path.stat().st_mtime_ns
                    except OSError:
                        continue
                    if seen.get(name) == stamp or (solution := read_json(path)) is None:
                        continue
                    seen[name] = stamp
                    emit(solution=solution, branch=branch)
                for name in METRICS:
                    if name not in seen and (metrics := read_json(work / name)) is not None:
                        seen[name] = True
                        emit(branch_a=summarize_blocks(metrics))
            if solver.poll() is not None:
                break
        if solver.returncode:
            watcher.join(5)  # Web dừng lượt xếp: chờ dọn hết tiến trình con rồi mới thoát.
            return solver.returncode
        done.set()
        final = read_json(home / "output.json")
        details = (read_json(home / "output.metrics.json") or {}).get("details", {})
        emit(final=final, choice={
            "a": details["u_n"] if details.get("u_ok") else None, "b": details["tile_n"] if details.get("tile_ok") else None,
            "winner": "2B" if details.get("winner") == "tile" else "2A", "cut": details.get("tile_rc") == "cut", "stopped": details.get("u_status") == "TIMEOUT",
            "source": None if any(details.get(key, {}).get("adopted") for key in ("tail", "extension")) else details.get("source")})
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    code = main()
    os._exit(code)  # Luồng canh stdin còn đang chờ đọc; thoát bình thường sẽ treo ở đó.
