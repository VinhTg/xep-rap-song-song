"""So các cách chia thời gian và cách nén bằng độ dày cuối cùng của dãy ô dài hơn tấm vải (100 giây, 3 luồng).

Độ dày liên tục nên ít nhiễu hơn số bộ. Chỉ dùng bộ train sau 40 bộ kiểm chứng của benchmark_compare_40.py.

    python benchmark_line.py ket_qua.jsonl --shard 1 16
"""

import argparse
import json
import math
import random
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

import spyrrow

from algorithms import tile_layout as tl
from benchmark_tile_density import REPORTED, ZIP
from validate_layout import read_problem

TOTAL, WORKERS = 100, 3
# tile: giây tìm ô; whole: các vòng nén cả dãy bằng 3 luồng (các vòng khác nén 3 vùng, mỗi vùng 1 luồng).
VARIANTS = {
    "hien_tai": dict(tile=40),
    "o25": dict(tile=25),
    "o55": dict(tile=55),
    "ca_day_cuoi": dict(tile=40, whole={4}),
    "ca_day_xen_ke": dict(tile=40, whole={2, 4}),
    "ca_day_het": dict(tile=40, whole={0, 1, 2, 3, 4}),
    "it_mau": dict(tile=40, options=dict(n_container_samples=40, n_focussed_samples=20)),
    "hang_so_goc": dict(tile=40, tuning=dict(eps=0.01, snd_t0=0.01)),
    "eps3": dict(tile=40, tuning=dict(eps=0.003, snd_t0=0.005)),
}


def squeeze(problem, pieces, tile, variant):
    length = problem["L"]
    for name, value in variant.get("tuning", tl.SPARROW_TUNING).items():
        spyrrow.set_tuning(name, value)
    saved = dict(tl.SPARROW_OPTIONS)
    tl.SPARROW_OPTIONS.update(variant.get("options", {}))
    chain = tl.Chain()
    pitch = chain.build([tile, tile])[0] - tile.extent
    tiles = [tile] * (math.floor((length - tile.extent) / pitch) + 2)
    used, offsets, variants = chain.build(tiles)
    start, seconds = used, (TOTAL - variant["tile"]) // 5
    groups = [tl._Group(problem, pieces, *part) for part in tl._split(tiles, offsets, variants, WORKERS)]
    for index in range(5):
        if index in variant.get("whole", ()):
            if len(groups) > 1:
                line = [t for group in groups for t in group.line()]
                _, offsets, variants = tl.Chain().build(line)
                groups = [tl._Group(problem, pieces, line, offsets, variants, rounds=max(g.rounds for g in groups))]
            groups[0].step(seconds, 900 + index, WORKERS)
        else:
            threads = [Thread(target=group.step, args=(seconds, 900 + index + 10 * i, WORKERS // len(groups)))
                       for i, group in enumerate(groups)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
    used = tl.Chain().build([t for group in groups for t in group.line()])[0]
    tl.SPARROW_OPTIONS.clear()
    tl.SPARROW_OPTIONS.update(saved)
    area = sum(piece.area * piece.quantity for piece in pieces.values())
    sets = sum(t.sets for t in tiles)
    return dict(sets=sets, start=round(start, 1), end=round(used, 1),
                density=round(sets * area / (used * problem["W"]), 6), rounds=[g.rounds for g in groups])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--shard", type=int, nargs=2, default=(1, 1))
    parser.add_argument("--tests", type=int, default=32)
    parser.add_argument("--start", type=int, default=140)
    args = parser.parse_args()
    index, count = args.shard
    with ZipFile(ZIP) as archive, args.output.open("w", encoding="utf-8") as out:
        paths = {Path(p).stem: p for p in archive.namelist() if "/train/" in p and p.endswith(".json")}
        pool = sorted(name for name in paths if name not in REPORTED)
        random.Random(777).shuffle(pool)
        for name in pool[args.start:args.start + args.tests][index - 1::count]:
            problem = json.loads(archive.read(paths[name]))
            pieces = read_problem(problem)[2]
            sets = max(1, round(tl.ITEMS_PER_TILE / sum(piece.quantity for piece in pieces.values())))
            found = {}
            for seconds in {v["tile"] for v in VARIANTS.values()}:
                for key, value in tl.SPARROW_TUNING.items():
                    spyrrow.set_tuning(key, value)
                slot = [None]
                tl._solve_one(problem, pieces, sets, seconds, 501, WORKERS, slot, 0)
                found[seconds] = slot[0]
            for key, variant in VARIANTS.items():
                if found[variant["tile"]] is None:
                    continue
                row = dict(test=name, variant=key, **squeeze(problem, pieces, found[variant["tile"]], variant))
                out.write(json.dumps(row) + "\n")
                out.flush()
                print(row, flush=True)


if __name__ == "__main__":
    main()
