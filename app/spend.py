"""A daily spending limit for each customer, so a bug or an attack cannot run up the model bill."""

import os

from app import db


def limit_cents() -> float | None:
    """The limit in cents. Not set means no limit (tests and local runs without the pilot database)."""
    value = os.environ.get("SPEND_LIMIT_CENTS")
    return float(value) if value else None


def spent_today_cents(customer_id: str) -> float:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(cost_cents), 0) FROM conversations "
            "WHERE customer_id = %s AND created_at >= date_trunc('day', now())",
            (customer_id,),
        ).fetchone()
    return float(row[0])


def over_limit(customer_id: str) -> bool:
    limit = limit_cents()
    return limit is not None and spent_today_cents(customer_id) >= limit
