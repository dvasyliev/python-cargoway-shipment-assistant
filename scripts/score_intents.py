"""Score the intent extraction against the labeled conversations.

Usage: uv run --env-file .env python -m scripts.score_intents --model gpt-6.1-terra --split validation
"""

import argparse
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.intent import extract
from app.llm import DEFAULT_MODEL, Parsed
from scripts.keyword_rules import predict

ROOT = Path(__file__).resolve().parent.parent


def load_rows(split: str) -> list[dict]:
    with open(ROOT / "data" / "conversations.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == split]
    unlabeled = [r["id"] for r in rows if not r["intent"]]
    if unlabeled:
        sys.exit(f"These rows have no intent label, fix the CSV first: {', '.join(unlabeled)}")
    return rows


def call(row: dict, model: str) -> Parsed | Exception:
    try:
        return extract(row["text"], model)
    except Exception as error:  # a failed call is a wrong answer, not a skipped row
        return error


def score(model: str, rows: list[dict]) -> dict:
    correct = errors = 0
    cost = latency = 0.0
    with ThreadPoolExecutor(max_workers=8) as pool:  # the calls wait for the network, so run them together
        results = list(pool.map(lambda row: call(row, model), rows))
    for row, parsed in zip(rows, results, strict=True):
        if isinstance(parsed, Exception):
            errors += 1
            print(f"  error on {row['id']}: {type(parsed).__name__}")
            continue
        correct += parsed.value.intent == row["intent"]
        cost += parsed.cost_cents
        latency += parsed.latency_ms
    answered = len(rows) - errors
    return {
        "accuracy": correct / len(rows),
        "errors": errors,
        "cost_cents": cost / answered if answered else 0.0,
        "latency_ms": latency / answered if answered else 0.0,
    }


def baseline(rows: list[dict]) -> float:
    return sum(predict(r["text"])["intent"] == r["intent"] for r in rows) / len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--split", choices=["dev", "validation", "sealed"], default="validation")
    parser.add_argument("--limit", type=int, default=None, help="score only the first N rows (a quick, cheap run)")
    args = parser.parse_args()

    rows = load_rows(args.split)[: args.limit]
    result = score(args.model, rows)
    print(f"split={args.split} rows={len(rows)} model={args.model}")
    print(f"model accuracy:    {result['accuracy']:.1%} ({result['errors']} errors counted as wrong)")
    print(f"keyword baseline:  {baseline(rows):.1%} on the same {len(rows)} rows")
    print(f"cost per conversation: {result['cost_cents']:.4f} cents")
    print(f"average latency:   {result['latency_ms']:.0f} ms")


if __name__ == "__main__":
    main()
