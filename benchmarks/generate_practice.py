"""Sinh bộ test luyện tập và bố trí minh họa có thể tái tạo."""

import json
import math
from collections import Counter
from copy import deepcopy
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from shapely import Polygon
from shapely.affinity import affine_transform, rotate as rotate_shape, translate

from solve_layout import solve_with_report
from validate_layout import validate_layout


ARCHIVE = Path(__file__).resolve().parents[1] / "Demo_Hackathon" / "luyen-tap-1000.zip"
L, W = 6000, 1500
SEED = 20261208
PER_GROUP = 100


def rectangle(w, h):
    return [(0, 0), (w, 0), (w, h), (0, h)]


def rotate(vertices, degrees):
    angle = math.radians(degrees)
    c, s = math.cos(angle), math.sin(angle)
    return [(x * c - y * s, x * s + y * c) for x, y in vertices]


def rounded(vertices):
    return [[round(x, 6), round(y, 6)] for x, y in vertices]


def cluster(*pieces):
    """Mỗi mảnh là (id, bán kính hoặc đỉnh, góc quay, x, y) trong cụm."""
    shapes, placements, bounds = {}, [], []
    for name, shape, angle, dx, dy in pieces:
        if isinstance(shape, int):
            definition = {"radius": shape}
            placement = {"center": [dx, dy]}
            bounds.extend([(dx - shape, dy - shape), (dx + shape, dy + shape)])
        else:
            vertices = rounded(shape)
            definition = {"vertices": vertices}
            points = [(round(x + dx, 9), round(y + dy, 9)) for x, y in rotate(vertices, angle)]
            placement = {"vertices": points}
            bounds.extend(points)
        if name in shapes and shapes[name] != definition:
            raise ValueError(f"Hình dạng trùng id {name}")
        shapes[name] = definition
        placements.append({"piece_id": name, **placement})
    xs, ys = zip(*bounds)
    left, bottom = min(xs), min(ys)
    return shapes, shift(placements, -left, -bottom), max(xs) - left, max(ys) - bottom


def shift(placements, dx, dy):
    def move(point):
        return [round(point[0] + dx, 9), round(point[1] + dy, 9)]

    return [
        {"piece_id": p["piece_id"], "center": move(p["center"])} if "center" in p
        else {"piece_id": p["piece_id"], "vertices": [move(point) for point in p["vertices"]]}
        for p in placements
    ]


def dense_outline(corners, count, rng, *, flat_edges=()):
    """Giữ các góc và phân bổ đỉnh theo chiều dài thật của từng cạnh."""
    edges = list(zip(corners, corners[1:] + corners[:1]))
    lengths = [math.dist(a, b) for a, b in edges]
    weights = [length / sum(lengths) * (count - len(edges)) for length in lengths]
    segments = [1 + int(weight) for weight in weights]
    for i in sorted(range(len(edges)), key=lambda i: weights[i] % 1, reverse=True)[:count - sum(segments)]:
        segments[i] += 1
    vertices = []
    for i, (((ax, ay), (bx, by)), steps) in enumerate(zip(edges, segments)):
        bend = 0 if i in flat_edges else rng.uniform(-0.09, 0.09)
        for step in range(steps):
            t = step / steps
            offset = 4 * t * (1 - t) * bend
            vertices.append((ax + t * (bx - ax) - offset * (by - ay),
                             ay + t * (by - ay) + offset * (bx - ax)))
    return rounded(vertices)


def asymmetric(vertices):
    shape = Polygon(vertices)
    if not shape.is_valid or not shape.exterior.is_ccw:
        return False
    shape = translate(shape, -shape.centroid.x, -shape.centroid.y)
    limit = 2 * shape.area * 0.95 / 1.95
    for angle in (60, 90, 120, 180):
        if shape.intersection(rotate_shape(shape, angle, origin=(0, 0))).area >= limit:
            return False

    def overlap(angle):
        c, s = math.cos(math.radians(2 * angle)), math.sin(math.radians(2 * angle))
        reflected = affine_transform(shape, [c, s, s, -c, 0, 0])
        return shape.intersection(reflected).area

    candidates = sorted(range(0, 180, 6), key=overlap, reverse=True)[:3]
    return all(overlap(angle + i) < limit for angle in candidates for i in range(-5, 6))


