import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";
import { LIMITS, isBolt, journal, race } from "./bolt.js";
import { Cloth, Lines, Pieces, Stage, Tape, TOP, clamp, ease, hidden } from "./cloth.js";
import {
  degrees, measureGap, pieceIcon, pieceTypes, placedOutline, posesFromRecord, posesFromSolution, siteFormat, solutionFromPoses, vi,
} from "./layout.js";

const $ = (id) => document.getElementById(id);
const MODE_NAMES = { timed: "BOLT", fast: "Xếp nhanh", recorded: "BOLT, đã ghi", checked: "Chấm tệp", preview: "Minh họa" };
/** Lượt đã ghi có thể là của thuật toán cũ, nên tên lấy theo chính sự kiện trong đó. */
const modeName = (run) => (run.mode === "recorded" && !isBolt(run.events) ? "Ghép ô (bản cũ), đã ghi" : MODE_NAMES[run.mode]);
const PRACTICE_GROUPS = {
  luoi_tron: "Hình tròn xếp dày", tron_khe_1mm: "Hình tròn lớn sát khe 1 mm", tron_trong_rap_L: "Hình tròn trong hõm",
  rang_long: "Đa giác lồng nhau", xoay_cheo: "Dải dài cần xoay", rap_trai_phai: "Cặp rập trái và phải",
  bien_nhieu_dinh: "Đa giác nhỏ nhiều đỉnh và hình tròn", dinh_thang_hang: "Đỉnh thẳng hàng và gần thẳng hàng",
  nhieu_loai: "Nhiều mảnh mỗi bộ", chenh_kich_thuoc: "Chênh kích thước",
};
const DENSE_SCENARIOS = { long_hom: "Hình tròn vừa hõm", sat_khe: "Khe đúng 1 mm", hut_khe: "Miệng hõm hụt khe", xoay_cheo: "Cụm xoay chéo" };
const still = matchMedia("(prefers-reduced-motion: reduce)");

async function api(path, body) {
  const options = body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("Không kết nối được máy chủ. Kiểm tra cửa sổ đang chạy web/server.py.");
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function element(tag, text, attributes = {}) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  return node;
}

function showError(id, message) {
  $(id).textContent = message ?? "";
  $(id).hidden = !message;
}

/* ------------------------------------------------------------------ bàn cắt */

const raycaster = new THREE.Raycaster();

class Table {
  constructor(canvas) {
    this.stage = new Stage(canvas);
    this.controls = new OrbitControls(this.stage.camera, canvas);
    Object.assign(this.controls, { zoomToCursor: true, minDistance: 0.08, maxDistance: 30, maxPolarAngle: 1.45, rotateSpeed: 0.6 });
    this.controls.addEventListener("change", () => { this.dirty = true; });
    this.controls.addEventListener("start", () => { this.flight = null; });
    this.top = false;
    new ResizeObserver(() => { this.stage.resize(); this.fit(true); }).observe(canvas);
    const loop = (now) => { this.tick(now); requestAnimationFrame(loop); };
    requestAnimationFrame(loop);
  }

  /** Dựng lại vải khi đổi đề và chừa đủ chỗ cho `counts[loại]` mảnh. */
  setProblem(input, types, counts) {
    this.clear();
    this.pieces?.dispose();
    if (!this.cloth || this.stage.length !== input.L || this.stage.width !== input.W) {
      this.cloth?.dispose();
      this.tape?.dispose();
      this.stage.setFabric(input.L, input.W);
      this.stage.lightArea(0, Math.max(0.6, (Math.hypot(input.L, input.W) / 2000) * 1.15));
      this.cloth = new Cloth(this.stage);
      this.tape = new Tape(this.stage);
    }
    this.types = types;
    this.counts = counts;
    this.pieces = new Pieces(this.stage, types, counts);
    this.poses = [];
    this.animate(this.pieces.current, this.pieces.floating(input.W), { duration: 1100, stagger: 0.4 });
    this.fit(true);
  }

  animate(start, end, { duration, then, ...options }) {
    this.motion = { start, end, options, then, duration: still.matches ? 1 : duration, from: performance.now() };
  }

  /** Cho mảnh bay từ vị trí đang đứng sang bố trí mới. */
  show(poses, duration = 2000) {
    this.clear();
    this.poses = poses;
    this.pieces.showRaw(poses);
    const { length, width } = this.stage;
    const [start, end] = this.pieces.arrange(this.pieces.current, poses, (type, target) => ({
      ...hidden(target.x + 260, width + 520, 620), a: target.a + 1.4, tx: 0.9, ty: -0.4,
    }));
    this.animate(start, end, { duration, stagger: 0.55, order: (a, b) => (b.s ? b.x : a.x) / length });
  }

  empty() {
    this.clear();
    this.poses = [];
    this.pieces.showRaw([]);
    this.animate(this.pieces.current, this.pieces.floating(this.stage.width), { duration: 1100 });
  }

  /** Bỏ đường cắt, số đo, vùng chọn và chế độ soi. */
  clear() {
    this.selected = null;
    this.bundled = false;
    this.cutLines?.dispose();
    this.gapLine?.dispose();
    this.cutLines = this.gapLine = this.cutting = null;
    this.setWaste(false);
  }

  setWaste(on) {
    this.waste = on;
    this.cloth?.showWaste(on);
    this.paint();
  }

  paint() {
    this.pieces?.tint((state, index) => {
      if (this.waste) return "#343c5c";
      if (this.picked?.includes(index)) return "#fff2b8";
      return this.selected !== null && state.set !== this.selected ? "#6b7699" : "#ffffff";
    });
    this.dirty = true;
  }

