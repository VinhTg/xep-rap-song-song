"""Đo độ dày ô mẫu Sparrow (diện tích bộ / diện tích dải, tính cả khe nối) cho một cấu hình.

Chỉ dùng bộ train KHÔNG thuộc 40 bộ so sánh set_000000, set_000025, …, set_000975, để chọn cấu hình
mà không học thuộc tập dùng để báo kết quả.

    python -m benchmarks.tile_density base ket_qua.jsonl --tests 16 --seeds 2 --seconds 40
"""

import argparse
import json
import math
import random
from pathlib import Path
from zipfile import ZipFile

import spyrrow

from algorithms.sparrow_layout import _strip_instance, aligned_orientations, export_sparrow, right_edge
from validate_layout import read_problem

ZIP = Path(__file__).resolve().parents[1] / "Demo_Hackathon" / "ITHackathon-train-74dc598.zip"
REPORTED = {f"set_{i:06d}" for i in range(0, 1000, 25)}
SEPARATION, SEAM = 1.022, 1.02

VARIANTS = {
    "base": dict(items=56),
    "t30": dict(items=30),
    "t42": dict(items=42),
    "t72": dict(items=72),
    "free": dict(items=56, free=True),
    "free30": dict(items=30, free=True),
    "pat1": dict(items=56, iter_no_imprv_limit=50, strike_limit=1),
    "pat2": dict(items=56, iter_no_imprv_limit=100, strike_limit=2),
    "samp": dict(items=56, n_container_samples=80, n_focussed_samples=40),
    "exact": dict(items=56, poly_simpl_tolerance=0.0),
    "concave": dict(items=56, narrow_concavity_cutoff=(0.01, 0.01)),
    "combo": dict(items=56, iter_no_imprv_limit=100, strike_limit=2, n_container_samples=80, n_focussed_samples=40,
                  narrow_concavity_cutoff=(0.01, 0.01)),
    "pat2c": dict(items=56, iter_no_imprv_limit=100, strike_limit=2, narrow_concavity_cutoff=(0.01, 0.01)),
    "pat3": dict(items=56, iter_no_imprv_limit=150, strike_limit=2),
    "samp2": dict(items=56, n_container_samples=120, n_focussed_samples=60),
}
# Vòng 3: các hằng số bên trong Sparrow (cần spyrrow vá, scripts/patch_spyrrow.py), trên nền "combo".
for _name, _tuning in {"eps5": dict(eps=0.005), "eps7": dict(eps=0.007), "snd5": dict(snd_t0=0.005),
                       "eps5snd5": dict(eps=0.005, snd_t0=0.005), "eps3": dict(eps=0.003)}.items():
    VARIANTS[_name] = dict(VARIANTS["combo"], tuning=_tuning)


def density(problem, variant, seconds, seed, workers):
    length, width, pieces = read_problem(problem)
    options = dict(VARIANTS[variant])
    items, free = options.pop("items"), options.pop("free", False)
    for name, value in options.pop("tuning", {}).items():
        spyrrow.set_tuning(name, value)  # Cho cả tiến trình; mỗi biến thể chạy trong tiến trình riêng.
    per_set = sum(piece.quantity for piece in pieces.values())
    sets = max(1, round(items / per_set))
    orientations = {pid: None for pid in pieces} if free else aligned_orientations(pieces)
    instance = _strip_instance(pieces, sets, width - 0.01 + 2 * SEPARATION, orientations)
    config = spyrrow.StripPackingConfig(total_computation_time=seconds, min_items_separation=SEPARATION,
                                        num_workers=workers, seed=seed, early_termination=False, **options)
    layout = export_sparrow(instance.solve(config).placed_items, pieces)
    extent = max(right_edge(placement, pieces) for placement in layout["placements"])
    area = sum(piece.area * piece.quantity for piece in pieces.values())
    return sets * area / ((extent + SEAM) * width)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=sorted(VARIANTS))
    parser.add_argument("output", type=Path)
    parser.add_argument("--tests", type=int, default=16)
    parser.add_argument("--start", type=int, default=0, help="Bỏ qua chừng này bộ đầu của danh sách xáo trộn")
    parser.add_argument("--seeds", type=int, default=2)
    parser.add_argument("--seconds", type=int, default=40)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    with ZipFile(ZIP) as archive, args.output.open("w", encoding="utf-8") as out:
        paths = {Path(p).stem: p for p in archive.namelist() if "/train/" in p and p.endswith(".json")}
        pool = sorted(name for name in paths if name not in REPORTED)
        random.Random(777).shuffle(pool)
        for name in pool[args.start:args.start + args.tests]:
            problem = json.loads(archive.read(paths[name]))
            if problem["L"] < problem["W"]:
                continue
            for seed in range(args.seeds):
                value = density(problem, args.variant, args.seconds, 11 + seed, args.workers)
                row = {"variant": args.variant, "test": name, "seed": seed, "density": round(value, 6)}
                out.write(json.dumps(row) + "\n")
                out.flush()
                print(row, flush=True)


if __name__ == "__main__":
    main()
