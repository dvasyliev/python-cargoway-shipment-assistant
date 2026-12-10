"""The shipment tool the model can call."""

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "shipments.json"

TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_shipment_status",
        "description": "Get the status, the promised date and the last carrier event of one shipment.",
        "parameters": {
            "type": "object",
            "properties": {
                "shipment_number": {"type": "string", "description": "The shipment number, for example CW-1001"},
                "customer_id": {"type": "string", "description": "The customer number, for example C-1001"},
            },
            "required": ["shipment_number", "customer_id"],
        },
    },
}


def get_shipment_status(shipment_number: str, customer_id: str) -> dict:
    for shipment in json.loads(DATA.read_text())["shipments"]:
        if shipment["shipment_number"] == shipment_number.strip().upper():
            return {
                "shipment_number": shipment["shipment_number"],
                "status": shipment["status"],
                "promised_date": shipment["promised_date"],
                "delivered_date": shipment["delivered_date"],
                "last_event": shipment["last_event"],
            }
    return {"error": "not_found"}
