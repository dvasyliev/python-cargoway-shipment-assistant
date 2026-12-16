"""Client for the client's payments API."""

import os

import httpx

MOCKS_URL = os.environ.get("MOCKS_URL", "http://localhost:8100")


def create_refund(approval_id: str, customer_id: str, amount_cents: int) -> dict:
    """Pay a refund. The id of the approval is the idempotency key: a second call with it pays nothing again."""
    response = httpx.post(
        f"{MOCKS_URL}/payments/refunds",
        json={"amount_cents": amount_cents, "customer_id": customer_id},
        headers={"Idempotency-Key": approval_id},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()