def small_asymmetric(rng, profile):
    profiles = [
        [(0, 0), (1, .11), (.78, .36), (.56, .55), (.36, 1), (.08, .75)],
        [(0, .07), (.76, 0), (1, .25), (.66, .38), (.30, .33), (.43, .83), (.20, 1), (.05, .58)],
        [(0, .21), (.22, 0), (.88, .08), (1, .42), (.73, .72), (.48, .92), (.13, 1), (.05, .60)],
        [(0, .07), (.59, 0), (.62, .25), (1, .29), (.80, .55), (.44, .58), (.35, 1), (.06, .80)],
    ]
    for _ in range(80):
        w, h = rng.randint(55, 150), rng.randint(42, 135)
        corners = [((x + rng.uniform(-.065, .065)) * w, (y + rng.uniform(-.065, .065)) * h)
                   for x, y in profiles[profile]]
        vertices = dense_outline(corners, rng.choice([64, 96, 128, 160, 192, 224, 256]), rng)
        if asymmetric(vertices):
            return vertices
    raise ValueError("Không sinh được biên đa giác bất đối xứng.")


DENSE_SCENARIOS = ("long_hom", "sat_khe", "hut_khe", "xoay_cheo")


def circle_notch(rng, scenario):
    for _ in range(80):
        radius = rng.randint(15, 27)
        gap = 1 if scenario == "sat_khe" else rng.choice([1.01, 1.5, 2])
        left, bottom = rng.randint(17, 27), rng.randint(18, 27)
        opening = (2 * radius + 1.5 if scenario == "hut_khe" else
                   2 * (radius + gap) + rng.randint(0, 6))
        right = left + opening
        top = bottom + 2 * radius + gap + rng.randint(6, 17)
        width = right + rng.randint(26, 51)
        corners = [(0, 0), (width - 16, 6), (width, top - 14), (right, top + 4),
                   (right, bottom), (left, bottom), (left, top - 8), (3, top - 18)]
        vertices = dense_outline(corners, rng.choice([96, 128, 160, 192, 224, 256]), rng,
                                 flat_edges=(3, 4, 5))
        if asymmetric(vertices):
            angle = rng.randint(27, 68) if scenario == "xoay_cheo" else 0
            cy = top + radius + 6 if scenario == "hut_khe" else bottom + radius + gap
            center, = rotate([(left + radius + gap, cy)], angle)
            fitted = cluster(("rap_hom", vertices, angle, 0, 0), ("tron_khop_hom", radius, 0, *center))
            return fitted, radius
    raise ValueError("Không sinh được hõm bất đối xứng.")


def dense_mixed(rng, scenario):
    polygon_types, circle_types = rng.randint(5, 9), rng.randint(4, 7)
    polygon_copies, circle_copies = rng.randint(12, 20), rng.randint(10, 20)
    fitted, radius = circle_notch(rng, scenario)
    polygons = [cluster((f"da_giac_{i:02d}", small_asymmetric(rng, (i - 1) % 4),
                         rng.randint(0, 179), 0, 0))
                for i in range(1, polygon_types)]
    radii = sorted(rng.sample([r for r in range(9, 55) if r != radius], circle_types - 3)
                   + [rng.randint(5, 8), rng.randint(55, 62)])
    discs = [cluster((f"tron_{i:02d}", radius, 0, 0, 0))
             for i, radius in enumerate(radii, start=1)]
    return ([fitted] + polygons + rng.choices(polygons, k=polygon_copies - polygon_types)
            + discs + rng.choices(discs, k=circle_copies - circle_types))


def discs(rng, variant):
    r = rng.randint(84, 185)
    pitch = 2 * r + 1
    cols = rng.randint(3, 6)
    rows = rng.randint(2, 4)
    if variant == 0:
        return [cluster(*[("dia", r, 0, pitch * (x + (y % 2) / 2),
                           pitch * math.sqrt(3) / 2 * y)
                          for y in range(rows) for x in range(cols)])]
    small = math.floor(pitch / math.sqrt(2) - r - 1)
    return [cluster(
        *[("dia", r, 0, pitch * x, pitch * y) for y in range(rows) for x in range(cols)],
        *[("dem", small, 0, pitch * (x + .5), pitch * (y + .5))
          for y in range(rows - 1) for x in range(cols - 1)])]


