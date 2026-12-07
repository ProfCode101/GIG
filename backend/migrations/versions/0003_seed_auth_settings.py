"""Seed the platform settings required by login and phone OTP."""

from alembic import op

revision = "0003_seed_auth_settings"
down_revision = "0002_gig_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO gig.platform_settings (key, value_int, origin, description)
        VALUES
            ('login_max_failures', 5, 'owner_decision', 'Failed logins before lockout'),
            ('lockout_seconds', 900, 'owner_decision', 'Account lockout duration'),
            ('login_ip_failures_per_hour', 20, 'industry_default', 'Failed logins per IP per hour'),
            ('otp_ttl_seconds', 300, 'owner_decision', 'Phone OTP lifetime'),
            ('otp_max_attempts', 5, 'owner_decision', 'Wrong attempts per code'),
            ('otp_resend_cooldown_seconds', 60, 'owner_decision', 'Delay between phone OTP sends'),
            ('otp_max_sends_per_day', 5, 'owner_decision', 'Phone OTP sends per phone per 24 hours')
        ON CONFLICT (key) DO NOTHING
    """)


def downgrade() -> None:
    # Existing or subsequently edited settings must survive a downgrade.
    pass
