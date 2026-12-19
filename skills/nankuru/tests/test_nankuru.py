import argparse
import base64
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import nankuru


def _png_bytes():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), (200, 30, 30)).save(buf, format="PNG")
    return buf.getvalue()


PNG_BYTES = _png_bytes()


class Checks(unittest.TestCase):
    rules = {"r1": {"rule": "A", "severity": "error"},
             "r2": {"rule": "B", "severity": "warning"}}

    def test_approval_binds_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.md"
            path.write_text("# nankuru チェックルール\n\n## 必須\n\n## 推奨\n")
            with self.assertRaises(ValueError):
                nankuru.load_rules(path, approve=True)
            path.write_text("## 必須\n- A\n## 推奨\n- B\n")
            with self.assertRaises(ValueError):
                nankuru.load_rules(path)
            nankuru.load_rules(path, approve=True)
            self.assertEqual(nankuru.load_rules(path)[0], self.rules)
            path.write_text("## 推奨\n- A\n- B\n")
            with self.assertRaises(ValueError):
                nankuru.load_rules(path)

    def test_default_decision_model(self):
        response = {"answers": {k: {"noul": 1.0} for k in self.rules}}
        with patch.object(nankuru, "post", return_value=response) as api:
            nankuru.screen("img", self.rules, "key")
        self.assertEqual(api.call_args.args[1]["model"], "gemini-decision-2")

    def test_pass_boundary_never_calls_detail(self):
        response = {"answers": {k: {"noul": 0.8} for k in self.rules}}
        with patch.object(nankuru, "post", side_effect=[response]) as api:
            rows, _u = nankuru.review_slide(10, "img", self.rules, "key", "flash")
        self.assertEqual(nankuru.outcome(rows), "PASS")
        self.assertEqual(api.call_count, 1)
        self.assertEqual({r["slide"] for r in rows}, {10})

    def test_escalation_only_sends_suspects(self):
        detail = '{"r2":{"verdict":"fail","location":"top","evidence":"overlap","fix":"move"}}'
        with patch.object(nankuru, "post", side_effect=[
            {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.79}}},
            {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": detail}]}}]},
        ]) as api:
            rows, _u = nankuru.review_slide(1, "img", self.rules, "key", "flash",
                                            detail="gemini")
        prompt = api.call_args.args[1]["contents"][0]["parts"][0]["text"]
        self.assertNotIn('"r1"', prompt)
        self.assertIn('"r2"', prompt)
        self.assertEqual(rows[1]["location"], "top")
        self.assertEqual(nankuru.outcome(rows), "PASS")
        self.assertEqual(nankuru.outcome([dict(rows[1], severity="error")]), "FAIL")
        self.assertEqual(nankuru.outcome([dict(rows[1], verdict="uncertain")]), "REVIEW")

    def test_bad_model_output_is_not_a_pass(self):
        for answers in ({}, {"r1": {"noul": float("nan")}, "r2": {"noul": 0.9}}):
            with patch.object(nankuru, "post", return_value={"answers": answers}), self.assertRaises(ValueError):
                nankuru.screen("img", self.rules, "key")
        with patch.object(nankuru, "post", return_value={"candidates": [
            {"finishReason": "STOP", "content": {"parts": [{"text": "{}"}]}}
        ]}), self.assertRaises(ValueError):
            nankuru.diagnose("img", self.rules, "key", "flash")


