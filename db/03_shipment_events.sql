-- Carrier events from the nightly file. The same event can arrive twice:
-- the key makes the import safe to repeat.
CREATE TABLE IF NOT EXISTS shipment_events (
    shipment_number TEXT NOT NULL,
    event_code      TEXT NOT NULL,
    event           TEXT NOT NULL,
    event_time      TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (shipment_number, event_code)
);
