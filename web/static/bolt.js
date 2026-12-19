// Đọc các sự kiện của một lượt BOLT thành nhật ký và hai đường đua.
// Lời giải thích theo Nội dung 2 của báo cáo. Chỉ nêu bước mà số đo của chính lượt chạy xác nhận.

import { vi } from "./layout.js";

export const LIMITS = { "2B": 108, "2A": 110, cut: 110.5, end: 120 };  // Giây, theo hybrid_v1/time_guard.py của BOLT.
const NAMES = { "2A": "Ghép khối", "2B": "Lặp ô" };
const FINAL_STEPS = {
  c2_blocks: "join", c2_profile_plus1: "join", trim_dp: "join",
  multi: "squeeze", world2: "squeeze", c3_i1d: "squeeze", disk_contact: "disks",
};
const percent = (part) => `${vi(part * 100, 2)}%`;
const mm = (value) => `${vi(value, 0)} mm`;

export const isBolt = (events) => events[0]?.event === "start";

/** Bước của nhánh 2A đã tạo ra bố trí `n` bộ, hoặc null khi số đo không cho biết. */
function blockStep(n, branchA, source) {
  if (branchA) {
    if (n === branchA.n) return FINAL_STEPS[branchA.source] ?? null;
    if (n === branchA.baseline) return "start";
    if (n === branchA.afterJoin) return "join";
    return null;
  }
  return source && n === source.n ? FINAL_STEPS[source.name] ?? null : null;
}

function whyBlocks(step, branchA, length, choice) {
  if (step === "squeeze") {
    return ["Các mảnh được rời khối, đi qua đường nối để tận dụng hốc trống của khối bên cạnh.",
      "Khi ép dải vào tấm, mảnh quanh mối nối đè lên nhau. BOLT dịch và xoay từng mảnh theo hướng giảm chồng lấn, rồi kiểm tra lại cả tấm mới nhận thêm bộ."];
  }
  if (step === "join") {
    const blocks = branchA?.blocks?.map(({ k, length: size }) => `${k} bộ dài ${mm(size)}`).join(", ");
    return ["Nhiều bộ xếp chung trong một khối thì mảnh của bộ này lấp được hốc của bộ kia.",
      ...(blocks ? [`Các khối đã dựng: ${blocks}.`] : []),
      `BOLT chọn tổ hợp khối cho nhiều bộ nhất trong ${mm(length)}. Khối ngắn nhất tính trên mỗi bộ chưa chắc là lựa chọn tốt nhất cho cả tấm.`];
  }
  if (step === "start") return ["Đây là sơ đồ an toàn dựng trước tiên, để luôn có kết quả hợp lệ trong lúc tìm cách xếp tốt hơn."];
  if (step === "disks") return ["Đĩa ở hàng trên nằm vào chỗ trũng giữa hai đĩa hàng dưới, nên các hàng sát nhau hơn."];
  return ["Nhánh 2A dựng khối chứa một hoặc vài bộ, ghép khối dọc tấm rồi nén cả dải.",
    choice?.stopped ? `Nhánh này bị dừng ở giây ${LIMITS["2A"]} để kịp hạn nên chưa ghi lại bộ mới đến từ bước nào.`
      : choice ? "Số đo của lượt này không cho biết bộ mới đến từ bước nào." : "BOLT chỉ cho biết bước nào tạo ra bộ mới sau khi nhánh 2A chạy xong."];
}

const BLOCK_TITLES = { start: "Sơ đồ an toàn", join: "Ghép khối", squeeze: "Nén dải", disks: "Xếp đĩa so le" };

/** Dải n + 1 bộ của nhánh 2A: vượt tấm bao nhiêu và BOLT đã làm gì với phần vượt đó. */
function trialEntry({ t, trial }, length) {
  if (!trial || trial.after == null && trial.before == null) return null;
  const { target, before, after, opened, squeezed, adopted } = trial;
  const last = after ?? before;
  const over = (excess) => `${mm(excess * length)} (${percent(excess)})`;
  const why = ["Nhánh 2A giữ chắc sơ đồ hợp lệ đang có, đồng thời thử một dải nhiều hơn một bộ. Độ dư là phần dải vượt mép so với chiều dài tấm."];
  if (opened) why.push(`Độ dư nằm trong khoảng 1% đến 6% nên BOLT mở biên: cho mảnh đi qua đường nối. ${(before - after) * length >= 1 ? `Dải rút từ ${over(before)} còn ${after > 0 ? over(after) : "vừa tấm"}.` : "Lần này dải hầu như không ngắn lại."}`);
  if (squeezed) why.push(`Độ dư còn ${percent(last)}, trong mức 4%, nên BOLT nén tinh. ${adopted ? "Dải đã vừa tấm và qua kiểm tra." : "Chưa gỡ hết chồng lấn nên giữ sơ đồ cũ."}`);
  else if (last > 0.04) why.push("Độ dư vượt mức 4% của bước nén tinh nên BOLT giữ sơ đồ cũ để kịp giờ.");
  const text = last > 0 ? `Thử ${target} bộ: dải vượt ${over(last)}` : `Thử ${target} bộ: dải vừa tấm`;
  return { t, branch: "2A", text, why };
}

