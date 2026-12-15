"""Turn a customer message into a typed intent."""

import sys
from typing import Literal

from pydantic import BaseModel

from app.llm import DEFAULT_MODEL, Parsed, parse
from app.rules import apply_rules

SYSTEM_PROMPT = """You read messages from customers of Cargoway Logistics
and fill in a form.
intent is one of:
- track_shipment: where a shipment is or when it arrives
- refund_request: money back
- policy_question: delivery times, damaged or lost parcels, insurance
- human_help: asks for a person
- other: anything else
shipment_number looks like CW-1234.
If the message has no shipment number, set shipment_number to null.
urgency is low, normal or high.

Message: Where is my shipment CW-2002?
Answer: track_shipment, CW-2002, normal

Message: I would like compensation for the late delivery of CW-1003.
Answer: refund_request, CW-1003, high
"""


class Intent(BaseModel):
    intent: Literal[
        "track_shipment",
        "policy_question",
        "refund_request",
        "human_help",
        "other",
    ]
    shipment_number: str | None
    urgency: Literal["low", "normal", "high"]


def extract(text: str, model: str = DEFAULT_MODEL) -> Parsed:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": text},
    ]
    parsed = parse(model, messages, Intent)
    parsed.value = apply_rules(parsed.value, text)
    return parsed


def extract_intent(text: str, model: str = DEFAULT_MODEL) -> Intent:
    return extract(text, model).value


if __name__ == "__main__":
    print(extract_intent(sys.argv[1]))
