"""The shipment tool the model can call."""

import json
import os
from pathlib import Path

import psycopg

from app import db
from app.models import Customer, Shipment

STATUS = {"PRC": "processing", "TRN": "in_transit", "OFD": "out_for_delivery", "DLV": "delivered"}

# The role erp_reader can only read. The admin user is never used here.
ERP_QUERY = """
    SELECT s.SHP_NO, s.CUST_NO, s.STAT_CD, s.PROM_DT, s.DLV_DT, s.FEE_CENTS
    FROM TBL_SHP s
    JOIN TBL_CUST c ON c.CUST_NO = s.CUST_NO
    WHERE s.SHP_NO = %s AND s.CUST_NO = %s
"""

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
            },
            "required": ["shipment_number"],
        },
    },
}


def _from_fixtures(shipment_number: str, customer_id: str) -> Shipment | None:
    for item in json.loads(DATA.read_text())["shipments"]:
        if item["shipment_number"] == shipment_number and item["customer_id"] == customer_id:
            return Shipment(
                shipment_number=item["shipment_number"],
                customer_id=item["customer_id"],
                status=item["status"],
                promised_date=item["promised_date"],
                delivered_date=item["delivered_date"],
                fee_cents=item["fee_cents"],
                last_event=item["last_event"],
            )
    return None


def _from_erp(shipment_number: str, customer_id: str) -> Shipment | None:
    url = os.environ.get("ERP_DATABASE_URL", "postgresql://erp_reader:erp_reader@localhost:5434/erp")
    with psycopg.connect(url) as conn:
        row = conn.execute(ERP_QUERY, (shipment_number, customer_id)).fetchone()
    if row is None:
        return None
    number, owner, code, promised, delivered, fee = row
    return Shipment(
        shipment_number=number,
        customer_id=owner,
        status=STATUS[code],
        promised_date=promised,
        delivered_date=delivered,
        fee_cents=fee,
    )


def _last_event(shipment_number: str) -> str | None:
    """The newest carrier event, imported from the nightly file."""
    with db.connect() as conn:
        row = conn.execute(
            "SELECT event, event_time FROM shipment_events WHERE shipment_number = %s "
            "ORDER BY event_time DESC LIMIT 1",
            (shipment_number,),
        ).fetchone()
    if row is None:
        return None
    event, when = row
    return f"{event} on {when:%Y-%m-%d}"


def get_customer(customer_id: str) -> Customer:
    """Name, email and phone of the signed-in customer, for masking. An unknown customer has empty details."""
    empty = Customer(customer_id=customer_id, name="", email="", phone="")
    if os.environ.get("SHIPMENT_SOURCE", "erp") == "fixtures":
        for item in json.loads(DATA.read_text())["customers"]:
            if item["customer_id"] == customer_id:
                return Customer(**item)
        return empty
    url = os.environ.get("ERP_DATABASE_URL", "postgresql://erp_reader:erp_reader@localhost:5434/erp")
    with psycopg.connect(url) as conn:
        row = conn.execute("SELECT NM, EML, PHN FROM TBL_CUST WHERE CUST_NO = %s", (customer_id,)).fetchone()
    if row is None:
        return empty
    return Customer(customer_id=customer_id, name=row[0], email=row[1], phone=row[2] or "")


def find_shipment(shipment_number: str, customer_id: str) -> Shipment | None:
    """The shipment of this customer, or None. Another customer's number looks the same as a missing one."""
    number = shipment_number.strip().upper()
    source = os.environ.get("SHIPMENT_SOURCE", "erp")
    shipment = _from_fixtures(number, customer_id) if source == "fixtures" else _from_erp(number, customer_id)
    if shipment is not None and source != "fixtures":
        shipment.last_event = _last_event(shipment.shipment_number)
    return shipment


def get_shipment_status(shipment_number: str, customer_id: str) -> dict:
    """Only the owner sees a shipment: another customer gets the same answer as for a number that does not exist."""
    shipment = find_shipment(shipment_number, customer_id)
    if shipment is None:
        return {"error": "not_found"}
    return {
        "shipment_number": shipment.shipment_number,
        "status": shipment.status,
        "promised_date": shipment.promised_date.isoformat(),
        "delivered_date": shipment.delivered_date.isoformat() if shipment.delivered_date else None,
        "last_event": shipment.last_event,
    }
