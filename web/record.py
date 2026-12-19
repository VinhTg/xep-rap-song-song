"""Ghi dữ liệu thật cho trang giới thiệu: một lượt BOLT xếp set_000000 và kết quả 1.000 test trong repo BOLT.

    python web/record.py              # mất khoảng 2 phút, ghi vào web/static/data/
    python web/record.py --benchmark  # chỉ ghi lại kết quả 1.000 test

Mỗi lượt tìm kiếm cho kết quả hơi khác. Nhịp "cách làm" trong index.html và `tileSets` trong landing.js
trích số của lượt đang lưu (quét lưới 28 bộ, ô 5 bộ dài 967 mm lặp 5 lần rồi thêm ô 6 bộ), nên ghi lại thì sửa theo.
"""

import json
import math
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
sys.path.insert(0, str(ROOT))

from validate_layout import read_problem  # noqa: E402

ARCHIVE = ROOT / "Demo_Hackathon/ITHackathon-train-74dc598.zip"
BENCHMARK = ROOT.parent / "ITHackPackingSolver/results/hybrid/full5010/rows.jsonl"  # Bản clone repo BOLT, đặt cạnh repo này.
RECORDED = "set_000000"
CHOICES = ("set_000000", "set_000215", "set_000653", "set_000836")  # Bốn bộ rập ở cuối trang giới thiệu.


def read_train(name):
    with ZipFile(ARCHIVE) as archive:
        return json.loads(archive.read(next(p for p in archive.namelist() if p.endswith(f"/train/{name}.json"))))


def to_poses(problem, solution):
    """Nén mỗi mảnh thành [loại, bộ, góc, x, y]: xoay quanh gốc cục bộ rồi dời."""
    types = {piece["id"]: (index, piece) for index, piece in enumerate(problem["pieces"])}
    poses = []
    for placement in solution["placements"]:
        index, piece = types[placement["piece_id"]]
        if "center" in placement:
            poses.append([index, placement["set_id"], 0, *placement["center"]])
            continue
        source, target = piece["vertices"], placement["vertices"]
        a = max(range(len(source)), key=lambda i: math.dist(source[0], source[i]))
        angle = (math.atan2(target[a][1] - target[0][1], target[a][0] - target[0][0])
                 - math.atan2(source[a][1] - source[0][1], source[a][0] - source[0][0]))
        x, y = source[0]
        poses.append([index, placement["set_id"], round(angle, 13),
                      round(target[0][0] - x * math.cos(angle) + y * math.sin(angle), 9),
                      round(target[0][1] - x * math.sin(angle) - y * math.cos(angle), 9)])
    return poses


def run(problem, mode):
    worker = subprocess.Popen([sys.executable, str(WEB / "worker.py"), mode], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True, encoding="utf-8")
    worker.stdin.write(json.dumps(problem))
    worker.stdin.close()
    events = []
    for line in worker.stdout:
        event = json.loads(line)
        print(mode, event["t"], event.get("line") or event["report"], flush=True)
        if "solution" in event:
            event["poses"] = to_poses(problem, event.pop("solution"))
        events.append(event)
    if worker.wait() or events[-1]["event"] != "done":
        raise SystemExit(f"Lượt {mode} dừng giữa chừng.")
    return events


def write(name, data):
    (WEB / "static/data" / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rows = sorted((row for row in map(json.loads, BENCHMARK.open(encoding="utf-8")) if row["part"] == "BTC1000"),
                  key=lambda row: row["case_id"])
    assert [row["case_id"] for row in rows] == [f"set_{i:06d}" for i in range(1000)]
    tests = []
    for row in rows:
        length, width, pieces = read_problem(read_train(row["case_id"]))
        ceiling = math.floor(length * width / math.fsum(p.area * p.quantity for p in pieces.values()) + 1e-9)
        tests.append([row["n"], round(100 * row["utilization"], 2), ceiling])
    write("benchmark.json", {
        "tests": tests, "sets": sum(row["n"] for row in rows),
        "utilization": 100 * sum(row["utilization"] for row in rows) / len(rows),
        "passed": sum(row["valid"] and row["wall_s"] <= 120 for row in rows),
    })
    write("choices.json", [{"name": name, "input": read_train(name)} for name in CHOICES])

    if "--benchmark" in sys.argv:
        return

    problem = read_train(RECORDED)
    shelf, fast, timed = (run(problem, mode) for mode in ("shelf", "fast", "bolt"))
    write("recorded.json", {"name": RECORDED, "input": problem, "shelf": shelf[-1], "maxrects": fast[-1], "timed": timed})


if __name__ == "__main__":
    main()
