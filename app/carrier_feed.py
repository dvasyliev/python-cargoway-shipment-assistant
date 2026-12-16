"""Import the nightly carrier file: check the header, check every row,
store times in UTC, never twice.

Run: uv run --env-file .env python -m app.carrier_feed latest
"""

import csv
import io
import os
import sys
from datetime import datetime, timedelta, timezone

import httpx
from pydantic import BaseModel, ValidationError

from app import db

EXPECTED_COLUMNS = [
    "shipment_number", "event_code", "event", "local_time", "utc_offset"
]
MOCKS_URL = os.environ.get("MOCKS_URL", "http://localhost:8100")

UPSERT = """
    INSERT INTO shipment_events (shipment_number, event_code, event, event_time)
    VALUES (%s, %s, %s, %s)
    ON CONFLICT (shipment_number, event_code) DO UPDATE
    SET event = EXCLUDED.event, event_time = EXCLUDED.event_time
"""


class FeedError(Exception):
    """The file is not what we expect: nothing is imported."""


class EventRow(BaseModel):
    shipment_number: str
    event_code: str
    event: str
    local_time: datetime
    utc_offset: str

    def event_time(self) -> datetime:
        sign = -1 if self.utc_offset.startswith("-") else 1
        hours, minutes = self.utc_offset.lstrip("+-").split(":")
        zone = timezone(
            sign * timedelta(hours=int(hours), minutes=int(minutes))
        )
        return self.local_time.replace(tzinfo=zone).astimezone(timezone.utc)


def parse_feed(text: str) -> list[EventRow]:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames != EXPECTED_COLUMNS:
        raise FeedError(
            f"unexpected header {reader.fieldnames}, "
            f"expected {EXPECTED_COLUMNS}"
        )
    rows = []
    for number, raw in enumerate(reader, start=2):
        try:
            rows.append(EventRow.model_validate(raw))
        except ValidationError as error:
            raise FeedError(
                f"line {number}: {error.errors()[0]['msg']}"
            ) from error
    return rows


def import_feed(name: str) -> int:
    response = httpx.get(f"{MOCKS_URL}/carrier/{name}.csv", timeout=30)
    response.raise_for_status()
    rows = parse_feed(response.text)
    with db.connect() as conn:
        for row in rows:
            conn.execute(
                UPSERT,
                (
                    row.shipment_number,
                    row.event_code,
                    row.event,
                    row.event_time(),
                ),
            )
        total = conn.execute(
            "SELECT count(*) FROM shipment_events"
        ).fetchone()[0]
    print(
        f"read {len(rows)} events from {name}.csv; "
        f"shipment_events now holds {total} rows"
    )
    return len(rows)


if __name__ == "__main__":
    try:
        import_feed(sys.argv[1] if len(sys.argv) > 1 else "latest")
    except FeedError as error:
        raise SystemExit(f"rejected: {error}") from error
