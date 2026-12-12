"""Đo hai solver trên đúng 100 test đa giác nhiều đỉnh và hình tròn."""

import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from validate_layout import validate_layout


ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "Demo_Hackathon/luyen-tap-1000.zip"
TESTS = [f"lt_bien_nhieu_dinh_{index:03d}" for index in range(1, 101)]
ALGORITHMS = ("cua_ban", "khanh")
RESEARCH = Path("_research")


def measure(command, directory, data, *, named_paths=False):
    directory.mkdir()
    source = directory / "input.json"
    target = directory / "output.json"
    source.write_bytes(data)
    problem = json.loads(data)
    paths = ["--input", str(source), "--output", str(target)] if named_paths else [str(source), str(target)]
    started = perf_counter()
    try:
        run = subprocess.run([*command, *paths], cwd=directory,
                             capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        run = None
    seconds = perf_counter() - started
    result = {"valid": False, "n": 0, "WA": problem["L"] * problem["W"], "utilization_pct": 0.0}
    if run is None or seconds >= 120:
        result["error"] = "timeout"
    elif run.returncode:
        result.update(error="solver_exit", returncode=run.returncode)
        print(run.stderr.decode(errors="replace")[-2000:], file=sys.stderr)
    else:
        try:
            result = validate_layout(problem, json.loads(target.read_bytes()))
        except (OSError, ValueError) as error:
            result.update(error="invalid_output", detail=str(error))
        if b"Traceback" in run.stderr:
            result["worker_error"] = True
    return {"seconds": round(seconds, 4), **result}


def run_part(part, repository, output):
    repository = repository.resolve()
    python = repository / RESEARCH / "IT_Hackathon_2026_E2E_20261210/.venv/Scripts/python.exe"
    deep = repository / RESEARCH / "IT_Hackathon_2026_PS_DEEP_20261210"
    engine = python.parents[2] / "external/packingsolver/packingsolver-windows-x64/packingsolver_irregular.exe"
    for path in (python, deep / "solver.py", engine):
        if not path.is_file():
            raise FileNotFoundError(path)
    commands = {
        "cua_ban": [sys.executable, str(ROOT / "solve_layout.py"), "--timed"],
        "khanh": [str(python), str(deep / "solver.py"), "--mode", "research_search", "--profile",
                  "local_feasible", "--seed", "42", "--workers", "2", "--budget", "120"],
    }
    with ZipFile(ARCHIVE) as archive, output.open("x", encoding="utf-8") as log:
        for index in range(part - 1, 100, 10):
            name = TESTS[index]
            data = archive.read(f"luyen-tap/train/{name}.json")
            row = {"test": name, "input_sha256": hashlib.sha256(data).hexdigest()}
            order = ALGORITHMS if index % 2 == 0 else ALGORITHMS[::-1]
            with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
                for algorithm in order:
                    row[algorithm] = measure(commands[algorithm], Path(temp) / algorithm, data,
                                             named_paths=algorithm == "khanh")
            print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
            print(f"{name}: {row['cua_ban']['n']} / {row['khanh']['n']} bộ", flush=True)


def vi(value, digits=0):
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def summarize(parts, output, revision, url):
    rows = [json.loads(line) for part in parts.glob("doi-chieu-*.jsonl")
            for line in part.read_text(encoding="utf-8").splitlines()]
    rows.sort(key=lambda row: row["test"])
    if [row["test"] for row in rows] != TESTS:
        raise ValueError("Kết quả phải có đủ 100 test, mỗi test đúng một lần")
    with ZipFile(ARCHIVE) as archive:
        for row in rows:
            data = archive.read(f"luyen-tap/train/{row['test']}.json")
            if hashlib.sha256(data).hexdigest() != row["input_sha256"]:
                raise ValueError(f"Sai mã băm đầu vào của {row['test']}")
    output.mkdir(parents=True, exist_ok=True)
    with (output / "benchmark-doi-chieu-100.jsonl").open("w", encoding="utf-8", newline="\n") as file:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=file)

    report = ["# Đối chiếu 100 test đa giác nhiều đỉnh và hình tròn", "",
              f"[Lượt đo GitHub Actions]({url}) chạy solver của bạn ở commit `{revision[:12]}` "
              "và PackingSolver của Khánh ở commit `6078f7d9eaae` "
              "(research_search, local_feasible, seed 42, 2 worker).", "",
              "Hai solver chạy tuần tự trên cùng runner Windows cho mỗi ca, đổi thứ tự giữa các ca. "
              "Hạn 120 giây tính từ khi gọi CLI đến khi ghi xong kết quả và thoát. "
              "Checker của repo chấm lại sau phép đo. Bố trí lỗi hoặc quá hạn tính 0 bộ và toàn bộ diện tích vải vào WA.", "",
              "| Chỉ số | Solver của bạn | Solver của Khánh |", "| --- | ---: | ---: |"]
    results = [[row[key] for row in rows] for key in ALGORITHMS]
    metrics = (
        ("Ca hợp lệ", lambda cases: f"{sum(r['valid'] for r in cases)}/100"),
        ("Ca quá hạn", lambda cases: str(sum(r.get("error") == "timeout" for r in cases))),
        ("Ca hợp lệ nhưng rỗng", lambda cases: str(sum(r["valid"] and r["n"] == 0 for r in cases))),
        ("Tổng số bộ", lambda cases: vi(sum(r["n"] for r in cases))),
        ("Tổng WA (mm²)", lambda cases: vi(sum(r["WA"] for r in cases), 2)),
        ("Thời gian trung vị (giây)", lambda cases: vi(statistics.median(r["seconds"] for r in cases), 2)),
        ("Thời gian lâu nhất (giây)", lambda cases: vi(max(r["seconds"] for r in cases), 2)),
    )
    report.extend(f"| {label} | {metric(results[0])} | {metric(results[1])} |" for label, metric in metrics)
    differences = [a["n"] - b["n"] for a, b in zip(*results)]
    report.extend(["", "Xét số bộ trên cùng test, solver của bạn "
                   f"thắng **{sum(d > 0 for d in differences)}**, hòa **{differences.count(0)}**, "
                   f"thua **{sum(d < 0 for d in differences)}**.", "",
                   "[Kết quả từng ca và mã SHA-256 đầu vào](benchmark-doi-chieu-100.jsonl)", ""])
    (output / "benchmark-doi-chieu-100.md").write_text("\n".join(report), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_subparsers(dest="mode", required=True)
    run = mode.add_parser("run")
    run.add_argument("part", type=int, choices=range(1, 11))
    run.add_argument("khanh", type=Path)
    run.add_argument("output", type=Path)
    report = mode.add_parser("report")
    report.add_argument("parts", type=Path)
    report.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.mode == "run":
        run_part(args.part, args.khanh, args.output)
    else:
        summarize(args.parts, args.output, os.environ["GITHUB_SHA"],
                  f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}")
