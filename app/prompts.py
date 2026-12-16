"""The system prompt. The fixed part comes first, for the provider's cache."""

from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUIDE = (ROOT / "data" / "assistant_guide.md").read_text()

INSTRUCTIONS = """You are the support assistant of Cargoway Logistics.
Answer in short, simple English. Use the shipment tool for every question about
a shipment and never guess.
Use the policy tool for every question about rules, and name the source file of the answer."""


def build_system_prompt() -> str:
    """Fixed text first, then the part that changes every day."""
    today = date.today().isoformat()
    return f"{INSTRUCTIONS}\n\n{GUIDE}\n\nToday is {today}."


def system_content(note: str) -> list[dict]:
    """The note must not break the cache of the fixed part."""
    fixed = {
        "type": "input_text",
        "text": build_system_prompt(),
        "prompt_cache_breakpoint": {"mode": "explicit"},
    }
    return [fixed, {"type": "input_text", "text": note}]
