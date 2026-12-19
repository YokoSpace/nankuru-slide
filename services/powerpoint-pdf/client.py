"""Optional desktop adapter. The remote command is fixed, paths stay local."""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from pptx_crop_pdf import MAX_FILE, read_layout


def receive():
    from convert import convert

    with TemporaryDirectory() as folder:
        deck = Path(folder) / "input.pptx"
        output = deck.with_suffix(".pdf")
        with deck.open("wb") as stream:
            while chunk := sys.stdin.buffer.read(65536):
                if stream.tell() + len(chunk) > MAX_FILE:
                    raise ValueError("PPTX exceeds 256 MiB")
                stream.write(chunk)
        convert(deck, output, 300)
        with output.open("rb") as stream:
            shutil.copyfileobj(stream, sys.stdout.buffer)


def run(deck, output, backend):
    if deck.suffix.lower() != ".pptx" or output.suffix.lower() != ".pdf":
        raise ValueError("入力は.pptx、出力は.pdfを指定してください。")
    if output.exists():
        raise FileExistsError(f"出力先が存在します。 {output}")
    if backend == "windows":
        from convert import convert
        convert(deck, output, 300)
        return
    host = os.environ.get("NANKURU_WINDOWS_SSH_HOST", "")
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.@-]*", host):
        raise ValueError("NANKURU_WINDOWS_SSH_HOST にSSHの接続先を設定してください。")
    read_layout(deck)
    with TemporaryDirectory(dir=output.parent) as folder:
        staged = Path(folder) / "received.pdf"
        with deck.open("rb") as source, staged.open("w+b") as result:
            subprocess.run(["ssh", "-T", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
                            "-oConnectTimeout=10", host, "nankuru-powerpoint-pdf"],
                           stdin=source, stdout=result, check=True, timeout=360)
            length = result.tell()
            result.seek(0)
            if not 8 <= length <= MAX_FILE or result.read(5) != b"%PDF-":
                raise ValueError("変換ホストの応答がPDFではありません。")
            result.seek(max(0, length - 1024))
            if not result.read().rstrip().endswith(b"%%EOF"):
                raise ValueError("変換ホストのPDFが途中で切れています。")
        os.link(staged, output)


def main():
    parser = argparse.ArgumentParser()
    try:
        if sys.argv[1:] == ["--receive"]:
            receive()
            return
        parser.add_argument("deck", type=Path)
        parser.add_argument("output", type=Path)
        parser.add_argument("--backend", required=True, choices=["windows", "windows-ssh"])
        args = parser.parse_args()
        run(args.deck, args.output, args.backend)
        print(args.output)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
