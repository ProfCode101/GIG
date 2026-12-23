# Job chat

Run `alembic upgrade head` (migration 0013) and restart the backend. Existing hired
jobs get conversations; new conversations are created in the same transaction as
hiring. The job workspace shows chat for both participants. Only the client and
the hired worker can fetch history, request tickets, connect, and send.

Chat is writable while assigned or in progress. It becomes read-only when the
worker submits completed work, or when the job is cancelled, disputed or closed.
Completion permanently closes sending even if the job later returns to in-progress;
history remains available. This implements “work is done” as worker submission,
rather than waiting for client approval. Messages are never deleted on completion.

The frontend requests a ticket with its existing bearer token via
`POST /chat/jobs/{job_id}/ticket`. Tickets are random, stored only as hashes,
conversation-scoped, expire within 60 seconds, and are consumed exactly once.
The WebSocket route is `/chat/jobs/{job_id}/ws`. The browser passes protocols
`chat` and `ticket.<opaque-ticket>`; the server selects `chat`. No reusable bearer
or ticket is placed in the URL/access log. Do not enable logging of authentication
or WebSocket protocol headers at a reverse proxy.

Set `CHAT_ALLOWED_ORIGINS` to comma-separated frontend origins (defaults include
localhost and 127.0.0.1 on port 5173). Production must use HTTPS/WSS and the proxy
must forward Upgrade, Connection and Sec-WebSocket-Protocol headers. Vite's /api
proxy enables WebSocket forwarding. VITE_API_URL can instead point to a backend.

Connections recheck active accounts, password-change revocation, original login
expiry and conversation membership each poll. The frontend closes the connection
when chat unmounts (including navigation away after logout). The existing auth
system does not globally revoke bearer tokens on logout; it removes them locally.

Text messages are persisted before acknowledgement. Client UUIDs make retries
idempotent. Sender identity always comes from the consumed ticket. A job row lock
serializes sending against completion. Message size is limited to 5000 characters,
frames to 24000 characters, and sends to 20 per 10 seconds per connection. Moderation
hides are respected in history. Attachments/read receipts are outside this change.

History uses `GET /chat/jobs/{job_id}?before=<seq>` for older pages (100 max).
WebSocket delivery tails PostgreSQL by sequence every second with short sessions;
there is no process-local room registry. This supports separate backend processes
without Redis, at the cost of database polling. At larger scale replace polling
with a broker or PostgreSQL notifications. Reconnect fetches history, and pending
messages can be retried safely using the same UUID. Chat text renders as plain text.
