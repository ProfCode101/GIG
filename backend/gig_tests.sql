-- GIG schema end-to-end tests. Run after gig_schema.sql:  psql -v ON_ERROR_STOP=1 -f gig_tests.sql
\set ON_ERROR_STOP on
\pset pager off
SET search_path = gig, public;

-- helper: statement must fail with a message matching the pattern
CREATE OR REPLACE FUNCTION public.expect_error(p_sql text, p_pattern text) RETURNS text LANGUAGE plpgsql AS $$
BEGIN
  BEGIN
    EXECUTE p_sql;
  EXCEPTION WHEN OTHERS THEN
    IF SQLERRM ~ p_pattern THEN RETURN 'ok: ' || left(SQLERRM, 70); END IF;
    RAISE EXCEPTION 'wrong error for [%]: %', p_sql, SQLERRM;
  END;
  RAISE EXCEPTION 'expected error % but statement succeeded: %', p_pattern, p_sql;
END $$;
CREATE OR REPLACE FUNCTION public.assert_ok(p_ok boolean, p_what text) RETURNS text LANGUAGE plpgsql AS $$
BEGIN IF p_ok IS DISTINCT FROM true THEN RAISE EXCEPTION 'CHECK FAILED: %', p_what; END IF; RETURN 'ok: ' || p_what; END $$;
GRANT EXECUTE ON FUNCTION public.expect_error(text, text), public.assert_ok(boolean, text) TO PUBLIC;

-- ---------- fixtures (superuser) ----------
INSERT INTO gig.users (full_name, email, mobile_e164, status, verification_status, verified_at, mobile_verified_at) VALUES
 ('Rahim Client',  'client@gig.test',  '+8801711111111', 'active', 'verified', now(), now()),
 ('Karim Worker',  'worker1@gig.test', '+8801722222222', 'active', 'verified', now(), now()),
 ('Selim Worker',  'worker2@gig.test', '+8801733333333', 'active', 'verified', now(), now()),
 ('Admin Nadia',   'admin@gig.test',   '+8801744444444', 'active', 'verified', now(), now()),
 ('Outsider Omar', 'out@gig.test',     '+8801755555555', 'active', 'verified', now(), now()),
 ('Unverified U',  'unv@gig.test',     '+8801766666666', 'active', 'not_submitted', NULL, now());
SELECT id AS c  FROM gig.users WHERE email = 'client@gig.test'  \gset
SELECT id AS w1 FROM gig.users WHERE email = 'worker1@gig.test' \gset
SELECT id AS w2 FROM gig.users WHERE email = 'worker2@gig.test' \gset
SELECT id AS adm FROM gig.users WHERE email = 'admin@gig.test'  \gset
SELECT id AS o  FROM gig.users WHERE email = 'out@gig.test'     \gset
SELECT id AS unv FROM gig.users WHERE email = 'unv@gig.test'    \gset
INSERT INTO gig.client_profiles (user_id) VALUES (:'c'), (:'unv');
INSERT INTO gig.gig_worker_profiles (user_id) VALUES (:'w1'), (:'w2'), (:'unv');
INSERT INTO gig.staff_roles (user_id, role) VALUES (:'adm', 'admin');
SELECT id AS cat FROM gig.categories WHERE slug = 'plumbing' \gset
SELECT id AS area FROM gig.areas WHERE slug = 'dhanmondi' \gset

-- helper to create + fund a job, returns via \gset
\set fund 'SET ROLE gig_app; SELECT set_config(''app.user_id'', :''c'', false); SELECT gig.create_job(:cat, ''Fix kitchen sink leak'', ''Leaking pipe under the sink'', 150000, 2, ''days'', now() + interval ''3 days'', false, :area, ''House 12, Road 5'', ''near the mosque'') AS job \\gset'

\echo '=== 1. create job, checkout, payment ==='
SET ROLE gig_app; SELECT set_config('app.user_id', :'c', false);
SELECT gig.create_job(:cat, 'Fix kitchen sink leak', 'Leaking pipe under the sink', 150000, 2, 'days',
                      now() + interval '3 days', false, :area, 'House 12, Road 5', 'near the mosque', '{}') AS job1 \gset
