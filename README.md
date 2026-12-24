# Twinstagram

A mobile-first social web app for finding collaborators in private circles. Share a request, match it to an offer, and open a conversation when both people agree.

[Full 10-phase roadmap](ROADMAP.md) · [Phase 2 operations and recovery](ops/README.md)

Use SQLite for local development or PostgreSQL, Redis and the alert worker for staging. The staging configuration requires external infrastructure.

## Phase 1 — Private memory

1. Open **Memory**. Save a goal, skill or project for 7, 30 or 90 days. Limit it to one circle if needed. Up to 24 details can be saved per account.
2. Pick Neutral, Warm, Direct or Professional in **Writing preferences**. Template drafting works without a model. The optional local drafting model gets the tone, intent and text you type. The server appends selected details after generation. The saved memory store is never sent to the model.
3. On **Canvas**, check Twin assistance and expand **Include saved details**. Choose up to three. By default none are selected. Read the preview before approving. Current and future members of that circle can see the included details after publication.
4. Edit or forget a memory to remove linked pending drafts. Pausing disables tone and memory use and removes pending drafts containing selected details. It leaves discovery settings alone. Editing restarts the selected retention period. Expiry blocks use immediately. Expired rows are purged when the memory dashboard loads or a card is saved.
5. Export your dashboard as JSON or clear memories, tone and memory history. History contains action names and times for up to 25 actions over 30 days. Published posts and previously exported copies or backups are separate. Remove a published post using Canvas if needed.

Memory is explicit. The app does not learn a style or extract personal facts from chat. SQLite files and exports contain plaintext. Keep them private, use test data, and do not commit them. Login and registration share a local limit of 30 attempts per client IP per minute. Shared Redis mode also limits authenticated API requests.

### Upgrade and recovery

The server initializes the original schema and applies numbered migrations automatically. Before upgrading an existing local database, stop the server and create a backup. For example, from the repository root with the virtual environment active, run

```sh
python storage.py twinstagram.sqlite before-upgrade.sqlite
```

To restore into a fresh database, run

```sh
python storage.py before-upgrade.sqlite recovered.sqlite
```

The utility refuses to overwrite files, checks database integrity and foreign keys, and removes active sessions from the copy. Set `TWIN_DB` to the recovered file before restarting the server. For PowerShell use `$env:TWIN_DB="recovered.sqlite"`. Verify the restored data before retiring the original. Snapshots contain private records and require separate secure storage and retention controls.

## Run on your computer

Use Python 3.12. From the repository root in Windows PowerShell, run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