  select(set) {
    this.selected = set;
    this.paint();
  }

  cut(then) {
    this.clear();
    const order = [...this.poses].sort((a, b) => a.set - b.set || a.x - b.x);
    this.cutLines = new Lines(this.stage, order.map((pose) => placedOutline(this.types, pose)));
    this.cutLines.draw(0);
    this.cutting = { from: performance.now(), duration: still.matches ? 1 : 3600, then: () => this.bundle(then) };
  }

  /** Sau khi cắt, gom mảnh cùng loại thành chồng trước bàn như khâu bóc tập ở xưởng may. */
  bundle(then) {
    this.bundled = true;
    const { spots, height } = this.pieces.rows(this.types.map((type) => type.index), this.stage.length * 0.92, 90);
    const spotOf = new Map(spots.map((spot) => [spot.type, spot]));
    const piled = this.types.map(() => 0);
    const start = this.pieces.current.slice();
    const sets = Math.max(...start.map((state) => state.set));
    const byHeight = start.map((state, i) => i).filter((i) => start[i].s).sort((a, b) => start[a].set - start[b].set);
    const end = start.slice();
    for (const i of byHeight) {
      const { type } = this.pieces.items[i], spot = spotOf.get(type);
      end[i] = { ...start[i], x: this.stage.length / 2 + spot.x, y: -230 - spot.y, z: 2 + piled[type]++ * 9.5, a: 0 };
    }
    this.animate(start, end, { duration: 4200, stagger: 0.75, arc: 420, order: (a) => a.set / sets, then });
    this.fit(false, -260 - height);
  }

  /** Đặt máy quay vừa đủ thấy tấm vải; `low` mở rộng khung nhìn xuống phía trước bàn. */
  fit(instant, low = this.bundled ? -900 : -130) {
    const { stage } = this;
    const tilt = this.top ? 0.0005 : 0.62;
    const direction = new THREE.Vector3(0, Math.cos(tilt), Math.sin(tilt));
    const corners = [[-110, low], [stage.length + 30, low], [-110, stage.width + 60], [stage.length + 30, stage.width + 60]]
      .map(([x, y]) => stage.world(x, y));
    const target = stage.world(stage.length / 2, (stage.width + low) / 2);
    const probe = stage.camera.clone();
    const fits = (distance) => {
      probe.position.copy(target).addScaledVector(direction, distance);
      probe.lookAt(target);
      probe.updateMatrixWorld();
      return corners.every((corner) => {
        const { x, y } = corner.clone().project(probe);
        return Math.abs(x) < 0.95 && Math.abs(y) < 0.76;
      });
    };
    let near = 0.05, far = 40;
    for (let i = 0; i < 24; i++) {
      const middle = (near + far) / 2;
      if (fits(middle)) far = middle; else near = middle;
    }
    this.fly(target.clone().addScaledVector(direction, far), target, instant ? 0 : 900);
  }

  fly(position, target, duration) {
    this.controls.mouseButtons.LEFT = this.top ? THREE.MOUSE.PAN : THREE.MOUSE.ROTATE;
    this.flight = {
      from: performance.now(), duration: still.matches ? 0 : duration, position, target,
      start: this.stage.camera.position.clone(), aim: this.controls.target.clone(),
    };
  }

  setTop(on) {
    this.top = on;
    this.fit(false);
  }

  /** Chỉ số mảnh dưới con trỏ chuột, hoặc -1. */
  pieceAt(event) {
    const box = this.stage.renderer.domElement.getBoundingClientRect();
    const point = new THREE.Vector2(((event.clientX - box.left) / box.width) * 2 - 1, 1 - ((event.clientY - box.top) / box.height) * 2);
    raycaster.setFromCamera(point, this.stage.camera);
    return this.pieces && !this.motion ? this.pieces.pick(raycaster) : -1;
  }

  /** Vẽ khe giữa hai mảnh và đưa máy quay lại gần. */
  gap(first, second) {
    const { current } = this.pieces;
    const gap = measureGap(this.types, current[first].pose, current[second].pose);
    this.gapLine?.dispose();
    this.gapLine = new Lines(this.stage, [[gap.from, gap.to]], { color: "#141C3A", z: TOP + 1, front: true });
    const middle = this.stage.world((gap.from[0] + gap.to[0]) / 2, (gap.from[1] + gap.to[1]) / 2, TOP);
    const distance = clamp((gap.distance / 1000) * 14, 0.11, 6);
    this.fly(middle.clone().add(new THREE.Vector3(0, distance, 0.0005)), middle, 1200);
    return gap.distance;
  }

  tick(now) {
    if (this.motion) {
      const { start, end, from, duration, options, then } = this.motion;
      const t = clamp((now - from) / duration);
      this.pieces.blend(start, end, t, options);
      this.dirty = true;
      if (t === 1) {
        this.motion = null;
        this.paint();
        then?.();
      }
    }
    if (this.cutting) {
      const t = clamp((now - this.cutting.from) / this.cutting.duration);
      this.cutLines.draw(t);
      this.dirty = true;
      if (t === 1) {
        const { then } = this.cutting;
        this.cutting = null;
        then();
      }
    }
    if (this.flight) {
      const { from, duration, position, target, start, aim } = this.flight;
      const t = duration ? ease(clamp((now - from) / duration)) : 1;
      this.stage.camera.position.lerpVectors(start, position, t);
      this.controls.target.lerpVectors(aim, target, t);
      if (t === 1) this.flight = null;
      this.controls.update();
      this.dirty = true;
    }
    if (this.dirty) {
      this.dirty = false;
      this.stage.render();
    }
  }
}

