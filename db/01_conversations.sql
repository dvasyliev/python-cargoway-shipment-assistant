-- One row per customer question and the assistant's answer.
CREATE TABLE IF NOT EXISTS conversations (
    id              UUID PRIMARY KEY,
    customer_id     TEXT NOT NULL,
    question        TEXT NOT NULL,
    answer          TEXT NOT NULL DEFAULT '',
    outcome         TEXT NOT NULL CHECK (outcome IN ('answered', 'handed over', 'failed')),
    resolved        BOOLEAN,                        -- null until the customer presses yes or no
    first_answer_ms INTEGER,
    cost_cents      NUMERIC(10, 4) NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS conversations_created_at_idx ON conversations (created_at);
