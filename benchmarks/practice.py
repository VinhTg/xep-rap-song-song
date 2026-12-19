"""Đo riêng chế độ --timed trên bộ đề luyện tập."""

import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from benchmarks.btc import measure
from benchmarks.generate_practice import ARCHIVE
from validate_layout import read_problem


def choose_cases(archive, *, all_cases=False):
    manifest = json.loads(archive.read("luyen-tap/manifest.json"))
    strata = defaultdict(list)
    for row in manifest["tests"]:
        name = row["id"]
        training = archive.read(f"luyen-tap/train/{name}.json")
        preview = json.loads(archive.read(f"luyen-tap/previews/{name}.json"))
        length, width, pieces = read_problem(json.loads(training))
        fabric = length * width
        area = math.fsum(p.quantity * p.area for p in pieces.values())
        polygon_sizes = [len(p.vertices) for p in pieces.values() if p.vertices]
        stratum = row.get("scenario") or preview["scenario"]
        metadata = {
            "test": name, "group": row["group"], "scenario": stratum,
            "area_per_set": area, "fabric_area": fabric, "area_upper_bound": math.floor(fabric / area),
            "preview_n": row["verified_sets"], "reference_n": preview.get("reference", preview["report"])["n"],
            "input_sha256": hashlib.sha256(training).hexdigest(),
        }
        features = (
            math.log(area), math.log(max(p.area for p in pieces.values()) / min(p.area for p in pieces.values())),
            len(pieces), sum(p.quantity for p in pieces.values()),
            sum(p.quantity for p in pieces.values() if p.radius), max(polygon_sizes, default=0),
        )
        strata[(row["group"], stratum)].append((metadata, features))

    if all_cases:
        cases = [meta for candidates in strata.values() for meta, _ in candidates]
        if len(cases) != 1000 or len({case["test"] for case in cases}) != 1000:
            raise ValueError("Bộ luyện tập phải có đúng 1.000 đề khác nhau.")
        return sorted(cases, key=lambda case: case["test"])

    selected = []
    for (group, _), candidates in sorted(strata.items()):
        quota = 7 if group == "bien_nhieu_dinh" else 4
        # Bắt buộc giữ các ca đã cho thấy xếp theo hàng trả rỗng hoặc ca chuẩn để đối chiếu.
        priority = {"lt_xoay_cheo_011", "lt_xoay_cheo_100", "lt_bien_nhieu_dinh_002", "lt_bien_nhieu_dinh_008"}
        columns = list(zip(*(features for _, features in candidates)))
        ranges = [(min(column), max(column) - min(column) or 1) for column in columns]
        points = {meta["test"]: tuple((value - low) / span for value, (low, span) in zip(features, ranges))
                  for meta, features in candidates}
        picks = [meta for meta, _ in candidates if meta["test"] in priority]
        if not picks:
            picks.append(max((meta for meta, _ in candidates), key=lambda meta: meta["reference_n"]))
        while len(picks) < quota:
            remaining = (meta for meta, _ in candidates if meta not in picks)
            picks.append(max(remaining, key=lambda meta: min(
                math.dist(points[meta["test"]], points[pick["test"]]) for pick in picks)))
        selected.append(picks)
    cases = [picks[index] for index in range(7) for picks in selected if index < len(picks)]
    if len(cases) != 100 or len({case["test"] for case in cases}) != 100:
        raise ValueError("Danh sách đo phải có đúng 100 test khác nhau.")
    return cases


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--all", action="store_true", help="Chạy đủ 1.000 đề luyện tập")
    parser.add_argument("--shard", type=int, nargs=2, metavar=("INDEX", "COUNT"),
                        help="Chỉ chạy phần INDEX trong COUNT phần, đánh số từ 1")
    args = parser.parse_args()
    if args.shard:
        index, count = args.shard
        if not args.all or not 1 <= index <= count <= 1000:
            parser.error("--shard cần --all và 1 <= INDEX <= COUNT <= 1000")
    solver = Path(__file__).resolve().parents[1] / "solve_layout.py"
    with ZipFile(ARCHIVE) as archive, TemporaryDirectory() as directory:
        cases = choose_cases(archive, all_cases=args.all)
        if args.shard:
            cases = cases[index - 1::count]
        plan = args.output.with_suffix(".selection.json")
        if plan.exists():
            if cases != json.loads(plan.read_text(encoding="utf-8")):
                raise ValueError("Danh sách hoặc dữ liệu đầu vào đã thay đổi.")
        else:
            with plan.open("x", encoding="utf-8") as file:
                json.dump(cases, file, ensure_ascii=False, indent=2)
        done = set()
        if args.output.exists():
            done = {json.loads(line)["test"] for line in args.output.read_text(encoding="utf-8").splitlines()}
        with args.output.open("a", encoding="utf-8") as log, ThreadPoolExecutor(args.workers) as pool:
            jobs = {}
            for meta in cases:
                name = meta["test"]
                if name not in done:
                    data = archive.read(f"luyen-tap/train/{name}.json")
                    job = pool.submit(measure, name, data, solver, Path(directory))
                    jobs[job] = meta
            print(f"Đã có {len(done)}/{len(cases)}. Đang chạy {len(jobs)} lượt với {args.workers} worker.", flush=True)
            for job in as_completed(jobs):
                meta = jobs[job]
                row = {**meta, **job.result(), "workers": args.workers}
                print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
                done.add(row["test"])
                print(f"{len(done)}/{len(cases)} {row['test']}: {row['n']} bộ, {row['seconds']:.2f}s, "
                      f"hợp lệ={row['valid']}", flush=True)


if __name__ == "__main__":
    main()
