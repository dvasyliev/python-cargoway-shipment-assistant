"""Typed records the tools return."""

from datetime import date

from pydantic import BaseModel


class Customer(BaseModel):
    customer_id: str
    name: str
    email: str
    phone: str


class Shipment(BaseModel):
    shipment_number: str
    customer_id: str
    status: str
    promised_date: date
    delivered_date: date | None = None
    fee_cents: int
    last_event: str | None = None
