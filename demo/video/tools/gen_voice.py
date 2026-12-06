#!/usr/bin/env python3
"""Generate nankuru intro narration clips into ../public/voice/n{N}.wav.

Primary: Gemini TTS (gemini-3.8-flash-tts) via the interactions REST API.
Fallback: macOS `say -v Kyoko` when TTS is unavailable or no key is set.
Key is read from GEMINI_API_KEY env only; never printed or persisted.
"""

import base64
import io
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
import wave
from pathlib import Path

MODEL = "gemini-3.8-flash-tts"
VOICE = "Kore"
STYLE = "calm and measured explainer"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"

LINES = {
    1: "AIが作ったスライド、見た目のチェックはどうしていますか。",
    2: "AIエージェントに全ページを見せると、問題のないページにも、毎回講評を書かせることになります。",
    3: "Gemini Decisionは、ルールを満たすかどうかを、確率だけで答えます。文章を書かないので、出力トークンはゼロです。",
    4: "nankuruは、まず全ページをDecisionでふるいにかけ、疑わしいルールだけを、いつものAIエージェントに見てもらいます。",
    5: "8枚の資料では、Checkのような不要な英語、ページ番号の抜け、会場名の入力忘れを見つけました。QRコードやAPIは、専門用語として残します。",
    6: "AIエージェントに全部見せた場合と同じ3件を見つけて、費用は56パーセント減りました。",
    7: "ルールはあなたが決める。見るのは、安いAIに。nankuru。",
}


def pcm_to_wav(pcm, rate=24000, width=2, channels=1):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def tts(text, key):
    payload = {
        "model": MODEL,
        "input": [{"type": "user_input", "content": [
            {"type": "text", "text": text,
             "annotations": [{"type": "speech_metadata", "style": STYLE}]}]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": VOICE}]},
    }
    req = urllib.request.Request(
        URL, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            result = json.load(res)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code}") from None
    for step in result.get("steps", []):
        for part in step.get("content", []):
            if part.get("type") == "audio" and part.get("data"):
                data = base64.b64decode(part["data"])
                return data if data[:4] == b"RIFF" else pcm_to_wav(data)
    raise RuntimeError("音声データがありません")


def fallback_say(text, out):
    aiff = out.with_suffix(".aiff")
    subprocess.run(["say", "-v", "Kyoko", "-o", str(aiff)], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16", str(aiff), str(out)],
                   check=True)
    aiff.unlink()


def wav_seconds(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def main():
    out_dir = Path(__file__).resolve().parents[1] / "public" / "voice"
    out_dir.mkdir(parents=True, exist_ok=True)
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        print("GEMINI_API_KEY 未設定 → say -v Kyoko を使用", file=sys.stderr)
    for n, text in LINES.items():
        out = out_dir / f"n{n}.wav"
        engine = "say"
        if key:
            try:
                out.write_bytes(tts(text, key))
                engine = f"tts:{VOICE}"
            except Exception as exc:
                print(f"n{n}: TTS失敗 ({exc}) → say にフォールバック", file=sys.stderr)
        if engine == "say":
            fallback_say(text, out)
        print(f"{out.name} {wav_seconds(out):.1f}s [{engine}]")


if __name__ == "__main__":
    main()
