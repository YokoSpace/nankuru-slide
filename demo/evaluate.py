"""Offline evaluation of first-stage routing, independent of detail verdicts."""
import argparse
import json
import math
from pathlib import Path


def evaluate(report, thresholds, price):
    truth = json.loads(Path(__file__).with_name("truth.json").read_text())
    n = report["rendered_pages"]
    if (n not in (8, 11) or report["pages_checked"] != list(range(1, n + 1))
            or report["rules_sha256"] != truth["rules_sha256"]):
        raise ValueError("図書館デモ全ページと指定の3ルールが必要です")
    gold = {(i, k): k in truth["violations_by_page"][str(i)]
            for i in range(1, n + 1) for k in truth["rule_ids"]}
    scores = {(r["slide"], r["id"]): r["pass_probability"] for r in report["checks"]}
    if (scores.keys() != gold.keys() or len(scores) != len(report["checks"])
            or any(type(v) not in (int, float) or not 0 <= v <= 1 for v in scores.values())):
        raise ValueError("ページ・ルール・確率が不正です")
    positive = {k for k in gold if gold[k]}
    results = []
    for edge in thresholds:
        if not 0 <= edge <= 1:
            raise ValueError("閾値は0〜1です")
        flagged = {k for k in scores if scores[k] < edge}
        hits = len(positive & flagged)
        results.append(dict(threshold=edge, tp=hits, fp=len(flagged - positive),
                            fn=len(positive - flagged), missed=sorted(positive - flagged),
                            recall=hits / len(positive), miss_rate=len(positive - flagged) / len(positive),
                            precision=hits / len(flagged) if flagged else None,
                            review_rate=len(flagged) / len(scores),
                            review_page_rate=len({i for i, _ in flagged}) / n))
    usage = report.get("usage_this_run", report["usage"])
    tokens = usage["decision_input_tokens"]
    attempts = report.get("http_attempts_this_run")
    if price is not None and (not math.isfinite(price) or price < 0):
        raise ValueError("単価が不正です")
    cost = tokens * price / 1e6 if tokens is not None and price is not None else None
    retries = None if attempts is None or report["detail_provider"] == "gemini" else attempts - usage["decision_calls"]
    # Failed requests do not expose billing. Model each as one mean successful input.
    estimate = None
    if cost is not None and retries is not None and usage["decision_calls"]:
        estimate = cost * attempts / usage["decision_calls"]
    return dict(model=report["decision_model"], items=len(scores), metrics=results,
                decision_input_this_run=tokens, http_attempts_this_run=attempts,
                decision_retries=retries, usd_per_million=price,
                decision_usd_success=cost, decision_usd_with_retries_estimate=estimate)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--thresholds", nargs="+", type=float, default=[.7, .8, .9])
    parser.add_argument("--usd-per-million", type=float)
    args = parser.parse_args()
    print(json.dumps(evaluate(json.loads(args.report.read_text()), args.thresholds,
                              args.usd_per_million), indent=2))
