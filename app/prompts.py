"""The system prompt. The part that never changes comes first, so the provider can reuse it from its cache."""

from datetime import date
from pathlib import Path

GUIDE = (Path(__file__).resolve().parent.parent / "data" / "assistant_guide.md").read_text()

INSTRUCTIONS = """You are the support assistant of Cargoway Logistics.
Answer in short, simple English. Use the shipment tool for every question about a shipment and never guess.
Use the policy tool for every question about rules, and name the source file of the answer."""


def build_system_prompt() -> str:
    """Fixed text first (instructions and the client guide), then the part that changes every day."""
    return f"{INSTRUCTIONS}\n\n{GUIDE}\n\nToday is {date.today().isoformat()}."


def system_content(note: str) -> list[dict]:
    """The system message in two blocks. The cache breakpoint ends the fixed one, so the note does not break the cache."""
    fixed = {"type": "input_text", "text": build_system_prompt(), "prompt_cache_breakpoint": {"mode": "explicit"}}
    return [fixed, {"type": "input_text", "text": note}]