SELECT gig.start_checkout(:'job1', 'chk-1', 'sess-1') AS pay1 \gset
SELECT assert_ok(gig.start_checkout(:'job1', 'chk-1') = :'pay1', 'retried checkout returns the same payment');
SELECT assert_ok(amount_poisha = 153000 AND gateway_charge_poisha = 3000, 'client pays budget + 2% gateway charge')
  FROM gig.payments WHERE id = :'pay1';
SELECT expect_error(format('SELECT gig.apply_to_job(%L, ''hi'', 100000, 1, ''days'')', :'job1'), 'GIG_NOT_A_WORKER|GIG_JOB_NOT_OPEN');
RESET ROLE; SET ROLE gig_system;
SELECT gig.confirm_payment(:'pay1', 'AGG-TXN-1', 'bkash', 3000);
SELECT gig.confirm_payment(:'pay1', 'AGG-TXN-1', 'bkash', 3000);   -- duplicate webhook: no-op
RESET ROLE;
SELECT assert_ok(status = 'funded', 'job funded') FROM gig.jobs WHERE id = :'job1';
SELECT assert_ok(status = 'held' AND held_poisha = 150000, 'escrow holds the budget only') FROM gig.escrows WHERE job_id = :'job1';

\echo '=== 2. apply (lower bid), reveal rule before hire ==='
SET ROLE gig_app; SELECT set_config('app.user_id', :'w1', false);
SELECT gig.apply_to_job(:'job1', 'I am a plumber with 5 years experience', 120000, 1, 'days') AS p1 \gset
SELECT assert_ok((SELECT count(*) FROM gig.job_addresses WHERE job_id = :'job1') = 0, 'applicant cannot see the address');
SELECT assert_ok((SELECT count(*) FROM gig.job_counterpart_contact(:'job1')) = 0, 'applicant cannot see client phone');
SELECT expect_error(format('SELECT gig.apply_to_job(%L, ''again'', 100000, 1, ''days'')', :'job1'), 'proposals_one_active_per_worker');
SELECT expect_error(format('SELECT gig.apply_to_job(%L, ''call me 01712345678'', 100000, 1, ''days'')', :'job1'), 'GIG_CONTACT_DETAILS_NOT_ALLOWED|proposals_one_active');
SELECT set_config('app.user_id', :'w2', false);
SELECT expect_error(format('SELECT gig.apply_to_job(%L, ''call ০১৭১২-৩৪৫ ৬৭৮'', 140000, 2, ''days'')', :'job1'), 'GIG_CONTACT_DETAILS_NOT_ALLOWED');
SELECT expect_error(format('SELECT gig.apply_to_job(%L, ''too much'', 160000, 2, ''days'')', :'job1'), 'proposals_check|check constraint');
SELECT gig.apply_to_job(:'job1', 'Available tomorrow morning', 150000, 2, 'days') AS p2 \gset
SELECT set_config('app.user_id', :'unv', false);
SELECT expect_error(format('SELECT gig.apply_to_job(%L, ''x'', 100000, 1, ''days'')', :'job1'), 'GIG_VERIFICATION_REQUIRED');
SELECT set_config('app.user_id', :'c', false);
SELECT assert_ok((SELECT count(*) FROM gig.v_job_proposals_received WHERE job_id = :'job1') = 2, 'client sees 2 proposals');
SELECT expect_error(format('UPDATE gig.jobs SET status = ''assigned'' WHERE id = %L', :'job1'), 'permission denied');

\echo '=== 3. hire lower bid: partial refund, others rejected, chat opens ==='
SELECT gig.hire_proposal(:'p1');
RESET ROLE;
SELECT assert_ok(e.held_poisha = 120000 AND e.refunded_poisha = 30000 AND e.agreed_price_poisha = 120000, 'lower bid refunded at hire')
  FROM gig.escrows e WHERE job_id = :'job1';
