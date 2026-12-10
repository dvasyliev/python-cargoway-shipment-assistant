"""The FastAPI application: the chat page and the chat endpoint."""

import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from app.agent import stream_agent

ROOT = Path(__file__).resolve().parent.parent
DEMO_CUSTOMER = "C-1001"  # the server decides who is asking; real sign-in comes in a later lesson

app = FastAPI(title="Cargoway Shipment Assistant")


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[Turn] = []


def chat_events(message: str, history: list[dict]) -> Iterator[dict]:
    """The events of one answer. A model failure becomes an `error` event, never a broken stream."""
    try:
        for event in stream_agent(message, DEMO_CUSTOMER, history):
            if event["type"] == "text":
                yield event
    except Exception:
        yield {"type": "error", "message": "The assistant could not answer right now. Please try again."}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


@app.post("/chat")
def chat(request: ChatRequest) -> StreamingResponse:
    history = [turn.model_dump() for turn in request.history]

    def stream() -> Iterator[str]:
        for event in chat_events(request.message, history):
            yield json.dumps(event) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")


if __name__ == "__main__":
    for event in chat_events(" ".join(sys.argv[1:]), []):
        print(json.dumps(event))
