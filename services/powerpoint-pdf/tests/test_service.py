import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bridge
import client
import convert
import pptx_crop_pdf as crop


class Service(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.deck = self.root / "slide deck.pptx"
        self.output = self.root / "deck.pdf"
        self.make_deck()
        for module in (bridge, convert):
            jobs = patch.object(module, "JOBS", self.root)
            jobs.start()
            self.addCleanup(jobs.stop)

    def make_deck(self, count=1, width=914400):
        with ZipFile(self.deck, "w") as deck:
            deck.writestr("ppt/presentation.xml",
                          f'<presentation><sldSz cx="{width}" cy="914400"/>'
                          '<sldIdLst>' + '<sldId/>' * count + '</sldIdLst></presentation>')

    def test_limits(self):
        with patch.object(crop, "MAX_XML", 16), self.assertRaises(ValueError):
            crop.read_layout(self.deck)
        for count, width in [(0, 914400), (501, 914400), (1, 914399), (1, 56 * 914400 + 1)]:
            self.make_deck(count, width)
            with self.assertRaises(ValueError):
                crop.read_layout(self.deck)
        self.make_deck(500, 56 * 914400)
        self.assertEqual(crop.read_layout(self.deck), (4032, 72, 500))

    def test_missing_or_stale_worker(self):
        ready = self.root / "ready"
        for stale in (False, True):
            if stale:
                ready.touch()
                os.utime(ready, (1, 1))
            with self.assertRaisesRegex(ValueError, "ワーカー"):
                convert.convert(self.deck, self.output, 300)
            self.assertFalse((self.root / "current").exists())

    def test_timeout_withdraws_job(self):
        (self.root / "ready").touch()
        with patch.dict(sys.modules, pymupdf=object()), patch.object(convert.time, "sleep") as sleep:
            def inspect_job(_):
                job = self.root / (self.root / "current").read_text()
                self.assertEqual(len((job / "token").read_text()), 64)
                raise TimeoutError
            sleep.side_effect = inspect_job
            with self.assertRaises(TimeoutError):
                convert.convert(self.deck, self.output, 300)
        self.assertFalse((self.root / "current").exists())
        self.assertFalse(any(self.root.glob("*/token")))

    def test_no_ssh_configuration(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "NANKURU_WINDOWS_SSH_HOST"):
                client.run(self.deck, self.output, "windows-ssh")
            run.assert_not_called()

    def test_remote_contract(self):
        def fake(command, **kwargs):
            self.assertEqual(command[-2:], ["fixture", "nankuru-powerpoint-pdf"])
            self.assertEqual(kwargs["stdin"].read(), self.deck.read_bytes())
            kwargs["stdout"].write(b"%PDF-1.7\n%%EOF\n")
        with patch.dict(os.environ, NANKURU_WINDOWS_SSH_HOST="fixture"):
            with patch.object(subprocess, "run"), self.assertRaises(ValueError):
                client.run(self.deck, self.output, "windows-ssh")
            self.assertFalse(self.output.exists())
            with patch.object(subprocess, "run", fake):
                client.run(self.deck, self.output, "windows-ssh")
            self.assertTrue(self.output.is_file())

    def test_authenticated_job_and_cancellation(self):
        server = bridge.HTTPServer(("127.0.0.1", 0), bridge.Bridge)
        self.addCleanup(server.server_close)
        server.worker_token = "a" * 64
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

        def request(path, token, body=None):
            connection = HTTPConnection(*server.server_address, timeout=2)
            try:
                connection.request("GET" if body is None else "PUT", path, body,
                                   {"Authorization": "Bearer " + token})
                response = connection.getresponse()
                return response.status, response.read()
            finally:
                connection.close()

        self.assertEqual(request("/job", "")[0], 403)
        self.assertFalse((self.root / "ready").exists())
        self.assertEqual(request("/job", server.worker_token)[0], 204)
        job = self.root / ("b" * 32)
        job.mkdir()
        token = "c" * 64
        (job / "token").write_text(token)
        pointer = self.root / "current"
        pointer.write_text(job.name)
        self.assertEqual(request("/job", server.worker_token), (200, f"{job.name} {token}".encode()))
        path = f"/jobs/{job.name}/"
        self.assertEqual(request(path + "active", server.worker_token)[0], 403)
        self.assertEqual(request(path + "active", token)[0], 204)
        self.assertEqual(request(path + "error.txt", token, b"fixture")[0], 201)
        self.assertEqual(request(path + "error.txt", token, b"replacement")[0], 409)
        os.utime(pointer, (1, 1))
        self.assertEqual(request(path + "active", token)[0], 410)
        pointer.unlink()
        self.assertEqual(request(path + "active", token)[0], 410)