SELECT assert_ok(reason = 'lower_bid_difference' AND amount_poisha = 30000, 'refund row created') FROM gig.refunds WHERE job_id = :'job1';
SELECT assert_ok(status = 'rejected' AND rejection_reason = 'another_worker_hired', 'other applicant rejected') FROM gig.proposals WHERE id = :'p2';
SELECT assert_ok(status = 'assigned' AND start_by_at > now() + interval '71 hours', 'assigned with 3-day start deadline') FROM gig.jobs WHERE id = :'job1';
SET ROLE gig_app; SELECT set_config('app.user_id', :'w1', false);
SELECT assert_ok((SELECT count(*) FROM gig.job_addresses WHERE job_id = :'job1') = 1, 'hired worker sees address');
SELECT assert_ok((SELECT mobile_e164 FROM gig.job_counterpart_contact(:'job1')) = '+8801711111111', 'hired worker sees client phone');
SELECT expect_error('SELECT mobile_e164 FROM gig.users LIMIT 1', 'permission denied');
SELECT set_config('app.user_id', :'w2', false);
SELECT assert_ok((SELECT count(*) FROM gig.job_addresses WHERE job_id = :'job1') = 0, 'rejected applicant still cannot see address');
SELECT expect_error(format('SELECT gig.withdraw_proposal(%L)', :'p1'), 'GIG_NOT_YOUR_PROPOSAL');
SELECT set_config('app.user_id', :'w1', false);
SELECT expect_error(format('SELECT gig.withdraw_proposal(%L)', :'p1'), 'GIG_ONLY_PENDING_CAN_BE_WITHDRAWN');

\echo '=== 4. chat: parties only, append-only, content flag ==='
SELECT id AS conv1 FROM gig.conversations WHERE job_id = :'job1' \gset
INSERT INTO gig.messages (conversation_id, job_id, kind, sender_user_id, body) VALUES (:'conv1', :'job1', 'text', :'w1', 'Coming at 10am');
SELECT set_config('app.user_id', :'c', false);
INSERT INTO gig.messages (conversation_id, job_id, kind, sender_user_id, body) VALUES (:'conv1', :'job1', 'text', :'c', 'ok, can I pay you on bkash directly?');
SELECT expect_error(format('INSERT INTO gig.messages (conversation_id, job_id, kind, sender_user_id, body) VALUES (%L, %L, ''text'', %L, ''spoof'')', :'conv1', :'job1', :'w1'), 'row-level security');
SELECT expect_error(format('UPDATE gig.messages SET body = ''x'' WHERE job_id = %L', :'job1'), 'permission denied');
SELECT set_config('app.user_id', :'o', false);
SELECT assert_ok((SELECT count(*) FROM gig.messages WHERE job_id = :'job1') = 0, 'outsider sees no messages');
SELECT expect_error(format('INSERT INTO gig.messages (conversation_id, job_id, kind, sender_user_id, body) VALUES (%L, %L, ''text'', %L, ''hi'')', :'conv1', :'job1', :'o'), 'row-level security');
SELECT set_config('app.user_id', :'c', false);
SELECT assert_ok((SELECT count(*) FROM gig.v_workspace_chat WHERE job_id = :'job1') >= 3, 'client sees chat incl. system message');
RESET ROLE;
SELECT assert_ok((SELECT count(*) FROM gig.content_flags WHERE surface = 'chat') = 1, 'off-platform payment message flagged');

\echo '=== 5. work: start, deliver (proof required), revision, resubmit, approve ==='
SET ROLE gig_app; SELECT set_config('app.user_id', :'w1', false);
SELECT gig.mark_in_progress(:'job1');
SELECT expect_error(format('SELECT gig.submit_delivery(%L, ''done'', ''{}'')', :'job1'), 'GIG_DELIVERY_NEEDS_PROOF_FILE');
INSERT INTO gig.files (owner_user_id, purpose, storage_key, original_filename, mime_type, size_bytes)
VALUES (:'w1', 'delivery', 'k/proof1.jpg', 'proof1.jpg', 'image/jpeg', 120000);
RESET ROLE; SELECT id AS f1 FROM gig.files WHERE storage_key = 'k/proof1.jpg' \gset
SET ROLE gig_app; SELECT set_config('app.user_id', :'w1', false);
SELECT gig.submit_delivery(:'job1', 'Pipe replaced', ARRAY[:'f1']::uuid[]);
RESET ROLE;
SELECT assert_ok(status = 'completed' AND auto_release_at > now() + interval '6 days 23 hours', 'completed, auto-release in 7 days') FROM gig.jobs WHERE id = :'job1';
SELECT due_window_seconds AS due1 FROM gig.jobs WHERE id = :'job1' \gset
SET ROLE gig_app; SELECT set_config('app.user_id', :'c', false);
SELECT gig.request_revision(:'job1', 'Still dripping slightly');
RESET ROLE;
SELECT assert_ok(status = 'in_progress' AND auto_release_at IS NULL AND due_window_seconds = :due1 / 2, 'revision: back to in_progress, timer cleared, due window halved')
  FROM gig.jobs WHERE id = :'job1';