def large_discs(rng, variant):
    r = rng.randint(495, 740) if variant == 0 else 750
    s = rng.randint(270, 460)
    rise = W - r - s
    dx = math.sqrt((r + s + 1)**2 - rise**2)
    return [cluster(("dia_lon", r, 0, r, r), ("dia_vua", s, 0, r + dx, W - s),
                    ("dia_dem", rng.randint(21, 55), 0, 30, W - 70))]


def pockets(rng, variant):
    r = rng.randint(47, 199)
    a, b = rng.randint(22, 70), rng.randint(19, 83)
    gap = 1 if variant == 0 else 1.000002
    opening = 2 * r + 2 * gap
    h = b + 4 * r + gap + rng.randint(6, 35)
    w = 2 * a + opening
    outline = [(0, 0), (w, 0), (w, b), (a, b), (a, h), (0, h)]
    if variant:
        outline = [(0, 0), (w, 0), (w, h), (w-a, h), (w-a, b), (a, b), (a, h), (0, h)]
    return [cluster(("rap", outline, 0, 0, 0),
                    ("dia", r, 0, a + r + gap, b + r + gap),
                    ("dia", r, 0, a + r + gap, b + 3*r + 2*gap))]


def interlock(rng, variant):
    if variant:
        a, b, h = rng.randint(30, 100), rng.randint(80, 160), rng.randint(75, 200)
        w = 2*a + b
        comb = [(0, 0), (w, 0), (w, 2*h), (a+b, 2*h), (a+b, h),
                (a, h), (a, 2*h), (0, 2*h)]
        peg = rectangle(b-2, h-1)
        return [cluster(("nga", comb, 0, 0, 0), ("luoi", peg, 0, a+1, h+1))] * rng.randint(2, 6)
    ys = sorted(rng.sample(range(80, 770, 25), rng.randint(6, 12)))
    w1, w2 = rng.randint(95, 220), rng.randint(150, 295)
    profile = [(0, 0)] + [(rng.randint(-32, 32), y) for y in ys] + [(0, 840)]
    left = [(0, 0), *[(w1 + x, y) for x, y in profile], (0, 840)]
    right = [profile[0], (w2, 0), (w2, 840), *profile[:0:-1]]
    return [cluster(("bien_1", left, 0, 0, 0), ("bien_2", right, 0, w1 + 3, 0))]


def strips(rng, variant):
    length = rng.randint(2600, 2960)
    if variant:
        # Chừa vài micromet cho sai số làm tròn đỉnh đầu vào.
        height, angle = W - .000003, rng.uniform(.35, 2.65)
    else:
        height, angle = rng.randint(35, 130), rng.uniform(36, 54)
    outline = rounded(rotate(rectangle(length, height), angle))
    return [cluster(("dai", outline, -angle, 0, 0))]


