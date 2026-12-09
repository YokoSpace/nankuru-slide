"""Exchange files only with the Windows guest on the private QEMU network."""

import os
import re
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from shutil import copyfileobj


APP = Path(__file__).resolve().parent
JOBS = Path("/jobs")
BOOTSTRAP = {
    "/setup.ps1": APP / "windows/setup.ps1",
    "/worker.ps1": APP / "windows/worker.ps1",
    "/pptx_print_pdf.ps1": APP / "windows/pptx_print_pdf.ps1",
    "/powerpoint.xml": APP / "windows/powerpoint.xml",
    "/odt.exe": APP / "odt.exe",
}
JOB_PATH = re.compile(r"/jobs/([0-9a-f]{32})/(input\.pptx|printed\.pdf|error\.txt)")


class Bridge(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(30)
        super().setup()

    def do_GET(self):
        if self.path == "/job":
            (JOBS / "ready").touch()
            current = JOBS / "current"
            if current.is_file():
                self.send_file(current, "text/plain")
            else:
                self.send_response(204)
                self.end_headers()
            return
        if self.path in BOOTSTRAP:
            self.send_file(BOOTSTRAP[self.path])
            return
        match = JOB_PATH.fullmatch(self.path)
        if match and match[2] == "input.pptx":
            self.send_file(JOBS / match[1] / match[2])
        else:
            self.send_error(404)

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
            self.receive_file(JOBS / "setup.log", 1024 * 1024)
            return
        match = JOB_PATH.fullmatch(self.path)
        if not match or match[2] == "input.pptx":
            self.send_error(404)
            return
        job = JOBS / match[1]
        if not job.is_dir():
            self.send_error(404)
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
    server.serve_forever()