INSERT INTO gig.files (owner_user_id, purpose, storage_key, original_filename, mime_type, size_bytes)
VALUES (:'w1', 'delivery', 'k/proof2.jpg', 'proof2.jpg', 'image/jpeg', 120000);
SELECT id AS f2 FROM gig.files WHERE storage_key = 'k/proof2.jpg' \gset
SET ROLE gig_app; SELECT set_config('app.user_id', :'w1', false);
SELECT gig.submit_delivery(:'job1', 'Fixed the joint', ARRAY[:'f2']::uuid[]);
SELECT set_config('app.user_id', :'c', false);
SELECT action, enabled FROM gig.workspace_actions(:'job1') ORDER BY action;
SELECT gig.approve_delivery(:'job1');
RESET ROLE;
SELECT assert_ok(status = 'released' AND commission_poisha = 12000 AND released_to_worker_poisha = 108000, '10% commission on agreed price; worker gets 1080 tk')
  FROM gig.escrows WHERE job_id = :'job1';
SELECT assert_ok(status = 'payment_released', 'job payment_released') FROM gig.jobs WHERE id = :'job1';
SELECT assert_ok(completed_jobs_count = 1, 'worker stats updated') FROM gig.gig_worker_profiles WHERE user_id = :'w1';
SELECT expect_error(format('SELECT gig.release_job(%L)', :'job1'), 'GIG_NOT_RELEASABLE');
SELECT expect_error(format('SELECT gig.post_ledger(''WORKER_RELEASE'', %L, 1, 2, 5)', 'release:' || :'job1'), 'duplicate key');
SELECT * FROM gig.v_release_receipt WHERE job_id = :'job1';

\echo '=== 6. payout hold, clearing, payout, refund settlement (GIG pays fees) ==='
SELECT assert_ok(balance_poisha = 108000, 'earnings pending during hold') FROM gig.ledger_accounts WHERE type = 'worker_pending' AND owner_user_id = :'w1';
UPDATE gig.escrows SET earnings_available_at = now() - interval '1 minute' WHERE job_id = :'job1';
SET ROLE gig_system; SELECT gig.sweep_clear_earnings(); RESET ROLE;
SELECT assert_ok(balance_poisha = 108000, 'earnings withdrawable after hold') FROM gig.ledger_accounts WHERE type = 'worker_payable' AND owner_user_id = :'w1';
INSERT INTO gig.payout_accounts (worker_user_id, destination_type, destination_encrypted, destination_masked, account_holder_name,
                                 is_default, verified_at, usable_after)
VALUES (:'w1', 'bkash', '\x00', 'bKash 017******22', 'Karim Worker', true, now(), now() - interval '1 hour');
SELECT id AS pa FROM gig.payout_accounts WHERE worker_user_id = :'w1' \gset
SET ROLE gig_app; SELECT set_config('app.user_id', :'w1', false);
SELECT expect_error(format('SELECT gig.request_payout(10000, %L, ''po-small'')', :'pa'), 'GIG_BELOW_MIN_PAYOUT');
SELECT expect_error(format('SELECT gig.request_payout(200000, %L, ''po-big'')', :'pa'), 'ledger_accounts_check|check constraint');
SELECT gig.request_payout(100000, :'pa', 'po-1') AS po1 \gset
SELECT assert_ok(gig.request_payout(100000, :'pa', 'po-1') = :'po1', 'retried payout request is idempotent');
RESET ROLE; SET ROLE gig_system;
SELECT gig.complete_payout(:'po1', 'AGG-PO-1', 1500);
SELECT id AS r1 FROM gig.refunds WHERE job_id = :'job1' \gset
SELECT gig.complete_refund(:'r1', 'AGG-RF-1', 500);
RESET ROLE;
SELECT assert_ok(balance_poisha = 8000, 'worker keeps 80 tk after withdrawing 1000 tk') FROM gig.ledger_accounts WHERE type = 'worker_payable' AND owner_user_id = :'w1';
SELECT assert_ok(balance_poisha = -2000, 'GIG absorbed 15 tk + 5 tk aggregator fees') FROM gig.ledger_accounts WHERE type = 'gateway_charges_absorbed';

