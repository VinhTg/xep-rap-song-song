"""Chạy và chấm CLI có hạn giờ trên bộ huấn luyện của ban tổ chức."""

import argparse
import json
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from validate_layout import validate_layout


def measure(name, data, solver, directory):
    source = directory / f"{name}.json"
    output = directory / f"{name}.out.json"
    source.write_bytes(data)
    cmd = [sys.executable, str(solver), "--timed", str(source), str(output)]
    started = perf_counter()
    try:
        run = subprocess.run(cmd, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        run = None
    seconds = perf_counter() - started
    problem = json.loads(data)
    if run is None or seconds >= 120:
        checked = {"valid": False, "n": 0, "WA": problem["L"] * problem["W"], "error": "timeout"}
    elif run.returncode:
        checked = {"valid": False, "n": 0, "WA": problem["L"] * problem["W"],
                   "error": run.stderr.decode(errors="replace")}
    else:
        checked = validate_layout(problem, json.loads(output.read_bytes()))
        if run.stderr and b"Traceback" in run.stderr:
            checked["worker_error"] = run.stderr.decode(errors="replace")
    return {"test": name, "seconds": round(seconds, 4), **checked}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--solver", type=Path, default=Path(__file__).resolve().parents[1] / "solve_layout.py")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261208)
    parser.add_argument("--all", action="store_true", help="Chạy đủ 1.000 test thay vì lấy mẫu 60 test")
    parser.add_argument("--shard", type=int, nargs=2, metavar=("INDEX", "COUNT"),
                        help="Chỉ chạy phần INDEX trong COUNT phần, đánh số từ 1")
    args = parser.parse_args()
    if args.shard:
        index, count = args.shard
        if not args.all or not 1 <= index <= count <= 1000:
            parser.error("--shard cần --all và 1 <= INDEX <= COUNT <= 1000")
    archive = Path(__file__).resolve().parents[1] / "Demo_Hackathon" / "ITHackathon-train-74dc598.zip"
    with ZipFile(archive) as zip_file:
        members = sorted(path for path in zip_file.namelist() if "/train/" in path and path.endswith(".json"))
        if args.all:
            if len(members) != 1000 or len({Path(path).stem for path in members}) != 1000:
                parser.error("Bộ huấn luyện phải có đúng 1.000 test với tên riêng biệt")
            if args.shard:
                members = members[index - 1::count]
        else:
            members = random.Random(args.seed).sample(members, 60)
        sample = [(Path(path).stem, zip_file.read(path)) for path in members]
    with args.output.open("x", encoding="utf-8") as log, TemporaryDirectory() as temp:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            jobs = [pool.submit(measure, name, data, args.solver.resolve(), Path(temp)) for name, data in sample]
            for job in as_completed(jobs):
                row = job.result()
                print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
                print(f"{row['test']}: {row['n']} in {row['seconds']:.2f}s, valid={row['valid']}", flush=True)


if __name__ == "__main__":
    main()
