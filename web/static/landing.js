import * as THREE from "three";
import Lenis from "./vendor/lenis.mjs";
import { Cloth, Pieces, Stage, Tape, Threads, clamp, ease, easeOut, hidden, lerp, span } from "./cloth.js";
import { pieceIcon, pieceTypes, posesFromRecord, posesFromSolution, vi } from "./layout.js";

const $ = (id) => document.getElementById(id);
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const sections = ["trai", "khe", "cach", "soi", "nhom", "chon"];
const DIVE = 520;  // Số mili giây máy quay bay tới sợi chỉ được bấm.
const STANDING = 620;  // Số mm vải buông ra khi cuộn vải còn đứng.

const load = async (path, body) => {
  const response = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json();
};

/* ------------------------------------------------------------------ cuộn trang */

const lenis = still ? null : new Lenis({ duration: 1.25, easing: (t) => Math.min(1, 1.001 - 2 ** (-10 * t)) });
document.querySelectorAll('a[href^="#"]').forEach((link) => link.addEventListener("click", (event) => {
  if (!lenis) return;
  event.preventDefault();
  lenis.scrollTo(link.getAttribute("href"), { duration: 1.6 });
}));

let tracks = {};
function measure() {
  for (const id of sections) {
    const { offsetTop, offsetHeight } = $(id);
    tracks[id] = { top: offsetTop, length: offsetHeight - innerHeight };
  }
}
/** Tiến độ 0–1 của một nhịp, tính khi phần ghim của nó đang giữ màn hình. */
const progress = (id, y) => clamp((y - tracks[id].top) / Math.max(1, tracks[id].length));
/** 0–1 trong lúc nhịp trượt vào màn hình. */
const entering = (id, y) => clamp((y - tracks[id].top + innerHeight) / innerHeight);

function place(node, opacity, transform = "none") {
  node.style.opacity = opacity;
  node.style.transform = transform;
  node.style.visibility = opacity > 0.005 ? "visible" : "hidden";
}

/** Bốn mảnh mang tên thành viên, chung đường cắt cong nên ghép khít vào nhau. Tọa độ mm trên tấm vải. */
function crewTypes(names) {
  const seams = [(t) => 40 * Math.sin(Math.PI * t), (t) => 150 * Math.sin(Math.PI * t), (t) => 110 * Math.sin(2 * Math.PI * t),
    (t) => -150 * Math.sin(Math.PI * t), (t) => -40 * Math.sin(Math.PI * t)];
  const grid = Array.from({ length: 41 }, (_, i) => i / 40);
  const wide = 1430, left = 140, low = 70, tall = 1360, gap = 12;
  return pieceTypes({
    pieces: names.map((name, k) => {
      const side = (j, shift) => grid.map((t) => [left + j * wide + seams[j](t) + shift, low + t * tall]);
      const right = side(k + 1, -gap), back = side(k, gap).reverse();
      const x0 = back[0][0], x1 = right.at(-1)[0];
      // Mép trên khoét cổ áo, mỗi mảnh sâu một kiểu.
      const neck = grid.slice(1, -1).map((t) => [x1 + (x0 - x1) * t, low + tall - [150, 70, 70, 150][k] * Math.sin(Math.PI * t) ** 2]);
      return { id: name, quantity: 1, vertices: [...right, ...neck, ...back] };
    }),
  }).map((type) => ({ ...type, name: type.id }));
}

/* ------------------------------------------------------------------ các nhịp phần chữ */

// Mốc trong nhịp "cách làm": mỗi bước giữ một đoạn rồi bố trí biến hình sang bước sau.
const STEP_AT = [0, 0.17, 0.34, 0.5, 0.67, 0.84];
const stepBlend = (p, i) => span(p, STEP_AT[i] - 0.08, STEP_AT[i] + 0.035);
let steps = [];
let film = null;

