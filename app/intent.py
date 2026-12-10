"""Turn a customer message into a typed intent."""

import sys
from typing import Literal

from pydantic import BaseModel

from app.llm import DEFAULT_MODEL, Parsed, parse
from app.rules import apply_rules

SYSTEM_PROMPT = """You read messages from customers of Cargoway Logistics and fill in a form.

intent is one of:
- track_shipment: the customer wants to know where a shipment is or when it arrives
- refund_request: the customer wants money back, usually for a late delivery
- policy_question: a general question about delivery times, damaged or lost parcels, insurance
- human_help: the customer asks for a person
- other: anything else

shipment_number looks like CW-1234. If the message has no shipment number, set shipment_number to null.
urgency is low, normal or high. Use high when the customer says it is urgent.

Message: Where is my shipment CW-2002?
Answer: track_shipment, CW-2002, normal

Message: I would like compensation for the late delivery of CW-1003.
Answer: refund_request, CW-1003, high
"""


class Intent(BaseModel):
    intent: Literal["track_shipment", "refund_request", "policy_question", "human_help", "other"]
    shipment_number: str | None
    urgency: Literal["low", "normal", "high"]


def extract(text: str, model: str = DEFAULT_MODEL) -> Parsed:
    """The intent with its token counts, cost and latency."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": text}]
    parsed = parse(model, messages, Intent)
    parsed.value = apply_rules(parsed.value, text)
    return parsed


def extract_intent(text: str, model: str = DEFAULT_MODEL) -> Intent:
    return extract(text, model).value


if __name__ == "__main__":
    print(extract_intent(" ".join(sys.argv[1:])).model_dump_json(indent=2))
