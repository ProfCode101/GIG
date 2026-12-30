from alembic import op

revision = "0019_notification_pin"
down_revision = "0018_chat_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER Table gig.notifications ADD COLUMN is_pinned boolean NOT NULL DEFAULT false")

def downgrade() -> None:
    op.execute("ALTER TABLE gig.notifications DROP COLUMN is_pinned")