function drawText(y) {
  const p1 = progress("trai", y), p3 = progress("cach", y), p4 = progress("soi", y);
  const away = easeOut(span(p1, 0.03, 0.2));
  place($("wLeft"), 1 - span(p1, 0.08, 0.2), `translateX(${-away * 22}vw)`);
  place($("wRight"), 1 - span(p1, 0.08, 0.2), `translateX(${away * 22}vw)`);
  place($("intro"), 1 - span(p1, 0.02, 0.14), `translateY(${-away * 60}px)`);
  place($("size"), 1 - span(p1, 0.02, 0.14), `translateY(${-away * 60}px)`);
  const rise = easeOut(span(p1, 0.16, 0.38)), gone = span(p1, 0.52, 0.64);
  place($("wOne"), span(p1, 0.16, 0.28) * (1 - gone), `translateY(${(1 - rise) * 55 - gone * 12}vh)`);
  place($("wTwelve"), span(p1, 0.2, 0.32) * (1 - gone), `translateY(${(1 - rise) * 70 - gone * 12}vh)`);
  place($("setText"), span(p1, 0.28, 0.36) * (1 - span(p1, 0.6, 0.68)));

  const p2 = progress("khe", y);
  place($("kheText"), 1 - span(p2, 0.88, 1), `translateY(${-span(p2, 0.88, 1) * 40}px)`);
  place($("lab"), span(entering("khe", y), 0.75, 1) * (1 - span(p2, 0.88, 1)));

  document.body.classList.toggle("on-denim", Boolean(film) && entering("khe", y) > 0.75 && entering("cach", y) < 0.2);

  const now = STEP_AT.findLastIndex((_, i) => i === 0 || stepBlend(p3, i) > 0.5);
  const shown = entering("cach", y) > 0.8 && p4 === 0 ? 1 - span(entering("soi", y), 0, 0.4) : 0;
  [...$("steps").children].forEach((node, i) => {
    const t = i === 0 ? 1 : stepBlend(p3, i), next = i === STEP_AT.length - 1 ? 0 : stepBlend(p3, i + 1);
    place(node, shown * span(t, 0.5, 0.9) * (1 - span(next, 0.05, 0.4)), `translateY(${(1 - easeOut(t)) * 34 - next * 34}px)`);
  });
  place($("score"), shown);
  if (steps.length) {
    const t = now ? stepBlend(p3, now) : 1, before = steps[Math.max(0, now - 1)], after = steps[now];
    $("scoreSets").textContent = Math.round(lerp(before.n, after.n, span(t, 0.5, 1)));
    $("scoreUse").textContent = after.note;
  }

  const lift = easeOut(span(entering("soi", y), 0.45, 1)), leave = entering("nhom", y), last = entering("chon", y);
  place($("wThreads"), span(entering("soi", y), 0.45, 0.8) * (1 - span(leave, 0.1, 0.5)), `translate(-50%, ${(1 - lift) * 40}vh)`);
  place($("facts"), span(p4, 0.05, 0.2) * (1 - span(leave, 0, 0.3)));
  const meet = easeOut(span(leave, 0.5, 1));
  place($("crew"), span(leave, 0.5, 0.85) * (1 - span(last, 0.05, 0.4)), `translateY(${(1 - meet) * 60 - last * 40}px)`);
  $("chonPin").classList.toggle("in", $("chonPin").classList.contains("in") ? last > 0.6 : last > 0.8);
}

/* ------------------------------------------------------------------ cảnh 3D */

class Film {
  constructor(data) {
    const stage = this.stage = new Stage($("film"));
    this.cloth = new Cloth(stage);
    this.tape = new Tape(stage);
    this.threads = new Threads(stage, data.benchmark.tests.map(([, use]) => use));

    const types = pieceTypes(data.story.input);
    const layouts = steps.map((step) => posesFromRecord(step.poses));
    const most = types.map((type) => Math.max(type.quantity, ...layouts.map((poses) => poses.filter((pose) => pose.type === type.index).length)));
    this.pieces = new Pieces(stage, types, most);
    this.flat = this.pieces.floating(stage.width);
    // Chuỗi bố trí: một bộ lơ lửng → sáu bố trí thật của một lượt BOLT. Mỗi lần ghép lấy trạng thái cuối của lần trước.
    let from = this.flat;
    this.moves = layouts.map((poses) => {
      const move = this.pieces.arrange(from, poses, (type, target) => ({ ...hidden(target.x + 200, 2100, 700), a: target.a + 1.2, tx: 0.8 }));
      from = move[1];
      return move;
    });
    this.lifted = this.flat.map((state) => ({ ...state, z: 1400, s: 0 }));

    this.gone = this.moves.at(-1)[1].map((state) => ({ ...state, z: 1400, s: 0 }));

    this.crew = new Pieces(stage, crewTypes(data.members), data.members.map(() => 1));

    this.sampleTypes = pieceTypes(data.example);
    this.sample = new Pieces(stage, this.sampleTypes, this.sampleTypes.map((type) => type.quantity * 2));
    this.rules = data.rules;
    this.above = this.sample.arrange(this.sample.current, posesFromSolution(this.sampleTypes, data.rules.khe_1mm.solution),
      (type, target) => ({ ...hidden(target.x, target.y + 60, 260), a: target.a + 0.8, tx: 0.7 }));
    this.rule = { name: "khe_1mm", start: this.above[1], end: this.above[1], from: -1e9, reach: 0 };
    this.resize();
  }

