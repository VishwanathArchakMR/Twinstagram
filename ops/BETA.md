# Pocket private beta

Use synthetic test accounts. Release remains gated. No regional infrastructure, payment processor or production on-call service is provisioned by this change.

## Browser

Serve over HTTPS or localhost. Open Pocket once while signed in, wait for offline readiness and select **Save on this device**. Turn off connectivity, reopen the installed app and edit. A dirty copy retains its base revision. On reconnect choose **Sync draft**. If another client changed the server version, compare the two versions, edit to merge if needed and choose which to keep. A further race triggers another comparison. Only Canvas can publish.

Only public editor assets enter the service worker cache. Bump the cache name in web/sw.js whenever offline assets change. There is one optional plaintext local draft per browser profile. Anyone with that profile can read it offline. Sign-out, account deletion and remote session revocation cannot erase a disconnected copy. Select **Remove local copy** on the device or clear site storage. Avoid shared devices. Keep one editing tab open at a time. Browser storage can be evicted.

## Android and iOS

In mobile/ use Node 22, run `npm ci`, set EXPO_PUBLIC_TWIN_ORIGIN to the HTTPS API origin without a trailing slash, then run `npm run check` to export both JavaScript bundles. Build development clients using `npm run android` with Android Studio or `npm run ios` with Xcode on macOS. The package identifiers are provisional. Assign identifiers you control before registration. Native editing requires an online save before closing. The PWA provides persistent offline editing.

Link a team-owned Expo project and set expo.extra.eas.projectId. Configure the Android googleServicesFile path and FCM v1 credentials, the Apple push entitlement, APNs key and signing profiles. Enable Expo push access security. Supply TWIN_EXPO_ACCESS_TOKEN only to the backend and rebuild the development clients after configuration. Use physical devices. The generic notification goes through Expo and the platform provider. Test tickets alone cannot establish device delivery.

Sign in, explicitly enable notifications, send a test chat from another account and verify delivery with the app backgrounded. Revoke that device from Safety in a second session. Verify the next sync is denied and a subsequent message generates no new notification. An in-flight message may still arrive. Repeat on both platforms with permission denied, device restart and a switched account. Check browser installation, keyboard layout and airplane mode on Safari and Chrome on real phones.

## Billing simulation

Pocket uses a fixed ₹99 simulated 30-day period with manual renewals. The total spending cap defaults to zero. Raising it permits a test subscription. Repeated submissions with an old revision cannot charge twice. Cancellation stops renewal and retains the test ledger. The [Phase 22 simulator](PHASE22.md) also supports opt-in renewal, usage and creator credits. No money moves. Keep live billing disabled pending provider, store, refund and reconciliation checks.

## Incident rehearsal and capacity

Run `python ops/drill.py` with ports 8431 and 8432 free. This isolated exercise runs two actual API processes over a disposable SQLite database. It stops the primary, observes a failed health probe, selects the standby, verifies a session and writes a draft. A simulated bad release returns HTTP 503. The drill rejects it, restarts the known working API and reads the standby write. No schema downgrade is performed.

Local rehearsal with 64 authenticated home reads per burst gave these measurements.

| Concurrent clients | p95 latency | Maximum |
|---:|---:|---:|
| 4 | 21 ms | 27 ms |
| 16 | 97 ms | 105 ms |
| 32 | 145 ms | 165 ms |

All 192 reads succeeded. The first verified standby write finished 36 ms after the process had stopped. This single-host measurement excludes detection intervals, regional networking, media and model work. It establishes no production capacity or recovery guarantee. Shared mode throttles 240 API requests per account per minute and limits each API pool to 10 PostgreSQL connections. Size the database for all replicas and workers before increasing traffic.

Run `python ops/monitor.py https://your-staging-host` from an independent monitor every 30 seconds. A nonready response, connection failure or latency at least 3 seconds emits availability_alert and exits 1. Wire failures to a staffed destination and test delivery before opening enrollment. On failure freeze releases, check the standby, isolate the affected upstream and verify a synthetic read and write. Revert to a compatible image only after checking migration compatibility. For incompatible changes freeze writes and restore into an empty isolated database per the recovery guide. Reconcile writes before switching traffic. Verify session revocation and delivery queues after recovery.

The encrypted recovery test compares notebooks and billing counts and excludes live sessions and push keys. Before any cross-region test approve data residency, provision a replica and separate cache, verify replication lag, fence the former writer, promote one writer, rotate sessions and test traffic switching and failback. Record recovery time and data loss. The local exercise covers process failure only.

## Release gates

Keep the beta private until the device matrix, live notification delivery, external alert routing, regional recovery, representative sustained load, privacy, moderation, reliability and independent security reviews have signed evidence. Launch and real charges require separate authorization.

See [Phase 20](PHASE20.md) for the additional private monitoring endpoint, registration controls, recovery receipts and simulated Plus refund flow.
