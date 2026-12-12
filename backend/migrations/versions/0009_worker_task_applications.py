"""Install database operations and the read view for worker applications."""

from alembic import op

revision = "0009_worker_task_applications"
down_revision = "0008_job_browse_view"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO gig.platform_settings (key, value_int, origin, description)
        VALUES (
            'max_pending_proposals_per_worker',
            30,
            'industry_default',
            'Maximum number of pending worker applications'
        )
        ON CONFLICT (key) DO NOTHING
    """)
    op.execute("""
        INSERT INTO gig.notification_types (code, category, mandatory, default_sms, default_email)
        VALUES ('proposal_received', 'job', false, false, false)
        ON CONFLICT (code) DO NOTHING
    """)
    op.execute(r"""
        INSERT INTO gig.content_filter_rules (name, kind, pattern, surfaces, action)
        VALUES
            ('bd_mobile_number', 'phone', '(\+?88)?01[3-9][0-9]{8}',
             ARRAY['job_title','job_description','cover_letter','bio','portfolio','review'], 'block'),
            ('email_address', 'email', '[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}',
             ARRAY['job_title','job_description','cover_letter','bio','portfolio','review'], 'block'),
            ('off_platform_payment', 'payment_handle',
             '(bkash|bikash|nagad|rocket|বিকাশ|নগদ|রকেট|send money|pay me directly)',
             ARRAY['chat','cover_letter'], 'flag')
        ON CONFLICT (name) DO NOTHING
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION gig.app_user_id() RETURNS uuid
        LANGUAGE sql STABLE AS $$
            SELECT NULLIF(current_setting('app.user_id', true), '')::uuid
        $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.set_actor(p_role text, p_user uuid, p_reason text DEFAULT NULL)
        RETURNS void LANGUAGE plpgsql AS $$
        BEGIN
            IF p_role NOT IN ('client','worker','admin','system') THEN
                RAISE EXCEPTION 'GIG_BAD_ACTOR_ROLE: %', p_role;
            END IF;
            PERFORM set_config('app.actor_role', p_role, true);
            PERFORM set_config('app.user_id', COALESCE(p_user::text, ''), true);
            PERFORM set_config('app.reason', COALESCE(p_reason, ''), true);
        END
        $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.setting_int(p_key text) RETURNS bigint
        LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
        DECLARE v bigint;
        BEGIN
            SELECT value_int INTO v FROM gig.platform_settings WHERE key = p_key;
            IF NOT FOUND OR v IS NULL THEN
                RAISE EXCEPTION 'GIG_SETTING_MISSING: %', p_key;
            END IF;
            RETURN v;
        END
        $$
    """)
    op.execute(r"""
        CREATE OR REPLACE FUNCTION gig.normalize_for_filter(p_text text) RETURNS text
        LANGUAGE sql IMMUTABLE AS $$
            SELECT regexp_replace(
                lower(translate(COALESCE(p_text, ''), '০১২৩৪৫৬৭৮৯', '0123456789')),
                '(?<=[0-9])[\s.\-()_/]+(?=[0-9])',
                '',
                'g'
            )
        $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.enforce_content(
            p_surface text, p_text text, p_entity uuid, p_user uuid
        ) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
        DECLARE r record; n text := gig.normalize_for_filter(p_text);
        BEGIN
            FOR r IN
                SELECT id, action, kind
                FROM gig.content_filter_rules
                WHERE is_active AND p_surface = ANY (surfaces) AND n ~ pattern
            LOOP
                IF r.action = 'block' THEN
                    RAISE EXCEPTION 'GIG_CONTACT_DETAILS_NOT_ALLOWED: % in %', r.kind, p_surface;
                END IF;
                INSERT INTO gig.content_flags (surface, entity_id, user_id, rule_id)
                VALUES (p_surface, p_entity, p_user, r.id);
            END LOOP;
        END
        $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.gig_raise(p_code text, p_detail text DEFAULT NULL)
        RETURNS void LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '%', p_code || COALESCE(': ' || p_detail, '');
        END
        $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.require_user_ready(p_user uuid, p_role text)
        RETURNS void LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
        BEGIN
            IF p_user IS NULL THEN PERFORM gig.gig_raise('GIG_NOT_AUTHENTICATED'); END IF;
            IF NOT EXISTS (
                SELECT 1 FROM gig.users
                WHERE id = p_user AND status = 'active' AND deleted_at IS NULL
            ) THEN
                PERFORM gig.gig_raise('GIG_ACCOUNT_NOT_ACTIVE');
            END IF;
            IF NOT EXISTS (
                SELECT 1 FROM gig.users
                WHERE id = p_user AND verification_status = 'verified'
            ) THEN
                PERFORM gig.gig_raise('GIG_VERIFICATION_REQUIRED');
            END IF;
            IF p_role = 'client' AND NOT EXISTS (
                SELECT 1 FROM gig.client_profiles WHERE user_id = p_user
            ) THEN
                PERFORM gig.gig_raise('GIG_NOT_A_CLIENT');
            END IF;
            IF p_role = 'worker' AND NOT EXISTS (
                SELECT 1 FROM gig.gig_worker_profiles WHERE user_id = p_user
            ) THEN
                PERFORM gig.gig_raise('GIG_NOT_A_WORKER');
            END IF;
        END
        $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.notify(
            p_user uuid, p_type text, p_job uuid, p_entity_type text, p_entity uuid,
            p_payload jsonb DEFAULT '{}', p_dedupe text DEFAULT NULL
        ) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
        DECLARE nid uuid; t record;
        BEGIN
            INSERT INTO gig.notifications (user_id, type_code, job_id, entity_type, entity_id, payload, dedupe_key)
            VALUES (p_user, p_type, p_job, p_entity_type, p_entity, p_payload, p_dedupe)
            ON CONFLICT (dedupe_key) DO NOTHING
            RETURNING id INTO nid;
            IF nid IS NULL THEN RETURN; END IF;

            SELECT * INTO t FROM gig.notification_types WHERE code = p_type;
            IF COALESCE((
                SELECT enabled FROM gig.notification_preferences
                WHERE user_id = p_user AND type_code = p_type AND channel = 'sms'
            ), t.default_sms) THEN
                INSERT INTO gig.notification_deliveries (notification_id, channel)
                VALUES (nid, 'sms');
            END IF;
            IF COALESCE((
                SELECT enabled FROM gig.notification_preferences
                WHERE user_id = p_user AND type_code = p_type AND channel = 'email'
            ), t.default_email) THEN
                INSERT INTO gig.notification_deliveries (notification_id, channel)
                VALUES (nid, 'email');
            END IF;
        END
        $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.apply_to_job(
            p_job uuid, p_cover_letter text, p_bid_poisha bigint,
            p_delivery_value integer, p_delivery_unit text
        ) RETURNS uuid
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
        DECLARE u uuid := gig.app_user_id(); j record; pid uuid;
        BEGIN
            PERFORM gig.require_user_ready(u, 'worker');
            SELECT * INTO j FROM gig.jobs WHERE id = p_job FOR SHARE;
            IF NOT FOUND OR j.deleted_at IS NOT NULL THEN
                PERFORM gig.gig_raise('GIG_UNKNOWN_JOB');
            END IF;
            IF j.status <> 'funded' THEN
                PERFORM gig.gig_raise('GIG_JOB_NOT_OPEN', j.status);
            END IF;
            IF now() >= j.deadline_at THEN
                PERFORM gig.gig_raise('GIG_APPLICATIONS_CLOSED');
            END IF;
            IF (
                SELECT count(*) FROM gig.proposals
                WHERE worker_user_id = u AND status = 'pending'
            ) >= gig.setting_int('max_pending_proposals_per_worker') THEN
                PERFORM gig.gig_raise('GIG_TOO_MANY_PENDING_PROPOSALS');
            END IF;

            PERFORM gig.set_actor('worker', u);
            INSERT INTO gig.proposals (
                job_id, client_user_id, job_budget_poisha, worker_user_id, cover_letter,
                bid_poisha, delivery_value, delivery_unit
            )
            VALUES (
                p_job, j.client_user_id, j.budget_poisha, u, p_cover_letter,
                p_bid_poisha, p_delivery_value, p_delivery_unit
            )
            RETURNING id INTO pid;

            PERFORM gig.enforce_content('cover_letter', p_cover_letter, pid, u);
            PERFORM gig.notify(j.client_user_id, 'proposal_received', p_job, 'proposal', pid);
            RETURN pid;
        END
        $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.withdraw_proposal(p_proposal uuid) RETURNS void
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
        DECLARE u uuid := gig.app_user_id(); pr record; j record;
        BEGIN
            SELECT * INTO pr FROM gig.proposals WHERE id = p_proposal;
            SELECT * INTO j FROM gig.jobs WHERE id = pr.job_id FOR SHARE;
            SELECT * INTO pr FROM gig.proposals WHERE id = p_proposal FOR UPDATE;
            IF pr.worker_user_id IS DISTINCT FROM u THEN
                PERFORM gig.gig_raise('GIG_NOT_YOUR_PROPOSAL');
            END IF;
            IF pr.status <> 'pending' THEN
                PERFORM gig.gig_raise('GIG_ONLY_PENDING_CAN_BE_WITHDRAWN');
            END IF;

            PERFORM gig.set_actor('worker', u);
            UPDATE gig.proposals
            SET status = 'withdrawn', withdrawn_at = now()
            WHERE id = p_proposal;
        END
        $$
    """)
    op.execute("""
        CREATE VIEW gig.v_worker_applications WITH (security_invoker = true) AS
        SELECT p.id AS proposal_id, p.worker_user_id, p.status AS proposal_status, p.rejection_reason,
               p.bid_poisha, p.delivery_value, p.delivery_unit, p.created_at AS applied_at, p.edited_at,
               p.accepted_at, p.withdrawn_at, p.rejected_at,
               j.id AS job_id, j.title, j.status AS job_status, j.budget_poisha, j.deadline_at, j.hire_by_at,
               j.is_remote, j.area_id, c.name_en AS category_en,
               (p.status = 'pending' AND j.status = 'funded') AS can_withdraw,
               (p.status = 'pending' AND j.status = 'funded') AS can_edit
        FROM gig.proposals p
        JOIN gig.jobs j ON j.id = p.job_id
        JOIN gig.categories c ON c.id = j.category_id
    """)

    op.execute("""
        REVOKE EXECUTE ON FUNCTION
            gig.app_user_id(),
            gig.set_actor(text, uuid, text),
            gig.setting_int(text),
            gig.normalize_for_filter(text),
            gig.enforce_content(text, text, uuid, uuid),
            gig.gig_raise(text, text),
            gig.require_user_ready(uuid, text),
            gig.notify(uuid, text, uuid, text, uuid, jsonb, text),
            gig.apply_to_job(uuid, text, bigint, integer, text),
            gig.withdraw_proposal(uuid)
        FROM PUBLIC
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION
            gig.apply_to_job(uuid, text, bigint, integer, text),
            gig.withdraw_proposal(uuid)
        TO CURRENT_USER
    """)
    op.execute("GRANT SELECT ON gig.v_worker_applications TO CURRENT_USER")


def downgrade() -> None:
    op.execute("DROP VIEW gig.v_worker_applications")
    op.execute("DROP FUNCTION gig.withdraw_proposal(uuid)")
    op.execute("DROP FUNCTION gig.apply_to_job(uuid, text, bigint, integer, text)")
    op.execute("DROP FUNCTION gig.notify(uuid, text, uuid, text, uuid, jsonb, text)")
    op.execute("DROP FUNCTION gig.require_user_ready(uuid, text)")
    op.execute("DROP FUNCTION gig.gig_raise(text, text)")
    op.execute("DROP FUNCTION gig.enforce_content(text, text, uuid, uuid)")
    op.execute("DROP FUNCTION gig.normalize_for_filter(text)")
    op.execute("DROP FUNCTION gig.setting_int(text)")
    op.execute("DROP FUNCTION gig.set_actor(text, uuid, text)")
    op.execute("DROP FUNCTION gig.app_user_id()")
