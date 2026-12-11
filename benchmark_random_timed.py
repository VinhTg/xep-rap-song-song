"""Chạy CLI có hạn giờ và chấm lại trên 60 tệp ngẫu nhiên cố định."""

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
    parser.add_argument("--solver", type=Path, default=Path(__file__).with_name("solve_layout.py"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261208)
    args = parser.parse_args()
    archive = Path(__file__).with_name("Demo_Hackathon") / "ITHackathon-train-74dc598.zip"
    with ZipFile(archive) as zip_file:
        members = sorted(path for path in zip_file.namelist() if "/train/" in path and path.endswith(".json"))
        sample = [(Path(path).stem, zip_file.read(path)) for path in random.Random(args.seed).sample(members, 60)]
    with args.output.open("x", encoding="utf-8") as log, TemporaryDirectory() as temp:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            jobs = [pool.submit(measure, name, data, args.solver.resolve(), Path(temp)) for name, data in sample]
            for job in as_completed(jobs):
                row = job.result()
                print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
                print(f"{row['test']}: {row['n']} in {row['seconds']:.2f}s, valid={row['valid']}", flush=True)


if __name__ == "__main__":
    main()
