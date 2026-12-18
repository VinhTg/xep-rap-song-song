"""Chạy một solver trên 40 bộ train set_000000, set_000025, …, set_000975 và chấm bằng validate_layout.

Đây là 40 bộ mà repo minhkoytech/it-hackathon-2026-nesting dùng để báo kết quả, nên hai solver được so trên
cùng đề, cùng máy và cùng checker.

    python benchmark_compare_40.py tilesqueeze ket_qua.jsonl --shard 1 10
    python benchmark_compare_40.py minhkoy ket_qua.jsonl --shard 1 10 --minhkoy-dir _mk

`--suite practice` chạy 100 test luyện tập phân tầng của benchmark_so_sanh_luyen_tap.py (10 test mỗi nhóm).
Solver `tilesqueeze` là `--timed` hiện tại (ghép ô mẫu rồi nén, algorithms/tile_layout.py).
Solver `old` là `--timed` của bản trước solver ô mẫu, lấy từ thư mục `--old-dir` (một checkout của 3535af4).
"""

import argparse
import json
import random
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from validate_layout import validate_layout

ZIP = Path(__file__).with_name("Demo_Hackathon") / "ITHackathon-train-74dc598.zip"
TESTS = [f"set_{i:06d}" for i in range(0, 1000, 25)]
# 40 bộ kiểm chứng: nằm sau mọi bộ mà benchmark_tile_density.py và benchmark_squeeze.py đã dùng để chọn cấu hình.
HOLDOUT = slice(100, 140)


def command(solver, source, output, minhkoy_dir, old_dir):
    if solver in ("tilesqueeze", "old"):
        root = Path(__file__).parent if solver == "tilesqueeze" else old_dir
        return [sys.executable, str(root / "solve_layout.py"), "--timed", str(source), str(output)], None
    return [sys.executable, "-m", "nest.solve_sparrow", str(source), "-o", str(output)], minhkoy_dir


def measure(solver, name, data, directory, minhkoy_dir, old_dir):
    source, output = directory / f"{name}.json", directory / f"{name}.out.json"
    source.write_bytes(data)
    cmd, cwd = command(solver, source.resolve(), output.resolve(), minhkoy_dir, old_dir)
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
    parser.add_argument("solver", choices=["tilesqueeze", "old", "minhkoy"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--shard", type=int, nargs=2, metavar=("INDEX", "COUNT"), default=(1, 1))
    parser.add_argument("--minhkoy-dir", type=Path, default=Path("_mk"))
    parser.add_argument("--old-dir", type=Path, default=Path("_old"))
    parser.add_argument("--suite", choices=["train40", "holdout", "practice"], default="train40")
    args = parser.parse_args()
    index, count = args.shard
    if args.suite == "practice":
        from benchmark_so_sanh_luyen_tap import ARCHIVE, select_tests
        archive_path, tests = ARCHIVE, select_tests()
    else:
        archive_path, tests = ZIP, TESTS
    names = tests[index - 1::count]
    with ZipFile(archive_path) as archive, TemporaryDirectory() as tmp, args.output.open("w", encoding="utf-8") as out:
        paths = {Path(p).stem: p for p in archive.namelist() if "/train/" in p and p.endswith(".json")}
        if args.suite == "holdout":
            pool = sorted(set(paths) - set(TESTS))
            random.Random(777).shuffle(pool)
            names = pool[HOLDOUT][index - 1::count]
        for name in names:
            row = measure(args.solver, name, archive.read(paths[name]), Path(tmp),
                          args.minhkoy_dir.resolve(), args.old_dir.resolve())
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            print(row["test"], row["valid"], row["n"], row["seconds"], flush=True)


if __name__ == "__main__":
    main()
