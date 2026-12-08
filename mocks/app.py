"""Mock client systems: help desk, payments and the carrier file server (one process, port 8100)."""

import time
from pathlib import Path

from fastapi import APIRouter, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

FEEDS = Path(__file__).parent / "feeds"
API_KEY = "demo-helpdesk-key"
PAGE_SIZE = 2
RATE_LIMIT = 5  # requests
RATE_WINDOW = 10  # seconds
RETRY_AFTER = 2  # seconds

# Oldest first here; the API returns the newest ticket first.
SEED_TICKETS = [
    {"id": "T-1", "customer": "C-1001", "status": "open", "subject": "Parcel label unreadable",
     "summary": "The label on CW-1001 cannot be scanned.", "created_at": "2026-02-20T09:00:00Z"},
    {"id": "T-2", "customer": "C-1001", "status": "closed", "subject": "Damaged box, already solved",
     "summary": "A damaged box was replaced.", "created_at": "2026-02-23T10:30:00Z"},
    {"id": "T-3", "customer": "C-1001", "status": "open", "subject": "Change of delivery window",
     "summary": "The customer wants a window after 16:00.", "created_at": "2026-02-26T14:15:00Z"},
    {"id": "T-4", "customer": "C-1002", "status": "open", "subject": "Customs fee question",
     "summary": "The customer asks why a customs fee was charged.", "created_at": "2026-02-27T08:45:00Z"},
    {"id": "T-5", "customer": "C-1001", "status": "open", "subject": "Invoice shows the wrong address",
     "summary": "The invoice for CW-1003 has an old address.", "created_at": "2026-03-01T11:20:00Z"},
]


class State:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.tickets = [dict(t) for t in SEED_TICKETS]
        self.requests: list[float] = []
        self.cooldown_until = 0.0
        self.blocked = False
        self.refunds: dict[str, dict] = {}


state = State()
app = FastAPI(title="Cargoway mock client systems")
helpdesk = APIRouter(prefix="/helpdesk")
payments = APIRouter(prefix="/payments")
carrier = APIRouter(prefix="/carrier")


def check_access(api_key: str | None) -> None:
    """The key names the account. 429 with Retry-After after 5 requests in 10 seconds; a client that does not
    wait for the time in Retry-After gets the account blocked (403)."""
    if api_key != API_KEY:
        raise HTTPException(401, "Missing or wrong X-Api-Key")
    now = time.monotonic()
    if state.blocked or now < state.cooldown_until:
        state.blocked = True
        raise HTTPException(403, "Account blocked: the client did not wait for Retry-After")
    state.requests = [t for t in state.requests if now - t < RATE_WINDOW]
    if len(state.requests) >= RATE_LIMIT:
        state.requests = []
        state.cooldown_until = now + RETRY_AFTER
        raise HTTPException(429, "Too many requests", headers={"Retry-After": str(RETRY_AFTER)})
    state.requests.append(now)


@helpdesk.get("/tickets")
def list_tickets(
    customer: str | None = None,
    status: str | None = None,
    page: str = "1",
    x_api_key: str | None = Header(default=None),
):
    check_access(x_api_key)
    if not page.isdigit() or int(page) < 1:
        raise HTTPException(400, "page must be a positive integer")
    if status not in (None, "open", "closed"):
        raise HTTPException(400, "status must be open or closed")
    items = [
        t
        for t in reversed(state.tickets)
        if (customer is None or t["customer"] == customer) and (status is None or t["status"] == status)
    ]
    start = (int(page) - 1) * PAGE_SIZE
    return items[start : start + PAGE_SIZE]


@helpdesk.post("/tickets", status_code=201)
async def create_ticket(request: Request, x_api_key: str | None = Header(default=None)):
    check_access(x_api_key)
    try:
        body = await request.json()
    except ValueError:
        raise HTTPException(400, "body must be JSON") from None
    if not isinstance(body, dict) or not body.get("customer") or not body.get("subject"):
        raise HTTPException(400, "customer and subject are required")
    ticket = {
        "id": f"T-{len(state.tickets) + 1}",
        "customer": body["customer"],
        "status": "open",
        "subject": body["subject"],
        "summary": body.get("summary", ""),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    state.tickets.append(ticket)
    return ticket


@payments.post("/refunds", status_code=201)
async def create_refund(request: Request, idempotency_key: str | None = Header(default=None)):
    if not idempotency_key:
        raise HTTPException(400, "Idempotency-Key header is required")
    if idempotency_key in state.refunds:
        return JSONResponse(state.refunds[idempotency_key], status_code=200)
    try:
        body = await request.json()
    except ValueError:
        raise HTTPException(400, "body must be JSON") from None
    amount = body.get("amount_cents") if isinstance(body, dict) else None
    if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
        raise HTTPException(400, "amount_cents must be a whole number of cents")
    refund = {
        "refund_id": f"RF-{len(state.refunds) + 1:04d}",
        "amount_cents": amount,
        "customer_id": body.get("customer_id"),
        "status": "paid",
    }
    state.refunds[idempotency_key] = refund
    return refund


@carrier.get("/{name}.csv")
def carrier_file(name: str):
    path = FEEDS / f"{name}.csv"
    if "/" in name or not path.is_file():
        raise HTTPException(404, "No such feed")
    return FileResponse(path, media_type="text/csv")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/reset")
def reset():
    state.reset()
    return {"reset": True}


app.include_router(helpdesk)
app.include_router(payments)
app.include_router(carrier)
