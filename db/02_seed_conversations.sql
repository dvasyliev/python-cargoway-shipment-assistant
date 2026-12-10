-- About 40 conversations from the last two weeks, so the dashboard and the weekly report are not empty.
INSERT INTO conversations (id, customer_id, question, answer, outcome, resolved, first_answer_ms, cost_cents, created_at)
SELECT
    md5('seed-' || i)::uuid,  -- the same id on every run, so a second run adds nothing
    CASE WHEN i % 2 = 0 THEN 'C-1001' ELSE 'C-1002' END,
    (ARRAY[
        'Where is my parcel?',
        'Can I get a refund for the late delivery?',
        'How long does express delivery take?',
        'What happens if my parcel is damaged?',
        'Please check the status of my shipment',
        'I want to talk to a person'
    ])[1 + i % 6],
    'Seeded answer ' || i,
    CASE WHEN i % 7 = 0 THEN 'handed over' WHEN i % 13 = 0 THEN 'failed' ELSE 'answered' END,
    CASE WHEN i % 7 = 0 THEN FALSE WHEN i % 13 = 0 THEN NULL ELSE (i % 4 <> 0) END,
    900 + (i * 137) % 1900,
    0.5 + (i % 5) * 0.25,
    now() - interval '14 days' + (i * interval '7 hours')
FROM generate_series(1, 40) AS i
ON CONFLICT (id) DO NOTHING;
