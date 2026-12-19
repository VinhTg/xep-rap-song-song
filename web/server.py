"""Trang giới thiệu và demo xếp rập, chạy ngoại tuyến trên máy này.

    python web/server.py [--port 8130]      rồi mở http://127.0.0.1:8130
    python web/server.py --solver cu        dùng thuật toán ghép ô cũ thay cho BOLT
    python web/server.py --public           cho người ngoài vào, xem docs/cloud-run.md
"""

import argparse
import gzip
import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from zipfile import ZipFile

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
sys.path.insert(0, str(ROOT))

import bolt  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402

STATIC = WEB / "static"
EXAMPLES = ROOT / "examples"
ARCHIVE = ROOT / "Demo_Hackathon/ITHackathon-train-74dc598.zip"
PRACTICE = ROOT / "Demo_Hackathon/luyen-tap-1000.zip"
PAGES = {"/": "index.html", "/demo": "demo.html"}
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
                 ".json": "application/json; charset=utf-8", ".woff2": "font/woff2", ".svg": "image/svg+xml",
                 ".webp": "image/webp", ".png": "image/png",
                 ".txt": "text/plain; charset=utf-8"}
EXAMPLE_INPUT = "vi_du_input"
EXAMPLE_LAYOUTS = ("khe_1mm", "khe_0_99mm", "bo_do_dang")
BUDGETS = {"timed": 120, "fast": 8}
GRACE = 30  # Bản công khai dừng hẳn lượt xếp nào quá giờ chừng này giây.
SILENCE = 25  # Trang báo "còn đây" mỗi 10 giây; im lâu hơn mức này là người xem đã rời đi.
MAX_BODY = 32 * 1024 * 1024
MAX_LENGTH, MAX_WIDTH = 6000, 1500  # Kích thước vải của đề.


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def featured_sets():
    """Bốn bộ rập ở cuối trang giới thiệu, có sẵn kể cả khi thiếu ZIP của ban tổ chức."""
    return {choice["name"]: choice["input"] for choice in json.loads((STATIC / "data/choices.json").read_text(encoding="utf-8"))}


def train_members():
    if not ARCHIVE.is_file():
        return {}
    with ZipFile(ARCHIVE) as archive:
        return {Path(member).stem: member for member in archive.namelist()
                if re.search(r"/train/set_\d{6}\.json$", member)}


def practice_tests():
    """Mã test luyện tập của nhóm → {group, scenario}."""
    if not PRACTICE.is_file():
        return {}
    with ZipFile(PRACTICE) as archive:
        return {test["id"]: test for test in json.loads(archive.read("luyen-tap/manifest.json"))["tests"]}


def read_practice(test):
    """Đề, bố trí minh họa và mốc số bộ: số cao hơn giữa bố trí đó và lượt xếp theo hàng lưu kèm (nếu có)."""
    with ZipFile(PRACTICE) as archive:
        problem, preview = (json.loads(archive.read(f"luyen-tap/{kind}/{test['id']}.json")) for kind in ("train", "previews"))
    goal = max((preview["report"], preview.get("reference", preview["report"])), key=lambda report: report["n"])
    return {"input": problem, "solution": preview["solution"], "goal": goal,
            "scenario": test.get("scenario") or preview["scenario"]}


def summarize(problem):
    length, width, pieces = read_problem(problem)
    if length > MAX_LENGTH or width > MAX_WIDTH:
        raise ValueError(f"Tấm vải tối đa {MAX_LENGTH} × {MAX_WIDTH} mm như đề.")
    set_area = math.fsum(piece.area * piece.quantity for piece in pieces.values())
    return {"setArea": set_area, "ceiling": math.floor(length * width / set_area + 1e-9),
            "piecesPerSet": sum(piece.quantity for piece in pieces.values()),
            "areas": {piece_id: piece.area for piece_id, piece in pieces.items()}}


