"""Let members report a job chat to the admins.

A chat report is a normal member report (gig.user_reports, from 0016) that also says where it came
from and, optionally, which message it is about. Admins read the conversation as evidence and can
hide an offending message (gig.message_hides, from 0002).
"""

from alembic import op

revision = "0018_chat_reports"
down_revision = "0017_review_functions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE gig.user_reports
            ADD COLUMN IF NOT EXISTS source varchar(10) NOT NULL DEFAULT 'profile'
                CHECK (source IN ('profile', 'chat')),
            ADD COLUMN IF NOT EXISTS message_id uuid REFERENCES gig.messages(id)
    """)
    # A chat report always names its task; a message can only be named from the chat.
    op.execute("""
        ALTER TABLE gig.user_reports
            ADD CONSTRAINT user_reports_chat_has_job CHECK (source <> 'chat' OR job_id IS NOT NULL),
            ADD CONSTRAINT user_reports_message_from_chat CHECK (message_id IS NULL OR source = 'chat')
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE gig.user_reports DROP CONSTRAINT IF EXISTS user_reports_message_from_chat")
    op.execute("ALTER TABLE gig.user_reports DROP CONSTRAINT IF EXISTS user_reports_chat_has_job")
    op.execute("ALTER TABLE gig.user_reports DROP COLUMN IF EXISTS message_id, DROP COLUMN IF EXISTS source")