class RuleCommands(unittest.TestCase):
    def run_rule(self, func, **kwargs):
        args = argparse.Namespace(**kwargs)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            func(args)
        return out.getvalue()

    def test_init_draft_has_five_required_defaults(self):
        rules = nankuru.parse_rules(nankuru.DRAFT.encode("utf-8"))
        self.assertEqual(len(rules), 5)
        self.assertTrue(all(item["severity"] == "error" for item in rules.values()))
        self.assertIn("誤字・脱字・変換ミス", rules["r1"]["rule"])

    def test_add_creates_defaults_approved_and_appends_to_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.md"
            out = self.run_rule(nankuru.rule_add, severity="推奨",
                                text="ページ番号が見える。", rules=path)
            rules, _digest = nankuru.load_rules(path)
            self.assertEqual(len(rules), 6)
            self.assertEqual(rules["r6"], {"rule": "ページ番号が見える。", "severity": "warning"})
            self.assertIn("r6 [推奨] ページ番号が見える。", out)
            self.assertTrue(out.rstrip().endswith("承認済み"))
            text = path.read_text(encoding="utf-8")
            self.assertLess(text.index("## 必須"), text.index("## 推奨"))
            self.assertGreater(text.index("- ページ番号が見える。"), text.index("## 推奨"))

    def test_remove_missing_rules_creates_neither_rules_nor_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "new" / "rules.md"
            with self.assertRaises(ValueError):
                self.run_rule(nankuru.rule_remove, rule_id="r1", rules=path)
            self.assertFalse(path.parent.exists())

    def test_remove_renumbers_and_stays_approved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.md"
            self.run_rule(nankuru.rule_add, severity="必須", text="追加", rules=path)
            before = nankuru.load_rules(path)[0]["r3"]["rule"]
            self.run_rule(nankuru.rule_remove, rule_id="r2", rules=path)
            rules, _digest = nankuru.load_rules(path)
            self.assertEqual(len(rules), 5)
            self.assertEqual(rules["r2"]["rule"], before)
            self.assertNotIn("r6", rules)

    def test_hand_edited_unapproved_file_is_not_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.md"
            edited = nankuru.DRAFT.replace("## 推奨\n", "## 推奨\n- 手で足した\n")
            path.write_text(edited, encoding="utf-8")
            original = path.read_bytes()
            with self.assertRaises(ValueError) as ctx:
                self.run_rule(nankuru.rule_add, severity="必須", text="追加", rules=path)
            self.assertIn("手で編集", str(ctx.exception))
            self.assertEqual(path.read_bytes(), original)

    def test_remove_unknown_or_last_rule_and_newline_text_are_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.md"
            path.write_text("## 必須\n- A\n", encoding="utf-8")
            nankuru.load_rules(path, approve=True)
            with self.assertRaises(ValueError):
                self.run_rule(nankuru.rule_remove, rule_id="r9", rules=path)
            with self.assertRaises(ValueError):
                self.run_rule(nankuru.rule_remove, rule_id="r1", rules=path)
            with self.assertRaises(ValueError):
                self.run_rule(nankuru.rule_add, severity="必須", text="悪い\nルール", rules=path)
            self.assertEqual(path.read_text(encoding="utf-8"), "## 必須\n- A\n")

    def test_list_marks_fresh_init_unapproved(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.md"
            path.write_text(nankuru.DRAFT, encoding="utf-8")
            out = self.run_rule(nankuru.rule_list, rules=path)
            lines = out.strip().splitlines()
            self.assertEqual(lines[0].split()[0], "r1")
            self.assertIn("[必須]", lines[0])
            self.assertEqual(lines[-1], "未承認")

class Transport(unittest.TestCase):
    rules = {"r1": {"rule": "A", "severity": "error"},
             "r2": {"rule": "B", "severity": "warning"}}

    @classmethod
    def setUpClass(cls):
        cls.png = PNG_BYTES
        cls.png_b64 = base64.b64encode(cls.png).decode("ascii")

    @staticmethod
    def fake_convert(cmd, **kw):
        Path(cmd[3], "slide-1.png").write_bytes(Transport.png)

    @staticmethod
    def approved_rules(tmp):
        path = Path(tmp) / "rules.md"
        path.write_text("## 必須\n- A\n## 推奨\n- B\n", encoding="utf-8")
        nankuru.load_rules(path, approve=True)
        return path

    def test_routes_endpoints_headers_and_reference(self):
        from PIL import Image
        for provider, (model, _env, url) in nankuru.ROUTES.items():
            with self.subTest(provider=provider), patch.object(
                    nankuru, "post",
                    return_value={"answers": {k: {"noul": 0.9} for k in self.rules}}) as api:
                nankuru.screen(self.png_b64, self.rules, "KEY", provider)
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
        out = Image.open(io.BytesIO(base64.b64decode(nankuru.jev_image(big.getvalue()))))
        self.assertEqual(out.format, "PNG")
        self.assertEqual(out.size, (1568, 1045))  # 縮小のみ・縦横比維持・クロップ無し
        small = io.BytesIO()
        Image.new("RGB", (100, 50), (255, 0, 0)).save(small, format="PNG")
        padded = Image.open(io.BytesIO(base64.b64decode(nankuru.jev_image(small.getvalue()))))
        self.assertEqual(padded.size, (280, 280))
        self.assertEqual(padded.getpixel((0, 0)), (255, 255, 255))
        self.assertEqual(padded.getpixel((140, 140)), (255, 0, 0))

    def test_redirect_handler_refuses(self):
        self.assertIsNone(nankuru._NoRedirect().redirect_request(
            None, None, 302, "Found", {}, "https://evil.example"))

    def test_http_error_sanitized_no_fallback(self):
        err = HTTPError(nankuru.ROUTES["typesafe"][2], 401, "Unauthorized", {}, None)
        with patch.object(nankuru, "urlopen", side_effect=err) as net, \
                self.assertRaises(ValueError) as ctx:
            nankuru.screen(self.png_b64, self.rules, "SECRETKEY", "typesafe")
        msg = str(ctx.exception)
        self.assertIn("api.typesafe.ai", msg)
        self.assertIn("401", msg)
        self.assertIn("キー", msg)
        self.assertNotIn("SECRETKEY", msg)
        self.assertNotIn("Unauthorized", msg)
        self.assertEqual(net.call_count, 1)
        self.assertEqual(net.call_args.args[0].full_url, nankuru.ROUTES["typesafe"][2])

    def test_opencode_400_mentions_image_header(self):
        err = HTTPError(nankuru.ROUTES["opencode-free"][2], 400, "Bad Request", {}, None)
        with patch.object(nankuru, "urlopen", side_effect=err), \
                self.assertRaises(ValueError) as ctx:
            nankuru.post(nankuru.ROUTES["opencode-free"][2], {}, {})
        msg = str(ctx.exception)
        self.assertIn("opencode.ai", msg)
        self.assertIn("TypeSafe-Danger-Zone-Images", msg)

    def test_mixed_detail_uses_google_key_and_original_image(self):
        detail = '{"r2":{"verdict":"fail","location":"top","evidence":"overlap","fix":"move"}}'
        with patch.object(nankuru, "post", side_effect=[
            {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.5}}},
            {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": detail}]}}]},
        ]) as api:
            rows, _u = nankuru.review_slide(1, self.png_b64, self.rules, "JEVKEY", "flash",
                                       provider="typesafe", detail="gemini",
                                       detail_key="GOOGKEY")
        screen_call, detail_call = api.call_args_list
        self.assertEqual(screen_call.args[0], nankuru.ROUTES["typesafe"][2])
        self.assertEqual(screen_call.args[2]["Authorization"], "Bearer JEVKEY")
        self.assertEqual(detail_call.args[0],
                         f"{nankuru.GEMINI_BASE}models/flash:generateContent")
        self.assertEqual(detail_call.args[2], {"x-goog-api-key": "GOOGKEY"})
        sent = detail_call.args[1]["contents"][0]["parts"][1]["inlineData"]["data"]
        self.assertEqual(sent, self.png_b64)  # Jev加工ではなく元画像を送る
        self.assertEqual(rows[1]["verdict"], "fail")
        self.assertEqual(nankuru.outcome(rows), "PASS")

    def test_jev_key_never_reaches_detail(self):
        with patch.object(nankuru, "post",
                          return_value={"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.5}}}), \
                self.assertRaises(ValueError):
            nankuru.review_slide(1, self.png_b64, self.rules, "JEVKEY", "flash",
                                provider="typesafe", detail="gemini")

    def test_agent_suspects_review_without_google(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules_path = self.approved_rules(tmp)
            answers = {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.5}}}
            for i, env in enumerate(({"TYPESAFE_API_KEY": "jev"},
                                     {"TYPESAFE_API_KEY": "jev", "GEMINI_API_KEY": "goog"})):
                args = argparse.Namespace(deck=Path("deck.pptx"), rules=rules_path, page=None,
                                          model=None, provider="typesafe", detail=None,
                                          images=Path(tmp) / f"pages{i}")
                with self.subTest(env=sorted(env)), \
                        patch.dict(os.environ, env, clear=True), \
                        patch.object(nankuru.subprocess, "run",
                                     side_effect=self.fake_convert), \
                        patch.object(nankuru, "post", side_effect=[answers]) as api, \
                        contextlib.redirect_stdout(io.StringIO()) as out:
                    code = nankuru.check(args)
                self.assertEqual(code, 3)
                report = json.loads(out.getvalue())
                self.assertEqual(report["status"], "REVIEW")
                self.assertEqual(report["decision_provider"], "typesafe")
                self.assertEqual(report["decision_model"], "jev-1.14.0")
                self.assertEqual(report["detail_provider"], "agent")
                self.assertIsNone(report["detail_model"])
                self.assertEqual(api.call_count, 1)
                self.assertEqual(api.call_args.args[0], nankuru.ROUTES["typesafe"][2])
                self.assertEqual(api.call_args.args[2]["Authorization"], "Bearer jev")
                suspect = next(r for r in report["checks"] if r["id"] == "r2")
                self.assertEqual((suspect["stage"], suspect["verdict"]), ("agent", "uncertain"))
                saved = Path(suspect["image"])
                self.assertTrue(saved.is_file())
                self.assertEqual(saved.read_bytes(), self.png)
                self.assertNotIn("evidence", suspect)
                self.assertNotIn("fix", suspect)
                clean = next(r for r in report["checks"] if r["id"] == "r1")
                self.assertEqual((clean["stage"], clean["verdict"]), ("decision", "pass"))
                self.assertNotIn("image", clean)
                self.assertEqual(report["usage"]["detail_calls"], 0)

    def test_missing_route_key_preflight_no_conversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules_path = self.approved_rules(tmp)
            for env, provider, detail, missing in (
                    ({"GEMINI_API_KEY": "g"}, "typesafe", "agent", "TYPESAFE_API_KEY"),
                    ({"TYPESAFE_API_KEY": "t"}, "typesafe", "gemini", "GEMINI_API_KEY"),
                    ({"TYPESAFE_API_KEY": "t"}, "gemini", "agent", "GEMINI_API_KEY")):
                args = argparse.Namespace(deck=Path("deck.pptx"), rules=rules_path,
                                          page=None, model=None,
                                          provider=provider, detail=detail,
                                          images=Path(tmp) / "pages")
                with self.subTest(provider=provider, detail=detail), \
                        patch.dict(os.environ, env, clear=True), \
                        patch.object(nankuru.subprocess, "run") as conv, \
                        patch.object(nankuru, "post") as api, \
                        contextlib.redirect_stdout(io.StringIO()), \
                        self.assertRaises(ValueError) as ctx:
                    nankuru.check(args)
                self.assertIn(missing, str(ctx.exception))
                conv.assert_not_called()
                api.assert_not_called()

    def test_gemini_end_to_end_pass_report_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules_path = self.approved_rules(tmp)
            args = argparse.Namespace(deck=Path("deck.pptx"), rules=rules_path, page=None,
                                      model=None, provider="gemini", detail=None,
                                      images=Path(tmp) / "pages")
            answers = {"answers": {k: {"noul": 0.99} for k in self.rules}}
            with patch.dict(os.environ, {"GEMINI_API_KEY": "g"}, clear=True), \
                    patch.object(nankuru.subprocess, "run", side_effect=self.fake_convert), \
                    patch.object(nankuru, "post", side_effect=[answers]) as api, \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                code = nankuru.check(args)
            self.assertEqual(code, 0)
            report = json.loads(out.getvalue())
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["decision_provider"], "gemini")
            self.assertEqual(report["decision_model"], nankuru.DECISION)
            self.assertEqual(report["detail_provider"], "agent")
            self.assertIsNone(report["detail_model"])
            self.assertEqual(api.call_count, 1)
            self.assertEqual(api.call_args.args[0], nankuru.GEMINI_BASE + "decisions")
            self.assertEqual(api.call_args.args[2], {"x-goog-api-key": "g"})

    def test_agent_saves_png_only_for_suspect_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules_path = self.approved_rules(tmp)
            images = Path(tmp) / "pages"
            args = argparse.Namespace(deck=Path("deck.pptx"), rules=rules_path, page=None,
                                      model=None, provider="gemini", detail=None,
                                      images=images)

            def fake_convert2(cmd, **kw):
                for n in (1, 2):
                    Path(cmd[3], f"slide-{n}.png").write_bytes(self.png)

            responses = [
                {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.99}}},
                {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.5}}},
            ]
            with patch.dict(os.environ, {"GEMINI_API_KEY": "g"}, clear=True), \
                    patch.object(nankuru.subprocess, "run", side_effect=fake_convert2), \
                    patch.object(nankuru, "post", side_effect=responses) as api, \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                code = nankuru.check(args)
            self.assertEqual(code, 3)
            report = json.loads(out.getvalue())
            self.assertEqual(api.call_count, 2)  # スクリーニングのみ・詳細モデルは呼ばない
            self.assertTrue(all(c.args[0] == nankuru.GEMINI_BASE + "decisions"
                                for c in api.call_args_list))
            saved = sorted(images.glob("*/slide-*.png"))
            self.assertEqual([p.name for p in saved], ["slide-2.png"])
            suspect = next(r for r in report["checks"] if r["verdict"] == "uncertain")
            self.assertEqual(suspect["slide"], 2)
            self.assertEqual(Path(suspect["image"]), saved[0])


