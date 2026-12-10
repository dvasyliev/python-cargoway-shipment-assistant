"""Score the intent extraction against the labeled conversations.

Usage: uv run --env-file .env python -m scripts.score_intents --model gpt-6.1-terra --split validation [--limit 10] [--write-row]
"""

import argparse
import csv
import fcntl
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.intent import extract
from app.llm import DEFAULT_MODEL, Parsed
from scripts.keyword_rules import predict

ROOT = Path(__file__).resolve().parent.parent

# The models we compare: name -> provider
MODELS = {
    "gpt-6.1-terra": "OpenAI",
    "gpt-6-luna": "OpenAI",
    "claude-haiku-5-5": "Anthropic",
}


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
    correct = urgency_errors = errors = 0
    cost = latency = 0.0
    with ThreadPoolExecutor(max_workers=8) as pool:  # the calls wait for the network, so run them together
        results = list(pool.map(lambda row: call(row, model), rows))
    for row, parsed in zip(rows, results, strict=True):
        if isinstance(parsed, Exception):
            errors += 1
            print(f"  error on {row['id']}: {type(parsed).__name__}")
            continue
        correct += parsed.value.intent == row["intent"]
        urgency_errors += parsed.value.intent == "refund_request" and parsed.value.urgency != "high"  # a refund request is always urgent
        cost += parsed.cost_cents
        latency += parsed.latency_ms
    answered = len(rows) - errors
    return {
        "accuracy": correct / len(rows),
        "errors": errors,
        "urgency_errors": urgency_errors,
        "cost_cents": cost / answered if answered else 0.0,
        "latency_ms": latency / answered if answered else 0.0,
    }


def write_row(model: str, split: str, result: dict) -> None:
    """Append one row to the comparison table. The lock keeps parallel runs from mixing their rows."""
    path = ROOT / "docs" / "model-comparison.md"
    header = (
        "| Model | Split | Accuracy | Cost per conversation (cents) | Average latency (ms) |\n"
        "|---|---|---|---|---|\n"
    )
    row = (
        f"| {model} | {split} | {result['accuracy']:.1%} | {result['cost_cents']:.4f} "
        f"| {result['latency_ms']:.0f} |\n"
    )
    with open(path, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        if not f.read():
            f.write("# Model comparison\n\n" + header)
        f.write(row)
        fcntl.flock(f, fcntl.LOCK_UN)


def baseline(rows: list[dict]) -> float:
    return sum(predict(r["text"])["intent"] == r["intent"] for r in rows) / len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL, choices=list(MODELS))
    parser.add_argument("--split", choices=["dev", "validation", "sealed"], default="validation")
    parser.add_argument("--limit", type=int, default=None, help="score only the first N rows (a quick, cheap run)")
    parser.add_argument("--write-row", action="store_true", help="append the result to docs/model-comparison.md")
    args = parser.parse_args()

    rows = load_rows(args.split)[: args.limit]
    result = score(args.model, rows)
    print(f"split={args.split} rows={len(rows)} model={args.model} ({MODELS[args.model]})")
    print(f"model accuracy:    {result['accuracy']:.1%} ({result['errors']} errors counted as wrong)")
    print(f"urgency errors: {result['urgency_errors']}")
    print(f"keyword baseline:  {baseline(rows):.1%} on the same {len(rows)} rows")
    print(f"cost per conversation: {result['cost_cents']:.4f} cents")
    print(f"average latency:   {result['latency_ms']:.0f} ms")
    if args.write_row:
        write_row(args.model, args.split, result)


if __name__ == "__main__":
    main()
