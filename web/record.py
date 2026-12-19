"""Ghi dữ liệu thật cho web: hai lượt BOLT và kết quả 1.000 test trong repo BOLT.

    python web/record.py              # mất khoảng 4 phút, ghi vào web/static/data/
    python web/record.py --benchmark  # chỉ ghi lại kết quả 1.000 test

story.json là sáu cảnh "cách làm" của trang giới thiệu, recorded.json là "Xem lượt đã ghi" ở bàn cắt.
Mỗi lượt tìm kiếm cho kết quả hơi khác, nên ghi lại story.json thì sửa số trong nhịp "cách làm" của index.html theo.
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

import bolt  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402

ARCHIVE = ROOT / "Demo_Hackathon/ITHackathon-train-74dc598.zip"
BENCHMARK = ROOT.parent / "ITHackPackingSolver/results/hybrid/full5010/rows.jsonl"  # Bản clone repo BOLT, đặt cạnh repo này.
# Ở lượt đo 1.000 test, set_000125 quá giờ (120,86 giây). Chạy lại ba lần trên máy của nhóm đều kịp; lấy lần đầu.
# Trang giới thiệu ghi rõ việc chạy lại này.
RERUNS = ROOT / "docs/bolt-set_000125-chay-lai-2026-12-19.jsonl"
RECORDED = "set_000000"
STORY = "set_000107"  # Nhánh 2A ghép khối được 31 bộ rồi nén thêm một bộ.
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
        print(mode, event["t"], event["event"], event.get("line") or event.get("report", ""), flush=True)
        if "solution" in event:
            event["poses"] = to_poses(problem, event.pop("solution"))
        events.append(event)
    if worker.wait() or events[-1]["event"] != "done":
        raise SystemExit(f"Lượt {mode} dừng giữa chừng.")
    return events


def split_blocks(problem, solution, blocks):
    """Chia bố trí ghép khối về lại từng khối: BOLT đánh số bộ theo thứ tự khối, và chiều dài mỗi cỡ khối đã biết."""
    ends = {}
    for placement in solution["placements"]:
        xs = [x for x, _ in placement["vertices"]]
        low, high = ends.get(placement["set_id"], (math.inf, -math.inf))
        ends[placement["set_id"]] = min(low, *xs), max(high, *xs)
    sizes, first = [], min(ends)
    while first <= max(ends):
        for block in sorted(blocks, key=lambda block: -block["k"]):
            members = [ends.get(first + i) for i in range(block["k"])]
            if None not in members and abs(max(high for _, high in members) - min(low for low, _ in members) - block["length"]) < 1:
                sizes.append(block["k"])
                first += block["k"]
                break
        else:
            raise SystemExit("Không tách được bố trí thành các khối đã dựng.")
    return sizes


def record_story():
    """Sáu cảnh lấy từ một lượt BOLT: sơ đồ an toàn, một khối, ghép khối, nén dải, lặp ô, sơ đồ được chọn."""
    problem = read_train(STORY)
    layouts, branch_a, tile_log = {"2A": {}, "2B": {}}, None, None
    for event in bolt.solve(problem):
        if "solution" in event:
            report = validate_layout(problem, event["solution"])
            if report["valid"]:
                layouts[event["branch"]][report["n"]] = event["solution"]
            print(STORY, event["branch"], report["n"], report["valid"], flush=True)
        branch_a = event.get("branch_a", branch_a)
        if event.get("log", "").startswith("ô: "):
            tile_log = tile_log or event["log"]
    joined = layouts["2A"].get(branch_a["afterJoin"])
    if branch_a["source"] != "multi" or joined is None or not layouts["2B"]:
        raise SystemExit(f"Lượt này không có đủ các bước để kể: {branch_a}")
    sizes = split_blocks(problem, joined, branch_a["blocks"])
    block = {"placements": [placement for placement in joined["placements"] if placement["set_id"] <= sizes[0]]}
    scenes = [layouts["2A"][min(layouts["2A"])], block, joined, layouts["2A"][branch_a["n"]], layouts["2B"][max(layouts["2B"])], event["final"]]
    steps = []
    for solution in scenes:
        report = validate_layout(problem, solution)
        steps.append({"n": report["n"], "use": report["utilization_pct"], "poses": to_poses(problem, solution)})
    facts = {"blocks": branch_a["blocks"], "joined": sizes, "trial": branch_a["trial"], "tile": tile_log, "choice": event["choice"]}
    print(json.dumps(facts, ensure_ascii=False), [step["n"] for step in steps])
    write("story.json", {"name": STORY, "input": problem, "facts": facts, "steps": steps})


def write(name, data):
    (WEB / "static/data" / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rows = sorted((row for row in map(json.loads, BENCHMARK.open(encoding="utf-8")) if row["part"] == "BTC1000"),
                  key=lambda row: row["case_id"])
    assert [row["case_id"] for row in rows] == [f"set_{i:06d}" for i in range(1000)]
    rerun = json.loads(RERUNS.read_text(encoding="utf-8").splitlines()[0])
    late = next(row for row in rows if row["case_id"] == rerun["case_id"])
    assert late["timeout"] and late["sha256"] == rerun["source_sha256"]
    late.update(rerun)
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

    record_story()
    problem = read_train(RECORDED)
    write("recorded.json", {"name": RECORDED, "input": problem, "timed": run(problem, "bolt")})


if __name__ == "__main__":
    main()
