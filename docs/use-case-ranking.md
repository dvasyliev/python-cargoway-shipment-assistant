# Use case ranking

Scores come from the score bands in `docs/discovery-notes.md`. Total = Volume + Value + Feasibility - Risk.

| Request | Volume | Value | Feasibility | Risk | Total |
|---|---|---|---|---|---|
| Shipment status | 5 | 5 | 4 | 2 | 12 |
| Delivery policy question | 4 | 3 | 4 | 2 | 9 |
| Late delivery refund | 3 | 3 | 4 | 3 | 7 |
| Carrier claim payouts | 1 | 5 | 2 | 4 | 4 |

Carrier claim payouts is the loudest request, but it has the lowest total: few requests, low feasibility and high risk. It goes to the next phase.

First pilot: Shipment status, Delivery policy question, Late delivery refund
