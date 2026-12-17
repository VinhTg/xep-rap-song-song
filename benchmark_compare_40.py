"""Chạy một solver trên 40 bộ train set_000000, set_000025, …, set_000975 và chấm bằng validate_layout.

Đây là 40 bộ mà repo minhkoytech/it-hackathon-2026-nesting dùng để báo kết quả, nên hai solver được so trên
cùng đề, cùng máy và cùng checker.

    python benchmark_compare_40.py ours ket_qua.jsonl --shard 1 10
    python benchmark_compare_40.py minhkoy ket_qua.jsonl --shard 1 10 --minhkoy-dir _mk
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from validate_layout import validate_layout

ZIP = Path(__file__).with_name("Demo_Hackathon") / "ITHackathon-train-74dc598.zip"
TESTS = [f"set_{i:06d}" for i in range(0, 1000, 25)]


def command(solver, source, output, minhkoy_dir):
    if solver == "ours":
        return [sys.executable, str(Path(__file__).with_name("solve_layout.py")), "--timed", str(source), str(output)], None
    return [sys.executable, "-m", "nest.solve_sparrow", str(source), "-o", str(output)], minhkoy_dir


def measure(solver, name, data, directory, minhkoy_dir):
    source, output = directory / f"{name}.json", directory / f"{name}.out.json"
    source.write_bytes(data)
    cmd, cwd = command(solver, source.resolve(), output.resolve(), minhkoy_dir)
    problem = json.loads(data)
    started = perf_counter()
    try:
        run = subprocess.run(cmd, capture_output=True, timeout=120, cwd=cwd)
    except subprocess.TimeoutExpired:
        run = None
    seconds = perf_counter() - started
    if run is None or seconds >= 120:
        checked = {"valid": False, "n": 0, "error": "timeout"}
    elif run.returncode or not output.exists():
        checked = {"valid": False, "n": 0, "error": run.stderr.decode(errors="replace")[-2000:]}
    else:
        checked = validate_layout(problem, json.loads(output.read_bytes()))
    if run is not None:
        # Dòng gỡ lỗi của pha nén (TILE_DEBUG=1), để biết nén có chạy và nén được bao nhiêu.
        checked["log"] = [line for line in run.stderr.decode(errors="replace").splitlines() if line.strip().startswith(("nén", "vòng", "vừa"))]
    return {"solver": solver, "test": name, "seconds": round(seconds, 2), **checked}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solver", choices=["ours", "minhkoy"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--shard", type=int, nargs=2, metavar=("INDEX", "COUNT"), default=(1, 1))
    parser.add_argument("--minhkoy-dir", type=Path, default=Path("_mk"))
    args = parser.parse_args()
    index, count = args.shard
    names = TESTS[index - 1::count]
    with ZipFile(ZIP) as archive, TemporaryDirectory() as tmp, args.output.open("w", encoding="utf-8") as out:
        paths = {Path(p).stem: p for p in archive.namelist() if "/train/" in p and p.endswith(".json")}
        for name in names:
            row = measure(args.solver, name, archive.read(paths[name]), Path(tmp), args.minhkoy_dir.resolve())
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            print(row["test"], row["valid"], row["n"], row["seconds"], flush=True)


if __name__ == "__main__":
    main()