/* ------------------------------------------------------------------ trạng thái trang */

const state = { name: "", input: null, types: [], summary: null, runs: [], run: null, live: null, measuring: false };
let table = null, benchmark = null;

try {
  table = new Table($("canvas"));
} catch (error) {
  console.warn(error);
  $("table").classList.add("no-gl");
}

const setStatus = (text) => { $("status").textContent = text; };

function countsFor(poses = []) {
  const counts = state.types.map((type) => Math.max(1, state.summary.ceiling) * type.quantity);
  const shown = state.types.map(() => 0);
  for (const pose of poses) shown[pose.type]++;
  return counts.map((count, type) => Math.max(count, shown[type]));
}

/** Nhận một đề mới: kiểm tra ở máy chủ, rồi cập nhật bảng bên trái và bàn cắt. */
async function useInput(input, name, practice = null) {
  const summary = await api("/api/inspect", { input });
  Object.assign(state, { input, name, summary, practice, types: pieceTypes(input), run: null });
  $("sample").value = name;
  if ($("sample").selectedIndex < 0) $("sample").value = "";
  const rows = [
    ["Tấm vải", `${vi(input.L)} × ${vi(input.W)} mm`],
    ["Một bộ", `${summary.piecesPerSet} mảnh, ${state.types.length} loại`],
    ["Diện tích một bộ", `${vi(summary.setArea)} mm²`],
    ["Trần theo diện tích", `${summary.ceiling} bộ`],
  ];
  if (practice) rows.push(["Tình huống", DENSE_SCENARIOS[practice.scenario] ?? practice.scenario], ["Mốc đã có", `${practice.goal.n} bộ`]);
  $("preview").hidden = !practice;
  $("facts").replaceChildren(...rows.flatMap(([term, value]) => [element("dt", term), element("dd", value)]));
  $("types").replaceChildren(...[...state.types].sort((a, b) => b.area - a.area).map((type) => {
    const item = element("li");
    item.innerHTML = pieceIcon(type);
    item.append(element("strong", type.id), element("span", `× ${type.quantity}`));
    return item;
  }));
  table?.setProblem(input, state.types, countsFor());
  setStatus(`${name}: chưa xếp`);
  renderRun();
}

async function guarded(errorId, action) {
  showError(errorId);
  try {
    await action();
  } catch (error) {
    showError(errorId, error.message);
  }
}

async function openSample(name) {
  if (state.live) throw new Error("Đang xếp. Bấm Dừng trước khi đổi bộ rập.");
  if (name.startsWith("lt_")) {
    const practice = await api(`/api/practice?name=${encodeURIComponent(name)}`);
    return useInput(practice.input, name, practice);
  }
  await useInput(await api(`/api/sample?name=${encodeURIComponent(name)}`), name);
}

function parseJson(text) {
  try {
    return JSON.parse(text.replace(/^\uFEFF/, ""));
  } catch {
    throw new Error("Tệp này không phải JSON hợp lệ.");
  }
}

/* ------------------------------------------------------------------ số liệu và lịch sử */

/** Kết quả đã biết của đề đang mở: mốc luyện tập hoặc lượt đo 1.000 test BTC. */
function measured() {
  if (state.practice) return { sets: state.practice.goal.n, use: state.practice.goal.utilization_pct, label: "mốc" };
  const match = /^set_(\d{6})$/.exec(state.name);
  if (!match || !benchmark) return null;
  const [sets, use] = benchmark.tests[Number(match[1])];
  return { sets, use, label: "lượt đo BOLT" };
}

function renderNumbers(report, seconds, { live = false, limit = "" } = {}) {
  const known = measured();
  $("nSets").textContent = report ? report.n : "–";
  $("nSetsNote").textContent = state.summary
    ? `Trần ${state.summary.ceiling} bộ${known ? `, ${known.label} đạt ${known.sets}` : ""}` : "";
  $("nUse").textContent = report ? `${vi(report.utilization_pct, 2)}%` : "–";
  $("nUseNote").textContent = known ? `${known.label[0].toUpperCase()}${known.label.slice(1)}: ${vi(known.use, 2)}%` : "";
  $("nWaste").textContent = report ? vi(report.WA) : "–";
  $("nTime").textContent = seconds == null ? "–" : `${vi(seconds, 1)} s`;
  $("nTimeNote").textContent = limit;
  $("nCheck").textContent = !report ? "–" : report.valid ? "✓ Hợp lệ" : "✕ Sai luật";
  $("nCheckNote").textContent = !report ? "" : report.valid ? (live ? "Đang tìm tiếp" : "Đủ bộ, khe từ 1 mm") : "Cả test tính 0 bộ";
  $("nCheckBox").className = report && !report.valid ? "bad" : "";
  showError("checkError", report?.error);
}

