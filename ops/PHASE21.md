# Phase 21 product audit and launch decision

**Decision · Keep public registration paused.** The next release candidate is for an operator-supervised, invitation-only staging rehearsal with synthetic accounts. No cloud resources, third-party payment accounts or store releases are provisioned here.

## Inventory

This is a repository and checklist review. The categories describe the [181 tracked requirements](../BACKLOG.md). Pilot means a private implementation exists. Partial includes simulation, limited scope and features awaiting live verification. External requires people, devices, services or review. Open indicates missing implementation. These counts are not a completion percentage. Tests cover representative paths and cannot certify every claim or external service.

| Product area | Pilot | Partial | External | Open |
|---|---:|---:|---:|---:|
| Backend and infrastructure | 1 | 6 | 5 | 0 |
| AI Twin intelligence | 16 | 1 | 0 | 0 |
| Social networking | 14 | 0 | 0 | 0 |
| Messaging and communication | 5 | 6 | 1 | 1 |
| AI Creative Studio | 2 | 9 | 2 | 1 |
| Emotional intelligence and wellbeing | 5 | 2 | 3 | 0 |
| Professional networking | 8 | 2 | 1 | 0 |
| Frontend and user experience | 0 | 11 | 1 | 0 |
| Android and iOS applications | 0 | 9 | 6 | 0 |
| Security, privacy and trust | 0 | 11 | 5 | 1 |
| Spatial computing and digital ownership | 1 | 6 | 3 | 1 |
| Monetization and business infrastructure | 0 | 5 | 3 | 3 |
| Administration and analytics | 4 | 7 | 0 | 0 |
| Production deployment and launch | 1 | 6 | 6 | 0 |
| Total | 57 | 81 | 36 | 7 |

Run `python ops/product_audit.py` after changing the backlog. The inventory check rejects missing IDs, duplicates, unexpected states and misplaced rows. Update the table when changing a state. The only status movement in this pass is item 68 from Open to Partial.

## Findings and remaining evidence

| IDs | Repository evidence | What remains before enabling the full feature |
|---|---|---|
| 1–12 | [Cloud configuration](cloud.py), [integration tests](integration.py) | Validate managed database limits, Redis outage behavior, TLS, object storage and actual cluster scheduling. |
| 13–29 | [Twin tests](../test_intelligence.py), [model tests](model_check.py) | Measure latency, factuality and inference cost on approved workloads. Verify production model routing. |
| 30–43 | [Social browser flow](social_check.py) | Rehearse moderation, blocked-user behavior and discovery ranking with a larger private cohort. |
| 44–56 | [Live checks](live_check.py) | Verify TURN and push on physical devices. Encrypted attachments remain open. Avoid promising end-to-end protection across all chat modes. |
| 57–70 | [Studio tests](../test_studio.py) | Synthetic media detection is open. Separate transcoding from the application trust boundary, review model outputs and test resource exhaustion on the target worker. |
| 71–80 | [Wellbeing tests](../test_growth.py) | Obtain independent wellbeing and consent review, including deletion and wearable data flows. |
| 81–91 | [Career flow](growth_check.py) | Verify employer sources, role expiration, portfolio permissions and real résumé exports. |
| 92–103 | [Pocket browser tests](pocket_check.py) | Conduct accessibility and language review, especially English-only detail screens. |
| 104–118 | [Mobile client](../mobile/) | Test signed Android and iOS builds on devices, background calls, notifications and offline erasure. |
| 119–135 | [Trust tests](../test_trust.py), [admission tests](../test_admission.py) | Email recovery remains open. Independently assess security, data retention, deletion, policies and legal obligations. |
| 136–146 | [Orbit checks](orbit_check.py) | Voice interaction is open. Verify headset behavior, consent and provenance before making claims. |
| 147–157 | [Trial ledger](../mobile_api.py) | Billing remains simulated. Automated renewals, metered AI billing and creator payouts are open. Keep paid access disabled. |
| 158–168 | [Support tests](beta_check.py) | Assign moderators and on-call coverage. Rehearse escalation, account recovery and access removal. |
| 169–181 | [Recovery drill](recovery_check.sh), [beta preflight](beta_gate.py) | Restore real off-site backups in isolation, exercise regional failover, test sustained traffic and obtain release approval. |

## Operator rehearsal

1. Back up the database. Apply migration 021 by starting the updated API in isolation. Upgrade workers together with the API. Avoid mixed versions during admission changes. Drain traffic or keep signups closed at the gateway until every instance agrees.
2. Set `TWIN_REGISTRATION=paused` and a positive `TWIN_ACCOUNT_CAP`. Compose and deployed environments default to paused. Local development still defaults to open. Production rejects new registrations without a positive cap and refuses simulated Plus quota activation.
3. Start with a verified operator account. For a new database, bootstrap the first account on an isolated instance without public ingress and grant the [moderator role](TRUST.md) through the database operator. Return registration to paused before routing traffic. Never enable public signup to create the first moderator.
4. In Support, create a code and transfer it privately. Each code expires in 48 hours, can be used once, and does not reserve capacity. A moderator can issue up to 20 per hour, with 100 pending across the service. Only a fingerprint is stored. Revocation, expiry, role removal and consumption prevent further use. Invite records are omitted from the supplied snapshot, migration transfer and PostgreSQL backup paths. A full provider snapshot can retain them. Clear restored invitations before reopening any such snapshot.
5. Render [the Kubernetes configuration](PHASE20.md) with `--invite-only` or set `TWIN_REGISTRATION=invite` everywhere. The legacy shared key applies only to open registration. Check `/api/registration` on each replica. Confirm two simultaneous attempts cannot redeem the same code. Confirm the last available account slot cannot be exceeded. Verify ordinary sign-in and existing-account recovery after pausing.
6. Run `python check.py`, the browser checks and the [operational preflight](PHASE20.md). Ensure a worker is online before allowing Studio renders. Exercise a queue failure and retry. Capture the release SHA, operator, test results, observed failures, restore time and rollback decision in the deployment record.
7. Stop admission on unexpected access, failed recovery, saturation or an unstaffed incident queue. Pause at the gateway, roll all replicas to paused and revoke unused codes. Preserve the updated database schema during application rollback. An older API may ignore the invitation policy, so block registration at the gateway throughout rollback.

## Media boundary

Staging and production APIs queue Studio renders. A worker invokes FFmpeg with a private working directory, no inherited service credentials in its environment, closed input and a wall timeout. Linux adds CPU, address space, file size and core dump limits. The worker still has its own application permissions. A credential-free transcoding service with filesystem and network isolation is outstanding.
