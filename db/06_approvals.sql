-- Refund drafts. The customer confirms or cancels; staff approve or reject; payments marks them paid.
CREATE TABLE IF NOT EXISTS approvals (
    id              UUID PRIMARY KEY,
    customer_id     TEXT NOT NULL,
    shipment_number TEXT NOT NULL,
    amount_cents    INTEGER NOT NULL CHECK (amount_cents > 0),
    status          TEXT NOT NULL DEFAULT 'draft'
                    CHECK (status IN ('draft', 'confirmed', 'cancelled', 'approved', 'paid', 'rejected')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at      TIMESTAMPTZ
);
