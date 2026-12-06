import argparse
import base64
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import review


class Checks(unittest.TestCase):
    rules = {"r1": {"rule": "A", "severity": "error"},
             "r2": {"rule": "B", "severity": "warning"}}

    def test_approval_binds_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.md"
            path.write_text(review.DRAFT)
            with self.assertRaises(ValueError):
                review.load_rules(path, approve=True)
            path.write_text("## 必須\n- A\n## 推奨\n- B\n")
            with self.assertRaises(ValueError):
                review.load_rules(path)
            review.load_rules(path, approve=True)
            self.assertEqual(review.load_rules(path)[0], self.rules)
            path.write_text("## 推奨\n- A\n- B\n")
            with self.assertRaises(ValueError):
                review.load_rules(path)

    def test_pass_boundary_never_calls_detail(self):
        response = {"answers": {k: {"noul": 0.8} for k in self.rules}}
        with patch.object(review, "post", side_effect=[response]) as api:
            rows = review.review_slide(10, "img", self.rules, "key", "flash")
        self.assertEqual(review.outcome(rows), "PASS")
        self.assertEqual(api.call_count, 1)
        self.assertEqual({r["slide"] for r in rows}, {10})

    def test_escalation_only_sends_suspects(self):
        detail = '{"r2":{"verdict":"fail","location":"top","evidence":"overlap","fix":"move"}}'
        with patch.object(review, "post", side_effect=[
            {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.79}}},
            {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": detail}]}}]},
        ]) as api:
            rows = review.review_slide(1, "img", self.rules, "key", "flash")
        prompt = api.call_args.args[1]["contents"][0]["parts"][0]["text"]
        self.assertNotIn('"r1"', prompt)
        self.assertIn('"r2"', prompt)
        self.assertEqual(rows[1]["location"], "top")
        self.assertEqual(review.outcome(rows), "PASS")
        self.assertEqual(review.outcome([dict(rows[1], severity="error")]), "FAIL")
        self.assertEqual(review.outcome([dict(rows[1], verdict="uncertain")]), "REVIEW")

    def test_bad_model_output_is_not_a_pass(self):
        for answers in ({}, {"r1": {"noul": float("nan")}, "r2": {"noul": 0.9}}):
            with patch.object(review, "post", return_value={"answers": answers}), self.assertRaises(ValueError):
                review.screen("img", self.rules, "key")
        with patch.object(review, "post", return_value={"candidates": [
            {"finishReason": "STOP", "content": {"parts": [{"text": "{}"}]}}
        ]}), self.assertRaises(ValueError):
            review.diagnose("img", self.rules, "key", "flash")