function renderRun() {
  const { run } = state;
  const ready = Boolean(run) && !state.live;
  for (const id of ["cut", "waste", "measure"]) $(id).disabled = !ready || !table || !run.poses.length;
  for (const id of ["saveSolution", "saveSite"]) $(id).disabled = !ready;
  $("saveLog").disabled = !ready || !run.log.length;
  $("cut").textContent = "Cắt vải";
  $("waste").setAttribute("aria-pressed", "false");
  setMeasuring(false);
  $("replay").hidden = !ready || run.marks.length < 2;
  if (!state.live) {
    renderNumbers(run?.report, run?.seconds, { limit: run?.seconds == null ? "" : run.seconds < 120 ? "Dưới hạn 120 s" : "Quá hạn 120 s" });
    $("gauge").hidden = !run?.used;
    if (run?.used) renderGauge(run.goal, run.used, run.input.L);
    renderLog(run?.log ?? []);
    renderRace(run?.events ?? []);
    renderReason(run?.marks.at(-1)?.reason);
  }
  if (ready && run.marks.length > 1) renderMarks();
  if (!state.runs.length) return;
  $("runs").replaceChildren(...state.runs.map((item, i) => {
    const row = element("tr", undefined, item === run ? { class: "current" } : {});
    const open = element("button", `Lần ${i + 1}`, { type: "button" });
    open.disabled = Boolean(state.live);
    open.addEventListener("click", () => openRun(item));
    const first = element("td");
    first.append(open);
    row.append(first, ...[item.name, modeName(item) + (item.stopped ? ", dừng sớm" : ""), item.report.n,
      `${vi(item.report.utilization_pct, 2)}%`, item.seconds == null ? "–" : `${vi(item.seconds, 1)} s`,
      item.report.valid ? "✓ Hợp lệ" : "✕ Sai luật"].map((value) => element("td", value)));
    return row;
  }).reverse());
}

async function openRun(run) {
  await guarded("inputError", async () => {
    if (run.input !== state.input) await useInput(run.input, run.name, run.practice);
    selectRun(run);
  });
}

function selectRun(run) {
  stopReplay();
  state.run = run;
  showPoses(run.poses);
  setStatus(`${run.name}: ${run.report.n} bộ, ${run.poses.length} mảnh`);
  renderRun();
}

function showPoses(poses, duration) {
  if (!table) return;
  const counts = countsFor(poses);
  if (counts.some((count, type) => count > table.counts[type])) table.setProblem(state.input, state.types, counts);
  table.show(poses, duration);
}

function addRun(run) {
  state.runs.push(run);
  selectRun(run);
}

/* ------------------------------------------------------------------ nhật ký và đồng hồ nén */

/** Đổi dòng nhật ký của bộ giải thành câu dễ đọc; trả null với dòng không cần hiện. */
function explain(line, length) {
  if (line.startsWith("ô: ")) {
    const tiles = [...line.matchAll(/(\d+)b (\d+)mm ([\d.]+)/g)].map(([, sets, extent, density]) => ({ sets, extent, density: Number(density) }));
    const best = tiles.reduce((a, b) => (b.density > a.density ? b : a));
    return { text: `Ô mẫu kín nhất: ${best.sets} bộ dài ${vi(Number(best.extent))} mm, kín ${vi(best.density * 100, 1)}%` };
  }
  const goal = /^nén (\d+) bộ: dãy ([\d.]+)\//.exec(line);
  if (goal) return { text: `Thử nén ${goal[1]} bộ, dãy đang dài ${vi(Number(goal[2]), 1)} mm`, goal: Number(goal[1]), used: Number(goal[2]) };
  const round = /vòng \d+ s: dãy ([\d.]+) mm/.exec(line);
  if (!round) return null;
  const over = Number(round[1]) - length;
  return { text: over > 0 ? `Nén xong một vòng, còn dư ${vi(over, 1)} mm` : `Dãy còn ${vi(Number(round[1]), 1)} mm, vừa tấm vải`, used: Number(round[1]) };
}

/** Cách tìm ra bố trí, theo `report.step` do bộ giải ghi lại. */
const STEPS = {
  shelf: () => ["Xếp theo hàng", "coi mỗi mảnh là một hình chữ nhật rồi xếp thành hàng"],
  maxrects: () => ["MaxRects", "chọn ô chữ nhật trống vừa nhất cho từng mảnh"],
  hybrid: () => ["NFP kết hợp MaxRects", "áp mảnh theo đường biên thật rồi lấp các vùng trống"],
  raster: () => ["Quét lưới", "dò từng vị trí trên lưới theo hình thật, nên mảnh lọt được vào chỗ lõm"],
  fill: () => ["Lấp chỗ trống", "giữ nguyên các mảnh đã xếp và đặt thêm bộ vào phần vải còn trống"],
  sparrow: () => ["Sparrow", "xếp lại cả tấm vải, xoay và dồn mảnh để lấy chỗ"],
  strips: () => ["Ghép dải", "chia tấm vải thành nhiều dải, xếp chặt từng dải rồi ghép lại"],
  tail: () => ["Xếp lại phần đuôi", "giữ phần đầu tấm vải và dồn chặt phần cuối"],
  tiles: ({ tiles, extent }) => {
    const main = tiles[0], repeats = tiles.filter((sets) => sets === main).length;
    const rest = tiles.filter((sets) => sets !== main);
    const tile = `ô mẫu ${main} bộ dài ${vi(extent, 1)} mm`;
    return ["Ghép ô mẫu", (repeats > 1 ? `lặp ${repeats} lần ${tile}` : `dùng ${tile}`)
      + (!rest.length ? "" : rest[0] === rest[1] ? `, lấp phần cuối bằng hai ô ${rest[0]} bộ`
        : `, lấp phần cuối bằng ô ${rest.join(" bộ và ô ")} bộ`)];
  },
  squeeze: ({ before, after }) => ["Nén cả dãy", `xoay nhẹ và dồn mảnh, dãy rút từ ${vi(before, 1)} còn ${vi(after, 1)} mm nên vừa tấm vải`],
};

/** Một câu nói vì sao bố trí này thay bố trí trước: thêm mấy bộ và nhờ thuật toán nào. */
function reasonFor(report, before) {
  const gain = before ? `Thêm ${report.n - before.n} bộ (từ ${before.n} lên ${report.n})` : `Bố trí đầu tiên, ${report.n} bộ`;
  const [name, how] = STEPS[report.step.name](report.step);
  return { gain, how: `${name}: ${how}.` };
}