def handed(rng, variant):
    w, h = rng.randint(140, 370), rng.randint(140, 320)
    notch = rng.randint(30, 80)
    left = [(0, 0), (w, 0), (w, h), (notch, h-12), (notch, h//3), (0, h//2)]
    right = [(w-x, y) for x, y in reversed(left)]
    angle = rng.randint(8, 29)
    pairs = [cluster(("trai", left, angle, 0, 0))] * rng.randint(2, 5)
    pairs += [cluster(("phai", right, -angle, 0, 0))] * (1 if variant else len(pairs))
    return pairs


def precise_edges(rng, variant):
    w, h = rng.randint(190, 580), rng.randint(33, 140)
    if variant:
        outline = [(0, 0), (.000002, 0), (w/2, .000001), (w, 0),
                   (w, h), (w-.000003, h+.000001), (0, h)]
    else:
        n = 127
        outline = ([(w*i/n, 0) for i in range(n+1)]
                   + [(w*i/n, h) for i in range(n, -1, -1)])
    gap = 1.000002 if variant else 1
    return [cluster(("canh", outline, 0, 0, 0), ("dem", rectangle(37, h), 0, w+gap, 0))] * rng.randint(2, 5)


def load_cases(rng, variant):
    count = 2 if variant else 30
    groups = []
    for i in range(count):
        w, h = rng.randint(35, 160), rng.randint(26, 123)
        outline = [(0, 0), (w, 0), (w, h), (w*.55, h*.61), (0, h*.9)]
        shape = rng.randint(11, 45) if i % 3 == 0 else outline
        groups.append(cluster((f"rap_{i+1:02d}", shape, rng.randint(0, 179), 0, 0)))
    return groups + rng.choices(groups, k=40-count)


def scale_mix(rng, variant):
    w, h = rng.randint(700, 1390), rng.randint(480, 890)
    a = rng.randint(29, 120)
    outline = [(0, 0), (w, 0), (w, h), (w-a, h), (w-a, a), (a, a), (a, h), (0, h)]
    if variant:
        tip = rng.randint(180, 260)
        strip = [(0, 0), (tip, 0), (tip*.6, 1.001)]
        return [cluster(("khung", outline, 0, 0, 0), *[
            ("tam_giac", strip, 0, a+1, a+1+i*2.001) for i in range(rng.randint(6, 13))])]
    r = rng.randint(125, 210)
    return [cluster(("khung", outline, 0, 0, 0), ("dia", r, 0, w/2, a+r+1), *[
        ("nut", 1, 0, a+2+i*3, a+2) for i in range(rng.randint(8, 23))])]


GROUPS = (
    ("luoi_tron", discs, ("Đĩa đều xếp lục giác", "Hai cỡ đĩa ghép ô vuông")),
    ("tron_khe_1mm", large_discs, ("Khe Euclid giữa hai đĩa", "Đĩa đường kính bằng khổ vải")),
    ("tron_trong_rap_L", pockets, ("Hai đĩa trong hõm L", "Hai đĩa trong hõm U sát khe")),
    ("rang_long", interlock, ("Hai biên zíc zắc bất quy tắc", "Lưỡi khớp đáy và hai thành hõm")),
    ("xoay_cheo", strips, ("Dải dài cần xoay chéo", "Rập sát khổ cần góc xoay rất chính xác")),
    ("rap_trai_phai", handed, ("Rập trái phải có số lượng bằng nhau", "Rập trái phải có số lượng lệch")),
    ("dinh_thang_hang", precise_edges, ("256 đỉnh gồm các chuỗi thẳng hàng", "Cạnh cực ngắn và đỉnh gần thẳng hàng")),
    ("nhieu_loai", load_cases, ("Đúng 30 loại và 40 mảnh mỗi bộ", "Hai loại với tổng 40 mảnh mỗi bộ")),
    ("chenh_kich_thuoc", scale_mix, ("Rập lớn, đĩa lớn và nút bán kính 1 mm", "Tam giác mỏng trong hõm rập lớn")),
)


def build_case(groups, rng, *, row_width=L, preview_limit=None, tile_gap=1.01):
    definitions, tile = {}, []
    x = y = row_height = right = 0
    for shapes, placements, w, h in sorted(groups, key=lambda group: group[3], reverse=True):
        if x + w > row_width:
            x, y, row_height = 0, y + row_height + 1.01, 0
        definitions.update(shapes)
        tile.extend(shift(placements, x, y))
        right = max(right, x + w)
        x += w + 1.01
        row_height = max(row_height, h)
    counts = Counter(item["piece_id"] for item in tile)
    pieces = [{"id": name, "quantity": counts[name], **shape} for name, shape in definitions.items()]
    rng.shuffle(pieces)
    problem = {"L": L, "W": W, "pieces": pieces}
    pitch_x, pitch_y = right + tile_gap, y + row_height + tile_gap
    cols, rows = int((L + tile_gap) / pitch_x), int((W + tile_gap) / pitch_y)
    count = cols * rows if preview_limit is None else min(cols * rows, preview_limit)
    solution = {"placements": [
        {"set_id": index + 1, **placement}
        for index in range(count)
        for placement in shift(tile, (index % cols) * pitch_x, (index // cols) * pitch_y)
    ]}
    report = validate_layout(problem, solution)
    if not report["valid"] or report["n"] < 1:
        raise ValueError(report.get("error", "Không xếp đủ một bộ."))
    return problem, {"solution": solution, "report": report}


def encode(data):
    return (json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode()


def geometry_signature(problem):
    return tuple(sorted(encode({key: value for key, value in piece.items() if key != "id"})
                        for piece in problem["pieces"]))


def checker_cases():
    """Các biến thể đầu ra có kỳ vọng độc lập với kết quả của checker."""
    corners = rounded(rectangle(10, 8))
    square = {"L": L, "W": W, "pieces": [{"id": "a", "quantity": 1, "vertices": corners}]}
    left = {"set_id": 1, "piece_id": "a", "vertices": corners}
    for label, x, valid in (
        ("khe_dung_1", 11, True), ("khe_trong_dung_sai", 10.9999995, True),
        ("khe_ngoai_dung_sai", 10.999998, False), ("khe_0_99", 10.99, False),
        ("tiep_xuc", 10, False), ("giao_nhau", 9.5, False),
    ):
        right = {"set_id": 2, "piece_id": "a", "vertices": shift([left], x, 0)[0]["vertices"]}
        yield label, square, [left, right], valid, 2 if valid else 0

    for label, x, valid in (
        ("cham_mep", 0, True), ("qua_mep_trong_dung_sai", -.0000005, True),
        ("qua_mep_ngoai_dung_sai", -.000002, False),
    ):
        yield label, square, [{"set_id": 1, **shift([left], x, 0)[0]}], valid, int(valid)

    outline = rounded([(0, 0), (51, 0), (51, 7), (12, 7), (12, 25), (0, 20)])
    mixed = {"L": L, "W": W, "pieces": [{"id": "a", "quantity": 1, "vertices": outline},
                                         {"id": "b", "quantity": 1, "radius": 3}]}
    tile = [{"piece_id": "a", "vertices": outline}, {"piece_id": "b", "center": [16, 11]}]
    good = [{"set_id": index, **piece} for index in (1, 2)
            for piece in shift(tile, 100 * (index - 1), 0)]
    yield "hai_bo_day_du", mixed, good, True, 2
    yield "bo_nguyen_mot_bo", mixed, good[:2], True, 1
    yield "bo_do_dang", mixed, good[:-1], False, 0
    yield "rong", mixed, [], True, 0
    for label, field, value in (
        ("gan_sai_set_id", "set_id", 1), ("sai_id_manh", "piece_id", "khac"),
        ("tron_nam_trong_phan_dac", "center", [105, 5]),
    ):
        altered = deepcopy(good)
        altered[-1][field] = value
        yield label, mixed, altered, False, 0
    for label, vertices in (
        ("lat_guong", [[151-x, y] for x, y in outline]),
        ("dao_thu_tu_dinh", good[2]["vertices"][1:] + good[2]["vertices"][:1]),
        ("mat_dinh", good[2]["vertices"][:-1]),
    ):
        altered = deepcopy(good)
        altered[2]["vertices"] = vertices
        yield label, mixed, altered, False, 0
    for label, deviation, valid in (("dinh_trong_dung_sai", .0000001, True),
                                    ("dinh_ngoai_dung_sai", .00002, False)):
        vertices = deepcopy(good[2]["vertices"])
        vertices[1][0] += deviation
        altered = deepcopy(good)
        altered[2]["vertices"] = vertices
        yield label, mixed, altered, valid, 2 if valid else 0


DENSE_GROUP = "bien_nhieu_dinh"


def save_case(archive, name, problem, preview):
    archive.writestr(f"luyen-tap/train/{name}.json", encode(problem))
    archive.writestr(f"luyen-tap/previews/{name}.json", encode(preview))


def preserve_dense(archive):
    if ARCHIVE.exists():
        with ZipFile(ARCHIVE) as source:
            manifest = json.loads(source.read("luyen-tap/manifest.json"))
            dense = [row for row in manifest["tests"] if row["group"] == DENSE_GROUP]
            samples = [row for row in manifest["samples"] if row["id"].startswith(f"lt_{DENSE_GROUP}_")]
            if len(dense) != PER_GROUP or len(samples) != PER_GROUP:
                raise ValueError("ZIP hiện tại phải có đủ 100 test đa giác nhiều đỉnh.")
            for row in dense:
                for folder in ("train", "previews"):
                    member = f"luyen-tap/{folder}/{row['id']}.json"
                    archive.writestr(member, source.read(member))
            return dense, samples

    rng = Random(SEED + 1)
    catalog, samples = [], []
    for index in range(PER_GROUP):
        scenario = DENSE_SCENARIOS[index % len(DENSE_SCENARIOS)]
        name = f"lt_{DENSE_GROUP}_{index+1:03d}"
        problem, preview = build_case(dense_mixed(rng, scenario), rng, row_width=1050, preview_limit=6)
        report = preview["report"]
        _, reference = solve_with_report(problem)
        preview.update(scenario=scenario, reference=max((reference, report), key=lambda item: item["n"]))
        save_case(archive, name, problem, preview)
        polygons = [p for p in problem["pieces"] if "vertices" in p]
        discs = [p for p in problem["pieces"] if "radius" in p]
        samples.append({"id": name, "polygons": sum(p["quantity"] for p in polygons),
                        "circles": sum(p["quantity"] for p in discs),
                        "vertices": max(len(p["vertices"]) for p in polygons), "scenario": scenario})
        catalog.append({"id": name, "group": DENSE_GROUP, "verified_sets": report["n"], "WA": report["WA"]})
    return catalog, sorted(samples, key=lambda sample: (sample["vertices"], sample["id"]))


def main():
    rng = Random(SEED + 900)
    sample_rng = Random(SEED + 900)
    signatures = set()
    samples, catalog = [], []
    with TemporaryDirectory(dir=ARCHIVE.parent) as directory:
        pending = Path(directory) / ARCHIVE.name
        with ZipFile(pending, "w", compression=ZIP_DEFLATED) as archive:
            dense, dense_samples = preserve_dense(archive)
            for key, create, labels in GROUPS:
                selected = {2 * sample_rng.randrange(PER_GROUP // 2) + variant for variant in (0, 1)}
                for index in range(PER_GROUP):
                    variant = index % 2
                    goal = labels[variant]
                    name = f"lt_{key}_{index + 1:03d}"
                    for _ in range(100):
                        groups = create(rng, variant)
                        problem, preview = build_case(groups, rng, row_width=1450 if key == "nhieu_loai" else L,
                                                      preview_limit=8, tile_gap=1)
                        signature = geometry_signature(problem)
                        if signature not in signatures:
                            break
                    else:
                        raise ValueError(f"Không sinh được test khác biệt: {name}")
                    signatures.add(signature)
                    if key == "rap_trai_phai" and variant:
                        # Gốc cục bộ nằm ngoài hình. Phép dời này không đổi bố trí.
                        for piece in problem["pieces"]:
                            piece["vertices"] = rounded([(x-500.000001, y+19) for x, y in piece["vertices"]])
                        preview["report"] = validate_layout(problem, preview["solution"])
                        if not preview["report"]["valid"]:
                            raise ValueError(name)
                    preview["goal"] = goal
                    report = preview["report"]
                    catalog.append({"id": name, "group": key, "scenario": goal,
                                    "verified_sets": report["n"], "WA": report["WA"]})
                    save_case(archive, name, problem, preview)
                    if index in selected:
                        samples.append({"id": name, "label": goal})
                print(f"{key}: {PER_GROUP} test", flush=True)

            fixtures = []
            for name, problem, placements, valid, count in checker_cases():
                solution = {"placements": placements}
                report = validate_layout(problem, solution)
                if (report["valid"], report["n"]) != (valid, count):
                    raise ValueError(f"Ca checker {name}: {report}")
                fixtures.append({"id": name, "input": problem, "output": solution,
                                 "expected": {"valid": valid, "n": count}})
            archive.writestr("luyen-tap/checker-cases.json", encode(fixtures))
            archive.writestr("luyen-tap/manifest.json",
                             encode({"seed": SEED + 900, "samples": samples + dense_samples,
                                     "tests": catalog + dense}))
        pending.replace(ARCHIVE)
    print(f"{len(catalog + dense)} tests, {len(samples + dense_samples)} samples, {len(fixtures)} checker cases")


if __name__ == "__main__":
    main()
