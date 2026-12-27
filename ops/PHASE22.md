# Phase 22 · Pilot scope and release checks

**Keep public admission paused.** Seven previously open entries now have limited implementations. This table tracks repository coverage. A zero in Open does not certify completion, security or production readiness. See the [original 181 requirements](../BACKLOG.md) and [previous inventory](PHASE21.md).

| Product area | Pilot | Partial | External | Open |
|---|---:|---:|---:|---:|
| Backend and infrastructure | 1 | 6 | 5 | 0 |
| AI Twin intelligence | 16 | 1 | 0 | 0 |
| Social networking | 14 | 0 | 0 | 0 |
| Messaging and communication | 5 | 7 | 1 | 0 |
| AI Creative Studio | 2 | 10 | 2 | 0 |
| Emotional intelligence and wellbeing | 5 | 2 | 3 | 0 |
| Professional networking | 8 | 2 | 1 | 0 |
| Frontend and user experience | 0 | 11 | 1 | 0 |
| Android and iOS applications | 0 | 9 | 6 | 0 |
| Security, privacy and trust | 0 | 12 | 5 | 0 |
| Spatial computing and digital ownership | 1 | 7 | 3 | 0 |
| Monetization and business infrastructure | 0 | 8 | 3 | 0 |
| Administration and analytics | 4 | 7 | 0 | 0 |
| Production deployment and launch | 1 | 6 | 6 | 0 |
| Total | 57 | 88 | 36 | 0 |

## Pilot boundaries

| ID | User flow | Outstanding work |
|---|---|---|
| 47 | On a local web build, unlock private chat before attaching an image, document or recording. Recipients choose **Decrypt file** and confirm before saving. | Encrypted uploads are disabled in staging, production and when ClamAV is configured. Device identity, endpoint scanning, independent review and native support remain pending. |
| 66 | Choose **Check a local copy** under a Studio output. The browser compares the candidate byte for byte with that authorized asset and reports the Studio label on an exact match. | This only recognizes copies of known outputs. No general synthetic-media classifier, origin proof for other files or detection after editing. |
| 123 | Verify a recovery address in Safety. Use **Email reset code** and **Use email code** at sign-in. | SMTP delivery, abuse controls, inbox placement and real authenticator compatibility require staging review. |
| 141 | Join Orbit and select **Join audio**. Use mute, leave audio or exit the board. | This shares the four-seat circle call with Inbox, including people outside the board. Position labels follow the board. Positional sound, relay deployment and physical devices need testing. |
| 149 | Enable automatic test renewal on an active Pocket subscription. | Simulation only. No provider, settlement, mandates or unattended real debit. |
| 153 | Enable test metering to count ₹1 per reserved model request. | No token-level provider measurement, invoice generation or real charge. |
| 154 | Send a test tip from a visible, non-expiring post by another creator. Pocket shows the total on current posts. | Simulated ₹5 once per supporter per post. No cash balance, transfer, payouts or tax reporting. |

## Deployment

Back up before applying migration 022. Upgrade API and worker together. Keep workers stopped during restores. The supplied database transfer and recovery paths omit pending email codes and clear automatic renewal and metering settings. A provider snapshot may retain them. Remove mail tokens and trial options on an isolated restore before exposing it. Verified addresses are private account data in the database, backups and owner exports. Restrict those systems accordingly.

Email recovery is off by default. Set `TWIN_SMTP_HOST`, `TWIN_SMTP_USER`, `TWIN_SMTP_FROM` and `TWIN_SMTP_PASSWORD` on the API. The server uses SMTP over TLS on port 465. Use `TWIN_SMTP_PASSWORD_FILE` instead of the password variable for a mounted secret. Configure a test mailbox and an authorized sender before any staging exercise. Check for `recovery_delivery_failed` events. Delivery is best effort after commit. Retry by requesting another code. Delivery has no durable queue.

Binding or clearing an address requires account credentials and the enrolled authenticator when enabled. Verification and reset codes have separate purposes, expire after 15 minutes and are stored as fingerprints. Successful email reset retains the authenticator, revokes sessions and removes passkey and external provider links. Re-link these after signing in. Each new code replaces the previous one of that purpose. Reset requests return a generic response. Test rate limits behind the intended trusted proxy.

Protected attachments use the existing shared chat key. Ciphertext is bound to the room, sender, message nonce and encrypted caption. Filenames are encrypted. Participants, timestamps and approximate sizes remain visible. Verify fingerprints privately before sending. The server cannot scan the decrypted file. Treat downloads as untrusted. Changing the room membership does not rotate the key.

## Simulator and reliability checks

Configure a total test cap in Pocket. Model metering is an independent opt-in and continues after plan cancellation until disabled. A reservation counts even when model output fails. At the cap, disable metering to continue. A refund reverses the latest current subscription charge only. Tips and model reservations remain on the simulated receipt history. Removing a post removes the corresponding displayed creator credits.

The worker processes one due renewal at a time. It rechecks the current state and cap in a write transaction. Successful renewal starts a new 30-day period without catching up missed periods. Insufficient capacity pauses automatic renewal without a charge. Re-enable after manual renewal. No real payment details are collected.

Run `python check.py` and the Chrome and WebKit checks in CI. Verify repeated requests, concurrent workers, expiry, cross-account visibility, session revocation and restoration. Before widening admission, follow the [operator rehearsal](PHASE21.md) and [recovery preflight](PHASE20.md).
