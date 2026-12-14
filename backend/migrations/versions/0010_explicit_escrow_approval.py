"""Allow completed jobs to await explicit client approval without auto-release."""
from alembic import op

revision = '0010_explicit_escrow_approval'
down_revision = '0009_worker_task_applications'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint('jobs_check6', 'jobs', schema='gig', type_='check')
    op.create_check_constraint('jobs_check6', 'jobs', "auto_release_at IS NULL OR status = 'completed'", schema='gig')


def downgrade():
    # Preserve the completed jobs when restoring the original non-null rule.
    op.execute("UPDATE gig.jobs SET auto_release_at = now() + interval '3 days' WHERE status = 'completed' AND auto_release_at IS NULL")
    op.drop_constraint('jobs_check6', 'jobs', schema='gig', type_='check')
    op.create_check_constraint('jobs_check6', 'jobs', "(status = 'completed') = (auto_release_at IS NOT NULL)", schema='gig')
