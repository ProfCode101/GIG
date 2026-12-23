"""Merge the chat-ticket and admin-review migration branches."""

revision = "0015_merge_heads"
down_revision = ("0013_chat_tickets", "0014_admin_verification_review")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
