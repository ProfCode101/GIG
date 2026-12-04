"""Move the existing account table to gig and update its columns."""

from alembic import op
import sqlalchemy as sa

revision = "0002_upgrade_gig_users"
down_revision = "0001_create_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS gig")
    op.execute("ALTER TABLE public.users SET SCHEMA gig")
    op.execute("ALTER TABLE gig.users RENAME COLUMN name TO full_name")
    op.execute("ALTER TABLE gig.users RENAME COLUMN phone TO mobile_e164")
    op.execute("ALTER TABLE gig.users RENAME COLUMN phone_verified_at TO mobile_verified_at")

    # Keep the retired values without duplicating account or contact information.
    op.create_table(
        "legacy_user_state",
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("gig.users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("suspended_at", sa.DateTime(timezone=True)),
        schema="gig",
    )
    op.execute("""
        INSERT INTO gig.legacy_user_state (user_id, role, suspended_at)
        SELECT id, role, suspended_at FROM gig.users
    """)
    op.execute("""
        ALTER TABLE gig.users
            ALTER COLUMN id SET DEFAULT gen_random_uuid(),
            ALTER COLUMN full_name TYPE varchar(100),
            ALTER COLUMN email TYPE varchar(254),
            ALTER COLUMN email DROP NOT NULL,
            ALTER COLUMN mobile_e164 TYPE varchar(16),
            ALTER COLUMN mobile_e164 DROP NOT NULL,
            ALTER COLUMN password_hash TYPE varchar(255),
            ALTER COLUMN password_hash DROP NOT NULL,
            ADD COLUMN email_verified_at timestamptz,
            ADD COLUMN password_updated_at timestamptz,
            ADD COLUMN failed_login_attempts smallint NOT NULL DEFAULT 0,
            ADD COLUMN locked_until timestamptz,
            ADD COLUMN status varchar(24) NOT NULL DEFAULT 'pending_verification',
            ADD COLUMN verification_status varchar(16) NOT NULL DEFAULT 'not_submitted',
            ADD COLUMN verified_at timestamptz,
            ADD COLUMN avatar_file_id uuid,
            ADD COLUMN last_login_at timestamptz,
            ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(),
            ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now(),
            ADD COLUMN deleted_at timestamptz,
            ADD CONSTRAINT ck_users_full_name CHECK (char_length(btrim(full_name)) > 0),
            ADD CONSTRAINT ck_users_email_lowercase CHECK (email = lower(email)),
            ADD CONSTRAINT ck_users_mobile_e164 CHECK (mobile_e164 ~ '^[+]8801[3-9][0-9]{8}$'),
            ADD CONSTRAINT ck_users_failed_login_attempts CHECK (failed_login_attempts >= 0),
            ADD CONSTRAINT ck_users_status CHECK (
                status IN ('pending_verification', 'active', 'suspended', 'banned', 'deactivated')
            ),
            ADD CONSTRAINT ck_users_verification_status CHECK (
                verification_status IN ('not_submitted', 'pending', 'verified', 'rejected')
            ),
            ADD CONSTRAINT ck_users_verified_at CHECK (
                (verification_status = 'verified') = (verified_at IS NOT NULL)
            ),
            ADD CONSTRAINT ck_users_live_contact CHECK (
                deleted_at IS NOT NULL OR (email IS NOT NULL AND mobile_e164 IS NOT NULL)
            ),
            ADD CONSTRAINT ck_users_deleted_status CHECK (
                deleted_at IS NULL OR status = 'deactivated'
            )
    """)
    op.execute("UPDATE gig.users SET status = 'suspended' WHERE suspended_at IS NOT NULL")
    op.execute("ALTER TABLE gig.users DROP COLUMN role, DROP COLUMN suspended_at")
    op.execute("ALTER TABLE gig.users RENAME CONSTRAINT uq_users_phone TO uq_users_mobile_e164")


def downgrade() -> None:
    op.execute("LOCK TABLE gig.users IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM gig.users AS u
                LEFT JOIN gig.legacy_user_state AS old ON old.user_id = u.id
                WHERE old.user_id IS NULL OR u.deleted_at IS NOT NULL
                   OR u.password_hash IS NULL OR u.status NOT IN ('pending_verification', 'suspended')
                   OR (u.status = 'suspended') <> (old.suspended_at IS NOT NULL)
            ) THEN
                RAISE EXCEPTION 'Some accounts cannot be represented in the old users schema';
            END IF;
        END $$
    """)
    op.execute("""
        ALTER TABLE gig.users
            ADD COLUMN role text,
            ADD COLUMN suspended_at timestamptz
    """)
    op.execute("""
        UPDATE gig.users AS u
        SET role = old.role, suspended_at = old.suspended_at
        FROM gig.legacy_user_state AS old WHERE old.user_id = u.id
    """)
    op.drop_table("legacy_user_state", schema="gig")
    op.execute("""
        ALTER TABLE gig.users
            ALTER COLUMN id DROP DEFAULT,
            ALTER COLUMN full_name TYPE text,
            ALTER COLUMN email TYPE text,
            ALTER COLUMN email SET NOT NULL,
            ALTER COLUMN mobile_e164 TYPE text,
            ALTER COLUMN mobile_e164 SET NOT NULL,
            ALTER COLUMN password_hash TYPE text,
            ALTER COLUMN password_hash SET NOT NULL,
            ALTER COLUMN role SET NOT NULL,
            ADD CONSTRAINT ck_users_role CHECK (role IN ('client', 'worker', 'admin')),
            DROP CONSTRAINT ck_users_full_name,
            DROP CONSTRAINT ck_users_email_lowercase,
            DROP CONSTRAINT ck_users_mobile_e164,
            DROP COLUMN email_verified_at,
            DROP COLUMN password_updated_at,
            DROP COLUMN failed_login_attempts,
            DROP COLUMN locked_until,
            DROP COLUMN status,
            DROP COLUMN verification_status,
            DROP COLUMN verified_at,
            DROP COLUMN avatar_file_id,
            DROP COLUMN last_login_at,
            DROP COLUMN created_at,
            DROP COLUMN updated_at,
            DROP COLUMN deleted_at
    """)
    op.execute("ALTER TABLE gig.users RENAME CONSTRAINT uq_users_mobile_e164 TO uq_users_phone")
    op.execute("ALTER TABLE gig.users RENAME COLUMN full_name TO name")
    op.execute("ALTER TABLE gig.users RENAME COLUMN mobile_e164 TO phone")
    op.execute("ALTER TABLE gig.users RENAME COLUMN mobile_verified_at TO phone_verified_at")
    op.execute("ALTER TABLE gig.users SET SCHEMA public")