class Usage(unittest.TestCase):
    rules = {"r1": {"rule": "A", "severity": "error"},
             "r2": {"rule": "B", "severity": "warning"}}

    @staticmethod
    def fake_convert(cmd, **kw):
        Path(cmd[3], "slide-1.png").write_bytes(Transport.png)

    @staticmethod
    def approved_rules(tmp):
        path = Path(tmp) / "rules.md"
        path.write_text("## 必須\n- A\n## 推奨\n- B\n", encoding="utf-8")
        nankuru.load_rules(path, approve=True)
        return path

    def run_check(self, tmp, provider, responses, detail="agent"):
        args = argparse.Namespace(deck=Path("deck.pptx"), rules=self.approved_rules(tmp),
                                  page=None, model=None, provider=provider, detail=detail,
                                  images=Path(tmp) / "pages")
        env = {"GEMINI_API_KEY": "g", "TYPESAFE_API_KEY": "t", "OPENCODE_API_KEY": "o"}
        with patch.dict(os.environ, env, clear=True), \
                patch.object(nankuru.subprocess, "run", side_effect=self.fake_convert), \
                patch.object(nankuru, "post", side_effect=responses), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            nankuru.check(args)
        return json.loads(out.getvalue())["usage"]

    def test_gemini_usage_summed_incl_thoughts(self):
        detail = '{"r2":{"verdict":"pass","location":"","evidence":"ok","fix":""}}'
        with tempfile.TemporaryDirectory() as tmp:
            usage = self.run_check(tmp, "gemini", [
                {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.5}},
                 "usage": {"total_input_tokens": 120}},
                {"candidates": [{"finishReason": "STOP",
                                 "content": {"parts": [{"text": detail}]}}],
                 "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 20,
                                   "thoughtsTokenCount": 5}},
            ], detail="gemini")
        self.assertEqual(usage, {"decision_calls": 1, "decision_input_tokens": 120,
                                 "detail_calls": 1, "detail_input_tokens": 50,
                                 "detail_output_tokens": 25})

    def test_jev_usage_is_null_and_missing_usage_is_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            usage = self.run_check(tmp, "typesafe", [
                {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.99}}}])
        self.assertEqual(usage["decision_calls"], 1)
        self.assertIsNone(usage["decision_input_tokens"])
        self.assertEqual(usage["detail_calls"], 0)
        with tempfile.TemporaryDirectory() as tmp:
            usage = self.run_check(tmp, "gemini", [
                {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.99}}}])
        self.assertIsNone(usage["decision_input_tokens"])


