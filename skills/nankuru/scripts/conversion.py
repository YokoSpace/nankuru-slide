"""Supervise a local Office job and verify its full PDF before page selection."""

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


# 一部のShigure構成では変換時間に加え、VMの起動・停止を待つ。
REST_JOB_TIMEOUT = 610

def slide_count(deck):
    # The presentation order includes hidden slides and excludes orphan slide files.
    with ZipFile(deck) as archive:
        info = archive.getinfo("ppt/presentation.xml")
        if info.file_size > 16 * 1024 * 1024:
            raise ValueError("presentation.xml が大きすぎます")
        root = ElementTree.fromstring(archive.read(info))
    count = len(root.findall("./{*}sldIdLst/{*}sldId"))
    if not count:
        raise ValueError("PPTX にスライドがありません")
    return count


def pdf_count(pdf):
    try:
        import pymupdf
    except ImportError:
        if not shutil.which("pdfinfo"):
            raise ValueError("ページ数の確認に PyMuPDF または Poppler の pdfinfo が必要です")
        result = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True,
                                env={**os.environ, "LC_ALL": "C"}, check=True)
        match = re.search(r"^Pages:\s+([0-9]+)$", result.stdout, re.MULTILINE)
        if not match:
            raise ValueError("PDF のページ数を取得できません")
        return int(match[1])
    with pymupdf.open(pdf) as document:
        return document.page_count


def verify(deck, pdf):
    expected = slide_count(deck)
    actual = pdf_count(pdf)
    if actual != expected:
        raise ValueError(f"ページ数が一致しません（PPTX は非表示を含め {expected} 枚、PDF は {actual} ページ）")


def verify_pngs(deck, directory):
    expected = slide_count(deck)
    pages = []
    for path in Path(directory).glob("slide-*.png"):
        match = re.fullmatch(r"slide-([0-9]+)\.png", path.name)
        if not match or not path.stat().st_size:
            raise ValueError(f"変換後の画像が不正です: {path.name}")
        pages.append(int(match[1]))
    if sorted(pages) != list(range(1, expected + 1)):
        raise ValueError(f"変換後の画像が元のスライド 1〜{expected} と一致しません")


def default_backend():
    if "NANKURU_REST_URL" in os.environ or "NANKURU_REST_TOKEN_FILE" in os.environ:
        return "rest"
    return "local"


def run(script, *args, timeout=None):
    if 2 <= len(args) < 5:
        args = (*args, *("both", "150")[len(args)-2:], default_backend())
    if timeout is None:
        backend = args[4] if len(args) > 4 else "local"
        timeout = {"rest": REST_JOB_TIMEOUT + 120, "windows": 420, "windows-ssh": 480}.get(backend, 300)
    root = Path.home() / "Library/Group Containers/UBF8T346G9.Office/tmp_pptx_convert"
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root, prefix="job.") as work:
        proc = subprocess.Popen(["bash", script, "--worker", work, *args],
                                start_new_session=True)
        try:
            return proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ValueError(f"変換がタイムアウトしました（{timeout} 秒）") from None
        finally:
            if proc.returncode is None:
                # Signal only this job, including children left behind by the shell.
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        pass
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()


if __name__ == "__main__":
    try:
        if sys.argv[1] == "verify":
            verify(*sys.argv[2:])
        elif sys.argv[1] == "png":
            verify_pngs(*sys.argv[2:])
        else:
            signal.signal(signal.SIGTERM, signal.default_int_handler)
            sys.exit(run(*sys.argv[2:]))
    except KeyboardInterrupt:
        sys.exit(130)
    except (BadZipFile, ElementTree.ParseError, KeyError, OSError, RuntimeError,
            ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Error: 変換エラー: {exc}")