function tileOf(line) {
  if (!line.startsWith("ô: ")) return null;
  const tiles = [...line.matchAll(/(\d+)b (\d+)mm ([\d.]+)/g)].map(([, sets, extent, density]) => ({ sets: Number(sets), extent: Number(extent), density: Number(density) }));
  return tiles.length ? tiles.reduce((a, b) => (b.density > a.density ? b : a)) : null;
}

function startEntry({ t, cores, pieces, vertices }, ceiling) {
  const reason = cores["2A"] === 2
    ? (pieces <= 8 ? `Bộ chỉ có ${pieces} mảnh (tối đa 8)` : `Các mảnh trong một bộ có tổng ${vi(vertices)} đỉnh (trên 1.800)`) + " nên nhánh 2A dùng hai lõi, 2B dùng một lõi."
    : `Bộ có ${pieces} mảnh với tổng ${vi(vertices)} đỉnh nên nhánh 2B dùng hai lõi, 2A dùng một lõi.`;
  return { t, text: `Trần theo diện tích: ${ceiling} bộ. Hai nhánh bắt đầu cùng lúc`, why: [
    "Trần lấy diện tích tấm chia cho diện tích một bộ. Có xếp vừa số bộ đó hay không còn tùy hình dạng mảnh và khe cắt 1 mm.", reason] };
}

function choiceEntries({ t, report, choice }, best) {
  const { a, b, winner, cut, stopped } = choice, { n } = report;
  const count = (sets) => (sets == null ? "chưa có sơ đồ đạt" : `${sets} bộ`);
  const why = ["Cả hai sơ đồ đều được kiểm tra: đủ mảnh từng bộ, nằm trong tấm, khe giữa mọi cặp mảnh từ 1,0001 mm. Sai một chỗ là loại cả sơ đồ."];
  if (a != null && a === b) why.push("Hai nhánh bằng số bộ nên BOLT ưu tiên nhánh 2A.");
  else why.push(`BOLT lấy sơ đồ nhiều bộ hơn, ở đây là ${NAMES[winner].toLowerCase()}.`);
  if (cut) why.push(`Nhánh 2B chưa xong ở giây ${vi(LIMITS.cut, 1)} nên bị ngắt, chừa thời gian kiểm tra và ghi kết quả.`);
  if (stopped) why.push(`Nhánh 2A hết giờ tìm ở giây ${LIMITS["2A"]}, BOLT dùng sơ đồ tốt nhất mà nhánh này đã lưu.`);
  if (best > n) why.push(`Có lúc xuất hiện sơ đồ ${best} bộ qua checker của web nhưng không được BOLT chọn.`);
  return { t, branch: winner, text: `Chọn nhánh ${winner}: ghép khối ${count(a)}, lặp ô ${count(b)}`, why };
}

/**
 * Nhật ký của một lượt BOLT. Mốc tăng bộ có `gain`, theo đúng thứ tự các sự kiện `solution`.
 * Nhánh 2A chỉ gửi số đo khi chạy xong, nên gọi lại với toàn bộ sự kiện để mốc cũ có lý do rõ hơn.
 */
