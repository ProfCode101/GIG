"""Admin verification review: what the database needs for admins to approve or reject NID submissions.

- The app's NID upload captures the front of the card only, but gig_schema.sql requires a back image
  for every NID. The rule stays for passports (no back page); the NID back becomes optional.
- Adds the gig_schema.sql functions the review uses, which earlier migrations did not create:
  app_actor_role, has_permission, audit, decide_verification, authorize_identity_file_view.
  The definitions are copied from gig_schema.sql; the only change is a notification entity type
  short enough for notifications.entity_type (VARCHAR(20)).
- Seeds the staff permissions and the identity photo retention setting they read.
Every statement is safe to run on a database that already has these.
"""

from alembic import op

revision = "0014_admin_verification_review"
down_revision = "0013_review_notification_seed"
branch_labels = None
depends_on = None

FUNCTIONS = r"""
CREATE OR REPLACE FUNCTION gig.app_actor_role() RETURNS text LANGUAGE sql STABLE AS
$$ SELECT NULLIF(current_setting('app.actor_role', true), '') $$;

CREATE OR REPLACE FUNCTION gig.has_permission(p_user uuid, p_permission text) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
  SELECT EXISTS (SELECT 1 FROM staff_roles s JOIN staff_role_permissions p ON p.role = s.role
                 WHERE s.user_id = p_user AND p.permission = p_permission)
$$;

CREATE OR REPLACE FUNCTION gig.audit(p_action text, p_target_type text, p_target uuid, p_meta jsonb DEFAULT '{}') RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  INSERT INTO audit_log (actor_user_id, actor_role, action, target_type, target_id, metadata)
  VALUES (app_user_id(),
          CASE app_actor_role() WHEN 'admin' THEN 'admin' WHEN 'system' THEN 'system'
               ELSE CASE WHEN EXISTS (SELECT 1 FROM staff_roles WHERE user_id = app_user_id() AND role = 'reviewer')
                         THEN 'reviewer' ELSE 'user' END END,
          p_action, p_target_type, p_target, p_meta);
END $$;

CREATE OR REPLACE FUNCTION gig.decide_verification(p_id uuid, p_decision text, p_reason_code text, p_note text, p_expected_version int)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); v record;
BEGIN
  IF NOT has_permission(u, 'verification.review') THEN PERFORM gig_raise('GIG_STAFF_REQUIRED'); END IF;
  IF p_decision NOT IN ('verified','rejected') THEN PERFORM gig_raise('GIG_BAD_DECISION'); END IF;
  UPDATE identity_verifications SET status = p_decision,
         rejection_reason_code = CASE WHEN p_decision = 'rejected' THEN p_reason_code END,
         rejection_note = CASE WHEN p_decision = 'rejected' THEN p_note END,
         reviewed_by = u, reviewed_at = now(),
         retention_until = now() + make_interval(secs => setting_int('identity_retention_seconds')),
         version = version + 1
   WHERE id = p_id AND status = 'pending' AND version = p_expected_version
  RETURNING * INTO v;
  IF NOT FOUND THEN PERFORM gig_raise('GIG_ALREADY_DECIDED'); END IF;
  UPDATE users SET verification_status = p_decision,
         verified_at = CASE WHEN p_decision = 'verified' THEN now() END WHERE id = v.user_id;
  PERFORM audit(CASE p_decision WHEN 'verified' THEN 'verification.approved' ELSE 'verification.rejected' END,
                'identity_verification', p_id);
  -- notifications.entity_type is VARCHAR(20): 'identity_verification' (gig_schema.sql) does not fit
  PERFORM notify(v.user_id, 'verification_result', NULL, 'verification', p_id);
END $$;

CREATE OR REPLACE FUNCTION gig.authorize_identity_file_view(p_file uuid) RETURNS bytea
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); f record;
BEGIN
  IF NOT has_permission(u, 'identity_files.view') THEN PERFORM gig_raise('GIG_STAFF_REQUIRED'); END IF;
  SELECT * INTO f FROM identity_files WHERE id = p_file;
  IF f.user_id = u THEN PERFORM gig_raise('GIG_STAFF_CONFLICT_OF_INTEREST'); END IF;
  IF f.purged_at IS NOT NULL THEN PERFORM gig_raise('GIG_FILE_PURGED'); END IF;
  PERFORM audit('identity_file.viewed', 'identity_file', p_file);
  RETURN f.storage_key_encrypted;
END $$;
"""


def upgrade() -> None:
    op.execute("ALTER TABLE gig.identity_verifications DROP CONSTRAINT identity_verifications_check")
    op.execute(
        "ALTER TABLE gig.identity_verifications ADD CONSTRAINT identity_verifications_check "
        "CHECK (document_type = 'nid' OR back_file_id IS NULL)"
    )
    op.execute(FUNCTIONS)
    op.execute("""
        INSERT INTO gig.staff_role_permissions (role, permission) VALUES
            ('reviewer', 'verification.review'), ('reviewer', 'identity_files.view'),
            ('admin', 'verification.review'), ('admin', 'identity_files.view')
        ON CONFLICT DO NOTHING
    """)
    op.execute("""
        INSERT INTO gig.platform_settings (key, value_int, origin, description)
        VALUES ('identity_retention_seconds', 15552000, 'industry_default', 'identity images purged 180 days after decision')
        ON CONFLICT (key) DO NOTHING
    """)


def downgrade() -> None:
    # The functions and seed rows come from gig_schema.sql and may be used by later features: kept.
    op.execute("ALTER TABLE gig.identity_verifications DROP CONSTRAINT identity_verifications_check")
    op.execute(
        "ALTER TABLE gig.identity_verifications ADD CONSTRAINT identity_verifications_check "
        "CHECK ((document_type = 'nid') = (back_file_id IS NOT NULL))"
    )
