// Hình học của bố trí, theo mm và gốc ở góc dưới trái tấm vải như đề.

// Màu theo loại mảnh, từ lớn đến nhỏ; loại thứ 9 trở đi dùng chung màu cuối.
const TONES = ["#F08A7B", "#8FB3E8", "#F4F1EA", "#B7A2E3", "#7CC6B5", "#EFB68B", "#5F86DB", "#E6A7C4", "#AEBBD2"];

const CIRCLE_SIDES = 72;

function outline(piece) {
  if (piece.vertices) return piece.vertices;
  return Array.from({ length: CIRCLE_SIDES }, (_, i) => {
    const t = (i / CIRCLE_SIDES) * 2 * Math.PI;
    return [piece.radius * Math.cos(t), piece.radius * Math.sin(t)];
  });
}

function bounds(points) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of points) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x);
    y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  return { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, cx: (x0 + x1) / 2, cy: (y0 + y1) / 2 };
}

function signedArea(points) {
  let sum = 0;
  points.forEach(([x, y], i) => {
    const [u, v] = points[(i + 1) % points.length];
    sum += x * v - u * y;
  });
  return sum / 2;
}

/** Danh sách loại mảnh kèm đường biên, khung bao, diện tích và màu. */
export function pieceTypes(problem) {
  const types = problem.pieces.map((piece, index) => {
    const points = outline(piece);
    const area = piece.radius ? Math.PI * piece.radius ** 2 : Math.abs(signedArea(points));
    return { index, id: piece.id, quantity: piece.quantity, radius: piece.radius, points, area, box: bounds(points) };
  });
  [...types].sort((a, b) => b.area - a.area).forEach((type, rank) => {
    type.color = TONES[Math.min(rank, TONES.length - 1)];
  });
  return types;
}

const turn = ([x, y], angle, dx, dy) => {
  const c = Math.cos(angle), s = Math.sin(angle);
  return [dx + x * c - y * s, dy + x * s + y * c];
};

const mean = (points) => points.reduce(([a, b], [x, y]) => [a + x / points.length, b + y / points.length], [0, 0]);

/**
 * Đổi một `placement` thành tư thế {type, set, a, x, y}: xoay góc `a` quanh gốc cục bộ rồi dời (x, y).
 * Mảnh sai hình (tệp tải lên bị lỗi) giữ tọa độ gốc trong `raw` để vẽ đúng như tệp ghi.
 * Trả null khi mảnh không đủ dữ liệu để vẽ.
 */
function poseOf(type, placement) {
  const pose = { type: type.index, set: placement.set_id, a: 0, x: 0, y: 0 };
  if (type.radius) {
    if (!Array.isArray(placement.center)) return null;
    [pose.x, pose.y] = placement.center;
    return pose;
  }
  const source = type.points, target = placement.vertices;
  if (!Array.isArray(target) || target.length < 3 || !target.every(Array.isArray)) return null;
  if (source.length !== target.length) return { ...pose, raw: target };
  const from = mean(source), to = mean(target);
  let dot = 0, cross = 0;
  source.forEach(([x, y], i) => {
    const p = x - from[0], q = y - from[1], u = target[i][0] - to[0], v = target[i][1] - to[1];
    dot += p * u + q * v;
    cross += p * v - q * u;
  });
  pose.a = Math.atan2(cross, dot);
  const [ox, oy] = turn(from, pose.a, 0, 0);
  pose.x = to[0] - ox;
  pose.y = to[1] - oy;
  const deformed = source.some((point, i) => {
    const [x, y] = turn(point, pose.a, pose.x, pose.y);
    return Math.hypot(x - target[i][0], y - target[i][1]) > 1e-3;
  });
  return deformed ? { ...pose, raw: target } : pose;
}

export function posesFromSolution(types, solution) {
  const byId = new Map(types.map((type) => [type.id, type]));
  return solution.placements
    .map((placement) => byId.has(placement?.piece_id) ? poseOf(byId.get(placement.piece_id), placement) : null)
    .filter(Boolean);
}

export const posesFromRecord = (rows) => rows.map(([type, set, a, x, y]) => ({ type, set, a, x, y }));

export const placedOutline = (types, pose) =>
  pose.raw ?? types[pose.type].points.map((point) => turn(point, pose.a, pose.x, pose.y));

/** JSON đáp án từ tư thế, dùng cho lượt đã ghi (bộ giải trả sẵn JSON cho các lượt chạy thật). */
export function solutionFromPoses(types, poses) {
  const digits = (value) => Number(value.toFixed(9));
  return {
    placements: poses.map((pose) => {
      const type = types[pose.type];
      const placement = { set_id: pose.set, piece_id: type.id };
      if (type.radius) placement.center = [digits(pose.x), digits(pose.y)];
      else placement.vertices = placedOutline(types, pose).map((point) => point.map(digits));
      return placement;
    }),
  };
}

