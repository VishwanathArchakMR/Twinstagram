# Orbit pilot

Use two test accounts in one private circle. Run the app as usual on localhost or HTTPS. Web Crypto and WebXR need secure contexts. The pilot has no public ledger, payment, token transfer or third-party login.

## Room and scene

1. Open Orbit on each account and join the same circle. Move to a square, choose a color and wave. Check the peer list and the dot counts on the 2D grid. Use Tab and Enter to navigate without a mouse.
2. Pin a short text card. Only the author controls its export, archive, connections and deletion. Each member can retain 20 cards per circle including receipts.
3. Use Show 3D and rotate the board. Low-poly avatars reflect explicit user gestures. Each square renders up to four figures. The list includes all visible participants. The 2D controls handle every operation. Compatible WebXR devices may view the scene in AR or VR. Test permissions, tracking, exit, comfort, and the return to 2D on hardware before wider use. No camera imagery, headset poses or microphone audio are sent to Twinstagram.
4. Leave and check that the peer list updates. A session streams changes over a WebSocket, falls back to four-second refreshes and renews presence roughly every 16 seconds. Presence expires after 60 seconds without renewal. A new device joining as the same member replaces that member's earlier presence. Blocked pairs cannot see one another's room content. Previously copied information stays with its recipients. Removing a member removes their cards, proposals and vote rows.

## Signed card exchange

Sign a card in the browser. Each signature uses a new P-256 key pair. Only the public key and signature travel with the card. The private key is discarded after signing. The did:jwk identifier represents this one key. It provides no persistent identity recovery, account login or independent proof of authorship or copyright.

Export JSON and keep it private. The format twinstagram.card.v1 contains id, circle, owner, cell, body, did and signature. The signed bytes are UTF-8 compact JSON for the ordered array [format, id, circle, owner, cell, body, did]. The identifier suffix is the unpadded base64url JSON public JWK. The signature is an unpadded base64url encoding of the 64-byte ECDSA P-256 SHA-256 signature in Web Crypto format. The server verifies the signature and compares the package with its current record. Anyone who already has a copy can still validate the mathematical signature offline.

Use Verify file before Archive. Archiving clears the active text and signature from the card row, keeps a digest and metadata, and revokes all connections. Restore requires the matching signed JSON, the original owner and the original circle. An edited file fails. Withdraw proof removes the current attestation and revokes keys. Erase deletes the record including any restore receipt. Backups follow the operator's retention policy.

## Connected service

Choose Connect service on your own signed card and enter a name. Give the displayed secret only to the intended trusted client. The name is a label. Any holder can use the key. Configure the client to GET /api/connected-card over HTTPS with an Authorization header using the Bearer scheme. Never put a key in a URL, diagnostic log or source file.

The client receives one signed card including the author's handle and circle ID. There is no access to other cards, voting, membership or writes. The server retains a digest of the secret. Keys expire within one hour or sooner on session expiry. Revoking a service, signing out of its issuing session, removing membership, withdrawing proof, archiving or erasing stops future reads. Existing downloads cannot be recalled. A member can leave the room and return to manage connections. Restore and migration exclude live grants and presence.

## Advisory decisions

A member may open up to three concurrent proposals per circle. Each eligible member can cast or replace one yes or no vote. After two distinct votes the proposer may close the poll. The circle sees the original question, proposer, closing time, totals and outcome. A strict yes majority adopts the proposal. A tie preserves the status quo. No permissions, spending or policy change happens automatically. Individual choices are stored by account and are visible to the database operator. The room shows only your own selection and the final totals. The frozen tally survives a voter leaving. The proposal is removed if the proposer loses circle membership.

## Automated checks

Run `python check.py` and `python ops/orbit_check.py` with Playwright Chromium installed. Use CHROMIUM to select an executable or WEBKIT=1 for WebKit. The disposable browser flow uses two accounts, exports and restores text, revokes a reader and confirms a two-vote decision. The PostgreSQL integration job checks two API processes against the same room. The recovery drill checks board data counts and confirms restored sessions have no live Orbit access.
