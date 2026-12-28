# Cross-platform beta release

Keep admission paused during rollout. Install the backend first, then the clients. Retain the [private beta gates](PHASE23.md). This release does not enroll users or enable payments.

## Phase 25 · Web navigation and Twin dashboard

Use **Go to…** or Ctrl/Cmd+K, type part of a section name and press Enter. Escape closes the dialog. The Twin page combines discovery status, matches, permissions and a shortcut to the daily brief. Opening Pocket, Orbit or Support provides direct links back to the main workspace. The system appearance option follows OS changes. Test light and dark modes at 360px and on a desktop. Check keyboard navigation, visible focus, the active section and unsaved form behavior before release. Changing sections can discard unsaved form input.

## Phase 26 · Android and iOS

Run npm ci and npm run check in mobile using Node 22. Follow the [device setup](BETA.md) for physical builds and push credentials. On both platforms use separate synthetic accounts to verify the following.

- Create a private memory with a selected circle. Start a daily offer or request brief. Rate a result, clear ratings, stop the brief and verify deletion from the web account. Try a disabled model and a paused Twin. See [brief permissions](PHASE24.md).
- Publish an offer with a photo and alt text. Review the preview, then approve or discard. Verify visibility from inside and outside the circle.
- Search latest and personal feeds, save a post, RSVP and open the attending list. Switch between Kannada, Hindi and English. Some explanations and confirmation dialogs remain English.
- Confirm expired sign-in returns to login. Check airplane mode, touch targets, screen reader focus, keyboard avoidance, large fonts and device rotation. Native network actions require connectivity. The offline notebook is separate.

## Phase 27 · Discussions and feed performance

Preview queries return up to 20 visible comments per post with the total count. The native feed initially shows three of those comments. The next-page endpoint uses both creation time and comment ID to order ties. Test simultaneous replies, blocking, deletion and removal from a circle before fetching the next page. Reaction and attendance counts are aggregated by the database. The query can still scan many records for popular posts. Benchmark with representative data before increasing limits.

## Phase 28 · Feedback and privacy

**Clear ratings** removes hidden and helpful votes, clears prior recommendations and schedules local ranking again. The brief permission and original expiry remain. **Stop brief** removes the permission as well. Ratings outside the current candidate window are removed at refresh. Shared terms are shown only inside the owner's brief. Semantic runs require separate confirmation. Automated messages and remote model execution remain separate permissions.

## Phase 29 · Reliability and rollout

The browser revalidates public UI assets. Private data stays outside the offline shell. Reload Pocket while connected to install the updated service worker. Simulate network loss during chat, switch rooms, then reconnect. Check that only the current room receives new messages. Run python check.py, ops/beta_check.py, ops/pocket_check.py, ops/social_check.py and the PostgreSQL integration workflow on isolated data.

The strict cohort gate now requires twinstagram_pending_invites. An overbooked result means accounts plus valid unused invitations exceed the configured cap. Revoke surplus invitations before distributing more. Invitations still do not reserve seats. Upgrade metrics producers before using the new gate. A passing check does not substitute for physical device acceptance, live provider tests, security review or release approval.