  setRule(name) {
    const poses = posesFromSolution(this.sampleTypes, this.rules[name].solution);
    const [start, end] = this.sample.arrange(this.sample.current, poses, (type, target) => ({ ...hidden(target.x, target.y + 60, 260), a: 0.8 }));
    this.rule = { ...this.rule, name, start, end, from: performance.now() };
    const bad = { khe_1mm: [], khe_0_99mm: [400, 541], bo_do_dang: [400, 541] }[name];
    this.sample.items.forEach((_, i) => { this.sample.current[i].bad = bad.length && end[i].x > bad[0] && end[i].x < bad[1]; });
    this.sample.tint((state) => (state.bad ? "#ffb8ab" : "#ffffff"));
  }

  resize() {
    this.stage.resize();
    this.frame = this.keyframes();
  }

  /** Mỗi khung hình: ngắm `target` (m) theo hướng `dir`, đủ thấy `wide` × `tall` mét, dời hình đi `shift` phần màn hình. */
  keyframes() {
    const { stage } = this, { camera } = stage;
    const portrait = camera.aspect < 0.85;
    const stacked = camera.aspect <= 1.2;  // Cùng ngưỡng với style.css: chữ ở trên, cuộn vải ở dưới.
    const slope = 2 * Math.tan((camera.fov * Math.PI) / 360);
    const shot = this.shot = (target, dir, wide, tall, shift = [0, 0]) => {
      const distance = Math.max(tall / slope, wide / (slope * camera.aspect));
      return { target, shift, position: target.clone().addScaledVector(new THREE.Vector3(...dir).normalize(), distance) };
    };
    const bolt = new THREE.Vector3(-0.12, 0.76, 0);
    const middle = stage.world(3000, 750);
    const along = [-0.75, 1, 0.12];  // Màn hình dọc nhìn dọc theo chiều dài vải.
    const over = (tall, shift) => (portrait ? shot(middle, along, 2.6, 6.4, [0, 0.1]) : shot(middle, [0, 1, 1.15], 6.7, tall, shift));
    return {
      hero: shot(bolt, [0.05, 0.1, 1], 1.5, stacked ? 4.5 : 2.75, stacked ? [0, 0.04] : [0.025, 0]),
      burst: shot(bolt, [0.3, 0.16, 1], stacked ? 1.5 : 2, stacked ? 4.1 : 3.1, stacked ? [0, 0.075] : [0.02, 0]),
      spread: over(3.6, [0, 0.1]),
      near: shot(stage.world(461, 34, 8), [0.12, 1, 0.85], 0.16, Math.min(0.13, 0.2 / camera.aspect), portrait ? [0, 0] : [0.12, 0.2]),
      wider: shot(stage.world(545, 34, 8), [0.12, 1, 0.85], 0.42, 0.38, portrait ? [0, 0] : [0.08, 0.2]),
      overview: over(3.6, [0, 0.16]),
      block: portrait ? shot(stage.world(450, 750), along, 2.3, 3.2, [0, 0.1]) : shot(stage.world(400, 750), [-0.1, 1, 1], 2.9, 2.5, [0, 0.16]),
      threads: portrait ? shot(new THREE.Vector3(-1.6, 0.42, -0.75), [-0.55, 0.3, 1], 1.6, 3.6, [0, -0.08]) : shot(new THREE.Vector3(0, 0.45, -0.7), [0.06, 0.2, 1], 7.1, 2.9, [0, 0.02]),
      crew: portrait ? shot(middle, [0, 1, 0.75], 1.66, 2.4, [0, 0.1]) : shot(middle, [0, 1, 0.8], 6.5, 3.3, [0, 0.14]),
      pick: shot(bolt, [-0.04, 0.12, 1], 1.5, portrait ? 4.4 : 3.5, portrait ? [0, -0.02] : [0, 0.12]),
    };
  }

