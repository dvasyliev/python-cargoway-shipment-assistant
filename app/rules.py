"""Business rules that code decides, never the prompt."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.intent import Intent


def apply_rules(intent: "Intent", text: str) -> "Intent":
    """A refund request is always high priority, whatever the model says."""
    if intent.intent == "refund_request" and intent.urgency != "high":
        return intent.model_copy(update={"urgency": "high"})
    return intent