class OpenCode(unittest.TestCase):
    rules = {"r1": {"rule": "A", "severity": "error"},
             "r2": {"rule": "B", "severity": "warning"}}
    detail = {"r2": {"verdict": "fail", "location": "右下", "evidence": "欠落", "fix": "追加"}}

    @staticmethod
    def approved_rules(tmp):
        path = Path(tmp) / "rules.md"
        path.write_text("## 必須\n- A\n## 推奨\n- B\n", encoding="utf-8")
        nankuru.load_rules(path, approve=True)
        return path

    def run_check(self, tmp, opencode_out, detail="opencode", model=None):
        args = argparse.Namespace(deck=Path("deck.pptx"), rules=self.approved_rules(tmp),
                                  page=None, model=model, provider="gemini", detail=detail,
                                  images=Path(tmp) / "pages")
        seen = {}

        def runner(cmd, **kw):
            if cmd[0] == "bash":
                Path(cmd[3], "slide-1.png").write_bytes(PNG_BYTES)
                return subprocess.CompletedProcess(cmd, 0, "", "")
            seen["env"] = kw["env"]
            seen["cmd"] = cmd
            seen["cwd"] = kw.get("cwd")
            seen["files"] = sorted(os.listdir(kw["cwd"])) if kw.get("cwd") else None
            return opencode_out

        with patch.dict(os.environ, {"GEMINI_API_KEY": "g"}, clear=True), \
                patch.object(nankuru.shutil, "which", return_value="/fake/opencode"), \
                patch.object(nankuru.subprocess, "run", side_effect=runner), \
                patch.object(nankuru, "post", side_effect=[
                    {"answers": {"r1": {"noul": 0.99}, "r2": {"noul": 0.5}}}]) as api, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            code = nankuru.check(args)
        return code, json.loads(out.getvalue()), seen, api

    def test_parses_events_sums_usage_and_args(self):
        body = json.dumps(self.detail, ensure_ascii=False)
        events = "\n".join([
            json.dumps({"type": "step_start", "part": {}}),
            "ノイズ行",
            json.dumps({"type": "text", "part": {"text": "```json\n" + body[:10]}}),
            json.dumps({"type": "text", "part": {"text": body[10:] + "\n```"}}),
            json.dumps({"type": "step_finish", "part": {"tokens": {
                "input": 100, "output": 40, "reasoning": 5, "cache": {"read": 20}}}}),
            json.dumps({"type": "step_finish", "part": {"tokens": {
                "input": 50, "output": 10}}}),
        ]) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            code, report, seen, api = self.run_check(
                tmp, subprocess.CompletedProcess([], 0, events, ""))
        self.assertEqual(code, 0)  # r2 は推奨ルールなので違反でも FAIL にならない
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["detail_provider"], "opencode")
        self.assertEqual(report["detail_model"], nankuru.OPENCODE_MODEL)
        usage = report["usage"]
        self.assertEqual((usage["detail_calls"], usage["detail_input_tokens"],
                          usage["detail_output_tokens"]), (1, 170, 55))
        suspect = next(r for r in report["checks"] if r["id"] == "r2")
        self.assertEqual((suspect["stage"], suspect["verdict"]), ("detail", "fail"))
        self.assertEqual(suspect["evidence"], "欠落")
        cmd = seen["cmd"]
        self.assertEqual(cmd[:3], ["/fake/opencode", "run", "--archived"])
        self.assertIn("--standalone", cmd)
        self.assertEqual(cmd[cmd.index("--agent") + 1], "slide")
        env = seen["env"]
        self.assertEqual(set(env), {"HOME", "PATH", "OPENCODE_CONFIG_CONTENT"})
        self.assertEqual(env["HOME"], seen["cwd"])
        config = json.loads(env["OPENCODE_CONFIG_CONTENT"])
        self.assertEqual(config["permission"], {"*": "deny"})
        self.assertEqual(config["agent"]["slide"]["permission"], {"*": "deny"})
        self.assertEqual(cmd[cmd.index("-m") + 1], nankuru.OPENCODE_MODEL)
        self.assertEqual(Path(cmd[cmd.index("-f") + 1]).name, "page.png")
        self.assertTrue(Path(cmd[cmd.index("-f") + 1]).is_absolute())
        self.assertEqual(cmd[cmd.index("--format") + 1], "json")
        suspects = {"r2": self.rules["r2"]}
        self.assertEqual(cmd[-1], nankuru.detail_prompt(suspects))
        self.assertEqual(seen["files"], ["page.png"])  # cwd はそのページだけの一時フォルダ
        self.assertEqual(api.call_count, 1)  # Decision スクリーニングのみ

    def test_missing_binary_preflight_no_conversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = argparse.Namespace(deck=Path("deck.pptx"), rules=self.approved_rules(tmp),
                                      page=None, model=None, provider="gemini",
                                      detail="opencode", images=Path(tmp) / "pages")
            real_which = nankuru.shutil.which
            with patch.dict(os.environ, {"GEMINI_API_KEY": "g"}, clear=True), \
                    patch.object(nankuru.shutil, "which",
                                 side_effect=lambda n: None if n == "opencode" else real_which(n)), \
                    patch.object(nankuru.subprocess, "run") as conv, \
                    patch.object(nankuru, "post") as api, \
                    contextlib.redirect_stdout(io.StringIO()), \
                    self.assertRaises(ValueError) as ctx:
                nankuru.check(args)
            self.assertIn("OpenCode", str(ctx.exception))
            conv.assert_not_called()
            api.assert_not_called()

    def test_bad_output_and_failure_are_errors(self):
        for result in (subprocess.CompletedProcess([], 1, "", "boom"),
                       subprocess.CompletedProcess([], 0, "no events here\n", ""),
                       subprocess.CompletedProcess([], 0, json.dumps(
                           {"type": "text", "part": {"text": "not json"}}) + "\n", "")):
            with tempfile.TemporaryDirectory() as tmp, \
                    self.subTest(rc=result.returncode, out=result.stdout[:12]), \
                    self.assertRaises(ValueError):
                self.run_check(tmp, result)