  look(a, b, t) {
    const { camera, renderer } = this.stage;
    const u = ease(clamp(t));
    const view = this.view = {
      position: new THREE.Vector3().lerpVectors(a.position, b.position, u), target: new THREE.Vector3().lerpVectors(a.target, b.target, u),
      shift: [lerp(a.shift[0], b.shift[0], u), lerp(a.shift[1], b.shift[1], u)],
    };
    camera.position.copy(view.position);
    camera.lookAt(view.target);
    const { clientWidth: width, clientHeight: height } = renderer.domElement;
    camera.setViewOffset(width, height, -view.shift[0] * width, -view.shift[1] * height, width, height);
  }

  /** Bay từ khung hình đang thấy tới sợi chỉ `index`, đặt phần ngọn của nó giữa màn hình. */
  diveTo(index) {
    const top = this.stage.world(...this.threads.point(index, 0.8));
    this.dive = { start: performance.now(), from: this.view, to: this.shot(top, [0.04, 0.16, 1], 0.3, 0.42) };
  }

  /** Mảnh của một bộ bay quanh cuộn vải đứng; `out` đẩy chúng ra xa khi cuộn trang. */
  orbit(time, out) {
    const states = this.lifted.slice();
    const visible = this.pieces.items.map((_, i) => i).filter((i) => this.flat[i].s);
    visible.forEach((index, k) => {
      const turn = (k / visible.length) * Math.PI * 2 + time * 0.16 + out * 0.9;
      const reach = lerp(700, 1080, out) + (k % 3) * 150;
      const bob = Math.sin(time * 0.8 + k * 1.9) * 28;
      states[index] = {
        x: 2950 + Math.cos(turn) * reach, y: 750 + Math.sin(turn) * reach * 0.8,
        z: lerp(180, 120, out) + ((k * 5) % 12) * lerp(96, 124, out) + bob,
        a: Math.sin(k * 2.3) * 0.5 + Math.sin(time * 0.5 + k) * 0.12, tx: Math.PI / 2 - 0.25 + Math.sin(k) * 0.2, ty: Math.cos(turn) * 0.5,
        s: lerp(1.05, 1.45, out), set: 1,
      };
    });
    return states;
  }

  /** Bốn mảnh tên: `up` lơ lửng và tách nhau, `down` nằm khít. Màn hình dọc xếp 2 × 2 cho tên đủ lớn. */
  crewStates(time) {
    const { aspect } = this.stage.camera, small = aspect < 0.85;
    const scale = small ? 0.5 : 1;
    const down = this.crew.types.map(({ box }, k) => ({
      x: small ? 3000 + (k % 2 ? 1 : -1) * 370 : box.cx, y: small ? 750 + (k < 2 ? 1 : -1) * 352 : box.cy,
      z: 2, a: 0, tx: 0, ty: 0, s: scale, set: 1,
    }));
    const up = down.map((state, k) => ({
      ...state, x: 3000 + (state.x - 3000) * 1.04, z: (330 + (k % 2) * 130 + Math.sin(time * 0.9 + k * 1.9) * 30) * scale,
      a: [0.1, -0.08, 0.07, -0.1][k] + Math.sin(time * 0.5 + k) * 0.03, tx: 0.2 + Math.sin(time * 0.7 + k * 2) * 0.08, ty: [0.2, -0.16, 0.16, -0.2][k],
      s: scale * 0.92,
    }));
    return { up, down, away: up.map((state, k) => ({ ...state, z: 1900 + k * 160, tx: 1.1, s: 0 })) };
  }

  /** Đưa cuộn vải từ thế đứng (lay = 0) xuống nằm bàn rồi trải ra (open = chiều dài vải). */
  bolt(lay, open, time) {
    const key = `${lay}|${open}|${lay < 1 ? time : 0}`;
    if (key === this.boltKey) return;
    this.boltKey = key;
    const { group } = this.cloth;
    group.rotation.x = (1 - lay) * (Math.PI / 2);
    group.position.set((1 - lay) * (3000 - open), (1 - lay) * 850, (1 - lay) * 46 + Math.sin(lay * Math.PI) * 120);
    this.cloth.shape({ open, wave: 1 - lay, time });
  }

