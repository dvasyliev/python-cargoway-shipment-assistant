"""The agent loop: the model calls tools until it has an answer."""

import argparse
import csv
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from app.intent import Intent, extract_intent
from app.llm import DEFAULT_MODEL, chat, stream_text
from app.tools import shipment

CONVERSATIONS = Path(__file__).resolve().parents[1] / "data" / "conversations.csv"

MAX_STEPS = 5

SYSTEM_PROMPT = """You are the support assistant of Cargoway Logistics.
Answer in short, simple English. Use the shipment tool for every question about a shipment and never guess.
The first reading of the message says: intent {intent}, urgency {urgency}."""

TOOLS = [shipment.TOOL_SCHEMA]


@dataclass
class AgentResult:
    answer: str
    steps: int
    cost_cents: float
    outcome: str = "answered"


def run_tool(name: str, arguments: dict, customer_id: str) -> dict:
    """The server adds the customer number. The model never chooses whose data it reads."""
    if name == "get_shipment_status":
        return shipment.get_shipment_status(arguments.get("shipment_number", ""), customer_id)
    return {"error": f"unknown tool {name}"}


def start_messages(text: str, history: list[dict] | None, intent: Intent) -> list[dict]:
    """The system prompt carries the intent that was read first."""
    system = SYSTEM_PROMPT.format(intent=intent.intent, urgency=intent.urgency)
    return [{"role": "system", "content": system}, *(history or []), {"role": "user", "content": text}]


def stream_agent(text: str, customer_id: str, history: list[dict] | None = None, model: str = DEFAULT_MODEL,
                 ) -> Iterator[dict]:
    """The same loop as run_agent, but the final answer arrives piece by piece as `text` events.

    The last event is `done` with the steps, the cost and the outcome.
    """
    messages = start_messages(text, history, extract_intent(text, model))
    cost = 0.0
    for step in range(1, MAX_STEPS + 1):
        reply = None
        for kind, value in stream_text(messages, TOOLS, model):
            if kind == "text":
                yield {"type": "text", "text": value}
            else:
                reply = value
        if reply is None:
            break
        cost += reply.cost_cents
        messages.append(reply.message)
        if not reply.tool_calls:
            yield {"type": "done", "steps": step, "cost_cents": cost, "outcome": "answered"}
            return
        for call in reply.tool_calls:
            result = run_tool(call.name, call.arguments, customer_id)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
    yield {"type": "text", "text": "Sorry, I could not finish this request."}
    yield {"type": "done", "steps": MAX_STEPS, "cost_cents": cost, "outcome": "failed"}


def run_agent(text: str, customer_id: str, history: list[dict] | None = None, model: str = DEFAULT_MODEL,
              verbose: bool = False) -> AgentResult:
    intent = extract_intent(text, model)
    if verbose:
        print(f"intent: {intent.intent} urgency: {intent.urgency}")
    messages = start_messages(text, history, intent)
    cost = 0.0
    for step in range(1, MAX_STEPS + 1):
        reply = chat(messages, TOOLS, model)
        cost += reply.cost_cents
        messages.append(reply.message)
        if not reply.tool_calls:
            return AgentResult(reply.content, step, cost)
        for call in reply.tool_calls:
            result = run_tool(call.name, call.arguments, customer_id)
            if verbose:
                print(f"step {step}: {call.name}({json.dumps(call.arguments)}) -> {json.dumps(result)}")
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
    return AgentResult("Sorry, I could not finish this request.", MAX_STEPS, cost, outcome="failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("text", nargs="?", help="the customer message")
    parser.add_argument("--customer", default="C-1001")
    parser.add_argument("--row", help="run a row of data/conversations.csv, for example m002")
    args = parser.parse_args()
    text, customer = args.text, args.customer
    if args.row:
        with CONVERSATIONS.open(newline="") as handle:
            row = next(r for r in csv.DictReader(handle) if r["id"] == args.row)
        text, customer = row["text"], row["customer_id"]
        print(f"row {args.row}: {text}")
    if not text:
        parser.error("give a message or --row")
    result = run_agent(text, customer, verbose=True)
    print(f"answer: {result.answer}")
