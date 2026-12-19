"""Trang giới thiệu và demo xếp rập, chạy ngoại tuyến trên máy này.

    python web/server.py [--port 8130]      rồi mở http://127.0.0.1:8130
"""

import argparse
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

from validate_layout import read_problem, validate_layout  # noqa: E402

STATIC = WEB / "static"
EXAMPLES = ROOT / "examples"
ARCHIVE = ROOT / "Demo_Hackathon/ITHackathon-train-74dc598.zip"
PRACTICE = ROOT / "Demo_Hackathon/luyen-tap-1000.zip"
PAGES = {"/": "index.html", "/demo": "demo.html"}
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
                 ".json": "application/json; charset=utf-8", ".woff2": "font/woff2", ".svg": "image/svg+xml",
                 ".txt": "text/plain; charset=utf-8"}
EXAMPLE_INPUT = "vi_du_input"
EXAMPLE_LAYOUTS = ("khe_1mm", "khe_0_99mm", "bo_do_dang")
BUDGETS = {"timed": 120, "fast": 8}
MAX_BODY = 32 * 1024 * 1024
MAX_LENGTH, MAX_WIDTH = 6000, 1500  # Kích thước vải của đề.


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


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

    def __init__(self, name, problem, mode):
        self.id, self.name, self.problem, self.mode = uuid.uuid4().hex, name, problem, mode
        self.started = time.monotonic()
        self.events = []
        self.finished = self.cancelled = False
        self.changed = threading.Condition()
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        self.process = subprocess.Popen([sys.executable, str(WEB / "worker.py"), mode], cwd=ROOT,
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
            message = "Đã dừng lượt xếp." if self.cancelled else "Bộ giải dừng giữa chừng. Xem lỗi trong cửa sổ chạy máy chủ."
            self.add(json.dumps({"event": "stopped", "cancelled": self.cancelled, "message": message}))
        with self.changed:
            self.finished = True
            self.changed.notify_all()

    def add(self, line):
        with self.changed:
            self.events.append(line)
            self.changed.notify_all()

    def cancel(self):
        """Dừng worker cùng các tiến trình tìm kiếm mà nó sinh ra."""
        if self.process.poll() is not None:
            return
        self.cancelled = True
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.process.pid)], capture_output=True)
        else:
            os.killpg(self.process.pid, signal.SIGKILL)

    def describe(self):
        return {"id": self.id, "name": self.name, "mode": self.mode, "budget": BUDGETS[self.mode],
                "elapsed": time.monotonic() - self.started}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def __init__(self, port):
        self.members = train_members()
        self.practice = practice_tests()
        self.job = None  # Bộ giải dùng gần hết số lõi, nên mỗi lúc chỉ chạy một lượt.
        self.job_lock = threading.Lock()
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=200):
        self.send(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), CONTENT_TYPES[".json"], status)

    def handle_route(self, route):
        # Chặn trang web khác trỏ tên miền của họ về máy này để gọi bộ giải.
        host = self.headers.get("Host", "").rsplit(":", 1)[0]
        try:
            if host not in ("127.0.0.1", "localhost"):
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
            self.send_json({"train": sorted(self.server.members), "example": EXAMPLE_INPUT,
                            "practice": [[test["id"], test["group"]] for test in self.server.practice.values()],
                            "running": job.describe() if job and not job.finished else None})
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
        elif self.path == "/api/cancel":
            self.find_job(data).cancel()
            self.send_json({})
        else:
            raise ApiError("Không có đường dẫn này.", 404)

    def send_static(self, path):
        path = path.resolve()
        if not path.is_relative_to(STATIC) or not path.is_file() or path.suffix not in CONTENT_TYPES:
            raise ApiError("Không có tệp này.", 404)
        self.send(path.read_bytes(), CONTENT_TYPES[path.suffix])

    def read_sample(self, name):
        if name == EXAMPLE_INPUT:
            return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
        if name not in self.server.members:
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
        with self.server.job_lock:
            if self.server.job and not self.server.job.finished:
                raise ApiError("Một lượt xếp khác đang chạy. Chờ lượt đó xong hoặc bấm Dừng.", 409)
            self.server.job = Job(str(data.get("name", ""))[:120], problem, mode)
        return self.server.job.describe()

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
    server = Server(parser.parse_args().port)
    if not server.members:
        print(f"Chưa có {ARCHIVE.name} trong Demo_Hackathon/. Trang vẫn chạy với ví dụ của đề và tệp bạn tải lên.")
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
