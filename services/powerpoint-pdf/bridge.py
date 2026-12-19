"""Exchange files only with the Windows guest on the private QEMU network."""

import hmac
import os
import re
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from shutil import copyfileobj


APP = Path(__file__).resolve().parent
JOBS = Path("/jobs")
JOB_PATH = re.compile(r"/jobs/([0-9a-f]{32})/(active|input\.pptx|printed\.pdf|error\.txt)")


def current_job():
    pointer = JOBS / "current"
    with pointer.open() as stream:
        if time.time() - os.fstat(stream.fileno()).st_mtime > 15:
            raise FileNotFoundError("Host stopped renewing job")
        return stream.read()


class Bridge(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(30)
        super().setup()

    def authorized(self, job=None):
        try:
            if job is None:
                token = self.server.worker_token
            else:
                if current_job() != job:
                    self.send_error(410)
                    return False
                token = (JOBS / job / "token").read_text()
        except FileNotFoundError:
            self.send_error(410)
            return False
        supplied = self.headers.get("Authorization", "")
        if not supplied.isascii() or not hmac.compare_digest(supplied, "Bearer " + token):
            self.send_error(403)
            return False
        return True

    def heartbeat(self):
        (JOBS / "ready").touch()
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if self.path in ("/job", "/odt.exe"):
            if not self.authorized():
                return
            if self.path == "/odt.exe":
                self.send_file(APP / "odt.exe")
                return
            try:
                job = current_job()
                if not re.fullmatch("[0-9a-f]{32}", job):
                    self.send_error(503)
                    return
                token = (JOBS / job / "token").read_text()
            except FileNotFoundError:
                self.heartbeat()
                return
            (JOBS / "ready").touch()
            payload = f"{job} {token}".encode("ascii")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        match = JOB_PATH.fullmatch(self.path)
        if not match or match[2] not in ("active", "input.pptx"):
            self.send_error(404)
        elif self.authorized(match[1]):
            if match[2] == "active":
                self.heartbeat()
            else:
                self.send_file(JOBS / match[1] / match[2])
                (JOBS / "ready").touch()

    def send_file(self, path, media_type="application/octet-stream"):
        try:
            stream = path.open("rb")
        except FileNotFoundError:
            self.send_error(404)
            return
        with stream:
            self.send_response(200)
            self.send_header("Content-Type", media_type)
            self.send_header("Content-Length", str(os.fstat(stream.fileno()).st_size))
            self.end_headers()
            copyfileobj(stream, self.wfile)

    def do_PUT(self):
        if self.path == "/setup.log":
            if not self.authorized():
                return
            self.receive_file(JOBS / "setup.log", 1024 * 1024)
            return
        match = JOB_PATH.fullmatch(self.path)
        if not match or match[2] not in ("printed.pdf", "error.txt"):
            self.send_error(404)
            return
        job = JOBS / match[1]
        if not self.authorized(match[1]):
            return
        if any((job / name).exists() for name in ("printed.pdf", "error.txt")):
            self.send_error(409)
            return
        limit = 256 * 1024 * 1024 if match[2] == "printed.pdf" else 64 * 1024
        self.receive_file(job / match[2], limit)

    def receive_file(self, path, limit):
        try:
            remaining = int(self.headers.get("Content-Length", ""))
        except ValueError:
            remaining = 0
        if not 0 < remaining <= limit:
            self.send_error(400)
            return
        partial = path.with_suffix(".tmp")
        try:
            with partial.open("wb") as stream:
                while remaining:
                    data = self.rfile.read(min(remaining, 64 * 1024))
                    if not data:
                        raise EOFError
                    stream.write(data)
                    if path.parent != JOBS:
                        (JOBS / "ready").touch()
                    remaining -= len(data)
            partial.replace(path)
        except (OSError, EOFError):
            partial.unlink(missing_ok=True)
            self.send_error(400)
            return
        self.send_response(201)
        self.end_headers()

    def log_request(self, code="-", size="-"):
        if self.path != "/job" or str(code) not in {"200", "204"}:
            super().log_request(code, size)


if __name__ == "__main__":
    # Dockur creates this interface after the Compose containers start.
    for attempt in range(60):
        try:
            server = HTTPServer(("192.168.254.1", 8765), Bridge)
            break
        except OSError:
            if attempt == 59:
                raise
            time.sleep(1)
    server.worker_token = (APP / "worker.token").read_text().strip()
    if not re.fullmatch("[0-9a-f]{64}", server.worker_token):
        raise ValueError("Invalid worker token")
    server.serve_forever()
