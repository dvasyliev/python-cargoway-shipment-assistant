# Roadmap

## Phase 1: pilot (done)

## Phase 2: next user stories

- Scheduler for the nightly carrier import (today a person runs it by hand).

### User story: Carrier claim payout request

**As a** support agent
**I want** the assistant to collect the details of a carrier claim from the ERP and prepare a payout request
**so that** I do not look up and write the claim by hand

#### Acceptance criteria

- [ ] The assistant finds the shipment and the carrier in the ERP from the shipment number.
- [ ] The assistant prepares a payout request with the claim details and sends it for approval.
- [ ] No money is paid to a carrier before a staff member approves.

#### Notes

Out of scope for the pilot, requested by the sponsor. About 10 requests a month, 2 support hours a month. Feasibility low, risk high. The ERP is read only. Claim rules and carrier contracts: Unknown.

### User story: Carrier claim payout approval

**As a** support lead
**I want** to review and approve each carrier claim payout
**so that** no payment of money to a carrier happens without a person

#### Acceptance criteria

- [ ] The support lead sees the claim details and the amount before deciding.
- [ ] The decision (approved or rejected) is recorded with the name of the person.
- [ ] A payout happens only after approval.

#### Notes

Needs payments of money to carriers, which the pilot does not do. Payment system and who may approve: Unknown. The pilot already requires a staff member to approve every refund.