export function journal(events, { length, ceiling, stopped = false }) {
  const branchA = events.findLast((event) => event.event === "branch_a");
  const done = events.find((event) => event.event === "done");
  const source = done?.choice?.source && { name: done.choice.source, n: done.choice.a };
  const entries = [];
  let best = 0, tile = null, goal = null, fits = false;
  for (const event of events) {
    const { t } = event;
    if (event.event === "start") entries.push(startEntry(event, ceiling));
    else if (event.event === "branch_a") {
      const entry = trialEntry(event, length);
      // Số đo tới sau khi nhánh chạy xong: đặt lần thử ngay trước mốc mà nó tạo ra, nếu có.
      const result = entries.findIndex(({ gain, branch, n }) => gain && branch === "2A" && n === event.trial?.target);
      if (entry && result >= 0) entries.splice(result, 0, { ...entry, t: null });
      else if (entry) entries.push(entry);
    } else if (event.event === "log") {
      const next = tileOf(event.line);
      if (next && (next.sets !== tile?.sets || next.extent !== tile?.extent)) {
        entries.push({ t, branch: "2B", text: `Ô kín nhất: ${next.sets} bộ dài ${mm(next.extent)}, kín ${vi(next.density * 100, 1)}%`, why: [
          "Nhánh 2B nhắm khoảng 56 mảnh mỗi ô để số mảnh phải xếp cùng lúc vừa sức, rồi chọn ô có mật độ cao nhất.",
          "Số ô đặt được tính theo bước lặp, tức phần dải dài thêm khi nối một bản sao. Ô dài hơn mà hai đầu lồng vào nhau vẫn có thể lợi hơn."] });
        tile = next;
      }
      const squeeze = /^nén (\d+) bộ: dãy ([\d.]+)\//.exec(event.line);
      if (squeeze) {
        goal = Number(squeeze[1]);
        fits = false;
        const over = Number(squeeze[2]) - length;
        entries.push({ t, branch: "2B", text: over > 0 ? `Thử nén ${goal} bộ: dải vượt ${mm(over)} (${percent(over / length)})` : `Thử nén ${goal} bộ`, why: [
          "Nhánh 2B chỉ nén khi dải vượt mép tối đa 2% và còn ít nhất 20 giây. Ngưỡng này riêng của 2B."] });
      }
      if (event.line.includes("vừa tấm vải: hợp lệ=True")) fits = true;
    } else if (event.event === "solution") {
      const { report } = event, { branch } = report.step;
      let title, why;
      if (branch === "2A") {
        const step = blockStep(report.n, branchA, source);
        title = BLOCK_TITLES[step] ?? "Nhánh ghép khối";
        why = whyBlocks(step, branchA, length, done?.choice);
      } else if (fits && report.n === goal) {
        title = "Nén dải";
        why = ["Dải thừa một bộ chỉ vượt mép rất ít. BOLT chia dải thành nhiều vùng, dịch và xoay mảnh trong từng vùng cho tới khi cả dải vừa tấm."];
      } else {
        title = NAMES["2B"];
        why = ["BOLT lặp ô chính dọc tấm, thử đặt ô kế tiếp cùng hướng hoặc xoay 180° rồi đẩy sát tới khe cho phép.",
          ...(tile ? [`Lúc này ô kín nhất chứa ${tile.sets} bộ, dài ${mm(tile.extent)}.`] : []),
          "Phần cuối tấm không đủ cho một ô chính thì BOLT thử ô phụ chứa số bộ khác."];
      }
      const added = report.n - best;
      why.push(best ? `Vải dùng tăng lên ${vi(report.utilization_pct, 2)}%. Chỉ bộ đủ mọi mảnh mới được tính.` : `Vải dùng đạt ${vi(report.utilization_pct, 2)}%.`);
      entries.push({ t, branch, n: report.n, gain: true, text: best ? `${title}: thêm ${added} bộ, từ ${best} lên ${report.n}` : `${title}: ${report.n} bộ đầu tiên`, why });
      best = report.n;
    } else if (event.event === "done") {
      if (event.choice) entries.push(choiceEntries(event, best));
      const { n } = event.report;
      entries.push(n >= ceiling
        ? { t, text: `Dừng ở ${n} bộ, đúng bằng trần theo diện tích`, why: ["Thêm một bộ nữa thì tổng diện tích mảnh đã lớn hơn tấm vải."] }
        : { t, text: `Dừng ở ${n} bộ`, why: [`Trong lượt này BOLT chưa tìm được cách xếp ${n + 1} bộ. Điều đó không chứng minh ${n + 1} bộ là không thể.`] });
    }
  }
  if (stopped) {
    entries.push({ t: stopped, text: best ? `Dừng ở ${best} bộ theo yêu cầu hoặc do lượt xếp bị ngắt` : "Lượt xếp bị dừng khi chưa có sơ đồ nào",
      why: ["Sơ đồ hợp lệ tốt nhất đã nhận vẫn được giữ."] });
  }
  return entries;
}

/** Mốc số bộ của từng nhánh, tính theo giây kể từ lúc BOLT khởi động hai nhánh. */
export function race(events) {
  const origin = events[0].t, lanes = { "2A": [], "2B": [] };
  for (const { event, t, branch, n } of events) if (event === "branch") lanes[branch].push({ t: t - origin, n });
  return { lanes, winner: events.find((event) => event.event === "done")?.choice?.winner };
}
