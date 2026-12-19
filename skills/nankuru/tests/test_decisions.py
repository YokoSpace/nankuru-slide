import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import nankuru as n


class Decisions(unittest.TestCase):
    rules = {"r1": {"rule": "A", "severity": "error"}}

    def test_transient(self):
        url = n.ROUTES["gemini"][2]
        for error in [TimeoutError(), URLError(TimeoutError()), HTTPError(url, 503, "", {}, None)]:
            with patch.object(n, "urlopen", side_effect=[
                    HTTPError(url, 429, "", {"Retry-After": "7"}, None), error, io.BytesIO(b'{}')]), \
                    patch.object(n.time, "sleep") as sleep:
                self.assertEqual(n.post(url, {}, {}), {})
                self.assertEqual([c.args[0] for c in sleep.call_args_list], [7, 2])
        with patch.object(n, "urlopen", side_effect=TimeoutError()) as api, \
                patch.object(n.time, "sleep"), self.assertRaises(ValueError):
            n.post(url, {}, {})
        self.assertEqual(api.call_count, 3)

    def test_bad_response(self):
        for usage in [[], "a", {"total_input_tokens": True}, {"total_input_tokens": -1}]:
            with patch.object(n, "post", return_value={"answers": {"r1": {"noul": .9}}, "usage": usage}), \
                    self.assertRaises(ValueError):
                n.screen("", self.rules, "key")
        for event in [[], {"type": "text", "part": 1}, {"type": "step_finish", "part": {"tokens": "x"}}]:
            with patch.object(n.subprocess, "run", return_value=n.subprocess.CompletedProcess(
                    [], 0, json.dumps(event))), self.assertRaises(ValueError):
                n.diagnose_opencode(b"", self.rules, "model")

    def test_model_boundary(self):
        with patch.object(n, "post", return_value={"answers": {"r1": {"noul": .6}}}) as api:
            rows, _ = n.review_slide(1, "", self.rules, "key", None, decision_model="other", auto_pass=.6)
            self.assertEqual(rows[0]["stage"], "decision")
            self.assertEqual(api.call_args.args[1]["model"], "other")

    def test_resume(self):
        def render(deck, tmp, fmt, dpi, *, verbose=False, backend="local"):
            for page in (1, 2):
                Path(tmp, f"slide-{page}.png").write_bytes(images[page])

        images = {1: b"a", 2: b"b"}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GEMINI_API_KEY="test"), \
                patch.object(n, "run_converter", side_effect=render):
            root = Path(tmp)
            rules = root / "rules.md"
            rules.write_text("## 必須\n- A\n")
            n.load_rules(rules, approve=True)
            args = argparse.Namespace(deck="x", rules=rules, provider="gemini", detail="agent",
                                      page=None, images=root / "first", resume=root / "cache")
            with patch.object(n, "screen", side_effect=[({"r1": .2}, 42), ValueError()]), \
                    self.assertRaises(ValueError):
                n.check(args)
            for i, expected in enumerate([[1], [1, 2], [1], []]):
                args.images = root / str(i)
                args.workers = 2
                if i == 2:
                    images[2] = b"changed"
                if i == 3:
                    args.auto_pass = .9
                with contextlib.redirect_stdout(io.StringIO()) as out, \
                        patch.object(n, "screen", return_value=({"r1": .3}, 42)) as api:
                    self.assertEqual(n.check(args), 3)
                data = json.loads(out.getvalue())
                self.assertEqual(data["reused_pages"], expected)
                self.assertEqual(data["usage_this_run"]["decision_calls"], 2 - len(expected))
                self.assertEqual(api.call_count, 2 - len(expected))
                for page, row in enumerate(data["checks"], 1):
                    self.assertEqual(row["slide"], page)
                    self.assertIn(args.images, Path(row["image"]).parents)
                    self.assertEqual(Path(row["image"]).read_bytes(), images[page])