\echo '=== 7. reviews: double-blind, ratings cached by trigger ==='
SET ROLE gig_app; SELECT set_config('app.user_id', :'c', false);
SELECT gig.submit_review(:'job1', 5, 'Great work, very tidy', ARRAY['on_time','skilled']);
SELECT set_config('app.user_id', :'o', false);
SELECT assert_ok((SELECT count(*) FROM gig.v_public_reviews WHERE job_id = :'job1') = 0, 'single review hidden (double-blind)');
SELECT set_config('app.user_id', :'w1', false);
SELECT expect_error(format('SELECT gig.submit_review(%L, 4, ''email me at a@b.com'')', :'job1'), 'GIG_CONTACT_DETAILS_NOT_ALLOWED');
SELECT gig.submit_review(:'job1', 4, 'Clear instructions', ARRAY['clear_instructions']);
SELECT set_config('app.user_id', :'o', false);
SELECT assert_ok((SELECT count(*) FROM gig.v_public_reviews WHERE job_id = :'job1') = 2, 'both reviews visible once both submitted');
RESET ROLE;
SELECT assert_ok(rating_avg = 5.00 AND rating_count = 1 AND rating_5 = 1, 'worker rating cached') FROM gig.gig_worker_profiles WHERE user_id = :'w1';
SELECT assert_ok(rating_avg = 4.00 AND rating_count = 1, 'client rating cached') FROM gig.client_profiles WHERE user_id = :'c';
SELECT reviewer_display_name, rating, tags FROM gig.v_public_reviews WHERE job_id = :'job1' ORDER BY rating;

\echo '=== 8. cancel at funded (with applications): full refund, gateway charge kept ==='
SET ROLE gig_app; SELECT set_config('app.user_id', :'c', false);
SELECT gig.create_job(:cat, 'Install ceiling fan', 'One fan in bedroom', 80000, 3, 'hours', now() + interval '2 days', true) AS job2 \gset
SELECT gig.start_checkout(:'job2', 'chk-2') AS pay2 \gset
RESET ROLE; SET ROLE gig_system; SELECT gig.confirm_payment(:'pay2', 'AGG-TXN-2', 'nagad'); RESET ROLE;
SET ROLE gig_app; SELECT set_config('app.user_id', :'w2', false);
SELECT gig.apply_to_job(:'job2', 'I can do it today', 80000, 2, 'hours') AS p3 \gset
SELECT set_config('app.user_id', :'c', false);
SELECT gig.cancel_job(:'job2');
RESET ROLE;
SELECT assert_ok(status = 'cancelled' AND cancellation_reason = 'client_cancelled', 'job cancelled') FROM gig.jobs WHERE id = :'job2';
SELECT assert_ok(status = 'refunded' AND refunded_poisha = 80000, 'full budget refunded') FROM gig.escrows WHERE job_id = :'job2';
SELECT assert_ok(rejection_reason = 'job_closed', 'pending proposal closed') FROM gig.proposals WHERE id = :'p3';