/** Câu kết khi lượt xếp xong: vì sao không xếp lại nữa. */
function reasonToStop(run, ceiling) {
  const { n } = run.report;
  if (run.stopped) return `Dừng ở ${n} bộ: lượt xếp bị dừng giữa chừng, giữ bố trí tốt nhất đã có.`;
  if (n >= ceiling) return `Dừng ở ${n} bộ: đã chạm trần theo diện tích vải.`;
  if (run.mode === "fast") {
    return run.marks.length > 1 ? `Dừng ở ${n} bộ: chế độ nhanh chỉ thử xếp theo hàng rồi MaxRects.`
      : `Giữ ${n} bộ xếp theo hàng: MaxRects không thêm được bộ nào.`;
  }
  return `Dừng ở ${n} bộ: chưa tìm được cách xếp vừa bộ thứ ${n + 1} trong thời gian cho phép.`;
}

function renderReason(reason) {
  $("reason").hidden = !reason;
  $("reason").replaceChildren(...(reason ? [element("strong", reason.gain), element("span", reason.how)] : []));
}

function renderLog(entries) {
  const list = entries.length ? entries : [{ t: null, text: "Các mốc của lượt xếp sẽ hiện ở đây." }];
  // Nhật ký được vẽ lại sau mỗi sự kiện: giữ các mục người xem đang mở và chỗ họ đang đọc.
  const log = $("log"), opened = new Set([...log.querySelectorAll("details[open]")].map((node) => node.dataset.key));
  const atEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 8, top = log.scrollTop;
  log.replaceChildren(...list.map(({ t, text, gain, how, why, branch }, i) => {
    const item = element("li", undefined, gain ? { class: "gain" } : {});
    item.append(element("time", t == null ? "" : `${vi(t, 1)} s`));
    const line = element("span", text);
    if (branch) line.prepend(element("b", branch, { class: "branch", "data-branch": branch }));
    if (why) {
      const more = element("details", undefined, { "data-key": `${i}|${t}` }), head = element("summary");
      head.append(line);
      more.append(head, ...why.map((sentence) => element("p", sentence)));
      more.open = opened.has(more.dataset.key);
      item.append(more);
    } else item.append(line);
    if (how) item.append(element("small", how));
    return item;
  }));
  log.scrollTop = atEnd ? log.scrollHeight : top;
}

/** Hai hàng 2A và 2B trên trục 120 giây, mỗi chấm là một lần nhánh đó tự tăng số bộ. */
function renderRace(events) {
  $("race").hidden = !isBolt(events);
  if (!isBolt(events)) return;
  const { lanes, winner } = race(events);
  const at = (t) => `${clamp(t / LIMITS.end) * 100}%`;
  for (const [branch, points] of Object.entries(lanes)) {
    const lane = $(`lane${branch}`);
    lane.style.setProperty("--limit", at(LIMITS[branch]));
    lane.replaceChildren(...points.map(({ t, n }, i) => {
      const dot = element("span", n, { title: `${n} bộ ở giây ${vi(t, 1)}` });
      dot.style.left = at(t);
      // Hai mốc sát nhau thì chỉ giữ chữ của mốc sau, vốn nhiều bộ hơn.
      dot.classList.toggle("crowded", i < points.length - 1 && points[i + 1].t - t < 5);
      return dot;
    }));
    const best = points.at(-1)?.n;
    $(`best${branch}`).textContent = `${best ? `${best} bộ` : "chưa có"}${winner === branch ? ", được chọn" : ""}`;
    lane.parentElement.classList.toggle("won", winner === branch);
  }
}

function renderGauge(goal, used, length) {
  // Thước chỉ hiện đoạn ±2% quanh mép vải: nhánh lặp ô (2B của BOLT) chỉ nén khi dãy dài hơn tấm vải không quá 2%.
  const over = used - length, reach = clamp(over / (length * 0.02), -1, 1) * 50;
  $("gauge").hidden = false;
  $("gaugeText").textContent = over > 0
    ? `Đang nén ${goal} bộ cho vừa ${vi(length)} mm, còn dư ${vi(over, 1)} mm`
    : `Đã nén ${goal} bộ còn ${vi(used, 1)} mm, vừa tấm vải ${vi(length)} mm`;
  $("gaugeFill").style.width = `${50 + Math.min(0, reach)}%`;
  $("gaugeOver").style.width = `${Math.max(0, reach)}%`;
}

/** Gom các sự kiện của một lượt thành một run; dùng chung cho lượt đang chạy và lượt đã ghi. */
function newRun(mode) {
  return { name: state.name, input: state.input, practice: state.practice, types: state.types, mode, events: [], marks: [], log: [], poses: [], report: null, seconds: null };
}

function applyEvent(run, event, poses) {
  run.events.push(event);
  if (isBolt(run.events)) return applyBolt(run, event, poses);
  if (event.event === "log") {
    const note = explain(event.line, run.input.L);
    if (!note) return null;
    run.goal = note.goal ?? run.goal;
    run.used = note.used ?? run.used;
    run.log.push({ t: event.t, text: note.text });
    return note;
  }
  if (event.event === "solution") {
    const reason = reasonFor(event.report, run.report);
    run.marks.push({ t: event.t, poses, report: event.report, solution: event.solution, reason });
    run.log.push({ t: event.t, text: `${reason.gain}, dùng ${vi(event.report.utilization_pct, 2)}% vải`, how: reason.how, gain: true });
    Object.assign(run, { poses, report: event.report, solution: event.solution });
  }
  return null;
}

