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

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import nankuru


def cli(*args):
    with patch.object(sys, "argv", ["nankuru", *map(str, args)]), \
            contextlib.redirect_stdout(io.StringIO()) as out, \
            contextlib.redirect_stderr(io.StringIO()) as err:
        try:
            code = nankuru.main() or 0
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class Cli(unittest.TestCase):
    def test_help_and_errors(self):
        for args in [(), ("check",)]:
            code, out, _ = cli(*args, "--help")
            self.assertEqual(code, 0)
            for term in ("nankuru", "3 REVIEW", "JSON"):
                self.assertIn(term, out)
        for dpi in (35, 601):
            code, _, err = cli("render", "missing.pptx", "--dpi", dpi, "--out", ".")
            self.assertEqual(code, 2)
            self.assertIn("--dpi", err)
        code, _, err = cli("check", "missing.pptx")
        self.assertEqual(code, 2)
        self.assertIn("missing.pptx", err)
        self.assertNotIn("pptx_convert.sh", err)

    def test_doctor_requires_selected_key_and_jev_pillow(self):
        with patch.dict(os.environ, {"TYPESAFE_API_KEY": "dummy"}, clear=True), \
                patch.object(nankuru.subprocess, "run", return_value=argparse.Namespace(stdout="soffice")), \
                patch.object(nankuru.shutil, "which", return_value=None), \
                patch.object(nankuru, "can_import", side_effect=lambda name: name == "pymupdf"):
            self.assertEqual(cli("doctor")[0], 2)
            self.assertEqual(cli("doctor", "--provider", "typesafe")[0], 2)
            os.environ["NANKURU_PROVIDER"] = "typesafe"
            with patch.object(nankuru, "can_import", return_value=True):
                self.assertEqual(cli("doctor")[0], 0)
                self.assertEqual(cli("doctor", "--provider", "gemini")[0], 2)

    def test_doctor_checks_pdf_page_counter(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "dummy"}, clear=True), \
                patch.object(nankuru.subprocess, "run", return_value=argparse.Namespace(stdout="soffice")), \
                patch.object(nankuru.shutil, "which", side_effect=lambda name: name if name == "pdftoppm" else None), \
                patch.object(nankuru, "can_import", return_value=False):
            code, output, _ = cli("doctor")
            self.assertEqual(code, 2)
            self.assertIn("NG ページ数検証", output)

    def test_work_copy_paths_and_provider(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(nankuru, "check") as check, \
                patch.dict(os.environ, {"NANKURU_PROVIDER": "typesafe"}):
            root = Path(tmp).resolve()
            deck = root / "deck.pptx"
            deck.touch()
            code, copy, _ = cli("work", "start", deck, "--request", "変更")
            self.assertEqual(code, 0)
            for src in [deck, copy.strip(), root / "nankuru-work/original/deck.pptx"]:
                cli("check", src)
                args = check.call_args.args[0]
                self.assertEqual(args.provider, "typesafe")
                self.assertEqual(args.rules, root / nankuru.DEFAULT_RULES)
                self.assertEqual(args.images, root / "nankuru-work/pages")
            cli("check", deck, "custom.md", "--images", "images", "--provider", "gemini")
            args = check.call_args.args[0]
            self.assertEqual((args.rules, args.images, args.provider),
                             (Path("custom.md"), Path("images"), "gemini"))

    def test_pdf_only(self):
        def convert(deck, tmp, fmt, dpi, **kw):
            self.assertEqual(fmt, "pdf")
            Path(tmp, "deck.pdf").write_bytes(b"pdf")

        with tempfile.TemporaryDirectory() as tmp, patch.object(nankuru, "run_converter", convert):
            deck = Path(tmp, "deck.pptx")
            deck.touch()
            args = ("render", deck, "--format", "pdf", "--out", tmp)
            self.assertEqual(cli(*args)[0], 0)
            self.assertEqual(deck.with_suffix(".pdf").read_bytes(), b"pdf")
            self.assertEqual(cli(*args)[0], 2)

    def test_lazy_unique_review_images(self):
        def convert(deck, tmp, *args, **kw):
            Path(tmp, "slide-1.png").write_bytes(b"image")

        with tempfile.TemporaryDirectory() as tmp, patch.object(nankuru, "run_converter", convert), \
                patch.dict(os.environ, {"GEMINI_API_KEY": "dummy"}, clear=True), \
                patch.object(nankuru, "screen") as screen:
            deck = Path(tmp, "deck.pptx")
            deck.touch()
            rules = Path(tmp, nankuru.DEFAULT_RULES)
            cli("init", rules)
            cli("approve", rules)
            ids = nankuru.load_rules(rules)[0]
            screen.return_value = (dict.fromkeys(ids, 1), 0)
            self.assertEqual(cli("check", deck)[0], 0)
            code, _, err = cli("check", deck, "--page", 999)
            self.assertEqual(code, 2)
            self.assertIn("1–1", err)
            self.assertFalse((rules.parent / "pages").exists())
            screen.return_value = (dict.fromkeys(ids, 0), 0)
            paths = set()
            for _ in range(2):
                code, out, _ = cli("check", deck)
                self.assertEqual(code, 3)
                image = Path(json.loads(out)["checks"][0]["image"])
                self.assertEqual(image.read_bytes(), b"image")
                paths.add(image.parent)
            self.assertEqual(len(paths), 2)
