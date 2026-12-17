"""Xếp vài bộ thật chặt thành một ô mẫu, lặp ô theo chiều dài vải rồi lấp phần dư bằng ô nhỏ hơn.

Ô được ghép sát theo hình thật: ô sau trượt sang trái đến khi khe thật giữa hai ô còn SEAM,
và có thể xoay 180° nếu cách đó cho hai mép ăn khớp hơn.
"""

import math
import os
from threading import Thread
from time import perf_counter

import spyrrow
from shapely import Point, Polygon
from shapely.affinity import translate

from .sparrow_layout import _strip_instance, aligned_orientations, combine_tiles, export_sparrow, right_edge
from validate_layout import EPSILON, read_problem, validate_layout

SEAM = 1.02  # Khe giữa hai ô mẫu, lớn hơn 1 mm để chừa sai số làm tròn.
SEPARATION = 1.022  # Khe Sparrow giữ giữa hai mảnh và giữa mảnh với mép dải.
# Chọn trên bộ train ngoài 40 bộ báo cáo (benchmark_tile_density.py): Sparrow kiên nhẫn hơn với một độ dài,
# lấy nhiều mẫu vị trí hơn và lấp các rãnh lõm hẹp, ô mẫu dày hơn ~0,2% mỗi thay đổi.
SPARROW_OPTIONS = dict(iter_no_imprv_limit=100, strike_limit=2, n_container_samples=80, n_focussed_samples=40,
                       narrow_concavity_cutoff=(0.01, 0.01))
ITEMS_PER_TILE = 56  # Sparrow hội tụ tốt trong vài chục giây với khoảng 40–80 mảnh.


class Tile:
    """Một ô `sets` bộ nằm trong [0, extent] × [0, W], kèm bản xoay 180° quanh tâm ô."""

    def __init__(self, sets, extent, layout, pieces, width):
        self.sets, self.extent = sets, extent
        self.variants = [layout, _turn(layout, pieces, extent, width)]
        self.shapes = [_shapes(variant, pieces) for variant in self.variants]


def _turn(layout, pieces, extent, width):
    turned = []
    for placement in layout["placements"]:
        moved = dict(placement)
        if "center" in placement:
            x, y = placement["center"]
            moved["center"] = [round(extent - x, 9), round(width - y, 9)]
        else:
            moved["vertices"] = [[round(extent - x, 9), round(width - y, 9)] for x, y in placement["vertices"]]
        turned.append(moved)
    return {"placements": turned}


def _shapes(layout, pieces):
    """(hình, bán kính, x trái, x phải) của từng mảnh; hình tròn giữ tâm để đo khoảng cách chính xác."""
    shapes = []
    for placement in layout["placements"]:
        radius = pieces[placement["piece_id"]].radius
        geometry = Point(placement["center"]) if radius else Polygon(placement["vertices"])
        x0, _, x1, _ = geometry.bounds
        shapes.append((geometry, radius, x0 - radius, x1 + radius))
    return shapes


def _advance(left, left_variant, right, right_variant):
    """Khoảng dời nhỏ nhất của ô phải so với ô trái để khe thật giữa hai ô không dưới SEAM."""
    start = left.extent + SEAM
    window = min(left.extent, right.extent) / 2
    near_left = [s for s in left.shapes[left_variant] if s[3] >= left.extent - window]
    near_right = [s for s in right.shapes[right_variant] if s[2] <= window]

    def clear(shift):
        for a, ra, _, a1 in near_left:
            for b, rb, b0, _ in near_right:
                if b0 + shift - SEAM <= a1 and a.distance(translate(b, shift)) - ra - rb < SEAM:
                    return False
        return True

    # Trượt dần sang trái tới lần va đầu tiên rồi chia đôi trong bước cuối.
    good, step = start, 4.0
    while good - step >= start - window and clear(good - step):
        good -= step
    bad = good - step
    for _ in range(14):
        middle = (good + bad) / 2
        good, bad = (middle, bad) if clear(middle) else (good, middle)
    return good


class Chain:
    """Ghép một dãy ô, chọn bản xoay cho từng ô để dãy ngắn nhất theo cách tham lam."""

    def __init__(self):
        self.cache = {}

    def advance(self, a, va, b, vb):
        key = (id(a), va, id(b), vb)
        if key not in self.cache:
            self.cache[key] = _advance(a, va, b, vb)
        return self.cache[key]

    def build(self, tiles):
        offsets, variants = [0.0], [0]
        for previous, tile in zip(tiles, tiles[1:]):
            shift, variant = min((self.advance(previous, variants[-1], tile, v), v) for v in (0, 1))
            offsets.append(offsets[-1] + shift)
            variants.append(variant)
        return offsets[-1] + tiles[-1].extent, offsets, variants


