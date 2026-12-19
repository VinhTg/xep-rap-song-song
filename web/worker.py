"""Tiến trình con của web: đọc đề từ stdin, chạy bộ giải và in mỗi sự kiện thành một dòng JSON.

    python web/worker.py bolt|timed|fast|shelf < de.json
"""

from time import perf_counter

STARTED = perf_counter()

import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from solve_layout import solve_with_report  # noqa: E402
from validate_layout import validate_layout  # noqa: E402

OUTPUT_LOCK = Lock()


def emit(kind, **data):
    with OUTPUT_LOCK:
        print(json.dumps({"event": kind, "t": round(perf_counter() - STARTED, 3), **data}, separators=(",", ":")), flush=True)


def follow(path, stop):
    """Chuyển từng dòng nhật ký của thuật toán ghép ô thành sự kiện `log`."""
    position, finished = 0, False
    while not finished:
        finished = stop.wait(0.25)
        if path.exists():
            with path.open("rb") as source:
                source.seek(position)
                chunk = source.read()
            complete = chunk.rfind(b"\n") + 1  # Dòng đang ghi dở để lần đọc sau.
            position += complete
            for line in chunk[:complete].decode("utf-8").splitlines():
                emit("log", line=line)


def solve_timed_with_log(problem, improved):
    from algorithms.timed_layout import solve_timed

    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = Path(folder) / "tile.log"
        os.environ["TILE_LOG"] = str(path)
        stop = Event()
        reader = Thread(target=follow, args=(path, stop))
        reader.start()
        try:
            return solve_timed(problem, started=STARTED, on_improvement=improved)
        finally:
            stop.set()
            reader.join()


def solve_bolt(problem, improved):
    """Chạy BOLT và chấm lại từng bố trí bằng checker của web."""
    import bolt

    best = {}
    for event in bolt.solve(problem):
        if "log" in event:
            emit("log", line=event["log"])
        elif "start" in event:
            emit("start", **event["start"])
        elif "branch_a" in event:
            emit("branch_a", **event["branch_a"])
        else:
            final = "final" in event
            solution, branch = event["final" if final else "solution"], event["choice"]["winner"] if final else event["branch"]
            report = {**validate_layout(problem, solution), "step": {"name": "bolt", "branch": branch}}
            if report["valid"] and report["n"] > best.get(branch, 0):
                best[branch] = report["n"]
                emit("branch", branch=branch, n=report["n"])
            improved((solution, report))
    return (solution, report), event["choice"]


def named(step, result):
    """Ghi bước đã tìm ra bố trí, cùng dạng với bộ giải 120 giây."""
    return result[0], {**result[1], "step": {"name": step}}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    problem = json.loads(sys.stdin.buffer.read())
    mode = sys.argv[1]
    best, extra = -1, {}

    def improved(candidate):
        nonlocal best
        solution, report = candidate
        if report["valid"] and report["n"] > best:
            best = report["n"]
            emit("solution", solution=solution, report=report)

    if mode == "bolt":
        result, choice = solve_bolt(problem, improved)
        extra = {"choice": choice}
    elif mode == "timed":
        result = solve_timed_with_log(problem, improved)
    else:
        result = named("shelf", solve_with_report(problem))
        if mode == "fast":
            from algorithms.maxrects_layout import solve_maxrects

            improved(result)
            result = max(result, named("maxrects", solve_maxrects(problem)), key=lambda candidate: candidate[1]["n"])
    improved(result)
    emit("done", solution=result[0], report=result[1], seconds=round(perf_counter() - STARTED, 3), **extra)


if __name__ == "__main__":
    main()
