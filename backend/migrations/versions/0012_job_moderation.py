"""Persist post-funding Gemini reviews and filter bad jobs from worker browsing."""
from alembic import op
import sqlalchemy as sa

revision = '0012_job_moderation'
down_revision = '0011_demo_verification_access'
branch_labels = None
depends_on = None


def browse_view(filtered):
    condition = "AND j.moderation_status IS DISTINCT FROM 'bad'" if filtered else ''
    op.execute(f"""
        CREATE OR REPLACE VIEW gig.v_job_browse WITH (security_invoker = true) AS
        SELECT j.id, j.title, j.description, j.budget_poisha, j.duration_value, j.duration_unit,
               j.deadline_at, j.is_remote, j.division_id, j.district_id, j.area_id,
               c.id AS category_id, c.name_en AS category_en, c.name_bn AS category_bn,
               a.name_en AS area_en, a.name_bn AS area_bn, d.name_en AS district_en,
               j.created_at, gig.job_proposal_bucket(j.id) AS proposals_bucket
        FROM gig.jobs j JOIN gig.categories c ON c.id = j.category_id
        LEFT JOIN gig.areas a ON a.id = j.area_id
        LEFT JOIN gig.districts d ON d.id = j.district_id
        WHERE j.status = 'funded' AND j.deleted_at IS NULL AND j.deadline_at > now() {condition}
    """)


def upgrade():
    for col in [sa.Column('moderation_status', sa.String(10)),
                sa.Column('moderation_state', sa.String(16), server_default='not_requested', nullable=False),
                sa.Column('moderation_reason', sa.Text()), sa.Column('moderation_error', sa.String(80)),
                sa.Column('moderation_model', sa.String(100)),
                sa.Column('moderation_attempts', sa.Integer(), server_default='0', nullable=False),
                sa.Column('moderation_started_at', sa.DateTime(timezone=True)),
                sa.Column('moderation_checked_at', sa.DateTime(timezone=True))]:
        op.add_column('jobs', col, schema='gig')
    op.create_check_constraint('jobs_moderation_status', 'jobs', "moderation_status IN ('good','suspicious','bad')", schema='gig')
    op.create_check_constraint('jobs_moderation_state', 'jobs', "moderation_state IN ('not_requested','pending','processing','completed','failed')", schema='gig')
    op.create_check_constraint('jobs_moderation_attempts', 'jobs', 'moderation_attempts >= 0', schema='gig')
    op.create_index('jobs_moderation_queue', 'jobs', ['moderation_state', 'moderation_started_at'], schema='gig')
    op.execute("""UPDATE gig.jobs j SET moderation_state='pending'
                  WHERE j.status='funded' AND EXISTS (SELECT 1 FROM gig.payments p WHERE p.job_id=j.id AND p.status='succeeded')""")
    browse_view(True)
    op.execute("""
        CREATE FUNCTION gig.check_job_moderation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM gig.jobs WHERE id=NEW.job_id AND moderation_status='bad' FOR SHARE) THEN
                RAISE EXCEPTION 'GIG_JOB_NOT_OPEN: rejected by moderation';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER proposals_check_moderation BEFORE INSERT ON gig.proposals
        FOR EACH ROW EXECUTE FUNCTION gig.check_job_moderation();
    """)


def downgrade():
    op.execute('DROP TRIGGER proposals_check_moderation ON gig.proposals')
    op.execute('DROP FUNCTION gig.check_job_moderation()')
    browse_view(False)
    op.drop_index('jobs_moderation_queue', table_name='jobs', schema='gig')
    for name in ('status', 'state', 'attempts'):
        op.drop_constraint('jobs_moderation_' + name, 'jobs', schema='gig', type_='check')
    for name in ('status', 'state', 'reason', 'error', 'model', 'attempts', 'started_at', 'checked_at'):
        op.drop_column('jobs', 'moderation_' + name, schema='gig')