def _solve_batch(problem, pieces, jobs, seconds, workers, deadline):
    """Chạy song song mỗi việc `(sets, seed)` bằng Sparrow trong dải cao bằng khổ vải; trả các Tile xếp được.

    Mật độ Sparrow dao động khoảng 1% giữa các lượt, nên nhiều lượt ít luồng có lợi hơn một lượt nhiều luồng.
    """
    seconds = int(min(seconds, deadline - perf_counter() - 4))
    if seconds < 1 or not jobs:
        return []
    tiles = [None] * len(jobs)
    threads = [Thread(target=_solve_one, args=(problem, pieces, sets, seconds, seed,
                                               max(1, workers // len(jobs)), tiles, slot))
               for slot, (sets, seed) in enumerate(jobs)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return [tile for tile in tiles if tile is not None]


def _solve_one(problem, pieces, sets, seconds, seed, workers, tiles, slot):
    width = problem["W"]
    # Sparrow giữ khe min_items_separation cả với hai mép dải, nhưng mép vải không cần khe:
    # nới dải mỗi mép đúng bằng khe đó để mảnh được nằm sát mép vải (lấy lại ~2 mm bề rộng).
    instance = _strip_instance(pieces, sets, width - 0.01 + 2 * SEPARATION, aligned_orientations(pieces))
    config = spyrrow.StripPackingConfig(total_computation_time=seconds, min_items_separation=SEPARATION,
                                        num_workers=workers, seed=seed, early_termination=False, **SPARROW_OPTIONS)
    try:
        result = instance.solve(config)
    except (ValueError, RuntimeError):
        return
    layout = export_sparrow(result.placed_items, pieces)
    if layout is None:
        return
    extent = max(right_edge(placement, pieces) for placement in layout["placements"])
    if validate_layout({**problem, "L": math.ceil(extent)}, layout)["valid"]:
        tiles[slot] = Tile(sets, extent, layout, pieces, width)


def _plans(library, main, length):
    """Các dãy ô (nhiều ô chính rồi tối đa hai ô phụ), xếp giảm dần theo số bộ."""
    kinds = sorted(library)
    pitch = {k: library[k].extent * 0.9 for k in kinds}  # cận dưới thô của bước ghép sau khi trượt
    plans = []
    for reps in range(int(length // pitch[main]) + 2):
        for extra in [()] + [(k,) for k in kinds] + [(a, b) for a in kinds for b in kinds if a <= b]:
            order = [main] * reps + list(extra)
            if order and sum(pitch[k] for k in order) <= length:
                plans.append((sum(order), order))
    plans.sort(key=lambda plan: -plan[0])
    return plans


def _layout(tiles, offsets, variants):
    return combine_tiles([(tile.sets, offset, tile.variants[variant])
                          for tile, offset, variant in zip(tiles, offsets, variants)])


def search_tiles(problem, deadline, keep, *, known_count=lambda: 0, workers=None):
    """Tìm bố trí ghép ô cho đến `deadline`; gọi `keep` với mỗi bố trí hợp lệ có thêm bộ."""
    length, width, pieces = read_problem(problem)
    if length < width:
        return  # Dải chạy theo chiều dài; vải đứng dọc để các nhánh khác xử lý.
    workers = workers or os.cpu_count() or 1
    runs = max(1, min(3, workers // 2))
    set_area = sum(piece.area * piece.quantity for piece in pieces.values())
    per_set = sum(piece.quantity for piece in pieces.values())
    ceiling = math.floor(length * width / set_area + EPSILON)
    guess = max(1, min(ceiling, round(ITEMS_PER_TILE / per_set)))
    library = {}
    chain = Chain()
    found = 0
    seeds = iter(range(501, 10**6))

    def density(sets):
        return sets * set_area / (library[sets].extent * width)

    def offer(tiles):
        nonlocal found
        for tile in tiles:
            if tile.sets not in library or tile.extent < library[tile.sets].extent:
                library[tile.sets] = tile
        if not library:
            return
        main = max(library, key=density)
        for total, order in _plans(library, main, length):
            if total <= max(found, known_count()):
                return
            tiles = [library[k] for k in order]
            used, offsets, variants = chain.build(tiles)
            if used > length - EPSILON:
                continue
            solution = _layout(tiles, offsets, variants)
            report = validate_layout(problem, solution)
            if report["valid"] and report["n"] == total:
                found = total
                keep((solution, report))
                return

    span = deadline - perf_counter()
    if span < 8:
        return
    # Ô chính: thử cùng lúc vài cỡ quanh mức dự đoán, giữ cỡ có mật độ cao nhất làm ô lặp.
    sizes = sorted({max(1, min(ceiling, guess + d)) for d in (0, 1, -1)})[:runs] or [guess]
    offer(_solve_batch(problem, pieces, [(sets, next(seeds)) for sets in sizes], span * 0.5, workers, deadline))
    tried = set()
    while library and deadline - perf_counter() >= 6:
        main = max(library, key=density)
        tile = library[main]
        pitch = chain.build([tile, tile])[0] - tile.extent
        q = int((length - tile.extent) // pitch) + 1
        goals = []
        # Phần dư sau q, q-1, q-2 ô chính: khoảng rộng hơn cho ô phụ lớn hơn và ít bị lượng tử hóa.
        for reps in (q, q - 1, q - 2):
            room = length - reps * pitch - SEAM if reps > 0 else length
            if reps < 0 or room <= 0:
                continue
            fit = math.floor(room * width * density(main) / set_area)
            for sets in (fit, fit + 1):
                if 0 < sets and (sets, reps) not in tried and reps * main + sets > max(found, known_count()):
                    if sets not in library or library[sets].extent > room:
                        goals.append((sets, reps))
        if not goals:
            # Không còn ô phụ hứa hẹn: xếp lại ô chính bằng seed khác để có ô ngắn hơn.
            jobs = [(main, next(seeds)) for _ in range(runs)]
            offer(_solve_batch(problem, pieces, jobs, 20, workers, deadline))
            tried.clear()
            continue
        goals = sorted(set(goals))[:runs]  # Ô nhỏ trước: rẻ và dễ thắng.
        tried.update(goals)
        seconds = max(6, 3 + 0.25 * max(sets for sets, _ in goals) * per_set)
        offer(_solve_batch(problem, pieces, [(sets, next(seeds)) for sets, _ in goals], seconds, workers, deadline))