class Transport(unittest.TestCase):
    rules = {"r1": {"rule": "A", "severity": "error"},
             "r2": {"rule": "B", "severity": "warning"}}

    @classmethod
    def setUpClass(cls):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (32, 32), (200, 30, 30)).save(buf, format="PNG")
        cls.png = buf.getvalue()
        cls.png_b64 = base64.b64encode(cls.png).decode("ascii")

    @staticmethod
    def fake_convert(cmd, **kw):
        Path(cmd[3], "slide-1.png").write_bytes(Transport.png)

    @staticmethod
    def approved_rules(tmp):
        path = Path(tmp) / "pptx-rules.md"
        path.write_text("## 必須\n- A\n## 推奨\n- B\n", encoding="utf-8")
        review.load_rules(path, approve=True)
        return path

    def test_routes_endpoints_headers_and_reference(self):
        from PIL import Image
        for provider, (model, _env, url) in review.ROUTES.items():
            with self.subTest(provider=provider), patch.object(
                    review, "post",
                    return_value={"answers": {k: {"noul": 0.9} for k in self.rules}}) as api:
                review.screen(self.png_b64, self.rules, "KEY", provider)
            called_url, payload, headers = api.call_args.args
            self.assertEqual(called_url, url)
            self.assertEqual(payload["model"], model)
            self.assertEqual(set(payload["questions"]), set(self.rules))
            if provider == "gemini":
                self.assertEqual(headers, {"x-goog-api-key": "KEY"})
                self.assertEqual(payload["input"][0]["data"], self.png_b64)
            else:
                self.assertEqual(headers["Authorization"], "Bearer KEY")
                self.assertEqual(headers["TypeSafe-Danger-Zone-Images"], "true")
                ref = payload["state"]["slide"]
                self.assertIn(ref, payload["assets"])
                asset = payload["assets"][ref]
                self.assertEqual((asset["type"], asset["format"]), ("image", "png"))
                img = Image.open(io.BytesIO(base64.b64decode(asset["data_base64"])))
                self.assertEqual(img.format, "PNG")

    def test_jev_image_bounds_pad_no_crop(self):
        from PIL import Image
        big = io.BytesIO()
        Image.new("RGB", (3000, 2000), (255, 0, 0)).save(big, format="PNG")
        out = Image.open(io.BytesIO(base64.b64decode(review.jev_image(big.getvalue()))))
        self.assertEqual(out.format, "PNG")
        self.assertEqual(out.size, (1568, 1045))  # 縮小のみ・縦横比維持・クロップ無し
        small = io.BytesIO()
        Image.new("RGB", (100, 50), (255, 0, 0)).save(small, format="PNG")
        padded = Image.open(io.BytesIO(base64.b64decode(review.jev_image(small.getvalue()))))
        self.assertEqual(padded.size, (280, 280))
        self.assertEqual(padded.getpixel((0, 0)), (255, 255, 255))
        self.assertEqual(padded.getpixel((140, 140)), (255, 0, 0))

    def test_redirect_handler_refuses(self):
        self.assertIsNone(review._NoRedirect().redirect_request(
            None, None, 302, "Found", {}, "https://evil.example"))

    def test_http_error_sanitized_no_fallback(self):
        err = HTTPError(review.ROUTES["typesafe"][2], 401, "Unauthorized", {}, None)
        with patch.object(review, "urlopen", side_effect=err) as net, \
                self.assertRaises(ValueError) as ctx:
            review.screen(self.png_b64, self.rules, "SECRETKEY", "typesafe")
        msg = str(ctx.exception)
        self.assertIn("api.typesafe.ai", msg)
        self.assertIn("401", msg)
        self.assertIn("キー", msg)
        self.assertNotIn("SECRETKEY", msg)
        self.assertNotIn("Unauthorized", msg)
        self.assertEqual(net.call_count, 1)
        self.assertEqual(net.call_args.args[0].full_url, review.ROUTES["typesafe"][2])

    def test_opencode_400_mentions_image_header(self):
        err = HTTPError(review.ROUTES["opencode-free"][2], 400, "Bad Request", {}, None)
        with patch.object(review, "urlopen", side_effect=err), \
                self.assertRaises(ValueError) as ctx:
            review.post(review.ROUTES["opencode-free"][2], {}, {})
        msg = str(ctx.exception)
        self.assertIn("opencode.ai", msg)
        self.assertIn("TypeSafe-Danger-Zone-Images", msg)

    def test_mixed_detail_uses_google_key_and_original_image(self):
        detail = '{"r2":{"verdict":"fail","location":"top","evidence":"overlap","fix":"move"}}'
        with patch.object(review, "post", side_effect=[
            {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.5}}},
            {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": detail}]}}]},
        ]) as api:
            rows = review.review_slide(1, self.png_b64, self.rules, "JEVKEY", "flash",
                                       provider="typesafe", detail="gemini",
                                       detail_key="GOOGKEY")
        screen_call, detail_call = api.call_args_list
        self.assertEqual(screen_call.args[0], review.ROUTES["typesafe"][2])
        self.assertEqual(screen_call.args[2]["Authorization"], "Bearer JEVKEY")
        self.assertEqual(detail_call.args[0],
                         f"{review.GEMINI_BASE}models/flash:generateContent")
        self.assertEqual(detail_call.args[2], {"x-goog-api-key": "GOOGKEY"})
        sent = detail_call.args[1]["contents"][0]["parts"][1]["inlineData"]["data"]
        self.assertEqual(sent, self.png_b64)  # Jev加工ではなく元画像を送る
        self.assertEqual(rows[1]["verdict"], "fail")
        self.assertEqual(review.outcome(rows), "PASS")

    def test_jev_key_never_reaches_detail(self):
        with patch.object(review, "post",
                          return_value={"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.5}}}), \
                self.assertRaises(ValueError):
            review.review_slide(1, self.png_b64, self.rules, "JEVKEY", "flash",
                                provider="typesafe", detail="gemini")

    def test_manual_suspects_review_without_google(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules_path = self.approved_rules(tmp)
            args = argparse.Namespace(deck=Path("deck.pptx"), rules=rules_path, page=None,
                                      model="flash", provider="typesafe", detail="manual")
            answers = {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.5}}}
            for env in ({"TYPESAFE_API_KEY": "jev"},
                        {"TYPESAFE_API_KEY": "jev", "GEMINI_API_KEY": "goog"}):
                with self.subTest(env=sorted(env)), \
                        patch.dict(os.environ, env, clear=True), \
                        patch.object(review.subprocess, "run",
                                     side_effect=self.fake_convert), \
                        patch.object(review, "post", side_effect=[answers]) as api, \
                        contextlib.redirect_stdout(io.StringIO()) as out:
                    code = review.check(args)
                self.assertEqual(code, 3)
                report = json.loads(out.getvalue())
                self.assertEqual(report["status"], "REVIEW")
                self.assertEqual(report["decision_provider"], "typesafe")
                self.assertEqual(report["decision_model"], "jev-1.14.0")
                self.assertEqual(report["detail_provider"], "manual")
                self.assertIsNone(report["detail_model"])
                self.assertEqual(api.call_count, 1)
                self.assertEqual(api.call_args.args[0], review.ROUTES["typesafe"][2])
                self.assertEqual(api.call_args.args[2]["Authorization"], "Bearer jev")
                suspect = next(r for r in report["checks"] if r["id"] == "r2")
                self.assertEqual((suspect["stage"], suspect["verdict"]), ("manual", "uncertain"))
                self.assertNotIn("evidence", suspect)
                self.assertNotIn("fix", suspect)
                clean = next(r for r in report["checks"] if r["id"] == "r1")
                self.assertEqual((clean["stage"], clean["verdict"]), ("decision", "pass"))

    def test_missing_route_key_preflight_no_conversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules_path = self.approved_rules(tmp)
            for env, provider, detail, missing in (
                    ({"GEMINI_API_KEY": "g"}, "typesafe", "manual", "TYPESAFE_API_KEY"),
                    ({"TYPESAFE_API_KEY": "t"}, "typesafe", "gemini", "GEMINI_API_KEY"),
                    ({"TYPESAFE_API_KEY": "t"}, "gemini", "manual", "GEMINI_API_KEY")):
                args = argparse.Namespace(deck=Path("deck.pptx"), rules=rules_path,
                                          page=None, model="flash",
                                          provider=provider, detail=detail)
                with self.subTest(provider=provider, detail=detail), \
                        patch.dict(os.environ, env, clear=True), \
                        patch.object(review.subprocess, "run") as conv, \
                        patch.object(review, "post") as api, \
                        contextlib.redirect_stdout(io.StringIO()), \
                        self.assertRaises(ValueError) as ctx:
                    review.check(args)
                self.assertIn(missing, str(ctx.exception))
                conv.assert_not_called()
                api.assert_not_called()

    def test_gemini_end_to_end_pass_report_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules_path = self.approved_rules(tmp)
            args = argparse.Namespace(deck=Path("deck.pptx"), rules=rules_path, page=None,
                                      model="flash", provider="gemini", detail=None)
            answers = {"answers": {k: {"noul": 0.99} for k in self.rules}}
            with patch.dict(os.environ, {"GEMINI_API_KEY": "g"}, clear=True), \
                    patch.object(review.subprocess, "run", side_effect=self.fake_convert), \
                    patch.object(review, "post", side_effect=[answers]) as api, \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                code = review.check(args)
            self.assertEqual(code, 0)
            report = json.loads(out.getvalue())
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["decision_provider"], "gemini")
            self.assertEqual(report["decision_model"], review.DECISION)
            self.assertEqual(report["detail_provider"], "gemini")
            self.assertEqual(report["detail_model"], "flash")
            self.assertEqual(api.call_count, 1)
            self.assertEqual(api.call_args.args[0], review.GEMINI_BASE + "decisions")
            self.assertEqual(api.call_args.args[2], {"x-goog-api-key": "g"})