\echo '=== 9. dispute → admin full refund ==='
SET ROLE gig_app; SELECT set_config('app.user_id', :'c', false);
SELECT gig.create_job(:cat, 'Repaint door', 'Front door repaint', 50000, 1, 'days', now() + interval '2 days', true) AS job3 \gset
SELECT gig.start_checkout(:'job3', 'chk-3') AS pay3 \gset
RESET ROLE; SET ROLE gig_system; SELECT gig.confirm_payment(:'pay3', 'AGG-TXN-3', 'visa'); RESET ROLE;
SET ROLE gig_app; SELECT set_config('app.user_id', :'w2', false);
SELECT gig.apply_to_job(:'job3', 'Experienced painter', 50000, 1, 'days') AS p4 \gset
SELECT set_config('app.user_id', :'c', false); SELECT gig.hire_proposal(:'p4');
SELECT set_config('app.user_id', :'w2', false); SELECT gig.mark_in_progress(:'job3');
SELECT set_config('app.user_id', :'c', false);
SELECT gig.report_to_gig(:'job3', 'work_not_done', 'Worker started but left after 1 hour') AS rep3 \gset
RESET ROLE;
SELECT assert_ok(j.status = 'disputed' AND e.status = 'frozen', 'dispute freezes escrow') FROM gig.jobs j JOIN gig.escrows e ON e.job_id = j.id WHERE j.id = :'job3';
SELECT id AS d3 FROM gig.disputes WHERE job_id = :'job3' \gset
SET ROLE gig_admin; SELECT set_config('app.user_id', :'w2', false);
SELECT expect_error(format('SELECT gig.resolve_dispute(%L, ''full_release'', ''x'')', :'d3'), 'GIG_ADMIN_REQUIRED');
SELECT set_config('app.user_id', :'adm', false);
SELECT gig.resolve_dispute(:'d3', 'full_refund', 'Evidence shows the work was not completed');
RESET ROLE;
SELECT assert_ok(j.status = 'cancelled' AND j.cancellation_reason = 'dispute_resolved' AND e.status = 'refunded', 'admin full refund applied')
  FROM gig.jobs j JOIN gig.escrows e ON e.job_id = j.id WHERE j.id = :'job3';

\echo '=== 10. no-show sweep ==='
SET ROLE gig_app; SELECT set_config('app.user_id', :'c', false);
SELECT gig.create_job(:cat, 'Fix tap', 'Bathroom tap', 30000, 1, 'hours', now() + interval '2 days', true) AS job4 \gset
SELECT gig.start_checkout(:'job4', 'chk-4') AS pay4 \gset
RESET ROLE; SET ROLE gig_system; SELECT gig.confirm_payment(:'pay4', 'AGG-TXN-4'); RESET ROLE;
SET ROLE gig_app; SELECT set_config('app.user_id', :'w2', false);
SELECT gig.apply_to_job(:'job4', 'Can come today', 30000, 1, 'hours') AS p5 \gset
SELECT set_config('app.user_id', :'c', false); SELECT gig.hire_proposal(:'p5');
RESET ROLE;
UPDATE gig.jobs SET hired_at = now() - interval '4 days', start_by_at = now() - interval '1 day' WHERE id = :'job4';
SET ROLE gig_system; SELECT assert_ok(gig.sweep_no_show() = 1, 'no-show sweep cancelled 1 job'); RESET ROLE;
SELECT assert_ok(cancellation_reason = 'worker_no_show', 'cancelled as worker_no_show') FROM gig.jobs WHERE id = :'job4';
SELECT assert_ok(status = 'refunded', 'no-show refunded in full') FROM gig.escrows WHERE job_id = :'job4';

\echo '=== 11. auto-release sweep + race safety ==='
SET ROLE gig_app; SELECT set_config('app.user_id', :'c', false);
SELECT gig.create_job(:cat, 'Clean AC', 'Split AC servicing', 100000, 1, 'days', now() + interval '2 days', true) AS job5 \gset
SELECT gig.start_checkout(:'job5', 'chk-5') AS pay5 \gset
RESET ROLE; SET ROLE gig_system; SELECT gig.confirm_payment(:'pay5', 'AGG-TXN-5'); RESET ROLE;
SET ROLE gig_app; SELECT set_config('app.user_id', :'w1', false);
SELECT gig.apply_to_job(:'job5', 'AC technician', 100000, 1, 'days') AS p6 \gset
SELECT set_config('app.user_id', :'c', false); SELECT gig.hire_proposal(:'p6');
SELECT set_config('app.user_id', :'w1', false); SELECT gig.mark_in_progress(:'job5');
INSERT INTO gig.files (owner_user_id, purpose, storage_key, original_filename, mime_type, size_bytes)
VALUES (:'w1', 'delivery', 'k/proof5.jpg', 'proof5.jpg', 'image/jpeg', 1000);
RESET ROLE; SELECT id AS f5 FROM gig.files WHERE storage_key = 'k/proof5.jpg' \gset
SET ROLE gig_app; SELECT set_config('app.user_id', :'w1', false);
SELECT gig.submit_delivery(:'job5', 'Serviced', ARRAY[:'f5']::uuid[]);
RESET ROLE;
UPDATE gig.jobs SET auto_release_at = now() - interval '1 minute' WHERE id = :'job5';
SET ROLE gig_system;
SELECT assert_ok(gig.sweep_auto_release() = 1, 'auto-release sweep released 1 job');
SELECT assert_ok(gig.sweep_auto_release() = 0, 'second sweep finds nothing (no double release)');
RESET ROLE;
SELECT assert_ok(response = 'auto_approved', 'delivery auto-approved') FROM gig.job_deliveries WHERE job_id = :'job5';
SELECT assert_ok(commission_poisha = 10000 AND released_to_worker_poisha = 90000, 'auto-release paid 900 tk') FROM gig.escrows WHERE job_id = :'job5';

