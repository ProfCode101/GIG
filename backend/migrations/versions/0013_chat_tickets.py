"""Single-use WebSocket tickets; create history rooms for already hired jobs."""
from alembic import op
import sqlalchemy as sa
revision = '0013_chat_tickets'
down_revision = '0012_job_moderation'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('chat_tickets',
        sa.Column('token_hash', sa.String(64), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('gig.users.id'), nullable=False),
        sa.Column('job_id', sa.Uuid(), sa.ForeignKey('gig.jobs.id'), nullable=False),
        sa.Column('issued_at', sa.BigInteger(), nullable=False),
        sa.Column('auth_expires_at', sa.BigInteger(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False), schema='gig')
    op.execute('''INSERT INTO gig.conversations (job_id, client_user_id, worker_user_id)
                  SELECT id, client_user_id, hired_worker_user_id FROM gig.jobs
                  WHERE hired_worker_user_id IS NOT NULL ON CONFLICT (job_id) DO NOTHING''')


def downgrade():
    op.drop_table('chat_tickets', schema='gig')