/**
 * Thêm góc và vị trí mà trang xem của BTC đọc: `rotation` theo độ, `x`, `y` là trọng tâm trừ bán kính bao.
 * Giữ nguyên `vertices` nên tệp vẫn đúng chuẩn đáp án.
 */
export function siteFormat(types, solution) {
  const byId = new Map(types.map((type) => [type.id, type]));
  return {
    placements: solution.placements.map((placement) => {
      const type = byId.get(placement.piece_id);
      const pose = type && poseOf(type, placement);
      if (!pose || pose.raw || type.radius) return placement;
      const area = signedArea(type.points);
      let gx = 0, gy = 0;
      type.points.forEach(([x, y], k) => {
        const [u, v] = type.points[(k + 1) % type.points.length];
        gx += (x + u) * (x * v - u * y);
        gy += (y + v) * (x * v - u * y);
      });
      const center = [gx / (6 * area), gy / (6 * area)];
      const reach = Math.max(...type.points.map(([x, y]) => Math.hypot(x - center[0], y - center[1])));
      const [cx, cy] = turn(center, pose.a, pose.x, pose.y);
      return { ...placement, rotation: degrees(pose.a), x: cx - reach, y: cy - reach };
    }),
  };
}

export const degrees = (angle) => {
  const value = (((angle * 180) / Math.PI) % 360 + 360) % 360;
  return value > 359.9999 ? 0 : value;
};

function inside([x, y], polygon) {
  let hit = false;
  polygon.forEach(([x0, y0], i) => {
    const [x1, y1] = polygon[(i + 1) % polygon.length];
    if (y0 > y !== y1 > y && x < ((x1 - x0) * (y - y0)) / (y1 - y0) + x0) hit = !hit;
  });
  return hit;
}

function nearestOnSegment([x, y], [x0, y0], [x1, y1]) {
  const dx = x1 - x0, dy = y1 - y0;
  const t = Math.max(0, Math.min(1, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy || 1)));
  return [x0 + t * dx, y0 + t * dy];
}

function crosses(a, b, c, d) {
  const side = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]));
  return side(a, b, c) !== side(a, b, d) && side(c, d, a) !== side(c, d, b);
}

/** Khe Euclid giữa hai mảnh và hai điểm gần nhau nhất. Hình tròn đo từ tâm rồi trừ bán kính. */
export function measureGap(types, first, second) {
  const shape = (pose) => {
    const { radius } = types[pose.type];
    return radius ? { points: [[pose.x, pose.y]], radius } : { points: placedOutline(types, pose), radius: 0 };
  };
  const a = shape(first), b = shape(second);
  const best = { distance: Infinity, from: a.points[0], to: b.points[0] };
  const scan = (points, polygon, flip) => {
    for (const point of points) {
      polygon.forEach((start, i) => {
        const near = nearestOnSegment(point, start, polygon[(i + 1) % polygon.length]);
        const distance = Math.hypot(point[0] - near[0], point[1] - near[1]);
        if (distance < best.distance) Object.assign(best, { distance, from: flip ? near : point, to: flip ? point : near });
      });
    }
  };
  if (a.radius && b.radius) best.distance = Math.hypot(first.x - second.x, first.y - second.y);
  if (!b.radius) scan(a.points, b.points, false);
  if (!a.radius) scan(b.points, a.points, true);
  const overlap = (!b.radius && inside(a.points[0], b.points)) || (!a.radius && inside(b.points[0], a.points)) ||
    (!a.radius && !b.radius && a.points.some((p, i) => b.points.some((q, j) =>
      crosses(p, a.points[(i + 1) % a.points.length], q, b.points[(j + 1) % b.points.length]))));
  if (overlap) return { ...best, distance: 0 };
  const toward = (p, q, r) => {
    const t = r / (best.distance || 1);
    return [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t];
  };
  return {
    distance: Math.max(0, best.distance - a.radius - b.radius),
    from: toward(best.from, best.to, a.radius),
    to: toward(best.to, best.from, b.radius),
  };
}

export const vi = (value, digits = 0) =>
  value.toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits });

/** Hình SVG của một loại mảnh, cho danh sách và thẻ chọn bộ. */
export function pieceIcon(type) {
  const { x0, y1, w, h } = type.box;
  const pad = Math.max(w, h) * 0.05;
  const points = type.points.map(([x, y]) => `${(x - x0).toFixed(1)},${(y1 - y).toFixed(1)}`).join(" ");
  return `<svg viewBox="${-pad} ${-pad} ${w + 2 * pad} ${h + 2 * pad}" aria-hidden="true">` +
    `<polygon points="${points}" fill="${type.color}" stroke="#141C3A" stroke-width="1.5" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>`;
}
