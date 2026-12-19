"""Chạy và chấm --timed trên mọi đề JSON trong các thư mục, ví dụ bộ đề của một repo khác.

    python benchmark_folder_timed.py ket_qua.jsonl _ct/NestBench-4100/Syn-Disk-100 _ct/TRAIN/Test_100
"""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark_random_timed import measure


def find_tests(folders):
    tests = [(folder.name, path) for folder in folders for path in sorted(folder.glob("*.json"))
             if "pieces" in json.loads(path.read_bytes())]  # Bỏ manifest.json.
    if not tests or len({path.stem for _, path in tests}) != len(tests):
        raise ValueError("Thư mục phải có đề JSON và tên đề không được trùng nhau.")
    return tests


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path)
    parser.add_argument("folders", type=Path, nargs="+")
    parser.add_argument("--shard", type=int, nargs=2, metavar=("INDEX", "COUNT"), default=(1, 1),
                        help="Chỉ chạy phần INDEX trong COUNT phần, đánh số từ 1")
    args = parser.parse_args()
    index, count = args.shard
    if not 1 <= index <= count:
        parser.error("--shard cần 1 <= INDEX <= COUNT")
    solver = Path(__file__).with_name("solve_layout.py").resolve()
    tests = find_tests(args.folders)[index - 1::count]
    with args.output.open("x", encoding="utf-8") as log, TemporaryDirectory() as temp:
        for done, (suite, path) in enumerate(tests, 1):
            row = {"suite": suite, **measure(path.stem, path.read_bytes(), solver, Path(temp))}
            print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
            print(f"{done}/{len(tests)} {row['test']}: {row['n']} bộ, {row['seconds']:.2f}s, "
                  f"hợp lệ={row['valid']}", flush=True)


if __name__ == "__main__":
    main()
