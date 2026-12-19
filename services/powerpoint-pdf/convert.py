# /// script
# requires-python = ">=3.10"
# dependencies = ["PyMuPDF==1.27.2.3"]
# ///

import argparse
import fcntl
import secrets
import shutil
import time
from pathlib import Path
from uuid import uuid4

from pptx_crop_pdf import MAX_FILE, crop_printed_pdf, read_slide_size


JOBS = Path(__file__).resolve().parent / ".runtime/jobs"


def check_worker():
    try:
        age = time.time() - (JOBS / "ready").stat().st_mtime
    except FileNotFoundError:
        age = float("inf")
    if not 0 <= age <= 30:
        raise ValueError("Windowsワーカーの応答がありません。VMと変換タスクを確認してください。")


def convert(pptx, output, timeout):
    if pptx.suffix.lower() != ".pptx" or output.suffix.lower() != ".pdf":
        raise ValueError("入力は .pptx、出力は .pdf を指定してください。")
    if output.exists():
        raise FileExistsError(f"出力先にファイルが存在します。 {output}")
    if not output.parent.is_dir():
        raise ValueError(f"出力先フォルダが存在しません。 {output.parent}")
    if not JOBS.is_dir():
        raise ValueError("先に start.sh で変換用のWindows VMを起動してください。")

    if not pptx.is_file() or pptx.stat().st_size > MAX_FILE:
        raise ValueError("256 MiB以内のPPTXファイルを指定してください。")
    check_worker()
    try:
        import pymupdf
    except ImportError:
        raise ValueError("変換ホストにPyMuPDFが必要です。") from None

    with (JOBS / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("別の変換を実行中です。完了後に再実行してください。") from None
        # Remove the previous pointer if a host process exited without cleaning up.
        current = JOBS / "current"
        if current.exists():
            previous = current.read_text()
            if len(previous) == 32 and all(ch in "0123456789abcdef" for ch in previous):
                shutil.rmtree(JOBS / previous, ignore_errors=True)
            current.unlink()

        job = JOBS / uuid4().hex
        job.mkdir(mode=0o700)
        try:
            deck = job / "input.pptx"
            shutil.copyfile(pptx, deck)
            read_slide_size(deck)
            # The guest can only see the job ID after the input copy is complete.
            (job / "token").write_text(secrets.token_hex(32))
            pointer = job / "id"
            pointer.write_text(job.name)
            pointer.replace(current)
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if (job / "error.txt").is_file():
                    message = (job / "error.txt").read_text(encoding="utf-8-sig", errors="replace")
                    raise ValueError(message.strip())
                if (job / "printed.pdf").is_file():
                    crop_printed_pdf(deck, job / "printed.pdf", output, pymupdf)
                    return
                current.touch(exist_ok=True)
                check_worker()
                time.sleep(1)
            raise TimeoutError("Windows VMからのPDFを待機中にタイムアウトしました。")
        finally:
            current.unlink(missing_ok=True)
            shutil.rmtree(job)


def main():
    parser = argparse.ArgumentParser(description="LinuxからWindows VMのPowerPointでPPTXをPDFに変換します。")
    parser.add_argument("pptx", type=Path)
    parser.add_argument("output_pdf", type=Path)
    parser.add_argument("--timeout", type=int, default=300, help="印刷PDFを待つ秒数")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout は正の秒数で指定してください。")
    try:
        convert(args.pptx, args.output_pdf, args.timeout)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(args.output_pdf)


if __name__ == "__main__":
    main()