\echo '=== 12. hire-window and unpaid-job expiry ==='
SET ROLE gig_app; SELECT set_config('app.user_id', :'c', false);
SELECT gig.create_job(:cat, 'Fix door lock', 'Main door lock jammed', 40000, 1, 'hours', now() + interval '1 day', true) AS job6 \gset
SELECT gig.start_checkout(:'job6', 'chk-6') AS pay6 \gset
SELECT gig.create_job(:cat, 'Never paid', 'Posted but never paid', 40000, 1, 'hours', now() + interval '1 day', true) AS job7 \gset
RESET ROLE; SET ROLE gig_system; SELECT gig.confirm_payment(:'pay6', 'AGG-TXN-6'); RESET ROLE;
UPDATE gig.jobs SET created_at = now() - interval '20 days', deadline_at = now() - interval '9 days',
                    hire_by_at = now() - interval '2 days' WHERE id = :'job6';
UPDATE gig.jobs SET unpaid_expires_at = now() - interval '1 minute' WHERE id = :'job7';
SET ROLE gig_system;
SELECT assert_ok(gig.sweep_hire_window() = 1, 'hire-window sweep cancelled 1 job');
SELECT assert_ok(gig.sweep_unpaid_jobs() = 1, 'unpaid sweep cancelled 1 job');
RESET ROLE;
SELECT assert_ok(cancellation_reason = 'hire_window_expired', 'expired job refunded') FROM gig.jobs WHERE id = :'job6';
SELECT assert_ok(cancellation_reason = 'unpaid_expired', 'unpaid job closed') FROM gig.jobs WHERE id = :'job7';

\echo '=== 13. late payment for a cancelled job → unallocated refund ==='
SET ROLE gig_app; SELECT set_config('app.user_id', :'c', false);
SELECT gig.create_job(:cat, 'Late pay test', 'Cancelled during checkout', 20000, 1, 'hours', now() + interval '1 day', true) AS job8 \gset
SELECT gig.start_checkout(:'job8', 'chk-8') AS pay8 \gset
SELECT gig.cancel_job(:'job8');
RESET ROLE; SET ROLE gig_system; SELECT gig.confirm_payment(:'pay8', 'AGG-TXN-8'); RESET ROLE;
SELECT assert_ok(reason = 'unallocated_payment' AND amount_poisha = 20000, 'late money owed back (budget only)') FROM gig.refunds WHERE job_id = :'job8';

\echo '=== 14. guards: illegal transitions and append-only tables ==='
SELECT expect_error(format('DO $x$ BEGIN PERFORM gig.set_actor(''worker'', %L); UPDATE gig.jobs SET status = ''funded'' WHERE id = %L; END $x$', :'w1', :'job7'), 'GIG_ILLEGAL_JOB_TRANSITION');
SELECT expect_error(format('DO $x$ BEGIN PERFORM gig.set_actor(''admin'', %L); UPDATE gig.jobs SET status = ''payment_released'' WHERE id = %L; END $x$', :'c', :'job7'), 'GIG_ADMIN_REQUIRED');
SELECT expect_error('UPDATE gig.ledger_entries SET amount_poisha = 1', 'GIG_APPEND_ONLY');
SELECT expect_error('DELETE FROM gig.audit_log', 'GIG_APPEND_ONLY');
SELECT expect_error(format('DELETE FROM gig.messages WHERE job_id = %L', :'job1'), 'GIG_APPEND_ONLY');
SELECT expect_error(format('DO $x$ DECLARE t uuid; BEGIN INSERT INTO gig.ledger_transactions (type, idempotency_key, actor) VALUES (''DEPOSIT'', ''bad'', ''system'') RETURNING id INTO t; INSERT INTO gig.ledger_entries (transaction_id, account_id, amount_poisha) VALUES (t, 1, -5); SET CONSTRAINTS ALL IMMEDIATE; END $x$'), 'GIG_LEDGER_UNBALANCED');

