"""Send one question to POST /chat without a browser and print the event lines.

Usage: uv run --env-file .env python -m scripts.try_chat "Where is CW-1001?"
"""

import sys

from fastapi.testclient import TestClient

from app.main import app


def main() -> None:
    question = " ".join(sys.argv[1:]) or "Where is my shipment CW-1001?"
    client = TestClient(app)
    response = client.post("/chat", json={"message": question})
    print(f"question: {question}")
    print(f"status: {response.status_code}")
    for line in response.text.splitlines():
        print(line)


if __name__ == "__main__":
    main()