/** Lượt BOLT: viết lại cả nhật ký mỗi lần, vì số đo của nhánh 2A chỉ tới khi nhánh đó chạy xong. */
function applyBolt(run, event, poses) {
  if (event.event === "solution") {
    run.marks.push({ t: event.t, poses, report: event.report, solution: event.solution, branch: event.report.step.branch });
    Object.assign(run, { poses, report: event.report, solution: event.solution });
  }
  run.log = journal(run.events, { length: run.input.L, ceiling: state.summary.ceiling, stopped: run.stopped && run.seconds });
  run.log.filter((entry) => entry.gain).forEach((entry, i) => { run.marks[i].reason = { gain: `${entry.text}.`, how: entry.why[0] }; });
  const note = event.event === "log" ? explain(event.line, run.input.L) : null;
  run.goal = note?.goal ?? run.goal;
  run.used = note?.used ?? run.used;
  return note;
}

/* ------------------------------------------------------------------ chạy bộ giải */

function setLive(live) {
  state.live = live;
  for (const id of ["solve", "fast", "recorded", "preview", "openLayout", "openInput", "random", "sample", "togglePaste"]) $(id).disabled = Boolean(live);
  document.querySelectorAll("[data-layout]").forEach((button) => { button.disabled = Boolean(live); });
  $("stop").hidden = !live;
  $("stop").disabled = false;
}

function follow(job) {
  const run = newRun(job.mode);
  const began = performance.now() - job.elapsed * 1000;
  const stream = new EventSource(`/api/stream?id=${job.id}`);
  const clock = setInterval(() => {
    const elapsed = (performance.now() - began) / 1000;
    const best = run.report ? `${run.report.n} bộ` : "đang tìm";
    setStatus(`${run.name}: ${best}, ${vi(Math.min(elapsed, job.budget))} / ${job.budget} giây`);
    $("nTime").textContent = `${vi(elapsed, 1)} s`;
  }, 200);
  // Bản công khai chỉ xếp cho một người mỗi lúc: hết tín hiệu này thì máy chủ nhường chỗ cho người sau.
  const alive = state.public && setInterval(() => api("/api/alive", { id: job.id }).catch(() => {}), 10000);
  state.run = null;
  stopReplay();
  setLive({ job, stream });
  renderRun();
  renderNumbers(null, 0);
  renderReason(null);
  renderLog([]);
  renderRace([]);
  table?.empty();

  const finish = (message) => {
    clearInterval(clock);
    clearInterval(alive);
    stream.close();
    setLive(null);
    showError("solveError", message);
    if (run.report) {
      if (!isBolt(run.events)) run.log.push({ t: run.seconds, text: reasonToStop(run, state.summary.ceiling) });
      return addRun(run);
    }
    renderRun();
    setStatus(`${state.name}: chưa xếp`);
  };
  stream.onerror = () => finish("Mất kết nối với máy chủ. Kết quả tốt nhất đã nhận vẫn được giữ lại.");
  stream.onmessage = ({ data }) => {
    const event = JSON.parse(data);
    if (event.event === "done") {
      Object.assign(run, { solution: event.solution, report: event.report, seconds: event.seconds });
      run.poses = posesFromSolution(run.types, event.solution);
      if (isBolt(run.events)) applyEvent(run, event);
      return finish();
    }
    if (event.event === "stopped") {
      run.stopped = true;
      run.seconds = (performance.now() - began) / 1000;
      if (isBolt(run.events)) applyEvent(run, event);
      return finish(event.cancelled ? undefined : event.message);
    }
    const poses = event.solution && posesFromSolution(run.types, event.solution);
    const note = applyEvent(run, event, poses);
    if (note?.used) renderGauge(run.goal, note.used, run.input.L);
    if (poses) {
      showPoses(poses);
      renderNumbers(event.report, event.t, { live: true });
      renderReason(run.marks.at(-1).reason);
    }
    renderLog(run.log);
    renderRace(run.events);
  };
}

const solve = (mode) => guarded("solveError", async () => {
  if (!state.input) throw new Error("Chọn một bộ rập trước.");
  follow(await api("/api/solve", { input: state.input, name: state.name, mode }));
});

/* ------------------------------------------------------------------ tua lại */

function renderMarks(active = state.run.marks.length - 1) {
  const { marks } = state.run;
  $("marks").replaceChildren(...marks.map((mark, i) => {
    const button = element("button", undefined, { type: "button", "aria-current": i === active });
    button.style.left = `${(i / (marks.length - 1)) * 100}%`;
    button.append(element("b", `${mark.report.n} bộ`), element("span", `${mark.branch ? `${mark.branch}, ` : ""}${vi(mark.t, 1)} s`));
    button.addEventListener("click", () => { stopReplay(); openMark(i); });
    return button;
  }));
}

function openMark(index) {
  const { run } = state, mark = run.marks[index];
  renderMarks(index);
  renderNumbers(mark.report, mark.t);
  renderReason(mark.reason);
  showPoses(mark.poses);
  setStatus(`${run.name}: ${mark.report.n} bộ ở giây ${vi(mark.t, 1)}`);
}

let replayTimer = 0;

function stopReplay() {
  clearInterval(replayTimer);
  replayTimer = 0;
  $("play").textContent = "Phát lại";
}

function replay() {
  if (replayTimer) return stopReplay();
  let index = 0;
  $("play").textContent = "Tạm dừng";
  table?.empty();
  const step = () => {
    if (index === state.run.marks.length) return stopReplay();
    openMark(index++);
  };
  replayTimer = setInterval(step, 2700);
  step();
}

