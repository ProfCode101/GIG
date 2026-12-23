"""Feature 3 (user safety): block users, report users, and admin account suspensions.

- user_blocks: one row per "A blocked B". Blocking works both ways: neither person can apply to the
  other's jobs or be hired by the other (enforced here by triggers, so every hire or apply path obeys it).
- user_reports: a member reports another member to the admins, from their public profile. This is
  separate from gig.reports, which is only between a client and their hired worker and opens money disputes.
- account_suspensions: why and by whom an account was suspended (users.status = 'suspended'), and when
  it was lifted. The newest row with lifted_at IS NULL is the current suspension.
"""

from alembic import op

revision = "0016_user_safety"
down_revision = "0015_merge_heads"  # Nahian's merge of the chat and admin-review migrations
branch_labels = None
depends_on = None

UPGRADE = r"""
CREATE TABLE IF NOT EXISTS gig.user_blocks (
    blocker_user_id uuid NOT NULL REFERENCES gig.users(id),
    blocked_user_id uuid NOT NULL REFERENCES gig.users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (blocker_user_id, blocked_user_id),
    CHECK (blocker_user_id <> blocked_user_id)
);
CREATE INDEX IF NOT EXISTS user_blocks_blocked_idx ON gig.user_blocks (blocked_user_id);

CREATE TABLE IF NOT EXISTS gig.user_reports (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    reporter_user_id uuid NOT NULL REFERENCES gig.users(id),
    reported_user_id uuid NOT NULL REFERENCES gig.users(id),
    job_id uuid REFERENCES gig.jobs(id),
    reason varchar(30) NOT NULL
        CHECK (reason IN ('harassment', 'scam', 'fake_profile', 'inappropriate_content', 'other')),
    details text NOT NULL CHECK (char_length(btrim(details)) BETWEEN 10 AND 2000),
    status varchar(20) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved', 'dismissed')),
    handled_by uuid REFERENCES gig.users(id),
    handled_at timestamptz,
    handling_note text CHECK (handling_note IS NULL OR char_length(handling_note) <= 2000),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (reporter_user_id <> reported_user_id),
    CHECK ((status = 'open') = (handled_at IS NULL))
);
-- one open report per person per member: no spamming the queue
CREATE UNIQUE INDEX IF NOT EXISTS user_reports_one_open_idx
    ON gig.user_reports (reporter_user_id, reported_user_id) WHERE status = 'open';
CREATE INDEX IF NOT EXISTS user_reports_status_idx ON gig.user_reports (status, created_at);

CREATE TABLE IF NOT EXISTS gig.account_suspensions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES gig.users(id),
    reason text NOT NULL CHECK (char_length(btrim(reason)) BETWEEN 5 AND 500),
    report_id uuid REFERENCES gig.user_reports(id),
    suspended_by uuid NOT NULL REFERENCES gig.users(id),
    suspended_at timestamptz NOT NULL DEFAULT now(),
    lifted_by uuid REFERENCES gig.users(id),
    lifted_at timestamptz,
    CHECK ((lifted_by IS NULL) = (lifted_at IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS account_suspensions_one_current_idx
    ON gig.account_suspensions (user_id) WHERE lifted_at IS NULL;

CREATE OR REPLACE FUNCTION gig.users_blocked(a uuid, b uuid) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT EXISTS (SELECT 1 FROM gig.user_blocks
                 WHERE (blocker_user_id = a AND blocked_user_id = b) OR (blocker_user_id = b AND blocked_user_id = a))
$$;

-- check_violation, so the apply and hire endpoints already turn it into a clear 4xx error
CREATE OR REPLACE FUNCTION gig.check_proposal_block() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF gig.users_blocked(NEW.worker_user_id, NEW.client_user_id) THEN
    RAISE EXCEPTION 'GIG_USER_BLOCKED: you can''t apply to this client''s tasks' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS proposals_check_block ON gig.proposals;
CREATE TRIGGER proposals_check_block BEFORE INSERT ON gig.proposals
    FOR EACH ROW EXECUTE FUNCTION gig.check_proposal_block();

CREATE OR REPLACE FUNCTION gig.check_hire_block() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.hired_worker_user_id IS NOT NULL
     AND NEW.hired_worker_user_id IS DISTINCT FROM OLD.hired_worker_user_id
     AND gig.users_blocked(NEW.hired_worker_user_id, NEW.client_user_id) THEN
    RAISE EXCEPTION 'GIG_USER_BLOCKED: this worker and client have blocked each other' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS jobs_check_hire_block ON gig.jobs;
CREATE TRIGGER jobs_check_hire_block BEFORE UPDATE OF hired_worker_user_id ON gig.jobs
    FOR EACH ROW EXECUTE FUNCTION gig.check_hire_block();
"""

DOWNGRADE = r"""
DROP TRIGGER IF EXISTS jobs_check_hire_block ON gig.jobs;
DROP TRIGGER IF EXISTS proposals_check_block ON gig.proposals;
DROP FUNCTION IF EXISTS gig.check_hire_block();
DROP FUNCTION IF EXISTS gig.check_proposal_block();
DROP FUNCTION IF EXISTS gig.users_blocked(uuid, uuid);
DROP TABLE IF EXISTS gig.account_suspensions;
DROP TABLE IF EXISTS gig.user_reports;
DROP TABLE IF EXISTS gig.user_blocks;
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute(DOWNGRADE)
