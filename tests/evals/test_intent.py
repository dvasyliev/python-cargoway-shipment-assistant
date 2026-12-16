"""Evals: run the real model on the labeled validation messages.

They call the model, so they need OPENAI_API_KEY.
The shipment data comes from the fixtures, not the ERP.
EVAL_LIMIT cuts the run short, so EVAL_LIMIT=10 reads ten messages.
"""

import csv
import os
from pathlib import Path

os.environ["SHIPMENT_SOURCE"] = "fixtures"

import pytest  # noqa: E402

from app.agent import run_agent  # noqa: E402
from app.intent import extract_intent  # noqa: E402

THRESHOLD = 0.85  # the accuracy we promised the client
STATUS_SAMPLE = 8  # tracking questions asked end to end

DATA = Path(__file__).resolve().parents[2] / "data" / "conversations.csv"
with DATA.open(newline="") as handle:
    ROWS = [r for r in csv.DictReader(handle) if r["split"] == "validation"]
if os.environ.get("EVAL_LIMIT"):
    ROWS = ROWS[: int(os.environ["EVAL_LIMIT"])]


def test_intent_accuracy_is_above_threshold() -> None:
    correct = sum(
        extract_intent(row["text"]).intent == row["intent"] for row in ROWS
    )
    accuracy = correct / len(ROWS)
    assert accuracy >= THRESHOLD, f"intent accuracy is {accuracy:.1%}"


def tracking_rows() -> list[dict]:
    return [row for row in ROWS if row["expected_status"]][:STATUS_SAMPLE]


@pytest.mark.parametrize("row", tracking_rows(), ids=lambda row: row["id"])
def test_answer_names_the_right_status(row: dict) -> None:
    answer = run_agent(row["text"], row["customer_id"]).answer.lower()
    expected = row["expected_status"]
    words = expected.replace("_", " ").removesuffix("ing")
    assert words in answer or expected in answer, answer
