"""Accept backend-validated, transaction-local demo verification in DB feature gates."""
from alembic import op

revision = '0011_demo_verification_access'
down_revision = '0010_explicit_escrow_approval'
branch_labels = None
depends_on = None


def install(allow_demo):
    demo = "OR COALESCE(NULLIF(current_setting('app.demo_verified_user_id', true), '') = p_user::text, false)" if allow_demo else ''
    op.execute(f"""
        CREATE OR REPLACE FUNCTION gig.require_user_ready(p_user uuid, p_role text)
        RETURNS void LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
        BEGIN
            IF p_user IS NULL THEN PERFORM gig.gig_raise('GIG_NOT_AUTHENTICATED'); END IF;
            IF NOT EXISTS (
                SELECT 1 FROM gig.users WHERE id = p_user AND status = 'active' AND deleted_at IS NULL
            ) THEN PERFORM gig.gig_raise('GIG_ACCOUNT_NOT_ACTIVE'); END IF;
            IF NOT (EXISTS (
                SELECT 1 FROM gig.users WHERE id = p_user AND verification_status = 'verified'
            ) {demo}) THEN
                PERFORM gig.gig_raise('GIG_VERIFICATION_REQUIRED');
            END IF;
            IF p_role = 'client' AND NOT EXISTS (
                SELECT 1 FROM gig.client_profiles WHERE user_id = p_user
            ) THEN PERFORM gig.gig_raise('GIG_NOT_A_CLIENT'); END IF;
            IF p_role = 'worker' AND NOT EXISTS (
                SELECT 1 FROM gig.gig_worker_profiles WHERE user_id = p_user
            ) THEN PERFORM gig.gig_raise('GIG_NOT_A_WORKER'); END IF;
        END
        $$
    """)


def upgrade():
    install(True)


def downgrade():
    install(False)
