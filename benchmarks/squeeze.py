"""So các kiểu nén trên cùng một dãy ô khởi đầu: mỗi kiểu bớt được bao nhiêu mm trong cùng thời gian.

Chỉ dùng bộ train ngoài 40 bộ báo cáo (cùng danh sách xáo trộn với benchmarks/tile_density.py). Cần spyrrow vá.

    python -m benchmarks.squeeze ket_qua.jsonl --shard 1 8
"""

import argparse
import json
import os
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZipFile

import spyrrow

from algorithms import tile_layout as tl
from algorithms.sparrow_layout import _strip_instance, aligned_orientations
from benchmarks.tile_density import REPORTED, ZIP
from validate_layout import read_problem

# free: xoay liên tục; explore: phần thời gian thăm dò; còn lại là overrides và bước nén thích nghi (recover).
QUICK = dict(cmpr_strikes=1, cmpr_iters=10)
VARIANTS = {
    "cu": dict(free=False, explore=0.8, overrides=dict(expl_step=0.005, cmpr_step0=0.00125, cmpr_decay=0.8)),
    "cu_xoay": dict(free=True, explore=0.8, overrides=dict(expl_step=0.005, cmpr_step0=0.00125, cmpr_decay=0.8)),
    "nhanh": dict(free=False, overrides=dict(QUICK, cmpr_step0=0.001, cmpr_step1=0.00003)),
    "nhanh_xoay": dict(free=True, overrides=dict(QUICK, cmpr_step0=0.001, cmpr_step1=0.00003)),
    "thich_nghi": dict(free=False, recover=2, overrides=dict(QUICK, cmpr_step0=0.001, cmpr_step1=0.00003, cmpr_decay=0.8)),
    "thich_nghi_xoay": dict(free=True, recover=2,
                            overrides=dict(QUICK, cmpr_step0=0.001, cmpr_step1=0.00003, cmpr_decay=0.8)),
    "thich_nghi_xoay30": dict(free=True, recover=2, overrides=dict(
        cmpr_strikes=1, cmpr_iters=30, cmpr_step0=0.001, cmpr_step1=0.00003, cmpr_decay=0.8)),
    "goc_xoay": dict(free=True, overrides=dict(cmpr_strikes=5, cmpr_iters=100)),
}


def make_tile(problem, sets, seconds):
    pieces = read_problem(problem)[2]
    tiles = [None]
    tl._solve_one(problem, pieces, sets, seconds, 11, 3, tiles, 0)
    tile = tiles[0]
    return tile and (tile.sets, tile.extent, tile.variants[0], tile.placed[0])


def squeeze(job):
    problem, packed, name, seconds = job
    variant = VARIANTS[name]
    length, width, pieces = read_problem(problem)
    sets, extent, layout, placed = packed
    tile = tl.Tile(sets, extent, layout, pieces, width)
    tile.placed = [placed, [(pid, a if pieces[pid].radius else (a + 180) % 360, extent - x, max(
        max(y for p in layout["placements"] for y in tl._ys(p, pieces)), width - tl.HEIGHT_TRIM) - y) for pid, a, x, y in placed]]
    tiles = [tile] * max(1, round(length / 2 / extent))  # Nửa tấm vải, như một vùng nén thật.
    offsets, variants = tl.Chain().build(tiles)[1:]
    group = tl._Group(problem, pieces, tiles, offsets, variants)
    margin = tl.SQUEEZE_SEPARATION + 0.003
    instance = _strip_instance(pieces, group.sets, width - tl.HEIGHT_TRIM + 2 * margin,
                               {pid: None for pid in pieces} if variant["free"] else aligned_orientations(pieces))
    explore = max(1, int(seconds * variant.get("explore", 0)))
    options = {k: v for k, v in tl.SPARROW_OPTIONS.items() if k != "narrow_concavity_cutoff"}
    config = spyrrow.StripPackingConfig(total_computation_time=None, exploration_time=explore, compression_time=seconds - explore,
                                        min_items_separation=tl.SQUEEZE_SEPARATION, num_workers=1, seed=5,
                                        early_termination=False, poly_simpl_tolerance=None, **options)
    start = group.extent + 2 * margin + 0.01
    state = spyrrow.StripPackingSolution(start, [spyrrow.PlacedItem(pid, (x + margin, y + margin), angle)
                                                 for pid, angle, x, y in group.placed])
    try:
        result = instance.solve(config, initial_solution=state, 
                                overrides=dict(variant["overrides"], cmpr_recover=variant.get("recover", 0)))
    except (ValueError, RuntimeError) as error:
        return dict(variant=name, error=str(error)[:200])
    return dict(variant=name, start=round(start, 2), shrink=round(start - result.width, 2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--shard", type=int, nargs=2, default=(1, 1))
    parser.add_argument("--tests", type=int, default=24)
    parser.add_argument("--start", type=int, default=48)
    parser.add_argument("--seconds", type=int, default=36)
    args = parser.parse_args()
    index, count = args.shard
    with ZipFile(ZIP) as archive, args.output.open("w", encoding="utf-8") as out:
        paths = {Path(p).stem: p for p in archive.namelist() if "/train/" in p and p.endswith(".json")}
        pool = sorted(name for name in paths if name not in REPORTED)
        random.Random(777).shuffle(pool)
        for name in pool[args.start:args.start + args.tests][index - 1::count]:
            problem = json.loads(archive.read(paths[name]))
            if problem["L"] < problem["W"]:
                continue
            per_set = sum(piece.quantity for piece in read_problem(problem)[2].values())
            packed = make_tile(problem, max(1, round(tl.ITEMS_PER_TILE / per_set)), 40)
            if packed is None:
                continue
            with ProcessPoolExecutor(os.cpu_count(), max_tasks_per_child=1) as executor:
                for row in executor.map(squeeze, [(problem, packed, v, args.seconds) for v in VARIANTS]):
                    out.write(json.dumps(dict(test=name, **row), ensure_ascii=False) + "\n")
                    out.flush()
                    print(name, row, flush=True)


if __name__ == "__main__":
    main()
