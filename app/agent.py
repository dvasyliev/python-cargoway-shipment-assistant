"""The agent loop: the model calls tools until it has an answer."""

import argparse
import csv
import json
import logging
import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from langfuse import get_client, observe

from app.intent import extract_intent
from app.llm import DEFAULT_MODEL, chat, stream_text
from app.mask import mask
from app.models import Customer
from app.tools import handoff, refund, shipment

log = logging.getLogger(__name__)

CONVERSATIONS = Path(__file__).resolve().parents[1] / "data" / "conversations.csv"

MAX_STEPS = 5

SYSTEM_PROMPT = """You are the support assistant of Cargoway Logistics.
Answer in short, simple English. Use the shipment tool for every question about a shipment and never guess.
The first reading of the message says: intent {intent}, urgency {urgency}."""

TOOLS = [shipment.TOOL_SCHEMA, handoff.TOOL_SCHEMA, refund.TOOL_SCHEMA]


@dataclass
class AgentResult:
    answer: str
    steps: int
    cost_cents: float
    outcome: str = "answered"
    draft: dict | None = None


def draft_of(result: dict) -> dict | None:
    """The refund draft the customer must confirm, when a tool call made one."""
    if "draft_id" not in result:
        return None
    return {"id": result["draft_id"], "shipment_number": result["shipment_number"], "amount_cents": result["amount_cents"]}


def hand_over(customer_id: str, question: str, reason: str) -> AgentResult:
    """A person takes over. The customer always gets an answer, even when the model is down."""
    result = handoff.hand_over(customer_id, question, reason)
    return AgentResult(result["message"], 0, 0.0, outcome="handed over")


def run_tool(name: str, arguments: dict, customer_id: str) -> dict:
    """The server adds the customer number. The model never chooses whose data it reads."""
    if name == "get_shipment_status":
        return shipment.get_shipment_status(arguments.get("shipment_number", ""), customer_id)
    if name == "create_refund_draft":
        return refund.create_refund_draft(arguments.get("shipment_number", ""), customer_id)
    return {"error": f"unknown tool {name}"}


def masked(text: str, customer: Customer) -> str:
    return mask(text, customer.name, customer.email, customer.phone)


def start_messages(
    text: str, history: list[dict] | None, customer_id: str, model: str, verbose: bool = False
) -> list[dict]:
    """The messages the model gets. Personal details are masked first, so no model call ever sees them."""
    customer = shipment.get_customer(customer_id)
    safe_text = masked(text, customer)
    intent = extract_intent(safe_text, model)
    if verbose:
        print(f"intent: {intent.intent} urgency: {intent.urgency}")
    system = SYSTEM_PROMPT.format(intent=intent.intent, urgency=intent.urgency)
    safe_history = [{**turn, "content": masked(turn["content"], customer)} for turn in history or []]
    return [{"role": "system", "content": system}, *safe_history, {"role": "user", "content": safe_text}]


@observe(name="stream_agent", capture_input=False, capture_output=False)  # the raw text is not masked
def stream_agent(text: str, customer_id: str, history: list[dict] | None = None, model: str = DEFAULT_MODEL,
                 ) -> Iterator[dict]:
    """The same loop as run_agent, but the final answer arrives piece by piece as `text` events.

    The last event is `done` with the steps, the cost and the outcome.
    """
    cost = 0.0
    try:
        messages = start_messages(text, history, customer_id, model)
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
                if call.name == "hand_over_to_person":
                    handed = hand_over(customer_id, text, call.arguments.get("reason", "customer asked for a person"))
                    yield {"type": "text", "text": handed.answer}
                    yield {"type": "done", "steps": step, "cost_cents": cost, "outcome": handed.outcome}
                    return
                result = run_tool(call.name, call.arguments, customer_id)
                if draft := draft_of(result):
                    yield {"type": "draft", **draft}
                messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
    except Exception as error:  # a model error or a timeout must not leave the customer without an answer
        log.warning("model call failed for %s: %s", customer_id, error)  # no stack trace: it fills the screen
        handed = hand_over(customer_id, text, "the assistant could not answer")
        yield {"type": "text", "text": handed.answer}
        yield {"type": "done", "steps": 0, "cost_cents": cost, "outcome": handed.outcome}
        return
    yield {"type": "text", "text": "Sorry, I could not finish this request."}
    yield {"type": "done", "steps": MAX_STEPS, "cost_cents": cost, "outcome": "failed"}


@observe(name="run_agent", capture_input=False, capture_output=False)  # the raw text is not masked
def run_agent(text: str, customer_id: str, history: list[dict] | None = None, model: str = DEFAULT_MODEL,
              verbose: bool = False) -> AgentResult:
    cost = 0.0
    draft = None
    try:
        messages = start_messages(text, history, customer_id, model, verbose)
        for step in range(1, MAX_STEPS + 1):
            reply = chat(messages, TOOLS, model)
            cost += reply.cost_cents
            messages.append(reply.message)
            if not reply.tool_calls:
                return AgentResult(reply.content, step, cost, draft=draft)
            for call in reply.tool_calls:
                if call.name == "hand_over_to_person":
                    return hand_over(customer_id, text, call.arguments.get("reason", "customer asked for a person"))
                result = run_tool(call.name, call.arguments, customer_id)
                draft = draft_of(result) or draft
                if verbose:
                    print(f"step {step}: {call.name}({json.dumps(call.arguments)}) -> {json.dumps(result)}")
                messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
    except Exception as error:  # a model error or a timeout must not leave the customer without an answer
        log.warning("model call failed for %s: %s", customer_id, error)  # no stack trace: it fills the screen
        return hand_over(customer_id, text, "the assistant could not answer")
    return AgentResult("Sorry, I could not finish this request.", MAX_STEPS, cost, outcome="failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("text", nargs="?", help="the customer message")
    parser.add_argument("--customer", default="C-1001")
    parser.add_argument("--row", help="run a row of data/conversations.csv, for example m002")
    parser.add_argument("--show-prompt", action="store_true", help="print the text the model gets, after masking")
    args = parser.parse_args()
    text, customer = args.text, args.customer
    if args.row:
        with CONVERSATIONS.open(newline="") as handle:
            row = next(r for r in csv.DictReader(handle) if r["id"] == args.row)
        text, customer = row["text"], row["customer_id"]
        print(f"row {args.row}: {text}")
    if not text:
        parser.error("give a message or --row")
    if args.show_prompt:
        print(f"model gets: {masked(text, shipment.get_customer(customer))}")
        raise SystemExit  # only show the prompt: no model call, no cost
    result = run_agent(text, customer, verbose=True)
    print(f"answer: {result.answer}")
    print(f"outcome: {result.outcome}")
    if os.environ.get("LANGFUSE_TRACING_ENABLED", "true").lower() == "true":
        get_client().flush()  # a short console run ends before the traces are sent, so send them now
