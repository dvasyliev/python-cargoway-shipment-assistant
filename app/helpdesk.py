"""Client for the client's help desk API: open tickets, with pages and polite retries."""

import os

import httpx
from tenacity import RetryCallState, retry, retry_if_exception, stop_after_attempt, wait_exponential

BASE_URL = os.environ.get("MOCKS_URL", "http://localhost:8100") + "/helpdesk"
API_KEY = "demo-helpdesk-key"  # the key names the account that the help desk blocks for a client that does not wait
PAGE_SIZE = 2  # the help desk sends two tickets per page
TIMEOUT = 10


def _retryable(error: BaseException) -> bool:
    """Retry a rate limit (429) and a server error (5xx). A 400 is our own mistake: retrying cannot fix it."""
    return isinstance(error, httpx.HTTPStatusError) and (
        error.response.status_code == 429 or error.response.status_code >= 500
    )


def wait_retry_after(state: RetryCallState) -> float:
    """Wait as long as the server asks in Retry-After; without it, wait longer after each failure."""
    error = state.outcome.exception() if state.outcome else None
    if isinstance(error, httpx.HTTPStatusError) and "Retry-After" in error.response.headers:
        return float(error.response.headers["Retry-After"])
    return wait_exponential(multiplier=1, max=10)(state)


@retry(retry=retry_if_exception(_retryable), wait=wait_retry_after, stop=stop_after_attempt(4), reraise=True)
def _get_page(client: httpx.Client, params: dict) -> list[dict]:
    response = client.get("/tickets", params=params)
    response.raise_for_status()
    return response.json()


@retry(retry=retry_if_exception(_retryable), wait=wait_retry_after, stop=stop_after_attempt(4), reraise=True)
def _post_ticket(client: httpx.Client, body: dict) -> dict:
    response = client.post("/tickets", json=body)
    response.raise_for_status()
    return response.json()


def create_ticket(customer_id: str, subject: str, summary: str) -> dict:
    """Open a ticket for a person to answer. The summary tells them what the customer asked."""
    with httpx.Client(base_url=BASE_URL, timeout=TIMEOUT, headers={"X-Api-Key": API_KEY}) as client:
        return _post_ticket(client, {"customer": customer_id, "subject": subject, "summary": summary})


def list_open_tickets(customer_id: str) -> list[dict]:
    """All open tickets of a customer, newest first. Follow the pages until one has fewer than PAGE_SIZE tickets."""
    tickets: list[dict] = []
    page = 1
    with httpx.Client(base_url=BASE_URL, timeout=TIMEOUT, headers={"X-Api-Key": API_KEY}) as client:
        while True:
            found = _get_page(client, {"customer": customer_id, "status": "open", "page": page})
            tickets.extend(found)
            if len(found) < PAGE_SIZE:
                return tickets
            page += 1


if __name__ == "__main__":
    # Four listings in a row read eight pages: more than the help desk allows in ten seconds.
    for run in range(1, 5):
        tickets = list_open_tickets("C-1001")
        print(f"run {run}: {len(tickets)} open tickets for C-1001: {[t['id'] for t in tickets]}")
