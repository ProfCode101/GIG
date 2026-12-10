"""Install the view used by the worker task browser."""

from alembic import op

revision = "0008_job_browse_view"
down_revision = "0007_confirmed_nids"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION gig.job_proposal_bucket(p_job uuid) RETURNS text
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
            SELECT CASE
                WHEN count(*) < 5 THEN 'less_than_5'
                WHEN count(*) < 10 THEN '5_to_10'
                WHEN count(*) < 20 THEN '10_to_20'
                ELSE '20_plus'
            END
            FROM gig.proposals WHERE job_id = p_job AND status <> 'withdrawn'
        $$
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION gig.job_proposal_bucket(uuid) FROM PUBLIC")
    op.execute("""
        CREATE VIEW gig.v_job_browse WITH (security_invoker = true) AS
        SELECT j.id, j.title, j.description, j.budget_poisha, j.duration_value, j.duration_unit,
               j.deadline_at, j.is_remote, j.division_id, j.district_id, j.area_id,
               c.id AS category_id, c.name_en AS category_en, c.name_bn AS category_bn,
               a.name_en AS area_en, a.name_bn AS area_bn, d.name_en AS district_en,
               j.created_at, gig.job_proposal_bucket(j.id) AS proposals_bucket
        FROM gig.jobs j
        JOIN gig.categories c ON c.id = j.category_id
        LEFT JOIN gig.areas a ON a.id = j.area_id
        LEFT JOIN gig.districts d ON d.id = j.district_id
        WHERE j.status = 'funded' AND j.deleted_at IS NULL AND j.deadline_at > now()
    """)


def downgrade() -> None:
    op.execute("DROP VIEW gig.v_job_browse")
    op.execute("DROP FUNCTION gig.job_proposal_bucket(uuid)")
