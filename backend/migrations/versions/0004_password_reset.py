"""Password reset: seed its settings and let auth_attempts store the 'reset_request' kind.

auth_attempts.kind was VARCHAR(12), but its CHECK allows 'reset_request' (13 characters),
so a reset request could never be logged. Widen it to VARCHAR(16).
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_password_reset"
down_revision = "0003_seed_auth_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "auth_attempts",
        "kind",
        schema="gig",
        type_=sa.String(16),
        existing_type=sa.String(12),
        existing_nullable=False,
    )
    op.execute("""
        INSERT INTO gig.platform_settings (key, value_int, origin, description)
        VALUES
            ('sms_reset_token_ttl_seconds', 600, 'industry_default', '10 minutes after a correct reset OTP'),
            ('reset_link_ttl_seconds', 1800, 'owner_decision', 'Email reset link lifetime (30 minutes)')
        ON CONFLICT (key) DO NOTHING
    """)


def downgrade() -> None:
    # Settings are kept (they may have been edited). Shrinking the column back would fail
    # once a 'reset_request' row exists, so remove those rows first.
    op.execute("DELETE FROM gig.auth_attempts WHERE kind = 'reset_request'")
    op.alter_column(
        "auth_attempts",
        "kind",
        schema="gig",
        type_=sa.String(12),
        existing_type=sa.String(16),
        existing_nullable=False,
    )
