"""Cut the policy files into pieces, embed them and store them in policy_chunks.

Usage: uv run --env-file .env python -m scripts.index_policies
Run it again after a policy file changes: the old pieces of that file are replaced.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pgvector.psycopg import register_vector  # noqa: E402

from app import db  # noqa: E402
from app.llm import embed  # noqa: E402

POLICIES = ROOT / "data" / "policies"


def split_chunks(text: str) -> list[str]:
    """One piece per section. Every piece keeps the document title, so it makes sense alone."""
    title, *sections = re.split(r"\n(?=## )", text.strip())
    return [f"{title.strip()}\n\n{section.strip()}" for section in sections] or [title.strip()]


def index_file(conn, path: Path) -> int:
    chunks = split_chunks(path.read_text())
    vectors = embed(chunks)  # the paid call comes first: nothing is deleted if it fails
    conn.execute("DELETE FROM policy_chunks WHERE source = %s", (path.name,))
    for number, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
        conn.execute(
            "INSERT INTO policy_chunks (source, chunk_index, content, embedding) VALUES (%s, %s, %s, %s)",
            (path.name, number, chunk, vector),
        )
    return len(chunks)


def main() -> None:
    with db.connect() as conn:  # one transaction for all files: it commits at the end or rolls back
        register_vector(conn)
        for path in sorted(POLICIES.glob("*.md")):
            print(f"{path.name}: {index_file(conn, path)} pieces")
        total = conn.execute("SELECT count(*) FROM policy_chunks").fetchone()[0]
    print(f"policy_chunks now holds {total} rows")


if __name__ == "__main__":
    main()