/* ------------------------------------------------------------------ tương tác với bàn cắt */

function setMeasuring(on) {
  state.measuring = on;
  $("measure").setAttribute("aria-pressed", on);
  if (!table) return;
  table.picked = [];
  if (!on) { table.gapLine?.dispose(); table.gapLine = null; }
  table.paint();
}

function pickForGap(index) {
  if (table.picked.length === 2) table.picked = [];
  if (!table.picked.includes(index)) table.picked.push(index);
  table.paint();
  if (table.picked.length < 2) return setStatus("Chọn mảnh thứ hai để đo khe");
  const distance = table.gap(...table.picked);
  setStatus(`Khe ${vi(distance, 3)} mm, ${distance >= 1 - 1e-6 ? "đủ 1 mm" : "dưới 1 mm nên sai luật"}`);
}

if (table) {
  const canvas = $("canvas"), tag = $("tag");
  let press = null;
  canvas.addEventListener("pointerdown", (event) => { press = [event.clientX, event.clientY]; });
  canvas.addEventListener("pointermove", (event) => {
    const index = event.buttons ? -1 : table.pieceAt(event);
    const piece = index >= 0 && table.poses.length ? table.pieces.current[index] : null;
    tag.hidden = !piece;
    if (!piece) return;
    const type = state.types[table.pieces.items[index].type];
    tag.textContent = `${type.id}, bộ ${piece.set}. ${type.radius ? `Bán kính ${vi(type.radius)} mm` : `Xoay ${vi(degrees(piece.a), 1)}°`}, ${vi(type.area)} mm²`;
    const left = event.clientX + 16 + tag.offsetWidth > innerWidth ? event.clientX - 16 - tag.offsetWidth : event.clientX + 16;
    tag.style.transform = `translate(${left}px, ${event.clientY + 16}px)`;
  });
  canvas.addEventListener("pointerleave", () => { tag.hidden = true; });
  canvas.addEventListener("pointerup", (event) => {
    if (!press || Math.hypot(event.clientX - press[0], event.clientY - press[1]) > 5) return;
    const index = table.pieceAt(event);
    if (state.measuring) {
      if (index >= 0) pickForGap(index);
      return;
    }
    if (!table.poses.length || table.waste) return;
    table.select(index < 0 ? null : table.pieces.current[index].set);
    if (table.selected !== null) setStatus(`Đang chọn bộ ${table.selected}. Bấm ra ngoài để bỏ chọn`);
  });
  addEventListener("keydown", (event) => { if (event.key === "Escape") { table.select(null); setMeasuring(false); } });
}

$("view").addEventListener("click", () => {
  if (!table) return;
  table.setTop(!table.top);
  $("view").setAttribute("aria-pressed", table.top);
});
$("fit").addEventListener("click", () => table?.fit(false));
$("cut").addEventListener("click", () => {
  stopReplay();
  setMeasuring(false);
  $("waste").setAttribute("aria-pressed", "false");
  if (table.bundled) {
    $("waste").disabled = $("measure").disabled = false;
    showPoses(state.run.poses, 2600);
    table.fit(false);
    $("cut").textContent = "Cắt vải";
    return;
  }
  $("cut").disabled = $("waste").disabled = $("measure").disabled = true;
  setStatus(`Đang cắt ${state.run.poses.length} mảnh`);
  table.cut(() => {
    $("cut").disabled = false;
    $("cut").textContent = "Trải lại";
    setStatus(`Đã bóc ${state.run.poses.length} mảnh thành ${state.types.length} chồng`);
  });
});
$("waste").addEventListener("click", () => {
  setMeasuring(false);
  table.setWaste(!table.waste);
  $("waste").setAttribute("aria-pressed", table.waste);
  if (table.waste) setStatus(`Vùng hồng là vải thừa: ${vi(state.run.report.WA)} mm²`);
});
$("measure").addEventListener("click", () => {
  const on = !state.measuring;
  if (table.waste) { table.setWaste(false); $("waste").setAttribute("aria-pressed", "false"); }
  table.select(null);
  setMeasuring(on);
  if (on) setStatus("Chọn hai mảnh để đo khe");
});

$("solve").addEventListener("click", () => solve("timed"));
$("fast").addEventListener("click", () => solve("fast"));
$("stop").addEventListener("click", () => guarded("solveError", async () => {
  $("stop").disabled = true;
  await api("/api/cancel", { id: state.live.job.id });
}));
$("play").addEventListener("click", replay);
$("preview").addEventListener("click", () => guarded("inputError", () => check(state.practice.solution, state.name, "preview")));

$("recorded").addEventListener("click", () => guarded("solveError", async () => {
  const record = await api("/static/data/recorded.json");
  await useInput(record.input, record.name);
  const run = newRun("recorded");
  for (const event of record.timed) applyEvent(run, event, event.poses && posesFromRecord(event.poses));
  const last = record.timed.at(-1);
  run.seconds = last.seconds;
  run.solution = solutionFromPoses(state.types, run.poses);
  if (!isBolt(run.events)) run.log.push({ t: run.seconds, text: reasonToStop(run, state.summary.ceiling) });
  addRun(run);
  replay();
}));

/* ------------------------------------------------------------------ nạp tệp và tải về */

