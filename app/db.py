"""The pilot database: one place for the connection and the conversation queries."""

import os

import psycopg


def connect() -> psycopg.Connection:
    url = os.environ.get(
        "DATABASE_URL", "postgresql://pilot:pilot@localhost:5433/pilot"
    )
    return psycopg.connect(url)


def log_conversation(
    conversation_id: str, customer_id: str, entry: dict
) -> None:
    with connect() as conn:
        conn.execute(
            """INSERT INTO conversations (id, customer_id, question, answer,
                   outcome, first_answer_ms, cost_cents)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (
                conversation_id,
                customer_id,
                entry["question"],
                entry["answer"],
                entry["outcome"],
                entry["first_answer_ms"],
                entry["cost_cents"],
            ),
        )


def set_feedback(conversation_id: str, resolved: bool) -> bool:
    """Save the customer's yes or no.
    Returns False when there is no such conversation."""
    with connect() as conn:
        row = conn.execute(
            "UPDATE conversations SET resolved = %s"
            " WHERE id = %s RETURNING id",
            (resolved, conversation_id),
        ).fetchone()
    return row is not None