class PagesAndRender(unittest.TestCase):
    def test_parse_pages(self):
        self.assertEqual(nankuru.parse_pages("2,5-7"), [2, 5, 6, 7])
        self.assertEqual(nankuru.parse_pages("3,1,3"), [1, 3])
        self.assertEqual(nankuru.parse_pages("1-3"), [1, 2, 3])
        for bad in ("0", "3-1", "abc", "2-", "", "1,,2", "-2", "2-3-4"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                nankuru.parse_pages(bad)

    def test_spec_label(self):
        self.assertEqual(nankuru.spec_label([2, 5, 6, 7]), "2,5-7")
        self.assertEqual(nankuru.spec_label([1]), "1")

    @staticmethod
    def fake_convert(cmd, **kw):
        for n in (1, 2, 3):
            Path(cmd[3], f"slide-{n}.png").write_bytes(b"PNG")
        Path(cmd[3], "deck.pdf").write_bytes(b"%PDF-1.4")

    def run_render(self, out_dir, pages, fmt="png"):
        args = argparse.Namespace(deck=Path("deck.pptx"), out=out_dir, pages=pages,
                                  format=fmt, dpi=150)
        with patch.object(nankuru.subprocess, "run", side_effect=self.fake_convert), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            nankuru.render(args)
        return out.getvalue()

    def test_render_png_subset(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_render(Path(tmp) / "out", "2")
            self.assertEqual(out.strip(), str(Path(tmp) / "out" / "slide-2.png"))
            self.assertEqual([p.name for p in (Path(tmp) / "out").iterdir()], ["slide-2.png"])

    def test_render_refuses_out_of_range_and_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self.run_render(Path(tmp) / "o1", "9")
            out_dir = Path(tmp) / "o2"
            out_dir.mkdir()
            (out_dir / "slide-2.png").write_bytes(b"old")
            with self.assertRaises(ValueError):
                self.run_render(out_dir, "2")
            self.assertEqual((out_dir / "slide-2.png").read_bytes(), b"old")


class Work(unittest.TestCase):
    import datetime as _dt

    def make_deck(self, root):
        deck = root / "deck.pptx"
        deck.write_bytes(b"PK-original")
        return deck

    def start(self, deck, stamp, request="直して"):
        args = argparse.Namespace(deck=deck, request=request, request_file=None)
        with patch.object(nankuru, "datetime") as md, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            md.now.return_value = self._dt.datetime(*stamp)
            nankuru.work_start(args)
        return Path(out.getvalue().strip())

    def finish(self, wdir, note="done"):
        args = argparse.Namespace(workdir=wdir, note=note)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            nankuru.work_finish(args)
        return Path(out.getvalue().strip())

    def test_invalid_start_creates_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            other = root / "notes.txt"
            other.write_bytes(b"notes")
            for deck in (root / "missing.pptx", other, root):
                with self.subTest(deck=deck), self.assertRaises(ValueError):
                    self.start(deck, (2025, 1, 1, 9, 0, 0))
            with self.assertRaises(ValueError):
                nankuru.work_start(argparse.Namespace(
                    deck=self.make_deck(root), request=None, request_file=root / "missing.md"))
            self.assertFalse((root / "nankuru-work").exists())
            self.assertFalse((root / "img").exists())

    def test_empty_original_and_multiple_decks_and_revisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = root / "nankuru-work/original"
            original.mkdir(parents=True)
            deck = self.make_deck(root)
            other = root / "other.PPTX"
            other.write_bytes(b"other")
            self.start(deck, (2025, 1, 1, 9, 0, 0))
            self.start(other, (2025, 1, 2, 9, 0, 0))
            self.assertEqual((original / other.name).read_bytes(), b"other")
            deck.write_bytes(b"second")
            copy = self.start(deck, (2025, 1, 3, 9, 0, 0))
            copy.write_bytes(b"third")
            saved = copy.parent / "base.pptx.bak"
            self.assertEqual(saved.read_bytes(), b"second")
            saved.unlink()
            with self.assertRaises(ValueError):
                self.finish(copy.parent)
            self.assertEqual(deck.read_bytes(), b"second")
            saved.write_bytes(b"second")
            self.finish(copy.parent)
            self.assertEqual(deck.read_bytes(), b"third")
            self.assertEqual((original / deck.name).read_bytes(), b"PK-original")

    def test_finish_rejects_invalid_paths_and_missing_records(self):
        for case in ("rename", "move", "legacy", "backup", "changed backup", "missing deck",
                     "linked deck", "linked copy", "linked backup", "linked log", "linked workdir"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                deck = self.make_deck(root)
                copy = self.start(deck, (2025, 1, 1, 9, 0, 0))
                copy.write_bytes(b"edited")
                wdir = copy.parent
                backup = wdir.parent / "original" / deck.name
                if case == "rename":
                    copy.rename(wdir / "other.pptx")
                elif case == "move":
                    wdir = wdir.rename(wdir.parent / "20250102-090000")
                elif case == "legacy":
                    (wdir / "source.json").unlink()
                elif case == "backup":
                    backup.unlink()
                elif case == "changed backup":
                    backup.write_bytes(b"changed")
                elif case == "missing deck":
                    deck.unlink()
                elif case == "linked log":
                    (root / "変更履歴.md").symlink_to(root / "log.md")
                else:
                    path = {"linked deck": deck, "linked copy": copy, "linked backup": backup,
                            "linked workdir": wdir}[case]
                    path.symlink_to(path.rename(path.with_name("saved")))
                with self.assertRaises(ValueError) as error:
                    self.finish(wdir)
                if case == "legacy":
                    self.assertIn("work start", str(error.exception))
                if case == "missing deck":
                    self.assertFalse(deck.exists())
                else:
                    self.assertEqual(deck.read_bytes(), b"PK-original")
                self.assertFalse((root / "other.pptx").exists())
                self.assertFalse((root / "変更履歴.md").exists())
                self.assertFalse((wdir / "finished.sha256").exists())

    def test_replace_failure_leaves_original_intact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deck = self.make_deck(root)
            copy = self.start(deck, (2025, 1, 1, 9, 0, 0))
            copy.write_bytes(b"revision")
            with patch.object(os, "replace", side_effect=OSError), self.assertRaises(OSError):
                self.finish(copy.parent)
            self.assertEqual(deck.read_bytes(), b"PK-original")
            self.assertFalse((copy.parent / "finished.sha256").exists())

    def test_start_creates_original_and_second_leaves_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deck = self.make_deck(root)
            copy1 = self.start(deck, (2025, 1, 1, 9, 0, 0))
            self.assertEqual(copy1.read_bytes(), b"PK-original")
            wdir = copy1.parent
            self.assertTrue((root / "img").is_dir())
            self.assertEqual((root / "nankuru-work/original/deck.pptx").read_bytes(), b"PK-original")
            self.assertIn("# 修正依頼 2025-01-01 09:00", (wdir / "request.md").read_text())
            import hashlib as h
            self.assertEqual((wdir / "base.sha256").read_text().strip(),
                             h.sha256(b"PK-original").hexdigest())
            # 2回目: original は温存される
            (root / "nankuru-work/original/marker").write_text("keep")
            deck.write_bytes(b"PK-second")
            copy2 = self.start(deck, (2025, 1, 2, 9, 0, 0))
            self.assertTrue((root / "nankuru-work/original/marker").exists())
            self.assertNotEqual(copy1, copy2)
            self.assertEqual(copy2.read_bytes(), b"PK-second")

    def test_finish_cycle_and_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deck = self.make_deck(root)
            wdir = self.start(deck, (2025, 1, 1, 9, 0, 0)).parent
            (wdir / "deck.pptx").write_bytes(b"PK-fixed")
            # 開始後にルートが変更されていたら拒否
            deck.write_bytes(b"PK-tampered")
            with self.assertRaises(ValueError) as ctx:
                self.finish(wdir)
            self.assertIn("ルートの資料が変更", str(ctx.exception))
            self.assertFalse((wdir / "finished.sha256").exists())
            # ルートを元に戻せば完了できる
            deck.write_bytes(b"PK-original")
            result = self.finish(wdir)
            self.assertEqual(result, (root / "deck.pptx").resolve())
            self.assertEqual(deck.read_bytes(), b"PK-fixed")
            log = (root / "変更履歴.md").read_text()
            self.assertIn("# 変更履歴", log)
            self.assertIn("- done", log)
            self.assertIn(f"作業フォルダ: nankuru-work/{wdir.name}", log)
            self.assertTrue((wdir / "finished.sha256").exists())
            with self.assertRaises(ValueError):
                self.finish(wdir)  # 二度目は拒否


class Progress(unittest.TestCase):
    def run_progress(self, workdir, step, note=None):
        args = argparse.Namespace(step=step, note=note, workdir=workdir)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            nankuru.progress(args)
        return Path(out.getvalue().strip())

    def test_unknown_step_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self.run_progress(Path(tmp), "bogus")

    def test_state_html_and_escaping(self):
        with tempfile.TemporaryDirectory() as tmp:
            wdir = Path(tmp) / "work"
            self.run_progress(wdir, "outline", "案を練る")
            out = self.run_progress(wdir, "review", "<script>alert(1)</script>")
            state = json.loads((wdir / "progress.json").read_text())
            self.assertEqual(state["current"], "review")
            self.assertEqual(len(state["log"]), 2)
            self.assertEqual(state["log"][1]["step"], "review")
            page = out.read_text()
            self.assertEqual(out.name, "Proceeding.html")
            self.assertNotIn("<script>alert", page)
            self.assertIn("&lt;script&gt;", page)
            self.assertEqual(page.count('class="step done"'), 4)
            self.assertEqual(page.count('class="step active"'), 1)
            self.assertIn("いまここ", page)
            out = self.run_progress(wdir, "done")
            page = out.read_text()
            self.assertEqual(page.count('class="step done"'), 7)
            self.assertNotIn("いまここ", page)


class Doctor(unittest.TestCase):
    def test_never_prints_key_values(self):
        env = {"GEMINI_API_KEY": "FAKE-SECRET-XYZ",
               "TYPESAFE_API_KEY": "JEV-SECRET-XYZ",
               "OPENCODE_API_KEY": "OC-SECRET-XYZ"}
        with patch.dict(os.environ, env), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            nankuru.doctor(argparse.Namespace())
        printed = out.getvalue()
        for secret in env.values():
            self.assertNotIn(secret, printed)
        for name in env:
            self.assertIn(name, printed)
