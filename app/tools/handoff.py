"""Hand a conversation over to a person: a help desk ticket with a short summary."""

from app import helpdesk

CUSTOMER_MESSAGE = "I have passed your request to our support team. They will answer you soon (ticket {ticket_id})."
SUMMARY_LIMIT = 500

TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "hand_over_to_person",
        "description": "Pass the conversation to a person. Use it when the customer is angry, asks for a person, "
        "or the question is not about a shipment status.",
        "parameters": {
            "type": "object",
            "properties": {"reason": {"type": "string", "description": "One short sentence: why a person is needed"}},
            "required": ["reason"],
        },
    },
}


def summarize(question: str, reason: str) -> str:
    """The ticket text comes from the conversation itself, never from a model: it must work when the model is down."""
    return f"Customer wrote: {question.strip()[:SUMMARY_LIMIT]}\nWhy a person is needed: {reason}"


def hand_over(customer_id: str, question: str, reason: str) -> dict:
    """Create the ticket and return what the customer should read."""
    ticket = helpdesk.create_ticket(customer_id, subject=f"Assistant handoff: {reason}", summary=summarize(question, reason))
    return {"ticket_id": ticket["id"], "message": CUSTOMER_MESSAGE.format(ticket_id=ticket["id"])}
