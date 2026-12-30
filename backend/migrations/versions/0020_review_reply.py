from alembic import op

revision = "0020_review_reply"
down_revision = "0019_notification_pin"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE gig.reviews ADD COLUMN reply text, ADD COLUMN replied_at timestamptz")
    op.execute("ALTER TABLE gig.reviews ADD CONSTRAINT reviews_reply_length CHECK (char_length(reply) <= 500)")

def downgrade() -> None:
    op.execute("ALTER TABLE gig.reviews DROP CONSTRAINT reviews_reply_length")
    op.execute("ALTER TABLE gig.reviews DROP COLUMN reply, DROP COLUMN replied_at")