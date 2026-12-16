"""The FastAPI application: the chat page and the chat endpoint."""

import json
import os
import sys
import time
import uuid
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from langfuse import get_client
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

from app import admin, auth, db
from app.agent import stream_agent
from app.tools import refund

ROOT = Path(__file__).resolve().parent.parent
DEMO_CUSTOMER = "C-1001"  # only for the console run at the bottom


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    if os.environ.get("LANGFUSE_TRACING_ENABLED", "true").lower() == "true":
        get_client().flush()  # send the waiting traces before the server stops


app = FastAPI(title="Cargoway Shipment Assistant", lifespan=lifespan)
app.include_router(admin.router)
app.add_middleware(SessionMiddleware, secret_key=auth.session_secret())


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[Turn] = []


class CodeRequest(BaseModel):
    email: str


class VerifyRequest(BaseModel):
    email: str
    code: str


class FeedbackRequest(BaseModel):
    conversation_id: str
    resolved: bool


def chat_events(message: str, history: list[dict], customer_id: str) -> Iterator[dict]:
    """The events of one answer. A model failure becomes an `error` event, never a broken stream."""
    try:
        yield from stream_agent(message, customer_id, history)
    except Exception:
        yield {"type": "error", "message": "The assistant could not answer right now. Please try again."}
@app.get("/health")
def health() -> dict:
    return {"status": "ok"}




@app.get("/")
def index() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


@app.post("/chat")
def chat(
    request: ChatRequest, http: Request, background: BackgroundTasks
) -> StreamingResponse:
    customer_id = http.session.get("customer_id")  # who is asking comes from the session, never from the request
    if not customer_id:
        raise HTTPException(401, "Sign in first")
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
        for event in chat_events(request.message, history, customer_id):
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
        db.log_conversation, conversation_id, customer_id, entry
    )
    return StreamingResponse(
        stream(),
        media_type="application/x-ndjson",
        headers={"X-Conversation-Id": conversation_id},
    )


@app.post("/auth/request-code")
def request_code(body: CodeRequest) -> dict:
    auth.request_code(body.email)
    return {"sent": True}  # the same answer for a known and an unknown email


@app.post("/auth/verify")
def verify(body: VerifyRequest, http: Request) -> dict:
    customer = auth.verify_code(body.email, body.code)
    if customer is None:
        raise HTTPException(401, "The code is wrong or expired")
    http.session.update(email=customer["email"], customer_id=customer["customer_id"], role=customer["role"])
    return {"email": customer["email"]}


@app.post("/auth/logout")
def logout(http: Request) -> dict:
    http.session.clear()
    return {"signed_out": True}


@app.get("/auth/me")
def me(http: Request) -> dict:
    if not http.session.get("customer_id"):
        raise HTTPException(401, "Not signed in")
    return {"email": http.session["email"], "customer_id": http.session["customer_id"], "role": http.session.get("role", "customer")}


@app.post("/drafts/{draft_id}/{action}")
def decide_draft(draft_id: str, action: Literal["confirm", "cancel"], http: Request) -> dict:
    customer_id = http.session.get("customer_id")
    if not customer_id:
        raise HTTPException(401, "Sign in first")
    status = "confirmed" if action == "confirm" else "cancelled"
    if not refund.decide_draft(draft_id, customer_id, status):  # only the owner, only a draft
        raise HTTPException(409, "This draft can no longer be changed")
    return {"status": status}


@app.post("/feedback")
def feedback(request: FeedbackRequest) -> dict:
    if not db.set_feedback(request.conversation_id, request.resolved):
        raise HTTPException(404, "No such conversation")
    return {"saved": True}


if __name__ == "__main__":
    for event in chat_events(" ".join(sys.argv[1:]), [], DEMO_CUSTOMER):
        print(json.dumps(event))
