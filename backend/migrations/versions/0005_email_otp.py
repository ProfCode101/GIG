"""Email OTPs: one table for email-verification and password-reset codes, plus their settings.

Codes live 10 minutes, allow 5 wrong tries, 60 s between sends, 5 sends per email per day
(the last three reuse the existing otp_* settings). Each IP may ask for at most 20 email
codes per hour. A correct reset code is exchanged for a 10-minute reset token.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_email_otp"
down_revision = "0004_password_reset"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "email_otps",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("code_hash", sa.LargeBinary(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.SmallInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.SmallInteger(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("request_ip", postgresql.INET(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("email = lower(email)", name="email_otps_email_lower"),
        sa.CheckConstraint("purpose IN ('verify_email','reset_password')", name="email_otps_purpose"),
        sa.CheckConstraint("attempts >= 0 AND attempts <= max_attempts", name="email_otps_attempts"),
        sa.CheckConstraint("expires_at > created_at", name="email_otps_expiry"),
        sa.CheckConstraint("consumed_at IS NULL OR superseded_at IS NULL", name="email_otps_closed_once"),
        sa.ForeignKeyConstraint(["user_id"], ["gig.users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="gig",
    )
    op.create_index(
        "email_otps_one_active",
        "email_otps",
        ["email", "purpose"],
        unique=True,
        schema="gig",
        postgresql_where=sa.text("consumed_at IS NULL AND superseded_at IS NULL"),
    )
    op.create_index("email_otps_send_log", "email_otps", ["email", "purpose", "created_at"], schema="gig")
    op.create_index("email_otps_by_user", "email_otps", ["user_id"], schema="gig")

    op.execute("""
        INSERT INTO gig.platform_settings (key, value_int, origin, description)
        VALUES
            ('email_otp_ttl_seconds', 600, 'owner_decision', 'Email OTP lifetime (10 minutes)'),
            ('email_otp_ip_sends_per_hour', 20, 'industry_default', 'Email OTP requests per IP per hour'),
            ('email_reset_token_ttl_seconds', 600, 'industry_default', '10 minutes after a correct email reset OTP')
        ON CONFLICT (key) DO NOTHING
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM gig.platform_settings
        WHERE key IN ('email_otp_ttl_seconds', 'email_otp_ip_sends_per_hour', 'email_reset_token_ttl_seconds')
    """)
    op.drop_index("email_otps_by_user", table_name="email_otps", schema="gig")
    op.drop_index("email_otps_send_log", table_name="email_otps", schema="gig")
    op.drop_index(
        "email_otps_one_active",
        table_name="email_otps",
        schema="gig",
        postgresql_where=sa.text("consumed_at IS NULL AND superseded_at IS NULL"),
    )
    op.drop_table("email_otps", schema="gig")