$("sample").addEventListener("change", (event) => guarded("inputError", () => openSample(event.target.value)));
$("random").addEventListener("click", () => guarded("inputError", () => {
  // Bốc trong đúng nhóm đang mở; đề ngoài danh sách thì bốc trong mọi bộ mẫu.
  const group = $("sample").selectedOptions[0]?.closest("optgroup");
  const options = [...(group ?? $("sample")).querySelectorAll("option")];
  return openSample(options[Math.floor(Math.random() * options.length)].value);
}));
$("openInput").addEventListener("click", () => $("inputFile").click());
$("openLayout").addEventListener("click", () => $("layoutFile").click());
$("inputFile").addEventListener("change", ({ target }) => guarded("inputError", async () => {
  const [file] = target.files;
  if (!file) return;
  const text = await file.text();
  target.value = "";
  await useInput(parseJson(text), file.name.replace(/\.json$/i, ""));
}));
$("togglePaste").addEventListener("click", () => {
  $("pasteBox").hidden = !$("pasteBox").hidden;
  $("togglePaste").setAttribute("aria-expanded", !$("pasteBox").hidden);
  if (!$("pasteBox").hidden) $("pasteText").focus();
});
$("pasteBox").addEventListener("submit", (event) => {
  event.preventDefault();
  guarded("inputError", () => useInput(parseJson($("pasteText").value), "JSON đã dán"));
});

async function check(solution, name, mode = "checked") {
  const report = await api("/api/check", { input: state.input, solution });
  const poses = Array.isArray(solution?.placements) ? posesFromSolution(state.types, solution) : [];
  addRun({ ...newRun(mode), name, report, solution, poses });
}
$("layoutFile").addEventListener("change", ({ target }) => guarded("layoutError", async () => {
  const [file] = target.files;
  if (!file) return;
  const text = await file.text();
  target.value = "";
  await check(parseJson(text), state.name);
}));
document.querySelectorAll("[data-layout]").forEach((button) => button.addEventListener("click", () => guarded("layoutError", async () => {
  if (state.name !== "vi_du_input") await openSample("vi_du_input");
  await check(await api(`/api/example-layout?name=${button.dataset.layout}`), "vi_du_input");
  zoomToLayout();
})));

/** Bố trí mẫu chỉ chiếm một góc tấm vải nên đưa máy quay lại gần. */
function zoomToLayout() {
  if (!table) return;
  const box = state.run.poses.flatMap((pose) => placedOutline(state.types, pose));
  const right = Math.max(...box.map(([x]) => x)), top = Math.max(...box.map(([, y]) => y));
  const target = table.stage.world(right / 2, top / 2);
  table.fly(target.clone().add(new THREE.Vector3(0, (right / 1000) * 1.5, (right / 1000) * 1.3)), target, 900);
}

function save(text, name, kind = "application/json") {
  const link = element("a", undefined, { href: URL.createObjectURL(new Blob([text], { type: kind })), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
$("saveSolution").addEventListener("click", () => save(JSON.stringify(state.run.solution), `${state.run.name}-dap-an.json`));
$("saveSite").addEventListener("click", () =>
  save(JSON.stringify(siteFormat(state.types, state.run.solution)), `${state.run.name}-trang-btc.json`));
$("saveLog").addEventListener("click", () => {
  const { run } = state;
  const lines = run.log.flatMap(({ t, text, how, why = [], branch }) => [
    `${t == null ? " ".repeat(10) : `${vi(t, 1).padStart(6)} s  `}${branch ? `[${branch}] ` : ""}${text}${how ? `. ${how}` : ""}`, ...why.map((sentence) => `${" ".repeat(10)}${sentence}`)]);
  save([`Bộ rập: ${run.name}`, `Cách xếp: ${modeName(run)}`, `Kết quả: ${run.report.n} bộ, vải thừa ${vi(run.report.WA)} mm²`, "", ...lines].join("\n"),
    `${run.name}-nhat-ky.txt`, "text/plain;charset=utf-8");
});

/* ------------------------------------------------------------------ mở trang */

await guarded("inputError", async () => {
  const samples = await api("/api/samples");
  benchmark = await api("/static/data/benchmark.json");
  state.public = samples.public;
  $("onlineNote").hidden = !samples.public;
  if (samples.solver === "cu") {
    MODE_NAMES.timed = "Ghép ô (bản cũ)";
    $("solveNote").textContent = "Đang dùng thuật toán ghép ô cũ, tìm trong 114 giây. Xếp nhanh dùng MaxRects.";
  }
  const option = (name, text = name) => element("option", text, { value: name });
  const groupOf = (label, names) => {
    const group = element("optgroup", undefined, { label });
    group.append(...names.map((name) => option(name)));
    return group;
  };
  $("sample").replaceChildren(option(samples.example, "Ví dụ trong đề"));
  if (samples.train.length) $("sample").append(groupOf(`Ban tổ chức (${vi(samples.train.length)} test)`, samples.train));
  for (const [key, label] of Object.entries(PRACTICE_GROUPS)) {
    const names = samples.practice.filter(([, group]) => group === key).map(([name]) => name);
    if (names.length) $("sample").append(groupOf(`Luyện tập: ${label} (${names.length})`, names));
  }
  await document.fonts.load("700 40px 'Bricolage Grotesque'");
  if (samples.running) {
    const job = await api(`/api/job?id=${samples.running.id}`);
    const known = samples.practice.some(([name]) => name === job.name);
    await useInput(job.input, job.name, known ? await api(`/api/practice?name=${job.name}`) : null);
    return follow(job);
  }
  const wanted = new URLSearchParams(location.search).get("set");
  const first = samples.train.includes(wanted) || samples.practice.some(([name]) => name === wanted) ? wanted : samples.train[0] ?? samples.example;
  await openSample(first);
  if (wanted && first !== wanted) throw new Error(`Bản này không kèm ${wanted}, nên trang mở ${first}. Bản chạy trên máy có đủ 1.000 test.`);
});