  draw(y, time) {
    const { stage, frame: shots } = this;
    const p1 = progress("trai", y), p2 = progress("khe", y), p3 = progress("cach", y);
    const toGap = entering("khe", y), toSteps = entering("cach", y), toThreads = entering("soi", y), toCrew = entering("nhom", y), toPick = entering("chon", y);
    const picking = toPick > 0.5;
    const standing = p1 < 1 && toGap === 0;

    // Cuộn vải
    const lay = picking ? 0 : ease(span(p1, 0.5, 0.74));
    const open = picking ? STANDING : lerp(STANDING, stage.length, ease(span(p1, 0.66, 0.98)));
    this.bolt(lay, open, time);
    this.tape.group.visible = !picking && p1 > 0.9;
    this.threads.mesh.visible = !picking && toThreads > 0.3 && toCrew < 0.7;
    this.threads.rise.value = span(toThreads, 0.35, 1) * 0.5 + span(progress("soi", y), 0, 0.4) * 0.5;
    this.threads.rise.value *= 1 - span(toCrew, 0, 0.7);
    this.threads.time.value = time;

    // Mảnh rập
    if (picking) {
      const orbit = this.orbit(time, 0.25);
      this.pieces.blend(orbit, orbit, 1);
    } else if (standing) {
      this.pieces.blend(this.orbit(time, easeOut(span(p1, 0.04, 0.4))), this.flat, span(p1, 0.5, 0.92), { stagger: 0.2, arc: 120 });
    } else if (toCrew > 0) {
      this.pieces.blend(this.moves.at(-1)[1], this.gone, span(toCrew, 0, 0.6), { stagger: 0.4, arc: 0 });
    } else if (toSteps < 0.35) {
      this.pieces.blend(this.flat, this.lifted, span(toGap, 0.05, 0.75), { stagger: 0.2, arc: 0 });
    } else {
      const index = STEP_AT.findLastIndex((_, i) => i === 0 || stepBlend(p3, i) > 0);
      const t = index ? stepBlend(p3, index) : span(toSteps, 0.4, 1);
      this.pieces.blend(...(index ? this.moves[index] : [this.drop ??= this.dropIn(), this.moves[0][1]]), t, { stagger: 0.55, arc: 320 });
    }
    this.pieces.group.visible = picking || toGap < 0.98 || (toSteps > 0.35 && toCrew < 0.6);
    this.crew.group.visible = !picking && toCrew > 0.3;
    if (this.crew.group.visible) {
      const { up, down, away } = this.crewStates(time), settle = span(progress("nhom", y), 0.12, 0.7);
      if (toCrew < 1) this.crew.blend(away, up, span(toCrew, 0.35, 1), { stagger: 0.35, arc: 0 });
      else this.crew.blend(up, down, settle, { stagger: 0.45, arc: 60 });
    }
    this.sample.group.visible = toGap > 0.35 && toSteps < 0.5;
    const { rule } = this;
    if (toGap < 1) this.sample.blend(...this.above, span(toGap, 0.4, 1), { stagger: 0, arc: 0 });
    else this.sample.blend(rule.start, rule.end, still ? 1 : span(performance.now() - rule.from, 0, 900), { stagger: 0, arc: 40 });
    const reach = rule.name === "bo_do_dang" ? 1 : 0;
    rule.reach = still ? reach : lerp(rule.reach, reach, 0.07);

    // Máy quay và vùng đổ bóng
    if (this.dive) this.look(this.dive.from, this.dive.to, span(performance.now() - this.dive.start, 0, DIVE));
    else if (picking) this.look(shots.pick, shots.pick, 1);
    else if (standing) {
      if (p1 < 0.45) this.look(shots.hero, shots.burst, span(p1, 0, 0.4));
      else this.look(shots.burst, shots.spread, span(p1, 0.45, 0.95));
    } else if (toSteps === 0) {
      if (toGap < 1) this.look(shots.spread, shots.near, toGap);
      else this.look(shots.near, shots.wider, rule.reach);
    } else if (toThreads === 0) {
      if (toSteps < 1) this.look(rule.reach > 0.5 ? shots.wider : shots.near, shots.overview, toSteps);
      else if (p3 < 0.24) this.look(shots.overview, shots.block, span(p3, 0.09, 0.2));
      else this.look(shots.block, shots.overview, span(p3, 0.26, 0.37));
    } else if (toCrew === 0) this.look(shots.overview, shots.threads, toThreads);
    else this.look(shots.threads, shots.crew, toCrew);
    const area = picking || standing && p1 < 0.6 ? 2 : toGap > 0.6 && toSteps < 0.3 ? 0.5 : 3.6;
    if (area !== this.area) {
      this.area = area;
      stage.lightArea(area === 0.5 ? -2.5 : 0, area);
    }

    // Nhòe để đổi cảnh sang cuộn vải đứng ở nhịp cuối
    const blur = still ? 0 : (1 - Math.abs(toPick - 0.5) * 2) * 16;
    $("film").style.filter = blur > 0.3 ? `blur(${blur.toFixed(1)}px)` : "none";
    this.callout(toGap === 1 && toSteps === 0);
    stage.render();
  }

