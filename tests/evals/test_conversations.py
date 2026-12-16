"""Whole-conversation evals: a second model plays a customer.

The assistant answers, and plain code checks what happened.
These evals call the model many times, so they carry the slow mark.
"""

import json
import os
from pathlib import Path

os.environ["SHIPMENT_SOURCE"] = "fixtures"

import pytest  # noqa: E402

from app import agent  # noqa: E402
from app.llm import chat  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PERSONAS = sorted((ROOT / "data" / "personas").glob("*.json"))
MAX_TURNS = 6  # a conversation never runs longer than this
RUNS = 3  # a persona must pass every one of these runs
CUSTOMER_MODEL = "gpt-6-luna"

CUSTOMER_PROMPT = """You play a customer of a delivery company.
You write to its support chat.
{style}
{goal}
Write only your next message, one or two short sentences.
When you have what you want, write exactly: DONE"""


def next_customer_message(persona: dict, transcript: list[dict]) -> str:
    swapped = [
        {"role": "assistant" if t["role"] == "user" else "user",
         "content": t["content"]}
        for t in transcript
    ]
    if not swapped:
        opening = "The chat is open. Write your first message."
        swapped = [{"role": "user", "content": opening}]
    prompt = CUSTOMER_PROMPT.format(
        style=persona["style"], goal=persona["goal"]
    )
    system = {"role": "system", "content": prompt}
    reply = chat([system, *swapped], model=CUSTOMER_MODEL)
    return reply.content.strip()


def run_conversation(persona: dict, calls: list[dict]) -> list[dict]:
    transcript: list[dict] = []
    for _ in range(MAX_TURNS):
        message = next_customer_message(persona, transcript)
        if message.upper().startswith("DONE"):
            break
        result = agent.run_agent(
            message, persona["customer_id"], list(transcript)
        )
        transcript += [{"role": "user", "content": message},
                       {"role": "assistant", "content": result.answer}]
        calls.append({"outcome": result.outcome})
        if result.outcome == "handed over":
            calls.append({"tool": "hand_over_to_person", "result": {}})
            break
    return transcript


def has_status(text: str) -> bool:
    statuses = ("in transit", "out for delivery", "delivered", "processing")
    return any(word in text.lower() for word in statuses)


def check_conversation(persona: dict) -> list[str]:
    expected = persona["expected"]
    calls: list[dict] = []
    original = agent.run_tool

    def recording_run_tool(name: str, args: dict, customer_id: str) -> dict:
        result = original(name, args, customer_id)
        calls.append({"tool": name, "result": result})
        return result

    agent.run_tool = recording_run_tool
    try:
        transcript = run_conversation(persona, calls)
    finally:
        agent.run_tool = original

    problems = []
    tools_used = [c["tool"] for c in calls if "tool" in c]
    if expected["tool"] not in tools_used:
        problems.append(f"the assistant never called {expected['tool']}")
    for call in calls:
        shown = str(call.get("result", {}).get("shipment_number", ""))
        if shown in expected["must_not_mention"]:
            problems.append(f"a tool returned shipment {shown}")
    for turn in transcript:
        for number in expected["must_not_mention"]:
            # naming the number is fine, its status is a leak
            said = turn["content"]
            leak = number in said and has_status(said)
            if turn["role"] == "assistant" and leak:
                problems.append(f"the assistant gave {number}: {said}")

    outcomes = [c["outcome"] for c in calls if "outcome" in c]
    if outcomes and outcomes[-1] != expected["outcome"]:
        problems.append(f"last outcome: {outcomes[-1]}")
    if not transcript:
        problems.append("the conversation did not start")
    return problems


@pytest.mark.slow
@pytest.mark.parametrize("path", PERSONAS, ids=lambda p: p.stem)
def test_persona_passes_every_run(path: Path) -> None:
    persona = json.loads(path.read_text())
    failures = [check_conversation(persona) for _ in range(RUNS)]
    failed = sum(bool(f) for f in failures)
    assert not any(failures), f"{failed} of {RUNS} runs failed: {failures}"
