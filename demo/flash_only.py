"""比較用：全ページ・全ルールをGemini Flashだけで判定し、トークン数を記録する。

nankuru の check と同じ変換（150dpi）・同じ詳細判定プロンプトを使う。
使い方: python3 demo/flash_only.py demo/library.pptx demo/rules.md > demo/flash-only.json
"""

import base64
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/nankuru/scripts"))
import nankuru  # noqa: E402


def main(deck, rules_path):
    rules, digest = nankuru.load_rules(Path(rules_path))
    key = os.environ["GEMINI_API_KEY"]
    checks, inputs, outputs = [], [], []
    with tempfile.TemporaryDirectory(prefix="nankuru-") as tmp:
        nankuru.run_converter(Path(deck), tmp, "png", 150)
        pages = sorted(Path(tmp).glob("slide-*.png"), key=lambda p: int(p.stem.split("-")[1]))
        for number, png in enumerate(pages, start=1):
            image = base64.b64encode(png.read_bytes()).decode("ascii")
            detail, usage = nankuru.diagnose(image, rules, key, nankuru.REVIEW_MODEL)
            inputs.append(usage["input"])
            outputs.append(usage["output"])
            checks += [{"slide": number, "id": k, "verdict": v["verdict"],
                        "evidence": v["evidence"]} for k, v in detail.items()]
    print(json.dumps({"model": nankuru.REVIEW_MODEL, "rules_sha256": digest,
                      "pages": len(pages), "calls": len(pages),
                      "input_tokens": sum(inputs), "output_tokens": sum(outputs),
                      "checks": checks}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:3])