On macOS or Linux use

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open [Twinstagram](http://localhost:8000) in a browser. No frontend build or cloud keys are required. Use local test credentials. The SQLite database persists across restarts.

## Try the full flow

1. Create an account and start a circle called Builders. Choose Request, enter Kannada as the topic and write a short request for caption feedback.
2. Check Twin assistance, preview the exact text and approve it. Go to Circles and copy the invitation.
3. Open that link in a private browser window on the same machine. Register a different account and join the circle.
4. Publish an Offer with the same topic. The matching request gets a badge. Request an introduction from that card.
5. In the first window, open Inbox and accept the request. Open chat and send a message. Open the accepted chat in the second window. New messages appear while the conversation is open.

## Twin discovery

Open **Twin** after joining a circle. Enter topics under “I’m looking for” to see offers, and “I can offer” to see requests. For the example above, enter Kannada under “I can offer” in the second account. Choose a single circle or all current and future circles. Save, then request an introduction from a suggestion. The author still has to accept before chat opens.

- Discovery reads up to 500 recent eligible posts from the past 30 days on opening or refreshing Twin. It skips unpublished posts, your posts, hidden posts and introductions you have already requested. It does not send messages automatically.
- Unicode-normalized matching checks topics and post text. Exact topics rank first, then direct matches, total matches and recency. Results show one post per person and up to five people. Regular results and alerts use a small shared vocabulary in related.py. For example, “machine learning” can match “ML” and “Kannada” can match “ಕನ್ನಡ”. Cards show the alternate wording. Abbreviations may be ambiguous and language coverage is limited.
- Your topics and hidden post IDs are stored in SQLite and scoped to your account. Hide dismisses one post. Restore brings all hidden posts back into consideration. Pausing persists through edits. Discovery stops 30 days after saving. Forget removes the preferences and hidden list. Expiry alone leaves the settings available to renew.
- Existing databases get the new tables when the server starts.

### Optional semantic search

For the local development server, install a local embedding model in Ollama. For example, run `ollama pull embeddinggemma` and set `$env:TWIN_EMBED_MODEL="embeddinggemma"` in PowerShell or `export TWIN_EMBED_MODEL=embeddinggemma` in a POSIX shell before starting the API. This setting is separate from TWIN_MODEL. Use only a locally served model.

Save topics and choose **Find related topics** on Twin. This sends saved preference labels and eligible post topics to the server’s loopback [Ollama embedding API](https://docs.ollama.com/api/embed). No post bodies, messages or user handles are included in the embedding request. Vectors are discarded after the request.

Each search considers up to 64 recent unmatched posts within the regular 500-post window. It compares requests with skills you offer and offers with topics you seek. Up to three additional authors appear separately. The initial cosine cutoff of 0.78 is heuristic and needs evaluation on the selected model. Treat suggestions as possibilities. Failed or malformed model responses leave regular results available. Model search never runs automatically during publication or alert generation. The automated suite uses synthetic embedding responses.

### Optional match alerts

Save your topics and choose **Enable alerts** on Twin. When another member approves a new matching post, the server records its ID for you even if your browser is closed. Reopen the app or refresh to see the unread badge. The five most recent unread posts appear first. **Mark seen** removes an alert while keeping the post eligible for regular discovery.

Alerts are in-app only. They do not send email, push notifications or introductions. Pause suspends new alerts and hides existing ones. Turning alerts off or saving topics clears unread alerts. Forgetting your topics also removes the subscription. The server checks circle membership, scope, expiry, hidden posts and requested introductions before displaying alerts. Only the last 30 days are shown.

Local mode matches immediately. Staging queues alert jobs in the publication transaction and processes them with a separate worker.

## How it works

- Semantic HTML, responsive CSS and browser JavaScript modules use same-origin JSON endpoints served by FastAPI. SQLite holds accounts, hashed sessions, memberships, posts, introductions and messages. See [schema.sql](schema.sql).
- The separate Canvas badge uses opposite Request and Offer intents with the same topic in one circle. SQLite lower() provides ASCII case folding. There is no semantic model for matching.
- Drafts are private until the author approves. Assistance uses a labeled question template by default. To use Ollama, start a local model server and set TWIN_MODEL to an installed local model tag before launching the API. The adapter sends the preferred tone, post type and typed text to the local generation endpoint. No chat context is included.
- The invite is a reusable bearer link until its owner rotates it. Future members see previous posts. Removing a post also removes its dependent introductions and chats.
- Canvas shows the latest 20 posts per circle. Chat opens with the last 100 messages and streams updates over a WebSocket.

## Verify

Install Node 22+ for frontend checks. Run `python check.py` inside the virtual environment with port 8123 free. This runs the API tests, checks JS syntax and exercises two clients against a disposable API using DOM substitutes. It does not test browser rendering. Run `python -m unittest -v` for just the Python tests.

## Phase 3 · Identity and moderation

Open **Safety** to manage authenticator codes, passkeys, linked sign-ins, devices, blocks, appeals and account data. See the [setup and verification guide](ops/TRUST.md) before enabling providers or assigning moderation rights.

## Scope

Use sample data for local and staging checks. Invitations point back to the current origin. Standard messages and attachments are readable on the server. Abandoned drafts remain in the database. Account recovery requires a previously saved recovery code. Reviewed end-to-end encryption remains pending. Before public hosting, complete the independent assessment, review authorization and storage retention, and validate HTTPS, backups, scaling and access controls on the target infrastructure.

## Phase 4 · Social feed and community events

1. Create an account and a circle. Share its private invitation with a second person. Joining grants access to prior circle posts.
2. Open **People** to edit your display name and bio, follow a member or request friendship. These relationships only affect ranking. Each person must still belong to the audience circle.
3. In **Feed**, choose **Event**, pick the audience and enter a future time in your local time zone. Publish and use **Copy link**. Members can RSVP until the start time. A post link never grants membership.
4. **For you** puts friends before followed accounts, then everyone else. **Latest** orders by publication time. Each view shows up to 15 results from 300 recent eligible posts. Search names, circles, text or an exact hashtag. Trends count posts over seven days in that view.
5. Use **Collection** to file a post in one private collection at a time. Stories are text only. They expire after 24 hours, cannot be saved and are purged on the next social feed request. Existing screenshots and database backups can outlast expiry.
6. Select the language and theme in the header. Navigation, social controls and key onboarding fields support English, Kannada and Hindi. Some older screens, prompts and server errors remain in English. Theme and language preferences stay in the current browser.

Run `python check.py` locally. With Playwright installed, run `CHROMIUM=/path/to/chrome python ops/social_check.py` for a desktop and emulated 360px mobile Chromium flow. Test real iOS and Android devices and assistive technologies before public rollout.

## Phase 5 · Live conversations

Open **Inbox** in two signed-in windows. Choose a shared circle for group chat or accept an introduction for direct chat. Membership grants access to earlier group messages. Removing a member deletes that person's group messages and prevents subsequent access. Deleting the source post removes its direct thread. Copies already downloaded to a device remain there.

- The active room uses an authenticated, same-origin WebSocket. The server reads committed changes about once a second and checks the session and audience on each pass. Reconnect requests use the last displayed sequence number and fetch batches of 100. Repeating a send with the same client ID returns the original sequence. Reloading the whole page starts a new visit with the latest 100 items.
- A typing indication expires after four seconds. Read receipts are optional for each visit. The latest shared position remains until cleared. A receipt requires the conversation to be focused and scrolled to the end.
- Attach a PNG, JPEG, PDF, plain text, WebM, MP4 or Ogg file up to 2 MiB. Voice recording stops after one minute. Attachments are stored in the database and checked against room access on download. They are unscanned. Use trusted test files until scanning and storage quotas are deployed.
- **On-device help** uses up to 20 recent messages for a recap or the latest incoming text for a reply draft. If a compatible browser model is already available, the browser runs it locally. Otherwise the tab selects excerpts or suggests a template. No chat text goes to a remote AI API. Review each suggestion before sending.

### Private text preview

In a direct chat, open **Private text**, create a random recovery key and save it privately. Give your partner the key through a separate trusted channel. Both devices must paste it, unlock and compare fingerprints independently before use. To recover protected messages on a new device, reopen the conversation and unlock with the same key. Losing the only copy loses access. Never paste the key into a message.

The browser uses Web Crypto AES-GCM with a random IV per text and binds the conversation, author and client message ID. The key stays in tab memory while unlocked. Standard messages, files, calls, group messages, sender and timing metadata are outside this protection. Anyone holding the shared key can impersonate a participant. The fingerprint identifies the shared secret. Device identity remains unverified. This experiment lacks independent review, device identity verification, automatic rotation and forward secrecy. Use sample data only.

### Calls and notifications

Both participants must have the direct conversation open. Choose **Audio call** or **Video call**. The recipient must answer before granting microphone or camera access. Closing the chat stops capture. WebRTC uses direct connectivity by default. For calls across restrictive networks, set TWIN_ICE_SERVERS to a JSON array of browser ICE server settings. These settings are visible to participants. Use short-lived relay credentials. Signaling is stored for delivery with a 40-second lifetime and expired rows are purged on subsequent signaling.

Web Push is opt-in and requires HTTPS or localhost. Configure TWIN_VAPID_PUBLIC (base64url), TWIN_VAPID_PRIVATE (server-only VAPID key) and TWIN_VAPID_CONTACT (mailto URI) before enabling it in Inbox. Supported push hosts are listed in live.py. The service worker shows only “New activity”. Delivery is best effort and subscriptions expire with the session. SQLite to PostgreSQL transfer excludes temporary signaling and push endpoints.

Run `python check.py` and `CHROMIUM=/path/to/chrome python ops/live_check.py` with Playwright installed. The latter uses disposable accounts, virtual media devices and a network interface that permits WebRTC. Verify real push delivery, relay connectivity and cross-device media on staging before rollout.
