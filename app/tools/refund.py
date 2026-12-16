"""Refund drafts. The model asks for a draft; the amount comes from the ERP, never from the model."""

import uuid

from app import db
from app.tools import shipment

TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "create_refund_draft",
        "description": "Prepare a refund draft for the delivery fee of a late shipment. The customer must confirm it.",
        "parameters": {
            "type": "object",
            "properties": {"shipment_number": {"type": "string", "description": "The shipment number, for example CW-1003"}},
            "required": ["shipment_number"],
        },
    },
}


def create_refund_draft(shipment_number: str, customer_id: str) -> dict:
    found = shipment.find_shipment(shipment_number, customer_id)
    if found is None:
        return {"error": "not_found"}
    late = found.delivered_date is not None and found.delivered_date > found.promised_date
    if not late:
        return {"error": "not_eligible", "reason": "Only a shipment delivered after the promised date can be refunded."}
    draft_id = str(uuid.uuid4())
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO approvals (id, customer_id, shipment_number, amount_cents, status) VALUES (%s, %s, %s, %s, 'draft')",
            (draft_id, customer_id, found.shipment_number, found.fee_cents),
        )
    return {"draft_id": draft_id, "shipment_number": found.shipment_number, "amount_cents": found.fee_cents}


def decide_draft(draft_id: str, customer_id: str, new_status: str) -> bool:
    """The owner confirms or cancels a draft that is still a draft. Returns False when nothing changed."""
    with db.connect() as conn:
        row = conn.execute(
            "UPDATE approvals SET status = %s, decided_at = now() "
            "WHERE id = %s AND customer_id = %s AND status = 'draft' RETURNING id",
            (new_status, draft_id, customer_id),
        ).fetchone()
    return row is not None