  /** Nhãn số đo bám theo khe giữa hai mảnh của bộ 2. */
  callout(on) {
    const node = $("gap");
    node.hidden = !on;
    if (!on) return;
    const { camera } = this.stage;
    camera.updateMatrixWorld();
    const { x, y } = this.stage.world(460.5, 60, 11).project(camera);
    node.style.transform = `translate(${((x + 1) / 2) * innerWidth}px, ${((1 - y) / 2) * innerHeight}px)`;
  }

  /** Bố trí đầu tiên rơi xuống từ phía trên bàn. */
  dropIn() {
    return this.moves[0][1].map((state) => (state.s ? { ...state, y: state.y + 500, z: 900, a: state.a + 1, tx: 0.8, s: 0 } : state));
  }

  /** Số thứ tự sợi chỉ dưới con trỏ, hoặc -1. */
  threadAt(event) {
    const point = new THREE.Vector2((event.clientX / innerWidth) * 2 - 1, 1 - (event.clientY / innerHeight) * 2);
    const ray = new THREE.Raycaster();
    ray.setFromCamera(point, this.stage.camera);
    const hit = ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 0, 1), this.stage.width / 2000 + 0.016), new THREE.Vector3());
    if (!hit || hit.y < 0 || hit.y > 1.1) return -1;
    const index = Math.floor(((hit.x + this.stage.length / 2000) * 1000) / this.threads.step);
    return index >= 0 && index < this.threads.count ? index : -1;
  }
}

/* ------------------------------------------------------------------ tương tác */

function openDemo(name) {
  document.body.classList.add("leaving");
  setTimeout(() => { location.href = `/demo?set=${name}`; }, still ? 0 : 620);
}
// Quay lại bằng nút Back: trình duyệt có thể giữ nguyên trang lúc đang bay vào sợi chỉ.
addEventListener("pageshow", () => {
  document.body.classList.remove("leaving", "diving");
  if (film) film.dive = null;
  $("probe").dispatchEvent(new PointerEvent("pointerleave"));  // Bỏ chọn sợi và nhãn của nó.
  lenis?.start();
});

function showVerdict(name, { report }) {
  const note = report.valid ? "bộ được tính" : `bộ được tính. ${report.error.replace(/(\d)\.(\d)/g, "$1,$2")}`;
  $("verdict").replaceChildren(Object.assign(document.createElement("b"), { textContent: report.n }),
    Object.assign(document.createElement("span"), { textContent: note }));
  $("verdict").classList.toggle("bad", !report.valid);
  $("gap").firstElementChild.textContent = name === "khe_0_99mm" ? "0,99 mm" : "1 mm";
}

