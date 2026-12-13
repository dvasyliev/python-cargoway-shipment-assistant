-- Who may sign in: an email, the customer number in the ERP and a role.
CREATE TABLE IF NOT EXISTS customers (
    email       TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    role        TEXT NOT NULL DEFAULT 'customer' CHECK (role IN ('customer', 'staff'))
);

INSERT INTO customers (email, customer_id, role) VALUES
    ('emily@example.com', 'C-1001', 'customer'),
    ('ben@example.com', 'C-1002', 'customer'),
    ('mike@cargoway.example', 'STAFF', 'staff')
ON CONFLICT (email) DO NOTHING;
