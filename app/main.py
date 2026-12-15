"""The FastAPI application: the chat page and the chat endpoint."""

import json
import sys
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from app import db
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


class FeedbackRequest(BaseModel):
    conversation_id: str
    resolved: bool


def chat_events(message: str, history: list[dict]) -> Iterator[dict]:
    """The events of one answer. A model failure becomes an `error` event, never a broken stream."""
    try:
        yield from stream_agent(message, DEMO_CUSTOMER, history)
    except Exception:
        yield {"type": "error", "message": "The assistant could not answer right now. Please try again."}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


@app.post("/chat")
def chat(
    request: ChatRequest, background: BackgroundTasks
) -> StreamingResponse:
    conversation_id = str(uuid.uuid4())
    history = [turn.model_dump() for turn in request.history]
    entry = {
        "question": request.message,
        "answer": "",
        "outcome": "answered",
        "first_answer_ms": None,
        "cost_cents": 0,
    }

    def stream() -> Iterator[str]:
        started = time.monotonic()
        for event in chat_events(request.message, history):
            if event["type"] == "text":
                # The customer waits for the first piece, not the whole answer.
                if entry["first_answer_ms"] is None:
                    entry["first_answer_ms"] = round(
                        (time.monotonic() - started) * 1000
                    )
                entry["answer"] += event["text"]
            elif event["type"] == "done":
                entry.update(
                    outcome=event["outcome"], cost_cents=event["cost_cents"]
                )
                continue
            elif event["type"] == "error":
                entry["outcome"] = "failed"
            yield json.dumps(event) + "\n"

    # The log is written after the last chunk has been sent,
    # so it never slows the answer down.
    background.add_task(
        db.log_conversation, conversation_id, DEMO_CUSTOMER, entry
    )
    return StreamingResponse(
        stream(),
        media_type="application/x-ndjson",
        headers={"X-Conversation-Id": conversation_id},
    )


@app.post("/feedback")
def feedback(request: FeedbackRequest) -> dict:
    if not db.set_feedback(request.conversation_id, request.resolved):
        raise HTTPException(404, "No such conversation")
    return {"saved": True}


if __name__ == "__main__":
    for event in chat_events(" ".join(sys.argv[1:]), []):
        print(json.dumps(event))
