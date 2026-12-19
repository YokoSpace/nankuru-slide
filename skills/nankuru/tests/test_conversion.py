import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import conversion


class Conversion(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.deck = self.root / "a b.pptx"
        with ZipFile(self.deck, "w") as archive:
            archive.writestr("ppt/presentation.xml", """
                <p:presentation xmlns:p="urn:p"><p:sldIdLst>
                  <p:sldId id="256"/><p:sldId id="258"/>
                </p:sldIdLst></p:presentation>""")
            archive.writestr("ppt/slides/slide2.xml", '<sld show="0"/>')
            archive.writestr("ppt/slides/slide3.xml", "<sld/>")

    def test_full_pdf_required_before_selection(self):
        self.assertEqual(conversion.slide_count(self.deck), 2)
        with patch.object(conversion, "pdf_count", return_value=1):
            with self.assertRaisesRegex(ValueError, "非表示"):
                conversion.verify(self.deck, "output.pdf")

    def test_png_identity(self):
        (self.root / "slide-01.png").write_bytes(b"one")
        with self.assertRaises(ValueError):
            conversion.verify_pngs(self.deck, self.root)
        (self.root / "slide-02.png").write_bytes(b"two")
        conversion.verify_pngs(self.deck, self.root)
        (self.root / "slide-2.png").write_bytes(b"duplicate")
        with self.assertRaises(ValueError):
            conversion.verify_pngs(self.deck, self.root)

    def test_timeout_cleans_job(self):
        script = self.root / "wait.sh"
        script.write_text('trap "wait" TERM\necho "$2" > "$HOME/job"\nsleep 30 &\necho $! > "$HOME/pid"\nwait\n')
        with patch.dict(os.environ, HOME=str(self.root)):
            with self.assertRaisesRegex(ValueError, "タイムアウト"):
                conversion.run(script, timeout=0.5)
        self.assertFalse(Path((self.root / "job").read_text().strip()).exists())
        with self.assertRaises(ProcessLookupError):
            os.kill(int((self.root / "pid").read_text()), 0)

    def test_shell_conversion_failure_cleans_job(self):
        for name, body in [("osascript", "exit 1"), ("soffice", "exit 5")]:
            exe = self.root / name
            exe.write_text("#!/bin/bash\n" + body + "\n")
            exe.chmod(0o755)
        result = subprocess.run(["bash", SCRIPTS / "pptx_convert.sh", self.deck,
                                 self.root / "out", "both", "150", "local"], capture_output=True,
                                env={**os.environ, "HOME": str(self.root),
                                     "PATH": f"{self.root}:{os.environ['PATH']}"})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)
        self.assertFalse(list(self.root.rglob("job.*")))
        self.assertFalse(list((self.root / "out").iterdir()))
