"""Authenticated PowerPoint conversion over a user-configured loopback tunnel."""

import http.client
import json
import os
import re
import stat
import subprocess
import sys
import time
import uuid
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import conversion

LIMIT = 16 * 1024 * 1024
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
INVALID = "REST 変換サービスの応答が不正です"


class Client:
    def __init__(self):
        url = os.getenv("NANKURU_REST_URL", "")
        path = os.getenv("NANKURU_REST_TOKEN_FILE", "")
        match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/?", url)
        if not match or int(match[1]) > 65535 or not os.path.isabs(path):
            raise ValueError("NANKURU_REST_URL (http://127.0.0.1:PORT) と NANKURU_REST_TOKEN_FILE (絶対パス) が必要です")
        self.port = int(match[1])
        try:
            with open(path, "rb", opener=lambda p, flags: os.open(p, flags | os.O_NONBLOCK)) as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
                    raise ValueError("REST トークンは本人のみ読める通常ファイルに保存してください")
                token = stream.read(131)
        except OSError:
            raise ValueError("REST トークンファイルを読み込めません") from None
        if not re.fullmatch(rb"[a-zA-Z0-9_-]{43,128}(?:\r?\n)?", token):
            raise ValueError("REST トークンの形式が不正です")
        self.auth = "Bearer " + token.decode("ascii").rstrip()

    def request(self, method, path, body=None, *, pdf=False):
        # Direct connection. Never resolve a server-provided URL or use a proxy.
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Authorization": self.auth}
        if body is not None:
            headers.update({"Content-Type": PPTX, "Idempotency-Key": uuid.uuid4().hex})
        try:
            conn.request(method, path, body, headers)
            with conn.getresponse() as response:
                expected = {"POST": 202, "GET": 200, "DELETE": 204}[method]
                if response.status != expected:
                    reason = {401: "認証失敗", 503: "受付停止中（保留または準備中）",
                              429: "混雑中", 413: "入力サイズ超過"}.get(response.status, "要求失敗")
                    raise ValueError(f"REST {method} HTTP {response.status}: {reason}")
                if method == "DELETE":
                    return
                mime = "application/pdf" if pdf else "application/json"
                if response.headers.get_content_type() != mime:
                    raise ValueError(INVALID)
                limit = LIMIT if pdf else 65536
                data = response.read(limit + 1)
                if len(data) > limit or response.length:
                    raise ValueError("REST 応答が上限を超えたか途中で切れました")
        except (OSError, http.client.HTTPException):
            raise ValueError("REST 通信失敗。SSH トンネルと変換サービスを確認してください") from None
        finally:
            conn.close()
        if pdf:
            if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
                raise ValueError(INVALID)
            return data
        try:
            result = json.loads(data)
        except (ValueError, RecursionError):
            raise ValueError(INVALID) from None
        if not isinstance(result, dict):
            raise ValueError(INVALID)
        return result

    def ready(self):
        if self.request("GET", "/ready").get("ready") is not True:
            raise ValueError("REST 変換サービスは受付停止中です")

    def convert(self, deck, pdf):
        if deck.suffix.lower() != ".pptx":
            raise ValueError("REST 変換には .pptx が必要です")
        with deck.open("rb") as stream:
            data = stream.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("PPTX が 16 MiB を超えています")
        conversion.slide_count(deck)
        self.ready()
        job = self.request("POST", "/jobs", data)
        identity = job.get("id")
        if not isinstance(identity, str) or not re.fullmatch("[0-9a-f]{32}", identity):
            raise ValueError(INVALID)
        path = "/jobs/" + identity
        deadline = time.monotonic() + conversion.REST_JOB_TIMEOUT
        while True:
            if job.get("id") != identity:
                raise ValueError(INVALID)
            if job.get("hold"):
                raise ValueError("REST ジョブは保留中です。サービスの稼働状況を確認してください")
            state = job.get("state")
            if state == "succeeded":
                break
            if state == "failed":
                code = job.get("error")
                if code not in ("conversion_timeout", "queue_timeout", "result_size_limit", "conversion_failed"):
                    code = "conversion_failed"
                raise ValueError(f"REST 変換失敗 ({code})")
            if state not in ("queued", "running", "settling"):
                raise ValueError(INVALID)
            if time.monotonic() >= deadline:
                raise ValueError("REST ジョブの待機がタイムアウトしました")
            time.sleep(1)
            job = self.request("GET", path)
        result = self.request("GET", path + "/pdf", pdf=True)
        with pdf.open("xb") as stream:
            stream.write(result)
        conversion.verify(deck, pdf)
        try:
            self.request("DELETE", path)
        except ValueError:
            print("Warning: REST ジョブの削除に失敗しました", file=sys.stderr)


if __name__ == "__main__":
    try:
        client = Client()
        if sys.argv[1:] == ["--doctor"]:
            client.ready()
            print("REST PowerPoint (/ready OK)")
        else:
            client.convert(*map(Path, sys.argv[1:]))
    except ValueError as exc:
        sys.exit(f"Error: {exc}")
    except (BadZipFile, ParseError, KeyError, OSError, RuntimeError, subprocess.CalledProcessError):
        sys.exit("Error: REST 変換の入力または PDF を検証できません")