class Job:
    """Một lượt xếp: tiến trình worker và các sự kiện nó đã gửi, giữ lại để trang tải lại vẫn xem tiếp được."""

    def __init__(self, name, problem, mode, solver, on_finish=lambda seconds: None):
        self.id, self.name, self.problem, self.mode = uuid.uuid4().hex, name, problem, mode
        self.started = self.seen = time.monotonic()
        self.events = []
        self.finished = self.cancelled = False
        self.on_finish = on_finish
        self.stop_message = None
        self.changed = threading.Condition()
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        self.process = subprocess.Popen([sys.executable, str(WEB / "worker.py"), "bolt" if mode == "timed" and solver == "bolt" else mode], cwd=ROOT,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, **group)
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        done = False
        try:
            self.process.stdin.write(json.dumps(self.problem).encode())
            self.process.stdin.close()
            for line in self.process.stdout:
                done = line.startswith(b'{"event":"done"')
                self.add(line.strip().decode())
        except OSError:
            pass  # Worker đã dừng; mã thoát bên dưới quyết định thông báo.
        self.process.wait()
        if not done:
            message = self.stop_message or "Bộ giải dừng giữa chừng. Xem lỗi trong cửa sổ chạy máy chủ."
            self.add(json.dumps({"event": "stopped", "cancelled": self.cancelled, "message": message}))
        self.on_finish(time.monotonic() - self.started)
        with self.changed:
            self.finished = True
            self.changed.notify_all()

    def add(self, line):
        with self.changed:
            self.events.append(line)
            self.changed.notify_all()

    def cancel(self, message="Đã dừng lượt xếp.", by_user=True):
        """Dừng worker cùng các tiến trình tìm kiếm mà nó sinh ra."""
        if self.process.poll() is not None:
            return
        self.cancelled, self.stop_message = by_user, message
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.process.pid)], capture_output=True)
        else:
            os.killpg(self.process.pid, signal.SIGKILL)

    def watch(self):
        """Dừng lượt quá giờ hoặc không còn ai xem. Không dựa vào kết nối SSE, vì Cloud Run không báo khi nó đứt."""
        while not self.finished:
            time.sleep(2)
            now = time.monotonic()
            if now - self.started > BUDGETS[self.mode] + GRACE:
                self.cancel("Lượt xếp quá giờ nên đã bị dừng.", by_user=False)
            elif now - self.seen > SILENCE:
                self.cancel("Lượt xếp đã dừng vì mất liên lạc với trang.", by_user=False)

    def describe(self):
        return {"id": self.id, "name": self.name, "mode": self.mode, "budget": BUDGETS[self.mode],
                "elapsed": time.monotonic() - self.started}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def __init__(self, port, public=False, daily_seconds=0, solver="bolt"):
        self.solver = solver
        self.public, self.daily_seconds = public, daily_seconds
        self.day, self.spent = None, 0
        self.members = train_members()
        self.featured = featured_sets()
        self.practice = practice_tests()
        self.job = None  # Bộ giải dùng gần hết số lõi, nên mỗi lúc chỉ chạy một lượt.
        self.job_lock = threading.Lock()
        super().__init__(("0.0.0.0" if public else "127.0.0.1", port), Handler)

    def spend(self, seconds):
        """Cộng thời gian xếp trong ngày (UTC) và trả về tổng."""
        today = time.gmtime()[:3]
        if today != self.day:
            self.day, self.spent = today, 0
        self.spent += seconds
        return self.spent


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, content_type, status=200, cache="no-cache"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if self.server.public and content_type != CONTENT_TYPES[".woff2"]:  # Băng thông ra ngoài tính tiền.
            self.send_header("Vary", "Accept-Encoding")
            if "gzip" in self.headers.get("Accept-Encoding", ""):
                body = gzip.compress(body, 6)
                self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=200):
        self.send(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), CONTENT_TYPES[".json"], status)

    def handle_route(self, route):
        # Chặn trang web khác trỏ tên miền của họ về máy này để gọi bộ giải.
        host = self.headers.get("Host", "").rsplit(":", 1)[0]
        try:
            if not self.server.public and host not in ("127.0.0.1", "localhost"):
                raise ApiError("Máy chủ chỉ nhận yêu cầu từ máy này.", 403)
            route()
        except ApiError as error:
            self.send_json({"error": str(error)}, error.status)
        except (ValueError, OverflowError) as error:
            self.send_json({"error": str(error)}, 400)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True

    def do_GET(self):
        self.handle_route(self.route_get)

    def do_POST(self):
        self.handle_route(self.route_post)

    def route_get(self):
        url = urlparse(self.path)
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        if url.path in PAGES:
            self.send_static(STATIC / PAGES[url.path])
        elif url.path.startswith("/static/"):
            self.send_static(STATIC / url.path.removeprefix("/static/"))
        elif url.path == "/api/samples":
            job = self.server.job
            self.send_json({"public": self.server.public, "solver": self.server.solver, "train": sorted(self.server.members or self.server.featured), "example": EXAMPLE_INPUT,
                            "practice": [[test["id"], test["group"]] for test in self.server.practice.values()],
                            "running": job.describe() if job and not job.finished and not self.server.public else None})
        elif url.path == "/api/sample":
            self.send_json(self.read_sample(query.get("name", "")))
        elif url.path == "/api/practice":
            name = query.get("name", "")
            if name not in self.server.practice:
                raise ApiError("Không có test luyện tập này.", 404)
            self.send_json(read_practice(self.server.practice[name]))
        elif url.path == "/api/example-layout":
            name = query.get("name", "")
            if name not in EXAMPLE_LAYOUTS:
                raise ApiError("Không có bố trí mẫu này.", 404)
            self.send_json(json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8")))
        elif url.path == "/api/job":
            job = self.find_job(query)
            self.send_json({**job.describe(), "input": job.problem})
        elif url.path == "/api/stream":
            self.stream(self.find_job(query))
        else:
            raise ApiError("Không có đường dẫn này.", 404)

    def route_post(self):
        if self.headers.get_content_type() != "application/json":
            raise ApiError("Yêu cầu phải chứa JSON.", 415)
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size <= MAX_BODY:
            raise ApiError("Dữ liệu phải có kích thước từ 1 byte đến 32 MiB.", 413)
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            raise ApiError("Yêu cầu phải là một đối tượng JSON.")
        if self.path == "/api/inspect":
            self.send_json(summarize(data.get("input")))
        elif self.path == "/api/check":
            summarize(data.get("input"))
            self.send_json(validate_layout(data["input"], data.get("solution")))
        elif self.path == "/api/solve":
            self.send_json(self.start_job(data))
        elif self.path == "/api/alive":
            self.find_job(data).seen = time.monotonic()
            self.send_json({})
        elif self.path == "/api/cancel":
            self.find_job(data).cancel()
            self.send_json({})
        else:
            raise ApiError("Không có đường dẫn này.", 404)

    def send_static(self, path):
        path = path.resolve()
        if not path.is_relative_to(STATIC) or not path.is_file() or path.suffix not in CONTENT_TYPES:
            raise ApiError("Không có tệp này.", 404)
        cache = "public, max-age=3600" if self.server.public and path.suffix != ".html" else "no-cache"
        self.send(path.read_bytes(), CONTENT_TYPES[path.suffix], cache=cache)

    def read_sample(self, name):
        if name == EXAMPLE_INPUT:
            return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
        if name not in self.server.members:
            if name in self.server.featured:
                return self.server.featured[name]
            raise ApiError("Không có bộ mẫu này.", 404)
        with ZipFile(ARCHIVE) as archive:
            return json.loads(archive.read(self.server.members[name]))

    def find_job(self, query):
        job = self.server.job
        if job is None or job.id != query.get("id"):
            raise ApiError("Không còn lượt xếp này.", 404)
        return job

    def start_job(self, data):
        problem, mode = data.get("input"), data.get("mode")
        if mode not in BUDGETS:
            raise ApiError("Chế độ xếp phải là `timed` hoặc `fast`.")
        summarize(problem)
        server = self.server
        if mode == "timed" and server.solver == "bolt" and not bolt.ready():
            raise ApiError(bolt.MISSING, 503)
        with server.job_lock:
            if server.job and not server.job.finished:
                raise ApiError("Có người khác đang xếp. Thử lại sau tối đa 2 phút." if server.public
                               else "Một lượt xếp khác đang chạy. Chờ lượt đó xong hoặc bấm Dừng.", 409)
            if server.public and server.spend(0) >= server.daily_seconds:
                raise ApiError("Hôm nay đã hết lượt xếp miễn phí. Bạn vẫn xem được lượt đã ghi và chấm đáp án.", 429)
            job = server.job = Job(str(data.get("name", ""))[:120], problem, mode, server.solver, server.spend)
        if server.public:
            threading.Thread(target=job.watch, daemon=True).start()
        return job.describe()

    def stream(self, job):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        sent = 0
        while True:
            with job.changed:
                if sent == len(job.events) and not job.finished:
                    job.changed.wait(5)
                batch, finished = job.events[sent:], job.finished
            for line in batch:
                self.wfile.write(f"data: {line}\n\n".encode())
            if not batch:
                self.wfile.write(b": con chay\n\n")  # Phát hiện trình duyệt đã đóng trang.
            self.wfile.flush()
            sent += len(batch)
            if finished:
                return


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8130)
    parser.add_argument("--public", action="store_true", help="nhận kết nối từ bên ngoài và giới hạn lượt xếp")
    parser.add_argument("--daily-seconds", type=int, default=1200, help="tổng số giây xếp mỗi ngày khi dùng --public")
    parser.add_argument("--solver", choices=("bolt", "cu"), default="bolt", help="thuật toán của nút xếp 2 phút (mặc định: bolt)")
    args = parser.parse_args()
    server = Server(args.port, args.public, args.daily_seconds, args.solver)
    if not server.members and not server.public:
        print(f"Chưa có {ARCHIVE.name} trong Demo_Hackathon/. Trang vẫn chạy với bốn bộ mẫu, đề luyện tập và tệp bạn tải lên.")
    if args.solver == "bolt" and not bolt.ready():
        print(bolt.MISSING)
    print(f"Mở http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if server.job:
            server.job.cancel()


if __name__ == "__main__":
    main()
