import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import rest_converter as rest

TOKEN = "fake_" + "a" * 43
JOB = "e" * 32
PATH = "/jobs/" + JOB


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def handle_request(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.server.calls.append((self.command, self.path, self.headers, data))
        status, body = self.server.responses.pop(0)
        self.send_response(status)
        self.send_header("Location", "http://127.0.0.1:1/never")
        if isinstance(body, bytes):
            self.send_header("Content-Type", "application/pdf")
        else:
            self.send_header("Content-Type", "application/json")
            body = json.dumps(body).encode()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = do_DELETE = handle_request


class Rest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.deck = self.root / "test deck.pptx"
        with ZipFile(self.deck, "w") as z:
            z.writestr("ppt/presentation.xml", "<p><sldIdLst><sldId/><sldId/></sldIdLst></p>")
        key = self.root / "key"
        key.write_text(TOKEN + "\n")
        key.chmod(0o600)
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(self.server.server_close)
        self.server.calls = []
        self.server.responses = [(200, {"ready": True})]
        thread = threading.Thread(target=self.server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        env = patch.dict(os.environ, HOME=str(self.root), NANKURU_REST_TOKEN_FILE=str(key),
                         NANKURU_REST_URL=f"http://127.0.0.1:{self.server.server_port}",
                         HTTP_PROXY="http://127.0.0.1:1", GEMINI_API_KEY="fake")
        env.start()
        self.addCleanup(env.stop)

    def cli(self, *args):
        proc = subprocess.run([sys.executable, SCRIPTS / "nankuru.py", *args],
                              capture_output=True, text=True, timeout=15)
        self.assertNotIn(TOKEN, proc.stdout + proc.stderr)
        return proc

    def render(self, *args):
        return self.cli("render", self.deck, "--out", self.root / "out", "--format", "both", *args)

    def test_auto_render_and_validation(self):
        try:
            import pymupdf
        except ImportError:
            self.skipTest("Requires pymupdf to generate test PDFs")
        with pymupdf.open() as doc:
            for pages in (1, 2):
                doc.new_page(width=100, height=60)
                self.server.responses = [(200, {"ready": True}), (202, {"id": JOB, "state": "queued"}),
                                         (200, {"id": JOB, "state": "succeeded"}), (200, doc.tobytes()),
                                         (204, b"")]
                proc = self.render()
                if pages == 1:
                    self.assertEqual(proc.returncode, 2)
                    self.assertIn("ページ数", proc.stderr)
                    self.assertFalse((self.root / "out").exists())
                    self.assertEqual(self.server.calls[-1][0], "GET")
                    self.server.calls.clear()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual({p.name for p in (self.root / "out").iterdir()},
                         {"test deck.pdf", "slide-1.png", "slide-2.png"})
        self.assertEqual([(m, p) for m, p, _, _ in self.server.calls],
                         [("GET", "/ready"), ("POST", "/jobs"), ("GET", PATH),
                          ("GET", PATH + "/pdf"), ("DELETE", PATH)])
        for _, _, headers, _ in self.server.calls:
            self.assertEqual(headers["Authorization"], "Bearer " + TOKEN)
        _, _, headers, data = self.server.calls[1]
        self.assertEqual(data, self.deck.read_bytes())
        self.assertEqual(headers["Content-Type"], rest.PPTX)
        self.assertRegex(headers["Idempotency-Key"], "^[a-f0-9]{32}$")

    def test_doctor_and_no_upload(self):
        self.assertIn("/ready OK", self.cli("doctor").stdout)
        for status in (302, 401, 503):
            self.server.responses = [(status, {"error": TOKEN})]
            proc = self.cli("doctor", "--backend", "rest")
            self.assertEqual(proc.returncode, 2)
            self.assertIn(str(status), proc.stdout)
        self.assertEqual([c[1] for c in self.server.calls], ["/ready"] * 4)

    def test_configuration(self):
        with patch.dict(os.environ, clear=True):
            self.assertEqual(rest.conversion.default_backend(), "local")
        for url in ("", "http://example.org:8766", "http://127.0.0.1:80@evil", "http://127.0.0.1:0"):
            with patch.dict(os.environ, NANKURU_REST_URL=url):
                with self.assertRaises(ValueError):
                    rest.Client()
        (self.root / "key").chmod(0o644)
        self.assertEqual(self.render().returncode, 2)
        self.assertFalse(self.server.calls)

    def test_poll_deadline(self):
        self.server.responses.append((202, {"id": JOB, "state": "queued"}))
        with patch.object(rest.time, "monotonic", side_effect=[0, rest.conversion.REST_JOB_TIMEOUT]):
            with self.assertRaisesRegex(ValueError, "タイムアウト"):
                rest.Client().convert(self.deck, self.root / "out")
        self.assertEqual(len(self.server.calls), 2)

    def test_limits_and_failures(self):
        client = rest.Client()
        with patch.object(rest, "LIMIT", 1):
            with self.assertRaisesRegex(ValueError, "16 MiB"):
                client.convert(self.deck, self.root / "out")
        self.assertFalse(self.server.calls)
        for job, reason in [({"id": "../evil"}, "不正"), ({"hold": TOKEN}, "保留"),
                            ({"state": "failed", "error": TOKEN}, "conversion_failed")]:
            self.server.responses = [(200, {"ready": True}), (202, {"id": JOB, "state": "queued", **job})]
            proc = self.render("--backend", "rest")
            self.assertEqual(proc.returncode, 2)
            self.assertIn(reason, proc.stderr)
        self.server.responses = [(200, b"%PDF-12345%%EOF")]
        with patch.object(rest, "LIMIT", 10), self.assertRaisesRegex(ValueError, "上限"):
            client.request("GET", PATH + "/pdf", pdf=True)
