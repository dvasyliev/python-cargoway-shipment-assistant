"""The client's old keyword rules. They are the baseline every model has to beat."""

import re

SHIPMENT = re.compile(r"\bCW-\d{4}\b", re.IGNORECASE)

RULES = [
    ("refund_request", ("refund", "money back", "compensat", "reimburs")),
    ("human_help", ("human", "agent", "manager", "real person", "call me")),
    ("policy_question", ("policy", "how long", "allowed", "do you deliver", "what happens if", "insurance")),
    ("track_shipment", ("where", "status", "track", "arrive", "delivered", "eta", "when will")),
]


def predict(text: str) -> dict:
    """Return the intent, the shipment number and the urgency the keywords suggest."""
    lowered = text.lower()
    intent = "other"
    for name, words in RULES:
        if any(word in lowered for word in words):
            intent = name
            break
    match = SHIPMENT.search(text)
    urgency = "high" if any(word in lowered for word in ("urgent", "asap", "immediately", "now")) else "normal"
    return {"intent": intent, "shipment_number": match.group(0).upper() if match else None, "urgency": urgency}
