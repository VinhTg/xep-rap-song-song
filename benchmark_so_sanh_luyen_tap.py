"""So sánh `--timed`, `--ladder` và solver của Khánh trên 100 test luyện tập phân tầng.

Mỗi nhóm trong bộ luyện tập góp 10 test, chọn bằng seed cố định. Trên mỗi test, ba solver chạy
tuần tự trên cùng máy, thứ tự xoay vòng giữa các test. Checker của repo chấm lại mọi đầu ra.
Bố trí lỗi hoặc quá 120 giây được tính 0 bộ và toàn bộ diện tích vải vào WA.
"""

import argparse
import hashlib
import json
import os
import random
import re
import statistics
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from validate_layout import validate_layout

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "Demo_Hackathon/luyen-tap-1000.zip"
SEED = 20261217
PER_GROUP = 10
LIMIT = 120
SOLVERS = ("timed", "ladder", "khanh")


def group_of(name):
    return re.sub(r"_\d+$", "", name)


def select_tests():
    with ZipFile(ARCHIVE) as archive:
        names = sorted(Path(n).stem for n in archive.namelist()
                       if n.startswith("luyen-tap/train/") and n.endswith(".json"))
    groups = defaultdict(list)
    for name in names:
        groups[group_of(name)].append(name)
    rng = random.Random(SEED)
    return sorted(name for group in sorted(groups) for name in rng.sample(groups[group], PER_GROUP))


def measure(command, directory, data):
    directory.mkdir()
    source, target = directory / "input.json", directory / "output.json"
    source.write_bytes(data)
    problem = json.loads(data)
    paths = ["--input", str(source), "--output", str(target)] if command[-1] == "--named" else [str(source), str(target)]
    command = [part for part in command if part != "--named"]
    started = perf_counter()
    try:
        run = subprocess.run([*command, *paths], cwd=directory, capture_output=True, timeout=LIMIT + 5)
    except subprocess.TimeoutExpired:
        run = None
    seconds = perf_counter() - started
    result = {"valid": False, "n": 0, "WA": problem["L"] * problem["W"], "utilization_pct": 0.0}
    if run is None or seconds >= LIMIT:
        result["error"] = "timeout"
    elif run.returncode:
        result.update(error="solver_exit", returncode=run.returncode)
        print(run.stderr.decode(errors="replace")[-2000:], file=sys.stderr)
    else:
        try:
            result = validate_layout(problem, json.loads(target.read_bytes()))
        except (OSError, ValueError) as error:
            result.update(error="invalid_output", detail=str(error))
    return {"seconds": round(seconds, 3), **result}


def run_part(part, parts, khanh_python, khanh_repo, output, budget):
    commands = {
        "timed": [sys.executable, str(ROOT / "solve_layout.py"), "--timed"],
        "ladder": [sys.executable, str(ROOT / "solve_layout.py"), "--ladder"],
        "khanh": [str(khanh_python), str(khanh_repo / "solver/solve.py"), "--budget", str(budget), "--named"],
    }
    tests = select_tests()
    with ZipFile(ARCHIVE) as archive, output.open("x", encoding="utf-8") as log:
        for index in range(part - 1, len(tests), parts):
            name = tests[index]
            data = archive.read(f"luyen-tap/train/{name}.json")
            row = {"test": name, "group": group_of(name), "input_sha256": hashlib.sha256(data).hexdigest(),
                   "cpus": os.cpu_count()}
            order = SOLVERS[index % 3:] + SOLVERS[:index % 3]
            with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
                for solver in order:
                    row[solver] = measure(commands[solver], Path(temp) / solver, data)
            print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
            print(name, *(f"{s}={row[s]['n']}" for s in SOLVERS), flush=True)


def vi(value, digits=0):
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def report(parts, output, url):
    rows = sorted((json.loads(line) for part in parts.rglob("*.jsonl")
                   for line in part.read_text(encoding="utf-8").splitlines()), key=lambda row: row["test"])
    tests = select_tests()
    if [row["test"] for row in rows] != tests:
        raise ValueError(f"Cần đủ {len(tests)} test, mỗi test một lần; có {len(rows)} dòng")
    with ZipFile(ARCHIVE) as archive:
        for row in rows:
            if hashlib.sha256(archive.read(f"luyen-tap/train/{row['test']}.json")).hexdigest() != row["input_sha256"]:
                raise ValueError(f"Sai mã băm đầu vào của {row['test']}")
    output.mkdir(parents=True, exist_ok=True)
    (output / "so-sanh-luyen-tap-100.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")

    def column(solver, metric):
        return metric([row[solver] for row in rows])

    lines = ["# So sánh 3 solver trên 100 test luyện tập phân tầng", "",
             f"[Lượt chạy]({url}). 10 test mỗi nhóm, seed {SEED}. Ba solver chạy tuần tự trên cùng runner "
             "cho mỗi test. Bố trí lỗi hoặc quá 120 giây tính 0 bộ và WA bằng diện tích vải.", "",
             "| Chỉ số | `--timed` | `--ladder` | Khánh |", "| --- | ---: | ---: | ---: |"]
    metrics = (("Hợp lệ", lambda c: f"{sum(r['valid'] for r in c)}/{len(c)}"),
               ("Quá hạn", lambda c: str(sum(r.get('error') == 'timeout' for r in c))),
               ("Tổng số bộ", lambda c: vi(sum(r['n'] for r in c))),
               ("Tổng WA (mm²)", lambda c: vi(sum(r['WA'] for r in c), 0)),
               ("Thời gian trung vị (s)", lambda c: vi(statistics.median(r['seconds'] for r in c), 1)),
               ("Thời gian lâu nhất (s)", lambda c: vi(max(r['seconds'] for r in c), 1)))
    lines += [f"| {label} | " + " | ".join(column(s, m) for s in SOLVERS) + " |" for label, m in metrics]
    lines += ["", "## WA theo nhóm (triệu mm², thấp hơn là tốt hơn)", "",
              "| Nhóm | `--timed` | `--ladder` | Khánh |", "| --- | ---: | ---: | ---: |"]
    for group in sorted({row["group"] for row in rows}):
        part = [row for row in rows if row["group"] == group]
        lines.append(f"| {group} | " + " | ".join(vi(sum(r[s]['WA'] for r in part) / 1e6, 1) for s in SOLVERS) + " |")
    lines += ["", "## Thắng / hòa / thua theo số bộ trên cùng test", ""]
    for i, a in enumerate(SOLVERS):
        for b in SOLVERS[i + 1:]:
            d = [row[a]["n"] - row[b]["n"] for row in rows]
            lines.append(f"- `{a}` so với `{b}`: {sum(x > 0 for x in d)} / {d.count(0)} / {sum(x < 0 for x in d)}")
    (output / "so-sanh-luyen-tap-100.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_subparsers(dest="mode", required=True)
    listing = mode.add_parser("list")
    run = mode.add_parser("run")
    run.add_argument("part", type=int)
    run.add_argument("parts", type=int)
    run.add_argument("khanh_python", type=Path)
    run.add_argument("khanh_repo", type=Path)
    run.add_argument("output", type=Path)
    run.add_argument("--budget", type=int, default=LIMIT, help="ngân sách truyền cho solver của Khánh")
    merge = mode.add_parser("report")
    merge.add_argument("parts", type=Path)
    merge.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.mode == "list":
        print("\n".join(select_tests()))
    elif args.mode == "run":
        run_part(args.part, args.parts, args.khanh_python, args.khanh_repo.resolve(), args.output, args.budget)
    else:
        report(args.parts, args.output, os.environ.get("RUN_URL", "local"))