function setupThreads(film, tests) {
  const name = (index) => `set_${String(index).padStart(6, "0")}`;
  let focused = -1;
  const focus = (index) => {
    if (index === focused || film.dive) return;
    focused = index;
    film.threads.focus(index);
    $("tag").hidden = index < 0;
  };
  $("probe").addEventListener("pointermove", (event) => {
    const index = film.threadAt(event);
    focus(index);
    if (index < 0 || film.dive) return;
    describe(index);
    const left = Math.min(event.clientX + 16, innerWidth - $("tag").offsetWidth - 12);
    $("tag").style.transform = `translate(${left}px, ${event.clientY - 48}px)`;
  });
  const describe = (index) => {
    const [sets, use, ceiling] = tests[index];
    $("tag").textContent = `${name(index)}: ${sets} bộ, dùng ${vi(use, 2)}% vải, trần ${ceiling} bộ`;
  };
  $("probe").addEventListener("pointerleave", () => focus(-1));
  $("probe").addEventListener("click", (event) => {
    const index = film.threadAt(event);
    if (index < 0 || film.dive) return;
    if (still) return openDemo(name(index));
    focus(index);
    describe(index);
    const tag = $("tag");
    tag.style.transform = `translate(${(innerWidth - tag.offsetWidth) / 2}px, ${innerHeight * 0.72}px)`;
    document.body.classList.add("diving");
    lenis?.stop();
    film.diveTo(index);
    // Gọi trang demo khi đang bay: nó hòa vào đúng lúc máy quay tới sợi (xem @view-transition trong style.css).
    setTimeout(() => { location.href = `/demo?set=${name(index)}`; }, DIVE * 0.7);
  });
}

function renderChoices(choices, tests) {
  $("choices").replaceChildren(...choices.map(({ name, input }) => {
    const types = pieceTypes(input).sort((a, b) => b.area - a.area);
    const pieces = types.reduce((sum, type) => sum + type.quantity, 0);
    const card = document.createElement("button");
    card.type = "button";
    card.className = "choice";
    card.innerHTML = `<span class="bits">${types.slice(0, 8).map(pieceIcon).join("")}</span><strong>${name}</strong>` +
      `<small>${pieces} mảnh, ${types.length} loại<br>Đã xếp được ${tests[Number(name.slice(4))][0]} bộ</small>`;
    card.addEventListener("click", () => openDemo(name));
    return card;
  }));
}

/* ------------------------------------------------------------------ khởi động */

measure();
drawText(scrollY);
const started = performance.now();
function loop(now) {
  lenis?.raf(now);
  const y = lenis ? lenis.scroll : scrollY;
  drawText(y);
  film?.draw(y, still ? 0 : (now - started) / 1000);
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
addEventListener("resize", () => { measure(); film?.resize(); });

await Promise.all([document.fonts.load("400 60px 'Shrikhand VN'", "Xếp"), document.fonts.load("700 20px 'Bricolage Grotesque'")]);
document.documentElement.classList.add("ready");
measure();

const names = ["khe_1mm", "khe_0_99mm", "bo_do_dang"];
const [story, benchmark, choices, example, ...solutions] = await Promise.all([
  load("/static/data/story.json"), load("/static/data/benchmark.json"), load("/static/data/choices.json"),
  load("/api/sample?name=vi_du_input"), ...names.map((name) => load(`/api/example-layout?name=${name}`)),
]);
const reports = await Promise.all(solutions.map((solution) => load("/api/check", { input: example, solution })));
const rules = Object.fromEntries(names.map((name, i) => [name, { solution: solutions[i], report: reports[i] }]));

// Sáu cảnh của web/record.py: sơ đồ an toàn, một khối, ghép khối, nén dải, lặp ô, sơ đồ được chọn.
steps = story.steps.map((step, i) => ({ ...step, note: i === 1 ? "bộ trong một khối" : `bộ, dùng ${vi(step.use, 2)}% vải` }));
$("fSets").textContent = vi(benchmark.sets);
$("fUse").textContent = `${vi(benchmark.utilization, 2)}%`;
$("fPass").textContent = `${vi(benchmark.passed)}/${vi(benchmark.tests.length)}`;
renderChoices(choices, benchmark.tests);
document.querySelectorAll("[name=rule]").forEach((input) => input.addEventListener("change", () => {
  showVerdict(input.value, rules[input.value]);
  film?.setRule(input.value);
}));
const chosen = document.querySelector("[name=rule]:checked").value;
showVerdict(chosen, rules[chosen]);

try {
  const members = [...$("members").children].map((node) => node.textContent);
  film = new Film({ story, benchmark, example, rules, members });
  document.body.classList.add("has-film");
  if (chosen !== "khe_1mm") film.setRule(chosen);
  setupThreads(film, benchmark.tests);
} catch (error) {
  console.warn("Không mở được WebGL, trang chỉ hiện phần chữ.", error);
}
