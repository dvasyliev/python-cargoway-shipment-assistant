"""Search the client's policy documents by meaning and return the text with its source."""

from pgvector import Vector
from pgvector.psycopg import register_vector

from app import db
from app.llm import embed

TOP_K = 3

TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_policies",
        "description": (
            "Search the Cargoway policy documents (delivery times, late delivery refunds, "
            "damaged or lost parcels). Use it for every question about rules. "
            "Answer only from the returned text and name the source file."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "The customer's question about a rule"}
            },
            "required": ["question"],
        },
    },
}

# <=> is the cosine distance: the smallest distance is the closest meaning.
SEARCH = (
    "SELECT source, content FROM policy_chunks "
    "ORDER BY embedding <=> %s ASC LIMIT %s"
)


def search_policies(question: str) -> dict:
    vector = Vector(embed([question])[0])
    with db.connect() as conn:
        register_vector(conn)
        rows = conn.execute(SEARCH, (vector, TOP_K)).fetchall()
    return {"results": [{"source": source, "text": content} for source, content in rows]}
