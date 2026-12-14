# shurjoPay sandbox job funding

No merchant account is needed. The adapter defaults to the public sandbox username
`sp_sandbox`, password `pyyk97hu&6u6`, and prefix `NOK` published at:
https://web2.shurjopay.com.bd/frontend-developers/integration-howto
API reference: https://web2.shurjopay.com.bd/frontend-developers/direct-integration-with-api

## Run

1. Apply the existing database migrations: `alembic upgrade head`. No additional
   payment tables are needed.
2. The sandbox credentials work by default. Optional overrides in backend/.env are
   `SHURJOPAY_USERNAME`, `SHURJOPAY_PASSWORD`, and `SHURJOPAY_PREFIX`.
3. Set `PAYMENT_BACKEND_URL` to the backend URL reachable by the customer's browser
   (default http://localhost:8000). Set `PAYMENT_FRONTEND_URL` to the frontend origin
   (default http://localhost:5173). Restart the backend after configuration changes.
   For a remote demo use publicly reachable URLs. A server IPN listener is not part
   of this integration; shurjoPay redirects the browser with `order_id`.
4. Create a task and select **Fund this job**, or select a job under **Your job
   funding** on the dashboard. The page displays the checkout total and redirects
   to shurjoPay sandbox. Complete a simulated payment there.
5. The backend verifies the returned order with shurjoPay before funding the job.
   If the browser return was missed, use **Check with payment gateway** on the
   funding page. Automatic page polling reads local status only.

## Records and verification

The backend obtains a token using `/get_token`, initiates `/secret-pay`, stores
`sp_order_id` in `payments.aggregator_session_id`, then calls `/verification`.
The merchant order ID (prefix plus local payment UUID) is saved as the payment's
idempotency key. Verification must match both order IDs, exact BDT amount and
`sp_code=1000`. Callback data alone cannot mark a job funded.

Successful verification atomically records the payment, balanced ledger entries,
held escrow budget, job funded status and receipt. Repeated returns do not repeat
money postings. Confirmed decline (`1001`) or cancellation (`1002`) permits retry;
unknown statuses and ambiguous initiation timeouts stay pending to prevent duplicate
charges. A checkout with a stored URL can be resumed before its local expiry.

Old SSLCommerz sandbox records are retained. Their checkout URLs cannot be resumed
through this adapter. An existing pending SSLCommerz attempt must be reconciled or
cancelled administratively before a new attempt; a new test job can be used instead.
No old gateway is contacted by this implementation.

Late payments for closed jobs create refund liabilities for manual review and sandbox
settlement. A second successful charge against an already-funded escrow requires manual
review because of the existing one-success constraint. Sandbox records represent
simulated funds, never real money.

## Checks

Backend: `.venv/bin/python -m pytest tests/payments -q`
Frontend: `npm run build` and `npm run lint`

End-to-end funding requires a running PostgreSQL database and sandbox connectivity.

## Escrow lifecycle

Apply migration `0010_explicit_escrow_approval` with `alembic upgrade head`.
The dashboard lists owned jobs for clients and hired jobs for workers. Open a job's
workspace to perform the next role-specific action:

- Client: hire a verified worker from pending applications. The agreed bid is
  reserved and any lower-bid difference is immediately refunded in simulation.
- Worker: start work, then submit a nonempty completion note for client review.
- Client: review the note and approve to release funds. The snapshotted commission
  is allocated to platform revenue and the remainder to worker earnings.
- Worker: withdraw the released earnings once per job using a simulated payout.
- Client: cancel a funded or assigned job before work starts to simulate refunding
  its remaining budget. Gateway charges are excluded. Pending refund liabilities
  (including late-payment refunds) can also be settled with **Simulate refund**.

This sandbox uses immediate earnings availability instead of the production payout
hold. Completion requires explicit client approval: no automatic release is
scheduled. Work submission currently uses a completion note, without file uploads.
Frozen or disputed escrows cannot be completed/released/withdrawn through these
endpoints. Opening/resolving disputes is outside this change.

Refund and payout success are LOCAL SIMULATIONS, identified by `SIMULATED-` gateway
references and fictional payout destinations. They do not call shurjoPay refund or
payout services and never transfer real money. Existing sandbox collection still
uses shurjoPay's actual checkout and verification endpoints. Cancellation after work
starts is blocked to protect worker earnings; it requires a separate dispute process.
All changes lock the job and escrow and commit accounting and statuses atomically.
Repeated approvals, cancellations and withdrawals cannot duplicate movements.

## Demo verification access

With `VERIFICATION_DEMO_ENABLED=1`, completing the existing email, ID confirmation,
face-match and liveness demo satisfies identity checks for browsing, applications,
offer management and worker hiring. The same policy drives profile verification
badges. It does not change the account's permanent verification fields. Active
account and client/worker role restrictions still apply. Demo results remain in
the existing short-lived, process-local verification store; repeating the demo may
be necessary after expiry or backend restart. Migration `0011_demo_verification_access`
allows application SQL checks to use a transaction-local demo identity marker set
only by the backend after inspecting that server-owned state.