\echo '=== 14b. security regressions (audit 2026-12-04) ==='
SELECT id AS rev FROM gig.ledger_accounts WHERE type = 'platform_revenue' \gset
SET ROLE gig_app; SELECT set_config('app.user_id', :'o', false);
-- internal money functions must not be callable by the app role
SELECT expect_error(format('SELECT gig.post_ledger(''COMMISSION'', ''hack'', %s, %s, 5000)', :rev, :rev), 'permission denied for function');
SELECT expect_error(format('SELECT gig.release_job(%L)', :'job5'), 'permission denied for function');
SELECT expect_error(format('SELECT gig.cancel_job_internal(%L, ''client_cancelled'')', :'job5'), 'permission denied for function');
SELECT expect_error(format('SELECT gig.confirm_payment(%L, ''x'')', :'pay1'), 'permission denied for function');
SELECT expect_error('SELECT gig.sweep_auto_release()', 'permission denied for function');
SELECT expect_error(format('SELECT gig.ledger_account(''worker_payable'', %L)', :'o'), 'permission denied for function');
-- read leaks closed
SELECT assert_ok((SELECT count(*) FROM gig.job_status_history) = 0, 'outsider reads no job history');
SELECT assert_ok((SELECT count(*) FROM gig.job_skills js JOIN gig.jobs j ON j.id = js.job_id WHERE j.status <> 'funded') = 0, 'outsider sees no skills of private jobs');
SELECT set_config('app.user_id', :'c', false);
SELECT assert_ok((SELECT count(*) FROM gig.job_status_history WHERE job_id = :'job1') = 8, 'client reads own job history');
-- chat cannot carry someone else's file
SELECT set_config('app.user_id', :'w1', false);
SELECT expect_error(format('INSERT INTO gig.messages (conversation_id, job_id, kind, sender_user_id, file_id) VALUES (%L, %L, ''file'', %L, %L)',
                           :'conv1', :'job1', :'w1', :'f1'), 'row-level security');
RESET ROLE;
SELECT assert_ok((SELECT count(*) FROM information_schema.routine_privileges
                  WHERE routine_schema = 'gig' AND grantee = 'PUBLIC') = 0, 'no gig function is executable by PUBLIC');

\echo '=== 15. reconciliation (all must be empty) ==='
SELECT assert_ok((SELECT count(*) FROM gig.v_recon_unbalanced_transactions) = 0, 'every transaction balances');
SELECT assert_ok((SELECT count(*) FROM gig.v_recon_account_balance_drift) = 0, 'account balances match ledger');
SELECT assert_ok((SELECT count(*) FROM gig.v_recon_escrow_drift) = 0, 'escrows match ledger');
SELECT assert_ok((SELECT count(*) FROM gig.v_recon_status_mismatch) = 0, 'job and escrow statuses agree');
SELECT assert_ok((SELECT count(*) FROM gig.v_recon_rating_drift) = 0, 'cached ratings match reviews');
SELECT assert_ok((SELECT count(*) FROM gig.v_recon_total_zero) = 0, 'all balances sum to zero');

\echo '=== ledger balances by account type ==='
SELECT type, sum(balance_poisha) AS poisha FROM gig.ledger_accounts GROUP BY type ORDER BY type;
\echo '=== job 1 history ==='
SELECT from_status, to_status, actor_role, reason FROM gig.job_status_history WHERE job_id = :'job1' ORDER BY created_at, to_status;
\echo 'ALL TESTS PASSED'
