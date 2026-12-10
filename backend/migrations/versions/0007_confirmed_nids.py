"""Store the latest encrypted NID confirmation per user."""

from alembic import op
import sqlalchemy as sa

revision = "0007_confirmed_nids"
down_revision = "0006_profile_editing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "confirmed_nids",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("gig.users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("submission_id", sa.Uuid(), nullable=False),
        sa.Column("details_encrypted", sa.LargeBinary(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        schema="gig",
    )


def downgrade() -> None:
    op.drop_table("confirmed_nids", schema="gig")
