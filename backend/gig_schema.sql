-- =====================================================================================
-- GIG — escrow-based gig marketplace for Bangladesh
-- Final database schema v1.0  (merges design Steps 1–5 + amendments A1–A14)
--
-- Target  : PostgreSQL 16 or later (tested on 16.x). Needs extension: pgcrypto.
-- Money   : BIGINT poisha (1 BDT = 100 poisha). Prices are whole taka.
-- Time    : TIMESTAMPTZ, stored in UTC; UI shows Asia/Dhaka.
-- Keys    : UUID for user-facing rows; INT/SMALLINT identity for reference data.
-- Session : every request sets app.user_id / app.actor_role / app.reason (see §1).
--
-- Run as a superuser on an empty database:   psql -v ON_ERROR_STOP=1 -f gig_schema.sql
-- =====================================================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- -------------------------------------------------------------------------------------
-- §0  Roles (group roles; create LOGIN roles separately and GRANT these to them)
--     gig_owner    owns every object; SECURITY DEFINER functions run as this role
--     gig_app      the web/API backend acting for clients and gig workers
--     gig_auth     the auth service (sessions, OTPs, reset tokens)
--     gig_system   background jobs: sweeps, payment/refund/payout webhooks
--     gig_reviewer staff: identity verification review
--     gig_admin    staff: disputes, moderation, settings, money operations
-- -------------------------------------------------------------------------------------
DO $$
DECLARE r text;
BEGIN
  FOREACH r IN ARRAY ARRAY['gig_owner','gig_app','gig_auth','gig_system','gig_reviewer','gig_admin'] LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
      EXECUTE format('CREATE ROLE %I NOLOGIN', r);
    END IF;
  END LOOP;
END $$;
GRANT gig_reviewer TO gig_admin;

CREATE SCHEMA gig AUTHORIZATION gig_owner;
SET ROLE gig_owner;
SET search_path = gig, public;

-- No function is executable by PUBLIC unless granted explicitly at the end.
-- (Must be the global form: a per-schema default privilege cannot remove PostgreSQL's built-in PUBLIC EXECUTE.)
ALTER DEFAULT PRIVILEGES FOR ROLE gig_owner REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

-- -------------------------------------------------------------------------------------
-- §1  Request context helpers
-- -------------------------------------------------------------------------------------
CREATE FUNCTION app_user_id() RETURNS uuid LANGUAGE sql STABLE AS
$$ SELECT NULLIF(current_setting('app.user_id', true), '')::uuid $$;

CREATE FUNCTION app_actor_role() RETURNS text LANGUAGE sql STABLE AS
$$ SELECT NULLIF(current_setting('app.actor_role', true), '') $$;

CREATE FUNCTION app_reason() RETURNS text LANGUAGE sql STABLE AS
$$ SELECT NULLIF(current_setting('app.reason', true), '') $$;

-- Sets the acting party for the rest of the current transaction.
CREATE FUNCTION set_actor(p_role text, p_user uuid, p_reason text DEFAULT NULL) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
  IF p_role NOT IN ('client','worker','admin','system') THEN
    RAISE EXCEPTION 'GIG_BAD_ACTOR_ROLE: %', p_role;
  END IF;
  PERFORM set_config('app.actor_role', p_role, true);
  PERFORM set_config('app.user_id', COALESCE(p_user::text, ''), true);
  PERFORM set_config('app.reason', COALESCE(p_reason, ''), true);
END $$;

CREATE FUNCTION trg_touch_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.updated_at := now(); RETURN NEW; END $$;

CREATE FUNCTION trg_forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'GIG_APPEND_ONLY: % on % is not allowed', TG_OP, TG_TABLE_NAME; END $$;

-- -------------------------------------------------------------------------------------
-- §2  Users, staff, files
-- -------------------------------------------------------------------------------------
CREATE TABLE users (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  full_name              VARCHAR(100) NOT NULL CHECK (char_length(btrim(full_name)) > 0),
  email                  VARCHAR(254) UNIQUE CHECK (email = lower(email)),
  email_verified_at      TIMESTAMPTZ,
  mobile_e164            VARCHAR(16) UNIQUE CHECK (mobile_e164 ~ '^\+8801[3-9][0-9]{8}$'),
  mobile_verified_at     TIMESTAMPTZ,
  password_hash          VARCHAR(255),                      -- Argon2id encoded string
  password_updated_at    TIMESTAMPTZ,
  failed_login_attempts  SMALLINT NOT NULL DEFAULT 0 CHECK (failed_login_attempts >= 0),
  locked_until           TIMESTAMPTZ,
  status                 VARCHAR(24) NOT NULL DEFAULT 'pending_verification'
                         CHECK (status IN ('pending_verification','active','suspended','banned','deactivated')),
  verification_status    VARCHAR(16) NOT NULL DEFAULT 'not_submitted'
                         CHECK (verification_status IN ('not_submitted','pending','verified','rejected')),
  verified_at            TIMESTAMPTZ,
  avatar_file_id         UUID,                              -- FK added after files
  last_login_at          TIMESTAMPTZ,
  created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  deleted_at             TIMESTAMPTZ,
  CHECK ((verification_status = 'verified') = (verified_at IS NOT NULL)),
  -- live accounts need both email and phone (Module 1); deleted accounts are PII-scrubbed
  CHECK (deleted_at IS NOT NULL OR (email IS NOT NULL AND mobile_e164 IS NOT NULL)),
  CHECK (deleted_at IS NULL OR status = 'deactivated')
);

CREATE TABLE files (
  id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_user_id      UUID NOT NULL REFERENCES users(id),
  purpose            VARCHAR(20) NOT NULL CHECK (purpose IN
                       ('avatar','portfolio','job_attachment','delivery','chat','report','dispute_evidence')),
  storage_key        VARCHAR(512) NOT NULL UNIQUE,
  original_filename  VARCHAR(255) NOT NULL,
  mime_type          VARCHAR(100) NOT NULL CHECK (mime_type IN (
                       'image/jpeg','image/png','image/webp','application/pdf',
                       'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                       'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                       'application/zip','text/plain')),
  size_bytes         BIGINT NOT NULL CHECK (size_bytes > 0 AND size_bytes <= 26214400),   -- 25 MB
  sha256             BYTEA,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX files_by_owner ON files (owner_user_id, created_at);
ALTER TABLE users ADD CONSTRAINT users_avatar_fk FOREIGN KEY (avatar_file_id) REFERENCES files(id) ON DELETE SET NULL;

CREATE TABLE user_social_accounts (       -- social login: later module; table kept for the design
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id           UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  provider          VARCHAR(20) NOT NULL CHECK (provider IN ('google','facebook')),
  provider_user_id  VARCHAR(255) NOT NULL,
  provider_email    VARCHAR(254),
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_used_at      TIMESTAMPTZ,
  UNIQUE (provider, provider_user_id),
  UNIQUE (user_id, provider)
);

CREATE TABLE staff_roles (
  user_id     UUID PRIMARY KEY REFERENCES users(id),
  role        VARCHAR(10) NOT NULL CHECK (role IN ('admin','reviewer')),
  granted_by  UUID REFERENCES users(id),
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE staff_role_permissions (
  role        VARCHAR(10) NOT NULL CHECK (role IN ('admin','reviewer')),
  permission  VARCHAR(40) NOT NULL,
  PRIMARY KEY (role, permission)
);

CREATE FUNCTION has_permission(p_user uuid, p_permission text) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
  SELECT EXISTS (SELECT 1 FROM staff_roles s JOIN staff_role_permissions p ON p.role = s.role
                 WHERE s.user_id = p_user AND p.permission = p_permission)
$$;

-- -------------------------------------------------------------------------------------
-- §3  Platform settings (every tunable value; snapshotted onto jobs/escrows when used)
-- -------------------------------------------------------------------------------------
CREATE TABLE platform_settings (
  key          VARCHAR(60) PRIMARY KEY,
  value_int    BIGINT,
  value_text   TEXT,
  origin       VARCHAR(16) NOT NULL CHECK (origin IN ('owner_decision','industry_default')),
  description  TEXT NOT NULL,
  updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_by   UUID REFERENCES users(id),
  CHECK ((value_int IS NULL) <> (value_text IS NULL))
);

CREATE TABLE platform_settings_history (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  key         VARCHAR(60) NOT NULL,
  old_int     BIGINT, new_int BIGINT, old_text TEXT, new_text TEXT,
  changed_by  UUID,
  changed_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE FUNCTION trg_settings_history() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  INSERT INTO platform_settings_history (key, old_int, new_int, old_text, new_text, changed_by)
  VALUES (NEW.key, OLD.value_int, NEW.value_int, OLD.value_text, NEW.value_text, app_user_id());
  NEW.updated_at := now(); NEW.updated_by := app_user_id();
  RETURN NEW;
END $$;
CREATE TRIGGER settings_history BEFORE UPDATE ON platform_settings
  FOR EACH ROW EXECUTE FUNCTION trg_settings_history();
CREATE TRIGGER settings_history_append_only BEFORE UPDATE OR DELETE ON platform_settings_history
  FOR EACH ROW EXECUTE FUNCTION trg_forbid_change();

CREATE FUNCTION setting_int(p_key text) RETURNS bigint LANGUAGE plpgsql STABLE
SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE v bigint;
BEGIN
  SELECT value_int INTO v FROM platform_settings WHERE key = p_key;
  IF NOT FOUND OR v IS NULL THEN RAISE EXCEPTION 'GIG_SETTING_MISSING: %', p_key; END IF;
  RETURN v;
END $$;

CREATE FUNCTION setting_text(p_key text) RETURNS text LANGUAGE plpgsql STABLE
SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE v text;
BEGIN
  SELECT value_text INTO v FROM platform_settings WHERE key = p_key;
  IF NOT FOUND OR v IS NULL THEN RAISE EXCEPTION 'GIG_SETTING_MISSING: %', p_key; END IF;
  RETURN v;
END $$;

-- -------------------------------------------------------------------------------------
-- §4  Locations, categories, skills
-- -------------------------------------------------------------------------------------
CREATE TABLE divisions (
  id          SMALLINT PRIMARY KEY,
  slug        VARCHAR(40) NOT NULL UNIQUE,
  name_en     VARCHAR(60) NOT NULL,
  name_bn     VARCHAR(60) NOT NULL,
  sort_order  SMALLINT NOT NULL DEFAULT 0
);

CREATE TABLE districts (
  id           SMALLINT PRIMARY KEY,
  division_id  SMALLINT NOT NULL REFERENCES divisions(id),
  slug         VARCHAR(40) NOT NULL,
  name_en      VARCHAR(60) NOT NULL,
  name_bn      VARCHAR(60) NOT NULL,
  UNIQUE (division_id, slug),
  UNIQUE (id, division_id)
);

CREATE TABLE areas (
  id           INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  district_id  SMALLINT NOT NULL REFERENCES districts(id),
  slug         VARCHAR(60) NOT NULL,
  name_en      VARCHAR(80) NOT NULL,
  name_bn      VARCHAR(80) NOT NULL,
  area_type    VARCHAR(10) NOT NULL CHECK (area_type IN ('upazila','thana')),
  is_active    BOOLEAN NOT NULL DEFAULT true,
  UNIQUE (district_id, slug),
  UNIQUE (id, district_id)
);

CREATE TABLE categories (
  id          INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  parent_id   INT REFERENCES categories(id),
  slug        VARCHAR(60) NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9-]+$'),
  name_en     VARCHAR(80) NOT NULL,
  name_bn     VARCHAR(80) NOT NULL,
  icon_key    VARCHAR(50),
  sort_order  SMALLINT NOT NULL DEFAULT 0,
  is_active   BOOLEAN NOT NULL DEFAULT true,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (parent_id IS NULL OR parent_id <> id)
);
CREATE INDEX categories_by_parent ON categories (parent_id, sort_order);

-- at most two levels (category → sub-category)
CREATE FUNCTION trg_categories_depth() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  IF NEW.parent_id IS NOT NULL AND EXISTS
     (SELECT 1 FROM categories WHERE id = NEW.parent_id AND parent_id IS NOT NULL) THEN
    RAISE EXCEPTION 'GIG_CATEGORY_TOO_DEEP: only two levels are allowed';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER categories_depth BEFORE INSERT OR UPDATE OF parent_id ON categories
  FOR EACH ROW EXECUTE FUNCTION trg_categories_depth();

CREATE TABLE skills (
  id           INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  slug         VARCHAR(60) NOT NULL UNIQUE,
  name_en      VARCHAR(80) NOT NULL,
  name_bn      VARCHAR(80) NOT NULL,
  category_id  INT REFERENCES categories(id),
  is_active    BOOLEAN NOT NULL DEFAULT true,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX skills_by_category ON skills (category_id);

-- -------------------------------------------------------------------------------------
-- §5  Profiles (one account can hold both roles; a role = its profile row)
-- -------------------------------------------------------------------------------------
CREATE TABLE client_profiles (
  user_id          UUID PRIMARY KEY REFERENCES users(id) ON DELETE RESTRICT,
  default_area_id  INT REFERENCES areas(id),
  rating_count     INT NOT NULL DEFAULT 0,
  rating_sum       INT NOT NULL DEFAULT 0,
  rating_1 INT NOT NULL DEFAULT 0, rating_2 INT NOT NULL DEFAULT 0, rating_3 INT NOT NULL DEFAULT 0,
  rating_4 INT NOT NULL DEFAULT 0, rating_5 INT NOT NULL DEFAULT 0,
  rating_avg       NUMERIC(3,2) GENERATED ALWAYS AS
                   (CASE WHEN rating_count > 0 THEN round(rating_sum::numeric / rating_count, 2) END) STORED,
  jobs_paid_count  INT NOT NULL DEFAULT 0 CHECK (jobs_paid_count >= 0),
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT client_rating_consistent CHECK (
    LEAST(rating_1, rating_2, rating_3, rating_4, rating_5) >= 0
    AND rating_count = rating_1 + rating_2 + rating_3 + rating_4 + rating_5
    AND rating_sum   = rating_1 + 2*rating_2 + 3*rating_3 + 4*rating_4 + 5*rating_5)
);

CREATE TABLE gig_worker_profiles (
  user_id               UUID PRIMARY KEY REFERENCES users(id) ON DELETE RESTRICT,
  bio                   TEXT CHECK (char_length(bio) <= 2000),
  rating_count          INT NOT NULL DEFAULT 0,
  rating_sum            INT NOT NULL DEFAULT 0,
  rating_1 INT NOT NULL DEFAULT 0, rating_2 INT NOT NULL DEFAULT 0, rating_3 INT NOT NULL DEFAULT 0,
  rating_4 INT NOT NULL DEFAULT 0, rating_5 INT NOT NULL DEFAULT 0,
  rating_avg            NUMERIC(3,2) GENERATED ALWAYS AS
                        (CASE WHEN rating_count > 0 THEN round(rating_sum::numeric / rating_count, 2) END) STORED,
  completed_jobs_count  INT NOT NULL DEFAULT 0 CHECK (completed_jobs_count >= 0),
  created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT worker_rating_consistent CHECK (
    LEAST(rating_1, rating_2, rating_3, rating_4, rating_5) >= 0
    AND rating_count = rating_1 + rating_2 + rating_3 + rating_4 + rating_5
    AND rating_sum   = rating_1 + 2*rating_2 + 3*rating_3 + 4*rating_4 + 5*rating_5)
);

CREATE TABLE worker_skills (
  worker_user_id  UUID NOT NULL REFERENCES gig_worker_profiles(user_id) ON DELETE CASCADE,
  skill_id        INT NOT NULL REFERENCES skills(id),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (worker_user_id, skill_id)
);
CREATE INDEX worker_skills_by_skill ON worker_skills (skill_id, worker_user_id);

CREATE TABLE worker_portfolio_items (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  worker_user_id  UUID NOT NULL REFERENCES gig_worker_profiles(user_id) ON DELETE CASCADE,
  title           VARCHAR(120) NOT NULL CHECK (char_length(btrim(title)) > 0),
  description     TEXT CHECK (char_length(description) <= 2000),
  category_id     INT REFERENCES categories(id),
  external_url    VARCHAR(2048) CHECK (external_url LIKE 'https://%'),
  sort_order      SMALLINT NOT NULL DEFAULT 0,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX portfolio_by_worker ON worker_portfolio_items (worker_user_id, sort_order);

CREATE TABLE portfolio_item_files (
  portfolio_item_id  UUID NOT NULL REFERENCES worker_portfolio_items(id) ON DELETE CASCADE,
  file_id            UUID NOT NULL UNIQUE REFERENCES files(id),
  sort_order         SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (portfolio_item_id, file_id)
);

-- -------------------------------------------------------------------------------------
-- §6  Auth: sessions, attempts, OTPs, email verification, password reset (Module 1)
-- -------------------------------------------------------------------------------------
CREATE TABLE user_sessions (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id          UUID NOT NULL REFERENCES users(id),
  token_hash       BYTEA NOT NULL UNIQUE,                 -- SHA-256 of a 32-byte random token
  is_staff_session BOOLEAN NOT NULL DEFAULT false,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_seen_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_auth_at     TIMESTAMPTZ NOT NULL DEFAULT now(),   -- password re-entered (step-up for sensitive actions)
  expires_at       TIMESTAMPTZ NOT NULL,
  idle_expires_at  TIMESTAMPTZ NOT NULL,
  revoked_at       TIMESTAMPTZ,
  revoked_reason   VARCHAR(20) CHECK (revoked_reason IN
                     ('logout','rotated','password_reset','password_change','admin','account_suspended','expired')),
  ip               INET,
  user_agent       TEXT,
  CHECK ((revoked_at IS NULL) = (revoked_reason IS NULL)),
  CHECK (expires_at > created_at)
);
CREATE INDEX user_sessions_active ON user_sessions (user_id) WHERE revoked_at IS NULL;

CREATE TABLE auth_attempts (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  kind             VARCHAR(16) NOT NULL CHECK (kind IN ('login','signup','reset_request','otp_send')),
  identifier_hmac  BYTEA NOT NULL,                       -- HMAC of normalized email/phone; raw value never stored
  user_id          UUID REFERENCES users(id),
  ip               INET NOT NULL,
  success          BOOLEAN NOT NULL,
  failure_reason   VARCHAR(20) CHECK (failure_reason IN ('bad_credentials','locked','blocked_status','rate_limited')),
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (success = (failure_reason IS NULL))
);
CREATE INDEX auth_attempts_by_ip         ON auth_attempts (kind, ip, created_at);
CREATE INDEX auth_attempts_by_identifier ON auth_attempts (kind, identifier_hmac, created_at);

CREATE TABLE phone_otps (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id        UUID REFERENCES users(id),
  phone_e164     VARCHAR(16) NOT NULL CHECK (phone_e164 ~ '^\+8801[3-9][0-9]{8}$'),
  purpose        VARCHAR(16) NOT NULL CHECK (purpose IN ('verify_phone','password_reset','payout_account')),
  code_hash      BYTEA NOT NULL,                         -- HMAC-SHA256(server secret, code)
  expires_at     TIMESTAMPTZ NOT NULL,
  attempts       SMALLINT NOT NULL DEFAULT 0,
  max_attempts   SMALLINT NOT NULL,
  consumed_at    TIMESTAMPTZ,
  superseded_at  TIMESTAMPTZ,
  request_ip     INET,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (attempts >= 0 AND attempts <= max_attempts),
  CHECK (expires_at > created_at),
  CHECK (consumed_at IS NULL OR superseded_at IS NULL)
);
CREATE UNIQUE INDEX phone_otps_one_active ON phone_otps (phone_e164, purpose)
  WHERE consumed_at IS NULL AND superseded_at IS NULL;
CREATE INDEX phone_otps_send_log ON phone_otps (phone_e164, created_at);

CREATE TABLE email_verification_tokens (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID NOT NULL REFERENCES users(id),
  email           VARCHAR(254) NOT NULL,
  token_hash      BYTEA NOT NULL UNIQUE,
  expires_at      TIMESTAMPTZ NOT NULL,
  used_at         TIMESTAMPTZ,
  invalidated_at  TIMESTAMPTZ,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (used_at IS NULL OR invalidated_at IS NULL)
);
CREATE UNIQUE INDEX email_verification_one_live ON email_verification_tokens (user_id)
  WHERE used_at IS NULL AND invalidated_at IS NULL;

CREATE TABLE password_reset_tokens (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID NOT NULL REFERENCES users(id),
  token_hash      BYTEA NOT NULL UNIQUE,
  channel         VARCHAR(5) NOT NULL CHECK (channel IN ('email','sms')),
  expires_at      TIMESTAMPTZ NOT NULL,
  used_at         TIMESTAMPTZ,
  invalidated_at  TIMESTAMPTZ,
  requester_ip    INET,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (used_at IS NULL OR invalidated_at IS NULL)
);
CREATE UNIQUE INDEX password_reset_one_live ON password_reset_tokens (user_id)
  WHERE used_at IS NULL AND invalidated_at IS NULL;

-- -------------------------------------------------------------------------------------
-- §7  Identity verification (stricter privacy than normal files)
-- -------------------------------------------------------------------------------------
CREATE TABLE identity_files (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id                UUID NOT NULL REFERENCES users(id),
  kind                   VARCHAR(16) NOT NULL CHECK (kind IN
                           ('document_front','document_back','passport_page','selfie','liveness_frame')),
  storage_key_encrypted  BYTEA,                         -- KMS-encrypted object key; NULL once purged
  content_sha256         BYTEA,
  mime_type              VARCHAR(10) NOT NULL CHECK (mime_type IN ('image/jpeg','image/png','image/webp')),
  size_bytes             INT NOT NULL CHECK (size_bytes > 0 AND size_bytes <= 5242880),
  exif_stripped          BOOLEAN NOT NULL CHECK (exif_stripped),
  created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  purged_at              TIMESTAMPTZ,
  CHECK ((purged_at IS NULL) = (storage_key_encrypted IS NOT NULL))
);

CREATE TABLE identity_verifications (
  id                         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id                    UUID NOT NULL REFERENCES users(id),
  document_type              VARCHAR(8) NOT NULL CHECK (document_type IN ('nid','passport')),
  document_number_encrypted  BYTEA,                     -- NULL once purged
  document_number_hmac       BYTEA NOT NULL,            -- kept for duplicate-account detection
  front_file_id              UUID NOT NULL REFERENCES identity_files(id),
  back_file_id               UUID REFERENCES identity_files(id),
  selfie_file_id             UUID NOT NULL REFERENCES identity_files(id),
  liveness_result            VARCHAR(8) NOT NULL DEFAULT 'not_run' CHECK (liveness_result IN ('not_run','passed','failed')),
  face_match_status          VARCHAR(8) NOT NULL DEFAULT 'queued' CHECK (face_match_status IN ('queued','done','error')),
  face_match_score           NUMERIC(5,4) CHECK (face_match_score BETWEEN 0 AND 1),
  face_match_threshold       NUMERIC(5,4) CHECK (face_match_threshold BETWEEN 0 AND 1),
  face_match_result          VARCHAR(10) CHECK (face_match_result IN ('match','no_match','no_face')),  -- advisory only
  face_match_provider        VARCHAR(40),
  document_face_found        BOOLEAN,
  selfie_face_found          BOOLEAN,
  flag_no_face               BOOLEAN NOT NULL DEFAULT false,
  flag_duplicate_of_user_id  UUID REFERENCES users(id),
  status                     VARCHAR(10) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','verified','rejected')),
  rejection_reason_code      VARCHAR(20) CHECK (rejection_reason_code IN
                               ('blurry_document','face_mismatch','document_expired','name_mismatch','suspected_fraud','other')),
  rejection_note             TEXT,
  reviewed_by                UUID REFERENCES users(id),
  reviewed_at                TIMESTAMPTZ,
  retention_until            TIMESTAMPTZ,
  files_purged_at            TIMESTAMPTZ,
  version                    INT NOT NULL DEFAULT 0,
  created_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK ((document_type = 'nid') = (back_file_id IS NOT NULL)),
  CHECK ((status = 'pending') = (reviewed_at IS NULL AND reviewed_by IS NULL)),
  CHECK ((status = 'rejected') = (rejection_reason_code IS NOT NULL)),
  CHECK (rejection_reason_code IS DISTINCT FROM 'other' OR char_length(btrim(rejection_note)) > 0),
  CHECK (reviewed_by IS NULL OR reviewed_by <> user_id),
  CHECK (status = 'pending' OR retention_until IS NOT NULL)
);
CREATE UNIQUE INDEX identity_one_pending ON identity_verifications (user_id) WHERE status = 'pending';
CREATE INDEX identity_by_user      ON identity_verifications (user_id, created_at);
CREATE INDEX identity_doc_hmac     ON identity_verifications (document_number_hmac) WHERE status = 'verified';
CREATE INDEX identity_queue        ON identity_verifications
  ((flag_no_face OR flag_duplicate_of_user_id IS NOT NULL) DESC, created_at) WHERE status = 'pending';
CREATE INDEX identity_purge_due    ON identity_verifications (retention_until) WHERE files_purged_at IS NULL AND status <> 'pending';

-- -------------------------------------------------------------------------------------
-- §8  Jobs
-- -------------------------------------------------------------------------------------
CREATE TABLE jobs (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  client_user_id         UUID NOT NULL REFERENCES client_profiles(user_id) ON DELETE RESTRICT,
  category_id            INT NOT NULL REFERENCES categories(id),
  title                  VARCHAR(150) NOT NULL CHECK (char_length(btrim(title)) > 0),
  description            TEXT NOT NULL CHECK (char_length(btrim(description)) BETWEEN 1 AND 5000),
  budget_poisha          BIGINT NOT NULL CHECK (budget_poisha > 0 AND budget_poisha % 100 = 0),  -- whole taka
  duration_value         INT NOT NULL CHECK (duration_value > 0),
  duration_unit          VARCHAR(6) NOT NULL CHECK (duration_unit IN ('hours','days','weeks','months')),
  deadline_at            TIMESTAMPTZ NOT NULL,          -- last moment to APPLY
  hire_by_at             TIMESTAMPTZ NOT NULL,          -- deadline_at + hire window (snapshot)
  unpaid_expires_at      TIMESTAMPTZ NOT NULL,          -- a never-funded 'posted' job auto-cancels here
  is_remote              BOOLEAN NOT NULL,
  division_id            SMALLINT,
  district_id            SMALLINT,
  area_id                INT,
  status                 VARCHAR(20) NOT NULL DEFAULT 'posted' CHECK (status IN
                           ('posted','funded','assigned','in_progress','completed','payment_released','disputed','cancelled')),
  cancellation_reason    VARCHAR(24) CHECK (cancellation_reason IN
                           ('client_cancelled','unpaid_expired','hire_window_expired','worker_no_show',
                            'dispute_resolved','admin_cancelled')),
  hired_proposal_id      UUID,
  hired_worker_user_id   UUID REFERENCES gig_worker_profiles(user_id),
  hired_proposal_status  VARCHAR(8) CHECK (hired_proposal_status = 'accepted'),
  hired_at               TIMESTAMPTZ,
  start_by_at            TIMESTAMPTZ,                   -- no-show deadline (hired_at + 3 days)
  started_at             TIMESTAMPTZ,
  due_window_seconds     BIGINT CHECK (due_window_seconds > 0),
  due_at                 TIMESTAMPTZ,
  completed_at           TIMESTAMPTZ,
  auto_release_at        TIMESTAMPTZ,
  status_changed_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  version                INT NOT NULL DEFAULT 0,
  created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  deleted_at             TIMESTAMPTZ,                   -- moderation takedown only
  CHECK (deadline_at > created_at),
  CHECK (hire_by_at > deadline_at),
  CHECK ((is_remote AND division_id IS NULL AND district_id IS NULL AND area_id IS NULL)
      OR (NOT is_remote AND division_id IS NOT NULL AND district_id IS NOT NULL AND area_id IS NOT NULL)),
  FOREIGN KEY (area_id, district_id)     REFERENCES areas (id, district_id),
  FOREIGN KEY (district_id, division_id) REFERENCES districts (id, division_id),
  CHECK ((status = 'cancelled') = (cancellation_reason IS NOT NULL)),
  CHECK ((hired_proposal_id IS NULL) = (hired_worker_user_id IS NULL)
     AND (hired_proposal_id IS NULL) = (hired_proposal_status IS NULL)
     AND (hired_proposal_id IS NULL) = (hired_at IS NULL)),
  CHECK ((status IN ('posted','funded') AND hired_proposal_id IS NULL)
      OR (status IN ('assigned','in_progress','completed','payment_released','disputed') AND hired_proposal_id IS NOT NULL)
      OR  status = 'cancelled'),
  CHECK ((status = 'completed') = (auto_release_at IS NOT NULL)),
  CHECK ((due_at IS NULL) = (due_window_seconds IS NULL)),
  CHECK (start_by_at IS NULL OR start_by_at > hired_at),
  UNIQUE (id, client_user_id),
  UNIQUE (id, client_user_id, budget_poisha),
  UNIQUE (id, hired_worker_user_id),
  UNIQUE (id, client_user_id, hired_worker_user_id)
);

CREATE TABLE job_addresses (                  -- exact address; visible only under the reveal rule
  job_id        UUID PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
  address_line  TEXT NOT NULL CHECK (char_length(btrim(address_line)) BETWEEN 1 AND 500),
  landmark      VARCHAR(200),
  latitude      NUMERIC(9,6) CHECK (latitude BETWEEN -90 AND 90),
  longitude     NUMERIC(9,6) CHECK (longitude BETWEEN -180 AND 180),
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK ((latitude IS NULL) = (longitude IS NULL))
);

CREATE TABLE job_skills (
  job_id    UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  skill_id  INT  NOT NULL REFERENCES skills(id),
  PRIMARY KEY (job_id, skill_id)
);
CREATE INDEX job_skills_by_skill ON job_skills (skill_id, job_id);

CREATE TABLE job_attachments (
  job_id      UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  file_id     UUID NOT NULL UNIQUE REFERENCES files(id),
  sort_order  SMALLINT NOT NULL DEFAULT 0,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (job_id, file_id)
);

CREATE TABLE job_status_transitions (
  from_status  VARCHAR(20) NOT NULL,
  to_status    VARCHAR(20) NOT NULL,
  actor_role   VARCHAR(8)  NOT NULL CHECK (actor_role IN ('client','worker','admin','system')),
  PRIMARY KEY (from_status, to_status, actor_role)
);

CREATE TABLE job_status_history (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id         UUID NOT NULL REFERENCES jobs(id),
  from_status    VARCHAR(20),
  to_status      VARCHAR(20) NOT NULL,
  actor_role     VARCHAR(8) NOT NULL CHECK (actor_role IN ('client','worker','admin','system')),
  actor_user_id  UUID REFERENCES users(id),
  reason         VARCHAR(40),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK ((actor_role = 'system') = (actor_user_id IS NULL))
);
CREATE INDEX job_status_history_by_job ON job_status_history (job_id, created_at);

-- -------------------------------------------------------------------------------------
-- §9  Proposals
-- -------------------------------------------------------------------------------------
CREATE TABLE proposals (
  id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id             UUID NOT NULL,
  client_user_id     UUID NOT NULL,                   -- copy of job owner (blocks self-apply)
  job_budget_poisha  BIGINT NOT NULL,                 -- copy of job budget (enforces bid <= budget)
  worker_user_id     UUID NOT NULL REFERENCES gig_worker_profiles(user_id),
  cover_letter       TEXT NOT NULL CHECK (char_length(btrim(cover_letter)) BETWEEN 1 AND 5000),
  bid_poisha         BIGINT NOT NULL CHECK (bid_poisha > 0 AND bid_poisha % 100 = 0),
  delivery_value     INT NOT NULL CHECK (delivery_value > 0),
  delivery_unit      VARCHAR(6) NOT NULL CHECK (delivery_unit IN ('hours','days','weeks','months')),
  status             VARCHAR(10) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','withdrawn','accepted','rejected')),
  rejection_reason   VARCHAR(24) CHECK (rejection_reason IN
                       ('another_worker_hired','job_closed','client_declined','worker_ineligible')),
  accepted_at        TIMESTAMPTZ,
  withdrawn_at       TIMESTAMPTZ,
  rejected_at        TIMESTAMPTZ,
  edited_at          TIMESTAMPTZ,
  status_changed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  version            INT NOT NULL DEFAULT 0,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (job_id, client_user_id, job_budget_poisha) REFERENCES jobs (id, client_user_id, budget_poisha),
  CHECK (worker_user_id <> client_user_id),
  CHECK (bid_poisha <= job_budget_poisha),
  CHECK ((status = 'rejected') = (rejection_reason IS NOT NULL)),
  CHECK (status <> 'pending'   OR (accepted_at IS NULL AND withdrawn_at IS NULL AND rejected_at IS NULL)),
  CHECK (status <> 'accepted'  OR (accepted_at IS NOT NULL AND withdrawn_at IS NULL AND rejected_at IS NULL)),
  CHECK (status <> 'withdrawn' OR (withdrawn_at IS NOT NULL AND accepted_at IS NULL AND rejected_at IS NULL)),
  CHECK (status <> 'rejected'  OR (rejected_at IS NOT NULL AND accepted_at IS NULL AND withdrawn_at IS NULL)),
  UNIQUE (id, job_id, worker_user_id, status)
);
CREATE UNIQUE INDEX proposals_one_active_per_worker ON proposals (job_id, worker_user_id) WHERE status IN ('pending','accepted');
CREATE UNIQUE INDEX proposals_one_accepted_per_job  ON proposals (job_id) WHERE status = 'accepted';
CREATE INDEX proposals_by_job            ON proposals (job_id, status, created_at DESC);
CREATE INDEX proposals_by_worker         ON proposals (worker_user_id, created_at DESC);
CREATE INDEX proposals_pending_by_worker ON proposals (worker_user_id, created_at DESC) WHERE status = 'pending';
CREATE INDEX proposals_by_client         ON proposals (client_user_id);

-- the hired pointer must be an ACCEPTED proposal of THIS job by THIS worker
ALTER TABLE jobs ADD CONSTRAINT jobs_hired_proposal_fk
  FOREIGN KEY (hired_proposal_id, id, hired_worker_user_id, hired_proposal_status)
  REFERENCES proposals (id, job_id, worker_user_id, status) DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE proposal_status_transitions (
  from_status  VARCHAR(10) NOT NULL,
  to_status    VARCHAR(10) NOT NULL,
  actor_role   VARCHAR(8)  NOT NULL CHECK (actor_role IN ('client','worker','admin','system')),
  PRIMARY KEY (from_status, to_status, actor_role)
);

CREATE TABLE proposal_status_history (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  proposal_id    UUID NOT NULL REFERENCES proposals(id),
  from_status    VARCHAR(10),
  to_status      VARCHAR(10) NOT NULL,
  actor_role     VARCHAR(8) NOT NULL CHECK (actor_role IN ('client','worker','admin','system')),
  actor_user_id  UUID REFERENCES users(id),
  reason         VARCHAR(40),
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK ((actor_role = 'system') = (actor_user_id IS NULL))
);
CREATE INDEX proposal_status_history_by_proposal ON proposal_status_history (proposal_id, created_at);

-- -------------------------------------------------------------------------------------
-- §10  Status guards: the database enforces WHO may make WHICH move, and logs every move
-- -------------------------------------------------------------------------------------
CREATE FUNCTION trg_jobs_status_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE r text := app_actor_role(); u uuid := app_user_id();
BEGIN
  IF TG_OP = 'INSERT' THEN
    IF NEW.status <> 'posted' THEN RAISE EXCEPTION 'GIG_JOB_MUST_START_POSTED'; END IF;
    IF r IS DISTINCT FROM 'client' OR u IS DISTINCT FROM NEW.client_user_id THEN
      RAISE EXCEPTION 'GIG_ACTOR_NOT_JOB_OWNER';
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.status IS NOT DISTINCT FROM OLD.status THEN RETURN NEW; END IF;
  IF r IS NULL THEN RAISE EXCEPTION 'GIG_NO_ACTOR: set app.actor_role before changing status'; END IF;
  IF r = 'admin' AND NOT EXISTS (SELECT 1 FROM staff_roles WHERE user_id = u AND role = 'admin') THEN
    RAISE EXCEPTION 'GIG_ADMIN_REQUIRED';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM job_status_transitions
                 WHERE from_status = OLD.status AND to_status = NEW.status AND actor_role = r) THEN
    RAISE EXCEPTION 'GIG_ILLEGAL_JOB_TRANSITION: % -> % by %', OLD.status, NEW.status, r;
  END IF;
  IF (r = 'client' AND u IS DISTINCT FROM OLD.client_user_id)
  OR (r = 'worker' AND u IS DISTINCT FROM OLD.hired_worker_user_id) THEN
    RAISE EXCEPTION 'GIG_ACTOR_NOT_PARTY';
  END IF;
  NEW.status_changed_at := now();
  NEW.version := OLD.version + 1;
  RETURN NEW;
END $$;
CREATE TRIGGER jobs_status_guard BEFORE INSERT OR UPDATE OF status ON jobs
  FOR EACH ROW EXECUTE FUNCTION trg_jobs_status_guard();

CREATE FUNCTION trg_jobs_status_log() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  INSERT INTO job_status_history (job_id, from_status, to_status, actor_role, actor_user_id, reason)
  VALUES (NEW.id, CASE WHEN TG_OP = 'UPDATE' THEN OLD.status END, NEW.status, app_actor_role(),
          CASE WHEN app_actor_role() <> 'system' THEN app_user_id() END, app_reason());
  RETURN NULL;
END $$;
CREATE TRIGGER jobs_status_log_ins AFTER INSERT ON jobs FOR EACH ROW EXECUTE FUNCTION trg_jobs_status_log();
CREATE TRIGGER jobs_status_log_upd AFTER UPDATE OF status ON jobs
  FOR EACH ROW WHEN (OLD.status IS DISTINCT FROM NEW.status) EXECUTE FUNCTION trg_jobs_status_log();

CREATE FUNCTION trg_proposals_status_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE r text := app_actor_role(); u uuid := app_user_id();
BEGIN
  IF TG_OP = 'INSERT' THEN
    IF NEW.status <> 'pending' THEN RAISE EXCEPTION 'GIG_PROPOSAL_MUST_START_PENDING'; END IF;
    IF r IS DISTINCT FROM 'worker' OR u IS DISTINCT FROM NEW.worker_user_id THEN
      RAISE EXCEPTION 'GIG_ACTOR_NOT_APPLICANT';
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.status IS NOT DISTINCT FROM OLD.status THEN RETURN NEW; END IF;
  IF r IS NULL THEN RAISE EXCEPTION 'GIG_NO_ACTOR'; END IF;
  IF NOT EXISTS (SELECT 1 FROM proposal_status_transitions
                 WHERE from_status = OLD.status AND to_status = NEW.status AND actor_role = r) THEN
    RAISE EXCEPTION 'GIG_ILLEGAL_PROPOSAL_TRANSITION: % -> % by %', OLD.status, NEW.status, r;
  END IF;
  IF (r = 'client' AND u IS DISTINCT FROM OLD.client_user_id)
  OR (r = 'worker' AND u IS DISTINCT FROM OLD.worker_user_id) THEN
    RAISE EXCEPTION 'GIG_ACTOR_NOT_PARTY';
  END IF;
  NEW.status_changed_at := now();
  NEW.version := OLD.version + 1;
  RETURN NEW;
END $$;
CREATE TRIGGER proposals_status_guard BEFORE INSERT OR UPDATE OF status ON proposals
  FOR EACH ROW EXECUTE FUNCTION trg_proposals_status_guard();

CREATE FUNCTION trg_proposals_status_log() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  INSERT INTO proposal_status_history (proposal_id, from_status, to_status, actor_role, actor_user_id, reason)
  VALUES (NEW.id, CASE WHEN TG_OP = 'UPDATE' THEN OLD.status END, NEW.status, app_actor_role(),
          CASE WHEN app_actor_role() <> 'system' THEN app_user_id() END, app_reason());
  RETURN NULL;
END $$;
CREATE TRIGGER proposals_status_log_ins AFTER INSERT ON proposals FOR EACH ROW EXECUTE FUNCTION trg_proposals_status_log();
CREATE TRIGGER proposals_status_log_upd AFTER UPDATE OF status ON proposals
  FOR EACH ROW WHEN (OLD.status IS DISTINCT FROM NEW.status) EXECUTE FUNCTION trg_proposals_status_log();

CREATE TRIGGER job_status_history_append_only      BEFORE UPDATE OR DELETE ON job_status_history      FOR EACH ROW EXECUTE FUNCTION trg_forbid_change();
CREATE TRIGGER proposal_status_history_append_only BEFORE UPDATE OR DELETE ON proposal_status_history FOR EACH ROW EXECUTE FUNCTION trg_forbid_change();

-- -------------------------------------------------------------------------------------
-- §11  Ledger (double-entry, append-only, no overdraft)
-- -------------------------------------------------------------------------------------
CREATE TABLE ledger_accounts (
  id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  type            VARCHAR(28) NOT NULL CHECK (type IN (
                    'aggregator_clearing','gateway_charges_absorbed','platform_revenue',
                    'client_funds','client_refund_payable','job_escrow',
                    'worker_pending','worker_payable','payout_in_transit')),
  owner_user_id   UUID REFERENCES users(id),
  job_id          UUID REFERENCES jobs(id),
  balance_poisha  BIGINT NOT NULL DEFAULT 0,
  allow_negative  BOOLEAN NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (allow_negative OR balance_poisha >= 0),                        -- no overdraft
  CHECK (allow_negative = (type IN ('aggregator_clearing','gateway_charges_absorbed'))),
  CHECK (type <> 'job_escrow' OR (job_id IS NOT NULL AND owner_user_id IS NULL)),
  CHECK (type NOT IN ('client_funds','client_refund_payable','worker_pending','worker_payable','payout_in_transit')
         OR (owner_user_id IS NOT NULL AND job_id IS NULL)),
  CHECK (type NOT IN ('aggregator_clearing','gateway_charges_absorbed','platform_revenue')
         OR (owner_user_id IS NULL AND job_id IS NULL))
);
CREATE UNIQUE INDEX ledger_accounts_system ON ledger_accounts (type) WHERE owner_user_id IS NULL AND job_id IS NULL;
CREATE UNIQUE INDEX ledger_accounts_user   ON ledger_accounts (type, owner_user_id) WHERE owner_user_id IS NOT NULL;
CREATE UNIQUE INDEX ledger_accounts_job    ON ledger_accounts (job_id) WHERE type = 'job_escrow';

CREATE TABLE escrows (
  id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id                      UUID NOT NULL UNIQUE REFERENCES jobs(id),
  client_user_id              UUID NOT NULL REFERENCES client_profiles(user_id),
  ledger_account_id           BIGINT NOT NULL UNIQUE REFERENCES ledger_accounts(id),
  status                      VARCHAR(16) NOT NULL DEFAULT 'pending_funding' CHECK (status IN
                                ('pending_funding','held','frozen','released','refunded','voided')),
  budget_poisha               BIGINT NOT NULL CHECK (budget_poisha > 0),
  commission_rate_bps         INT NOT NULL CHECK (commission_rate_bps BETWEEN 0 AND 10000),   -- snapshot
  auto_release_after_seconds  INT NOT NULL CHECK (auto_release_after_seconds > 0),             -- snapshot
  payout_hold_seconds         INT NOT NULL CHECK (payout_hold_seconds >= 0),                   -- snapshot
  agreed_price_poisha         BIGINT CHECK (agreed_price_poisha > 0),
  deposited_poisha            BIGINT NOT NULL DEFAULT 0,
  refunded_poisha             BIGINT NOT NULL DEFAULT 0,
  commission_poisha           BIGINT NOT NULL DEFAULT 0,
  released_to_worker_poisha   BIGINT NOT NULL DEFAULT 0,
  held_poisha                 BIGINT NOT NULL DEFAULT 0,
  funded_at                   TIMESTAMPTZ,
  frozen_at                   TIMESTAMPTZ,
  settled_at                  TIMESTAMPTZ,
  earnings_available_at       TIMESTAMPTZ,              -- release + payout hold
  earnings_cleared_at         TIMESTAMPTZ,
  version                     INT NOT NULL DEFAULT 0,
  created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (agreed_price_poisha IS NULL OR agreed_price_poisha <= budget_poisha),
  CHECK (held_poisha = deposited_poisha - refunded_poisha - commission_poisha - released_to_worker_poisha),
  CHECK (LEAST(held_poisha, deposited_poisha, refunded_poisha, commission_poisha, released_to_worker_poisha) >= 0),
  CHECK (deposited_poisha IN (0, budget_poisha)),
  CHECK (status NOT IN ('pending_funding','voided') OR deposited_poisha = 0),
  CHECK (status NOT IN ('held','frozen') OR held_poisha > 0),
  CHECK (status NOT IN ('released','refunded','voided') OR (held_poisha = 0 AND settled_at IS NOT NULL)),
  CHECK (status <> 'refunded' OR (commission_poisha = 0 AND released_to_worker_poisha = 0 AND refunded_poisha = deposited_poisha)),
  CHECK (status <> 'released' OR (agreed_price_poisha IS NOT NULL
         AND commission_poisha + released_to_worker_poisha = agreed_price_poisha
         AND refunded_poisha = budget_poisha - agreed_price_poisha)),
  CHECK ((status = 'released') = (earnings_available_at IS NOT NULL)),
  CHECK (earnings_cleared_at IS NULL OR status = 'released'),
  CHECK (status <> 'frozen' OR frozen_at IS NOT NULL)
);

CREATE TABLE payments (
  id                              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  idempotency_key                 VARCHAR(80) NOT NULL UNIQUE,
  client_user_id                  UUID NOT NULL REFERENCES users(id),
  job_id                          UUID NOT NULL REFERENCES jobs(id),
  escrow_id                       UUID NOT NULL REFERENCES escrows(id),
  escrow_amount_poisha            BIGINT NOT NULL CHECK (escrow_amount_poisha > 0),
  gateway_charge_poisha           BIGINT NOT NULL CHECK (gateway_charge_poisha >= 0),   -- paid by client, never refunded
  amount_poisha                   BIGINT NOT NULL,
  aggregator_reported_fee_poisha  BIGINT CHECK (aggregator_reported_fee_poisha >= 0),
  instrument                      VARCHAR(40),            -- as reported by the aggregator (bkash, nagad, visa, ...)
  status                          VARCHAR(10) NOT NULL DEFAULT 'pending'
                                  CHECK (status IN ('pending','succeeded','failed','expired','cancelled')),
  aggregator_session_id           VARCHAR(128) UNIQUE,
  aggregator_txn_ref              VARCHAR(128) UNIQUE,
  instrument_txn_ref              VARCHAR(128),
  payer_masked                    VARCHAR(32),            -- masked by the aggregator; never a card number
  failure_code                    VARCHAR(60),
  failure_message                 TEXT,
  expires_at                      TIMESTAMPTZ NOT NULL,
  succeeded_at                    TIMESTAMPTZ,
  failed_at                       TIMESTAMPTZ,
  version                         INT NOT NULL DEFAULT 0,
  created_at                      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at                      TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (amount_poisha = escrow_amount_poisha + gateway_charge_poisha),
  CHECK ((status = 'succeeded') = (succeeded_at IS NOT NULL)),
  CHECK (status <> 'succeeded' OR aggregator_txn_ref IS NOT NULL)
);
CREATE UNIQUE INDEX payments_one_success_per_escrow  ON payments (escrow_id) WHERE status = 'succeeded';
CREATE UNIQUE INDEX payments_one_inflight_per_escrow ON payments (escrow_id) WHERE status = 'pending';

CREATE TABLE payment_events (                   -- aggregator webhooks for payments, refunds and payouts
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  aggregator_event_id  VARCHAR(128) NOT NULL UNIQUE,
  payment_id           UUID REFERENCES payments(id),
  refund_id            UUID,
  payout_id            UUID,
  event_type           VARCHAR(40) NOT NULL,
  payload              JSONB NOT NULL,            -- redacted
  signature_valid      BOOLEAN NOT NULL,
  received_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  processed_at         TIMESTAMPTZ,
  processing_error     TEXT
);

CREATE TABLE ledger_transactions (
  id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  type                     VARCHAR(28) NOT NULL CHECK (type IN (
                             'DEPOSIT','GATEWAY_CHARGE','HOLD','PARTIAL_REFUND','FULL_REFUND','UNALLOCATED_REFUND',
                             'COMMISSION','WORKER_RELEASE','EARNINGS_CLEARED','REFUND_SENT',
                             'PAYOUT_RESERVE','PAYOUT_SENT','PAYOUT_RETURNED','AGGREGATOR_FEE_ABSORBED','REVERSAL')),
  idempotency_key          VARCHAR(120) NOT NULL UNIQUE,
  job_id                   UUID REFERENCES jobs(id),
  escrow_id                UUID REFERENCES escrows(id),
  payment_id               UUID REFERENCES payments(id),
  refund_id                UUID,
  payout_id                UUID,
  dispute_id               UUID,
  reverses_transaction_id  UUID UNIQUE REFERENCES ledger_transactions(id),
  actor                    VARCHAR(8) NOT NULL CHECK (actor IN ('client','worker','admin','system')),
  actor_user_id            UUID REFERENCES users(id),
  note                     TEXT,
  created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK ((type = 'REVERSAL') = (reverses_transaction_id IS NOT NULL)),
  CHECK (type <> 'REVERSAL' OR char_length(btrim(note)) > 0)
);
CREATE INDEX ledger_transactions_by_job ON ledger_transactions (job_id, created_at);

CREATE TABLE ledger_entries (
  id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  transaction_id  UUID NOT NULL REFERENCES ledger_transactions(id),
  account_id      BIGINT NOT NULL REFERENCES ledger_accounts(id),
  amount_poisha   BIGINT NOT NULL CHECK (amount_poisha <> 0),   -- signed; positive = into the account
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (transaction_id, account_id)
);
CREATE INDEX ledger_entries_by_account ON ledger_entries (account_id, created_at);

-- keep account balances in step with entries (no-overdraft CHECK fires here)
CREATE FUNCTION trg_ledger_apply_entry() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  UPDATE ledger_accounts SET balance_poisha = balance_poisha + NEW.amount_poisha WHERE id = NEW.account_id;
  RETURN NULL;
END $$;
CREATE TRIGGER ledger_apply_entry AFTER INSERT ON ledger_entries FOR EACH ROW EXECUTE FUNCTION trg_ledger_apply_entry();

-- every ledger transaction must balance to zero, checked at COMMIT
CREATE FUNCTION trg_ledger_balanced() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE s bigint; n int;
BEGIN
  SELECT COALESCE(SUM(amount_poisha), 0), count(*) INTO s, n FROM ledger_entries WHERE transaction_id = NEW.transaction_id;
  IF s <> 0 OR n < 2 THEN
    RAISE EXCEPTION 'GIG_LEDGER_UNBALANCED: transaction % sums to % over % entries', NEW.transaction_id, s, n;
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER ledger_balanced AFTER INSERT ON ledger_entries
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION trg_ledger_balanced();

CREATE TRIGGER ledger_transactions_append_only BEFORE UPDATE OR DELETE ON ledger_transactions FOR EACH ROW EXECUTE FUNCTION trg_forbid_change();
CREATE TRIGGER ledger_entries_append_only      BEFORE UPDATE OR DELETE ON ledger_entries      FOR EACH ROW EXECUTE FUNCTION trg_forbid_change();
CREATE TRIGGER ledger_transactions_no_truncate BEFORE TRUNCATE ON ledger_transactions FOR EACH STATEMENT EXECUTE FUNCTION trg_forbid_change();
CREATE TRIGGER ledger_entries_no_truncate      BEFORE TRUNCATE ON ledger_entries      FOR EACH STATEMENT EXECUTE FUNCTION trg_forbid_change();

CREATE TABLE refunds (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  idempotency_key        VARCHAR(120) NOT NULL UNIQUE,
  client_user_id         UUID NOT NULL REFERENCES users(id),
  job_id                 UUID REFERENCES jobs(id),
  escrow_id              UUID REFERENCES escrows(id),
  original_payment_id    UUID NOT NULL REFERENCES payments(id),
  ledger_transaction_id  UUID NOT NULL REFERENCES ledger_transactions(id),
  amount_poisha          BIGINT NOT NULL CHECK (amount_poisha > 0),
  reason                 VARCHAR(24) NOT NULL CHECK (reason IN (
                           'client_cancelled','hire_window_expired','worker_no_show','dispute_resolved',
                           'admin_cancelled','lower_bid_difference','unallocated_payment')),
  status                 VARCHAR(16) NOT NULL DEFAULT 'pending' CHECK (status IN
                           ('pending','processing','succeeded','failed_retryable','failed','manual_review')),
  aggregator_refund_ref  VARCHAR(128) UNIQUE,
  gateway_charge_poisha  BIGINT NOT NULL DEFAULT 0 CHECK (gateway_charge_poisha >= 0),  -- fee GIG paid (A3)
  settle_txn_id          UUID REFERENCES ledger_transactions(id),
  attempt_count          SMALLINT NOT NULL DEFAULT 0,
  next_retry_at          TIMESTAMPTZ,
  failure_code           VARCHAR(60),
  failure_message        TEXT,
  created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at           TIMESTAMPTZ,
  CHECK ((status = 'succeeded') = (settle_txn_id IS NOT NULL AND completed_at IS NOT NULL))
);
CREATE INDEX refunds_due ON refunds (next_retry_at) WHERE status IN ('pending','failed_retryable');

CREATE TABLE payout_accounts (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  worker_user_id         UUID NOT NULL REFERENCES gig_worker_profiles(user_id),
  destination_type       VARCHAR(16) NOT NULL CHECK (destination_type IN ('bkash','nagad','rocket','bank_account')),
  destination_encrypted  BYTEA NOT NULL,              -- app-level encryption (KMS), never hashed
  destination_masked     VARCHAR(32) NOT NULL,
  account_holder_name    VARCHAR(100) NOT NULL,
  bank_routing_code      VARCHAR(20),
  is_default             BOOLEAN NOT NULL DEFAULT false,
  status                 VARCHAR(10) NOT NULL DEFAULT 'active' CHECK (status IN ('active','disabled')),
  verified_at            TIMESTAMPTZ,                 -- OTP to the worker's verified phone
  usable_after           TIMESTAMPTZ NOT NULL,        -- cooldown after adding/changing (anti-takeover)
  created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK ((destination_type = 'bank_account') = (bank_routing_code IS NOT NULL))
);
CREATE UNIQUE INDEX payout_accounts_one_default ON payout_accounts (worker_user_id) WHERE is_default AND status = 'active';

CREATE TABLE payouts (
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  idempotency_key        VARCHAR(80) NOT NULL UNIQUE,
  worker_user_id         UUID NOT NULL REFERENCES gig_worker_profiles(user_id),
  payout_account_id      UUID NOT NULL REFERENCES payout_accounts(id),
  destination_type       VARCHAR(16) NOT NULL,
  destination_masked     VARCHAR(32) NOT NULL,
  amount_poisha          BIGINT NOT NULL CHECK (amount_poisha > 0),
  gateway_charge_poisha  BIGINT NOT NULL DEFAULT 0 CHECK (gateway_charge_poisha >= 0),  -- fee GIG paid (A3)
  status                 VARCHAR(16) NOT NULL DEFAULT 'requested' CHECK (status IN
                           ('requested','processing','succeeded','failed_retryable','failed','cancelled')),
  reserve_txn_id         UUID NOT NULL REFERENCES ledger_transactions(id),
  settle_txn_id          UUID REFERENCES ledger_transactions(id),
  aggregator_payout_ref  VARCHAR(128) UNIQUE,
  attempt_count          SMALLINT NOT NULL DEFAULT 0,
  next_retry_at          TIMESTAMPTZ,
  failure_code           VARCHAR(60),
  failure_message        TEXT,
  requested_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
  sent_at                TIMESTAMPTZ,
  completed_at           TIMESTAMPTZ,
  CHECK ((status IN ('succeeded','failed','cancelled')) = (settle_txn_id IS NOT NULL))
);
CREATE INDEX payouts_by_worker ON payouts (worker_user_id, requested_at DESC);
CREATE INDEX payouts_due       ON payouts (next_retry_at) WHERE status IN ('requested','failed_retryable');

ALTER TABLE ledger_transactions ADD CONSTRAINT ledger_tx_refund_fk FOREIGN KEY (refund_id) REFERENCES refunds(id);
ALTER TABLE ledger_transactions ADD CONSTRAINT ledger_tx_payout_fk FOREIGN KEY (payout_id) REFERENCES payouts(id);
ALTER TABLE payment_events ADD CONSTRAINT payment_events_refund_fk FOREIGN KEY (refund_id) REFERENCES refunds(id);
ALTER TABLE payment_events ADD CONSTRAINT payment_events_payout_fk FOREIGN KEY (payout_id) REFERENCES payouts(id);

CREATE TABLE receipts (                         -- sequential receipt numbers for every money document
  id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  receipt_no             BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE,
  kind                   VARCHAR(16) NOT NULL CHECK (kind IN ('client_payment','worker_release','client_refund')),
  user_id                UUID NOT NULL REFERENCES users(id),
  job_id                 UUID REFERENCES jobs(id),
  payment_id             UUID REFERENCES payments(id),
  refund_id              UUID REFERENCES refunds(id),
  ledger_transaction_id  UUID REFERENCES ledger_transactions(id),
  gross_poisha           BIGINT NOT NULL CHECK (gross_poisha >= 0),
  commission_poisha      BIGINT NOT NULL DEFAULT 0 CHECK (commission_poisha >= 0),
  gateway_charge_poisha  BIGINT NOT NULL DEFAULT 0 CHECK (gateway_charge_poisha >= 0),
  net_poisha             BIGINT NOT NULL CHECK (net_poisha >= 0),
  commission_rate_bps    INT,
  issued_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX receipts_by_user ON receipts (user_id, issued_at DESC);
CREATE TRIGGER receipts_append_only BEFORE UPDATE OR DELETE ON receipts FOR EACH ROW EXECUTE FUNCTION trg_forbid_change();

-- -------------------------------------------------------------------------------------
-- §12  Work flow: deliveries, chat
-- -------------------------------------------------------------------------------------
CREATE TABLE job_deliveries (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id          UUID NOT NULL,
  worker_user_id  UUID NOT NULL,
  version_no      INT  NOT NULL CHECK (version_no >= 1),
  note            TEXT CHECK (char_length(note) <= 5000),
  submitted_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  response        VARCHAR(20) NOT NULL DEFAULT 'pending'
                  CHECK (response IN ('pending','approved','auto_approved','revision_requested','disputed')),
  response_note   TEXT,
  responded_at    TIMESTAMPTZ,
  responded_by    UUID REFERENCES users(id),
  UNIQUE (job_id, version_no),
  FOREIGN KEY (job_id, worker_user_id) REFERENCES jobs (id, hired_worker_user_id),
  CHECK ((response = 'pending') = (responded_at IS NULL)),
  CHECK (response <> 'revision_requested' OR char_length(btrim(response_note)) > 0),
  CHECK (response NOT IN ('auto_approved','disputed') OR responded_by IS NULL)
);
CREATE UNIQUE INDEX job_deliveries_one_pending ON job_deliveries (job_id) WHERE response = 'pending';

CREATE TABLE job_delivery_files (
  delivery_id  UUID NOT NULL REFERENCES job_deliveries(id),
  file_id      UUID NOT NULL UNIQUE REFERENCES files(id),
  sort_order   SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (delivery_id, file_id)
);

-- A13: every completion needs at least one proof file (checked at COMMIT)
CREATE FUNCTION trg_delivery_requires_file() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM job_delivery_files WHERE delivery_id = NEW.id) THEN
    RAISE EXCEPTION 'GIG_DELIVERY_NEEDS_PROOF_FILE: delivery %', NEW.id;
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER delivery_requires_file AFTER INSERT ON job_deliveries
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION trg_delivery_requires_file();

CREATE TABLE conversations (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id          UUID NOT NULL UNIQUE,
  client_user_id  UUID NOT NULL,
  worker_user_id  UUID NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (id, job_id),
  FOREIGN KEY (job_id, client_user_id) REFERENCES jobs (id, client_user_id),
  FOREIGN KEY (job_id, worker_user_id) REFERENCES jobs (id, hired_worker_user_id),
  CHECK (client_user_id <> worker_user_id)
);

CREATE TABLE messages (                         -- append-only: nobody can edit or delete (A14)
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  seq              BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE,
  conversation_id  UUID NOT NULL,
  job_id           UUID NOT NULL,
  kind             VARCHAR(8) NOT NULL CHECK (kind IN ('text','file','system')),
  sender_user_id   UUID REFERENCES users(id),
  body             TEXT CHECK (char_length(body) <= 5000),
  file_id          UUID UNIQUE REFERENCES files(id),
  system_event     VARCHAR(40),
  system_payload   JSONB,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (conversation_id, job_id) REFERENCES conversations (id, job_id),
  CHECK (kind <> 'text'   OR (body IS NOT NULL AND char_length(btrim(body)) > 0 AND file_id IS NULL AND sender_user_id IS NOT NULL)),
  CHECK (kind <> 'file'   OR (file_id IS NOT NULL AND sender_user_id IS NOT NULL)),
  CHECK (kind <> 'system' OR (sender_user_id IS NULL AND system_event IS NOT NULL AND file_id IS NULL))
);
CREATE INDEX messages_by_conversation ON messages (conversation_id, seq);
CREATE INDEX messages_by_job          ON messages (job_id, seq);
CREATE TRIGGER messages_append_only BEFORE UPDATE OR DELETE ON messages FOR EACH ROW EXECUTE FUNCTION trg_forbid_change();

CREATE TABLE message_hides (                    -- admin-only moderation: hides from the other party, keeps evidence
  message_id  UUID PRIMARY KEY REFERENCES messages(id),
  hidden_by   UUID NOT NULL REFERENCES users(id),
  reason      TEXT NOT NULL CHECK (char_length(btrim(reason)) > 0),
  hidden_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE conversation_reads (
  conversation_id  UUID NOT NULL REFERENCES conversations(id),
  user_id          UUID NOT NULL REFERENCES users(id),
  last_read_seq    BIGINT NOT NULL DEFAULT 0,
  last_read_at     TIMESTAMPTZ,
  PRIMARY KEY (conversation_id, user_id)
);

-- -------------------------------------------------------------------------------------
-- §13  Content filter (contact details / off-platform payment)
-- -------------------------------------------------------------------------------------
CREATE TABLE content_filter_rules (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name        VARCHAR(60) NOT NULL UNIQUE,
  kind        VARCHAR(16) NOT NULL CHECK (kind IN ('phone','email','url','payment_handle','keyword')),
  pattern     TEXT NOT NULL,                    -- regex, matched against normalized text
  surfaces    TEXT[] NOT NULL CHECK (surfaces <@ ARRAY['job_title','job_description','cover_letter','bio',
                                                         'portfolio','review','chat']::text[]),
  action      VARCHAR(8) NOT NULL CHECK (action IN ('block','flag')),
  is_active   BOOLEAN NOT NULL DEFAULT true,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE content_flags (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  surface       VARCHAR(20) NOT NULL,
  entity_id     UUID NOT NULL,
  user_id       UUID NOT NULL REFERENCES users(id),
  rule_id       UUID NOT NULL REFERENCES content_filter_rules(id),
  status        VARCHAR(10) NOT NULL DEFAULT 'open' CHECK (status IN ('open','dismissed','actioned')),
  reviewed_by   UUID REFERENCES users(id),
  reviewed_at   TIMESTAMPTZ,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX content_flags_open ON content_flags (created_at) WHERE status = 'open';

-- Bangla digits → ASCII, lower-case, remove separators between digits ("০১৭ ১২-৩৪" → "0171234")
CREATE FUNCTION normalize_for_filter(t text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
  SELECT regexp_replace(lower(translate(COALESCE(t, ''), '০১২৩৪৫৬৭৮৯', '0123456789')),
                        '(?<=[0-9])[\s.\-()_/]+(?=[0-9])', '', 'g')
$$;

-- raises on a 'block' rule; records 'flag' matches
CREATE FUNCTION enforce_content(p_surface text, p_text text, p_entity uuid, p_user uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE r record; n text := normalize_for_filter(p_text);
BEGIN
  FOR r IN SELECT id, action, kind FROM content_filter_rules
           WHERE is_active AND p_surface = ANY (surfaces) AND n ~ pattern LOOP
    IF r.action = 'block' THEN
      RAISE EXCEPTION 'GIG_CONTACT_DETAILS_NOT_ALLOWED: % in %', r.kind, p_surface;
    END IF;
    INSERT INTO content_flags (surface, entity_id, user_id, rule_id) VALUES (p_surface, p_entity, p_user, r.id);
  END LOOP;
END $$;

CREATE FUNCTION trg_messages_filter() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  IF NEW.kind = 'text' THEN PERFORM enforce_content('chat', NEW.body, NEW.id, NEW.sender_user_id); END IF;
  RETURN NULL;
END $$;
CREATE TRIGGER messages_filter AFTER INSERT ON messages FOR EACH ROW EXECUTE FUNCTION trg_messages_filter();

-- -------------------------------------------------------------------------------------
-- §14  Reports and disputes
-- -------------------------------------------------------------------------------------
CREATE TABLE reports (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id          UUID NOT NULL,
  client_user_id  UUID NOT NULL,
  worker_user_id  UUID NOT NULL,
  reporter_role   VARCHAR(8) NOT NULL CHECK (reporter_role IN ('client','worker')),
  category        VARCHAR(24) NOT NULL CHECK (category IN
                    ('work_not_done','work_quality','late_or_stalled','payment_issue',
                     'harassment','safety','off_platform_request','other')),
  opens_dispute   BOOLEAN NOT NULL,
  description     TEXT NOT NULL CHECK (char_length(btrim(description)) BETWEEN 1 AND 5000),
  status          VARCHAR(20) NOT NULL DEFAULT 'waiting_for_admin'
                  CHECK (status IN ('waiting_for_admin','resolved','dismissed')),
  handled_by      UUID REFERENCES users(id),
  handled_at      TIMESTAMPTZ,
  handling_note   TEXT,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (job_id, client_user_id, worker_user_id) REFERENCES jobs (id, client_user_id, hired_worker_user_id),
  CHECK (opens_dispute = (category IN ('work_not_done','work_quality','late_or_stalled','payment_issue'))),
  CHECK ((status = 'waiting_for_admin') = (handled_at IS NULL)),
  CHECK (handled_by IS NULL OR handled_by NOT IN (client_user_id, worker_user_id))
);
CREATE INDEX reports_open ON reports (created_at) WHERE status = 'waiting_for_admin';
CREATE INDEX reports_by_job ON reports (job_id);

CREATE TABLE report_files (
  report_id  UUID NOT NULL REFERENCES reports(id),
  file_id    UUID NOT NULL UNIQUE REFERENCES files(id),
  PRIMARY KEY (report_id, file_id)
);

CREATE TABLE disputes (
  id                         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id                     UUID NOT NULL UNIQUE REFERENCES jobs(id),
  escrow_id                  UUID NOT NULL REFERENCES escrows(id),
  report_id                  UUID NOT NULL UNIQUE REFERENCES reports(id),
  opened_by_user_id          UUID NOT NULL REFERENCES users(id),
  opened_by_role             VARCHAR(8) NOT NULL CHECK (opened_by_role IN ('client','worker')),
  opened_from_job_status     VARCHAR(12) NOT NULL CHECK (opened_from_job_status IN ('in_progress','completed')),
  status                     VARCHAR(20) NOT NULL DEFAULT 'waiting_for_admin' CHECK (status IN ('waiting_for_admin','resolved')),
  respond_by_at              TIMESTAMPTZ NOT NULL,        -- other party's evidence deadline
  decide_by_at               TIMESTAMPTZ NOT NULL,        -- admin decision target
  resolution                 VARCHAR(12) CHECK (resolution IN ('full_refund','full_release')),
  decision_reason            TEXT,
  held_at_resolution_poisha  BIGINT CHECK (held_at_resolution_poisha > 0),
  resolved_by_user_id        UUID REFERENCES users(id),
  opened_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
  resolved_at                TIMESTAMPTZ,
  CHECK (decide_by_at >= respond_by_at),
  CHECK ((status = 'resolved') = (resolution IS NOT NULL)),
  CHECK ((status = 'resolved') = (resolved_at IS NOT NULL AND resolved_by_user_id IS NOT NULL
                                  AND held_at_resolution_poisha IS NOT NULL
                                  AND char_length(btrim(decision_reason)) > 0))
);
CREATE INDEX disputes_open ON disputes (decide_by_at) WHERE status = 'waiting_for_admin';
ALTER TABLE ledger_transactions ADD CONSTRAINT ledger_tx_dispute_fk FOREIGN KEY (dispute_id) REFERENCES disputes(id);

CREATE TABLE dispute_evidence (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  dispute_id      UUID NOT NULL REFERENCES disputes(id),
  submitted_by    UUID NOT NULL REFERENCES users(id),
  submitted_role  VARCHAR(8) NOT NULL CHECK (submitted_role IN ('client','worker','admin')),
  note            TEXT CHECK (char_length(note) <= 5000),
  file_id         UUID UNIQUE REFERENCES files(id),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (note IS NOT NULL OR file_id IS NOT NULL)
);
CREATE TRIGGER dispute_evidence_append_only BEFORE UPDATE OR DELETE ON dispute_evidence FOR EACH ROW EXECUTE FUNCTION trg_forbid_change();

-- -------------------------------------------------------------------------------------
-- §15  Reviews (two-way, double-blind, 14-day window)
-- -------------------------------------------------------------------------------------
CREATE TABLE review_tags (
  code         VARCHAR(30) NOT NULL,
  for_role     VARCHAR(8)  NOT NULL CHECK (for_role IN ('worker','client')),
  label_en     VARCHAR(40) NOT NULL,
  label_bn     VARCHAR(40) NOT NULL,
  is_positive  BOOLEAN NOT NULL,
  is_active    BOOLEAN NOT NULL DEFAULT true,
  sort_order   SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (code, for_role)
);

CREATE TABLE reviews (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id          UUID NOT NULL,
  client_user_id  UUID NOT NULL,
  worker_user_id  UUID NOT NULL,
  reviewer_role   VARCHAR(8) NOT NULL CHECK (reviewer_role IN ('client','worker')),
  reviewee_role   VARCHAR(8) GENERATED ALWAYS AS (CASE reviewer_role WHEN 'client' THEN 'worker' ELSE 'client' END) STORED,
  rating          SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment         TEXT CHECK (char_length(comment) <= 1000),
  visible_at      TIMESTAMPTZ,                   -- double-blind reveal
  hidden_at       TIMESTAMPTZ,                   -- admin moderation
  hidden_by       UUID REFERENCES users(id),
  hidden_reason   TEXT,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (job_id, reviewer_role),
  UNIQUE (id, reviewee_role),
  FOREIGN KEY (job_id, client_user_id, worker_user_id) REFERENCES jobs (id, client_user_id, hired_worker_user_id),
  CHECK ((hidden_at IS NULL) = (hidden_by IS NULL)),
  CHECK (hidden_at IS NULL OR char_length(btrim(hidden_reason)) > 0)
);
CREATE INDEX reviews_public_worker ON reviews (worker_user_id, visible_at DESC) WHERE reviewee_role = 'worker' AND hidden_at IS NULL;
CREATE INDEX reviews_public_client ON reviews (client_user_id, visible_at DESC) WHERE reviewee_role = 'client' AND hidden_at IS NULL;
CREATE INDEX reviews_reveal_due    ON reviews (job_id) WHERE visible_at IS NULL;

CREATE TABLE review_tag_links (
  review_id      UUID NOT NULL,
  reviewee_role  VARCHAR(8) NOT NULL,
  tag_code       VARCHAR(30) NOT NULL,
  PRIMARY KEY (review_id, tag_code),
  FOREIGN KEY (review_id, reviewee_role) REFERENCES reviews (id, reviewee_role),
  FOREIGN KEY (tag_code, reviewee_role)  REFERENCES review_tags (code, for_role)
);

-- Ratings count only reviews that are visible and not hidden. Only this trigger writes them.
CREATE FUNCTION apply_rating(p_role text, p_user uuid, p_rating int, p_delta int) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  IF p_role = 'worker' THEN
    UPDATE gig_worker_profiles SET
      rating_count = rating_count + p_delta, rating_sum = rating_sum + p_delta * p_rating,
      rating_1 = rating_1 + CASE WHEN p_rating = 1 THEN p_delta ELSE 0 END,
      rating_2 = rating_2 + CASE WHEN p_rating = 2 THEN p_delta ELSE 0 END,
      rating_3 = rating_3 + CASE WHEN p_rating = 3 THEN p_delta ELSE 0 END,
      rating_4 = rating_4 + CASE WHEN p_rating = 4 THEN p_delta ELSE 0 END,
      rating_5 = rating_5 + CASE WHEN p_rating = 5 THEN p_delta ELSE 0 END
    WHERE user_id = p_user;
  ELSE
    UPDATE client_profiles SET
      rating_count = rating_count + p_delta, rating_sum = rating_sum + p_delta * p_rating,
      rating_1 = rating_1 + CASE WHEN p_rating = 1 THEN p_delta ELSE 0 END,
      rating_2 = rating_2 + CASE WHEN p_rating = 2 THEN p_delta ELSE 0 END,
      rating_3 = rating_3 + CASE WHEN p_rating = 3 THEN p_delta ELSE 0 END,
      rating_4 = rating_4 + CASE WHEN p_rating = 4 THEN p_delta ELSE 0 END,
      rating_5 = rating_5 + CASE WHEN p_rating = 5 THEN p_delta ELSE 0 END
    WHERE user_id = p_user;
  END IF;
END $$;

CREATE FUNCTION trg_reviews_rating() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE
  was_counted boolean := TG_OP = 'UPDATE' AND OLD.visible_at IS NOT NULL AND OLD.hidden_at IS NULL;
  now_counted boolean := NEW.visible_at IS NOT NULL AND NEW.hidden_at IS NULL;
  reviewee uuid := CASE NEW.reviewee_role WHEN 'worker' THEN NEW.worker_user_id ELSE NEW.client_user_id END;
BEGIN
  IF TG_OP = 'UPDATE' AND (OLD.rating, OLD.reviewer_role, OLD.job_id) IS DISTINCT FROM (NEW.rating, NEW.reviewer_role, NEW.job_id) THEN
    RAISE EXCEPTION 'GIG_REVIEW_IMMUTABLE';
  END IF;
  IF now_counted AND NOT was_counted THEN PERFORM apply_rating(NEW.reviewee_role, reviewee, NEW.rating, 1); END IF;
  IF was_counted AND NOT now_counted THEN PERFORM apply_rating(NEW.reviewee_role, reviewee, NEW.rating, -1); END IF;
  RETURN NULL;
END $$;
CREATE TRIGGER reviews_rating AFTER INSERT OR UPDATE ON reviews FOR EACH ROW EXECUTE FUNCTION trg_reviews_rating();
CREATE TRIGGER reviews_no_delete BEFORE DELETE ON reviews FOR EACH ROW EXECUTE FUNCTION trg_forbid_change();

-- -------------------------------------------------------------------------------------
-- §16  Notifications
-- -------------------------------------------------------------------------------------
CREATE TABLE notification_types (
  code           VARCHAR(40) PRIMARY KEY,
  category       VARCHAR(16) NOT NULL CHECK (category IN ('job','money','account','safety','chat','review')),
  mandatory      BOOLEAN NOT NULL,
  default_sms    BOOLEAN NOT NULL,
  default_email  BOOLEAN NOT NULL
);

CREATE TABLE notifications (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id      UUID NOT NULL REFERENCES users(id),
  type_code    VARCHAR(40) NOT NULL REFERENCES notification_types(code),
  job_id       UUID REFERENCES jobs(id),
  entity_type  VARCHAR(20),
  entity_id    UUID,
  payload      JSONB NOT NULL DEFAULT '{}',      -- never phones, addresses or secrets
  dedupe_key   VARCHAR(160) UNIQUE,
  read_at      TIMESTAMPTZ,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX notifications_feed   ON notifications (user_id, created_at DESC);
CREATE INDEX notifications_unread ON notifications (user_id) WHERE read_at IS NULL;

CREATE TABLE notification_preferences (
  user_id     UUID NOT NULL REFERENCES users(id),
  type_code   VARCHAR(40) NOT NULL REFERENCES notification_types(code),
  channel     VARCHAR(6) NOT NULL CHECK (channel IN ('in_app','sms','email')),
  enabled     BOOLEAN NOT NULL,
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, type_code, channel)
);
CREATE FUNCTION trg_prefs_mandatory() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  IF NOT NEW.enabled AND NEW.channel = 'in_app'
     AND EXISTS (SELECT 1 FROM notification_types WHERE code = NEW.type_code AND mandatory) THEN
    RAISE EXCEPTION 'GIG_NOTIFICATION_MANDATORY: %', NEW.type_code;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER prefs_mandatory BEFORE INSERT OR UPDATE ON notification_preferences
  FOR EACH ROW EXECUTE FUNCTION trg_prefs_mandatory();

CREATE TABLE notification_deliveries (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  notification_id  UUID NOT NULL REFERENCES notifications(id),
  channel          VARCHAR(6) NOT NULL CHECK (channel IN ('sms','email')),
  status           VARCHAR(10) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','sent','failed','skipped')),
  provider_ref     VARCHAR(128),
  attempts         SMALLINT NOT NULL DEFAULT 0,
  last_error       TEXT,
  sent_at          TIMESTAMPTZ,
  UNIQUE (notification_id, channel)
);
CREATE INDEX notification_deliveries_pending ON notification_deliveries (id) WHERE status = 'pending';

-- -------------------------------------------------------------------------------------
-- §17  Audit log (append-only)
-- -------------------------------------------------------------------------------------
CREATE TABLE audit_log (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  actor_user_id  UUID REFERENCES users(id),
  actor_role     VARCHAR(10) NOT NULL CHECK (actor_role IN ('user','reviewer','admin','system')),
  action         VARCHAR(50) NOT NULL,
  target_type    VARCHAR(30),
  target_id      UUID,
  metadata       JSONB NOT NULL DEFAULT '{}',    -- never passwords, OTPs, tokens, document numbers, images
  ip             INET,
  user_agent     TEXT,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX audit_log_target ON audit_log (target_type, target_id, created_at);
CREATE INDEX audit_log_actor  ON audit_log (actor_user_id, created_at);
CREATE INDEX audit_log_action ON audit_log (action, created_at);
CREATE TRIGGER audit_log_append_only BEFORE UPDATE OR DELETE ON audit_log FOR EACH ROW EXECUTE FUNCTION trg_forbid_change();

-- -------------------------------------------------------------------------------------
-- §18  updated_at triggers
-- -------------------------------------------------------------------------------------
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['users','categories','client_profiles','gig_worker_profiles','worker_portfolio_items',
                           'jobs','job_addresses','proposals','escrows','payments','payout_accounts'] LOOP
    EXECUTE format('CREATE TRIGGER %I BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION trg_touch_updated_at()',
                   t || '_touch_updated_at', t);
  END LOOP;
END $$;

-- -------------------------------------------------------------------------------------
-- §19  Indexes for browsing and sweeps
-- -------------------------------------------------------------------------------------
CREATE INDEX jobs_browse_category   ON jobs (category_id, created_at DESC)          WHERE status = 'funded' AND deleted_at IS NULL;
CREATE INDEX jobs_browse_cat_budget ON jobs (category_id, budget_poisha)             WHERE status = 'funded' AND deleted_at IS NULL;
CREATE INDEX jobs_browse_deadline   ON jobs (deadline_at)                             WHERE status = 'funded' AND deleted_at IS NULL;
CREATE INDEX jobs_browse_area       ON jobs (area_id, category_id, created_at DESC)  WHERE status = 'funded' AND deleted_at IS NULL;
CREATE INDEX jobs_browse_district   ON jobs (district_id, category_id, created_at DESC) WHERE status = 'funded' AND deleted_at IS NULL;
CREATE INDEX jobs_browse_division   ON jobs (division_id, created_at DESC)           WHERE status = 'funded' AND deleted_at IS NULL;
CREATE INDEX jobs_browse_remote     ON jobs (category_id, created_at DESC)           WHERE is_remote AND status = 'funded' AND deleted_at IS NULL;
CREATE INDEX jobs_browse_fts        ON jobs USING gin (to_tsvector('simple', title || ' ' || description))
                                                                                     WHERE status = 'funded' AND deleted_at IS NULL;
CREATE INDEX jobs_by_client         ON jobs (client_user_id, created_at DESC);
CREATE INDEX jobs_by_hired_worker   ON jobs (hired_worker_user_id, status) WHERE hired_worker_user_id IS NOT NULL;
CREATE INDEX jobs_by_status         ON jobs (status, status_changed_at);
CREATE INDEX jobs_unpaid_expiry     ON jobs (unpaid_expires_at) WHERE status = 'posted';
CREATE INDEX jobs_hire_window_expiry ON jobs (hire_by_at)       WHERE status = 'funded';
CREATE INDEX jobs_no_show_due       ON jobs (start_by_at)       WHERE status = 'assigned';
CREATE INDEX jobs_auto_release_due  ON jobs (auto_release_at)   WHERE status = 'completed';
CREATE INDEX escrows_clearing_due   ON escrows (earnings_available_at) WHERE status = 'released' AND earnings_cleared_at IS NULL;

-- foreign-key indexes for joins, reconciliation and support lookups
CREATE INDEX escrows_by_client             ON escrows (client_user_id);
CREATE INDEX payments_by_job               ON payments (job_id);
CREATE INDEX payments_by_client            ON payments (client_user_id, created_at DESC);
CREATE INDEX payment_events_by_payment     ON payment_events (payment_id) WHERE payment_id IS NOT NULL;
CREATE INDEX payment_events_by_refund      ON payment_events (refund_id)  WHERE refund_id  IS NOT NULL;
CREATE INDEX payment_events_by_payout      ON payment_events (payout_id)  WHERE payout_id  IS NOT NULL;
CREATE INDEX ledger_transactions_by_escrow ON ledger_transactions (escrow_id)  WHERE escrow_id  IS NOT NULL;
CREATE INDEX ledger_transactions_by_payment ON ledger_transactions (payment_id) WHERE payment_id IS NOT NULL;
CREATE INDEX ledger_transactions_by_refund ON ledger_transactions (refund_id)  WHERE refund_id  IS NOT NULL;
CREATE INDEX ledger_transactions_by_payout ON ledger_transactions (payout_id)  WHERE payout_id  IS NOT NULL;
CREATE INDEX ledger_transactions_by_dispute ON ledger_transactions (dispute_id) WHERE dispute_id IS NOT NULL;
CREATE INDEX ledger_accounts_by_owner      ON ledger_accounts (owner_user_id) WHERE owner_user_id IS NOT NULL;
CREATE INDEX refunds_by_job                ON refunds (job_id);
CREATE INDEX refunds_by_client             ON refunds (client_user_id, created_at DESC);
CREATE INDEX refunds_by_payment            ON refunds (original_payment_id);
CREATE INDEX payouts_by_account            ON payouts (payout_account_id);
CREATE INDEX receipts_by_job               ON receipts (job_id);
CREATE INDEX disputes_by_escrow            ON disputes (escrow_id);
CREATE INDEX dispute_evidence_by_dispute   ON dispute_evidence (dispute_id, created_at);
CREATE INDEX content_flags_by_user         ON content_flags (user_id, created_at);
CREATE INDEX notifications_by_job          ON notifications (job_id) WHERE job_id IS NOT NULL;
CREATE INDEX identity_files_by_user        ON identity_files (user_id);
CREATE INDEX phone_otps_by_user            ON phone_otps (user_id) WHERE user_id IS NOT NULL;
CREATE INDEX job_status_history_by_actor   ON job_status_history (actor_user_id, created_at) WHERE actor_user_id IS NOT NULL;
CREATE INDEX messages_by_sender            ON messages (sender_user_id, created_at) WHERE sender_user_id IS NOT NULL;

-- =====================================================================================
-- §20  Access: the reveal predicate (one rule for address, phones, chat, deliveries)
-- =====================================================================================
-- returns 'none' | 'read' | 'write'
CREATE FUNCTION job_party_access(p_job uuid, p_uid uuid, p_what text) RETURNS text
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE j record; mode text; win bigint;
BEGIN
  IF p_uid IS NULL THEN RETURN 'none'; END IF;
  SELECT client_user_id, hired_worker_user_id, status, status_changed_at INTO j FROM jobs WHERE id = p_job;
  IF NOT FOUND OR j.hired_worker_user_id IS NULL OR p_uid NOT IN (j.client_user_id, j.hired_worker_user_id) THEN
    RETURN 'none';                                    -- never visible to unaccepted applicants
  END IF;
  IF j.status IN ('assigned','in_progress','completed','disputed') THEN RETURN 'write'; END IF;
  -- payment_released, or cancelled after hire: Q27 settings
  mode := setting_text(CASE WHEN p_what = 'chat' THEN 'post_job_chat_access' ELSE 'post_job_contact_access' END);
  win  := setting_int('post_job_access_seconds');     -- 0 = no time limit
  IF mode = 'read_only' AND (win = 0 OR now() < j.status_changed_at + make_interval(secs => win)) THEN
    RETURN 'read';
  END IF;
  RETURN 'none';
END $$;

-- own account, including phone and email (column SELECT on these is revoked from gig_app)
CREATE FUNCTION my_account() RETURNS TABLE (id uuid, full_name text, email text, mobile_e164 text,
                                           status text, verification_status text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
  SELECT u.id, u.full_name, u.email, u.mobile_e164, u.status, u.verification_status
  FROM users u WHERE u.id = app_user_id()
$$;

-- the other party's name and phone, only while the reveal rule allows it
CREATE FUNCTION job_counterpart_contact(p_job uuid) RETURNS TABLE (user_id uuid, full_name text, mobile_e164 text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
  SELECT u.id, u.full_name, u.mobile_e164
  FROM jobs j JOIN users u ON u.id = CASE WHEN app_user_id() = j.client_user_id
                                         THEN j.hired_worker_user_id ELSE j.client_user_id END
  WHERE j.id = p_job AND job_party_access(p_job, app_user_id(), 'contact') <> 'none'
$$;

-- =====================================================================================
-- §21  Internal helpers (not granted to app roles)
-- =====================================================================================
CREATE FUNCTION gig_raise(p_code text, p_detail text DEFAULT NULL) RETURNS void LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION '%', p_code || COALESCE(': ' || p_detail, ''); END $$;

CREATE FUNCTION require_user_ready(p_user uuid, p_role text) RETURNS void
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  IF p_user IS NULL THEN PERFORM gig_raise('GIG_NOT_AUTHENTICATED'); END IF;
  IF NOT EXISTS (SELECT 1 FROM users WHERE id = p_user AND status = 'active' AND deleted_at IS NULL) THEN
    PERFORM gig_raise('GIG_ACCOUNT_NOT_ACTIVE');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM users WHERE id = p_user AND verification_status = 'verified') THEN
    PERFORM gig_raise('GIG_VERIFICATION_REQUIRED');
  END IF;
  IF p_role = 'client' AND NOT EXISTS (SELECT 1 FROM client_profiles WHERE user_id = p_user) THEN
    PERFORM gig_raise('GIG_NOT_A_CLIENT');
  END IF;
  IF p_role = 'worker' AND NOT EXISTS (SELECT 1 FROM gig_worker_profiles WHERE user_id = p_user) THEN
    PERFORM gig_raise('GIG_NOT_A_WORKER');
  END IF;
END $$;

CREATE FUNCTION ledger_account(p_type text, p_owner uuid DEFAULT NULL, p_job uuid DEFAULT NULL) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE v bigint;
BEGIN
  SELECT id INTO v FROM ledger_accounts
  WHERE type = p_type AND owner_user_id IS NOT DISTINCT FROM p_owner AND job_id IS NOT DISTINCT FROM p_job;
  IF v IS NULL THEN
    INSERT INTO ledger_accounts (type, owner_user_id, job_id, allow_negative)
    VALUES (p_type, p_owner, p_job, p_type IN ('aggregator_clearing','gateway_charges_absorbed'))
    RETURNING id INTO v;
  END IF;
  RETURN v;
END $$;

-- posts one balanced two-leg transfer; the idempotency key makes a second post impossible
CREATE FUNCTION post_ledger(p_type text, p_key text, p_from bigint, p_to bigint, p_amount bigint,
                            p_job uuid DEFAULT NULL, p_escrow uuid DEFAULT NULL, p_refs jsonb DEFAULT '{}')
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE tx uuid; r text := COALESCE(app_actor_role(), 'system');
BEGIN
  IF p_amount <= 0 THEN PERFORM gig_raise('GIG_LEDGER_NON_POSITIVE', p_key); END IF;
  INSERT INTO ledger_transactions (type, idempotency_key, job_id, escrow_id, payment_id, refund_id, payout_id,
                                   dispute_id, actor, actor_user_id)
  VALUES (p_type, p_key, p_job, p_escrow, (p_refs->>'payment_id')::uuid, (p_refs->>'refund_id')::uuid,
          (p_refs->>'payout_id')::uuid, (p_refs->>'dispute_id')::uuid, r,
          CASE WHEN r <> 'system' THEN app_user_id() END)
  RETURNING id INTO tx;
  -- insert legs in account-id order so balance row locks are always taken in the same order
  IF p_from < p_to THEN
    INSERT INTO ledger_entries (transaction_id, account_id, amount_poisha) VALUES (tx, p_from, -p_amount);
    INSERT INTO ledger_entries (transaction_id, account_id, amount_poisha) VALUES (tx, p_to,    p_amount);
  ELSE
    INSERT INTO ledger_entries (transaction_id, account_id, amount_poisha) VALUES (tx, p_to,    p_amount);
    INSERT INTO ledger_entries (transaction_id, account_id, amount_poisha) VALUES (tx, p_from, -p_amount);
  END IF;
  RETURN tx;
END $$;

CREATE FUNCTION commission_of(p_agreed bigint, p_rate_bps int) RETURNS bigint LANGUAGE sql IMMUTABLE AS
$$ SELECT (p_agreed * p_rate_bps + 5000) / 10000 $$;   -- round half up to the nearest poisha

CREATE FUNCTION unit_seconds(p_value int, p_unit text) RETURNS bigint
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
  SELECT p_value::bigint * CASE p_unit WHEN 'hours' THEN 3600 WHEN 'days' THEN 86400
                                       WHEN 'weeks' THEN 604800 ELSE setting_int('month_seconds') END
$$;

CREATE FUNCTION notify(p_user uuid, p_type text, p_job uuid, p_entity_type text, p_entity uuid,
                       p_payload jsonb DEFAULT '{}', p_dedupe text DEFAULT NULL) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE nid uuid; t record;
BEGIN
  INSERT INTO notifications (user_id, type_code, job_id, entity_type, entity_id, payload, dedupe_key)
  VALUES (p_user, p_type, p_job, p_entity_type, p_entity, p_payload, p_dedupe)
  ON CONFLICT (dedupe_key) DO NOTHING
  RETURNING id INTO nid;
  IF nid IS NULL THEN RETURN; END IF;
  SELECT * INTO t FROM notification_types WHERE code = p_type;
  IF COALESCE((SELECT enabled FROM notification_preferences WHERE user_id = p_user AND type_code = p_type AND channel = 'sms'), t.default_sms) THEN
    INSERT INTO notification_deliveries (notification_id, channel) VALUES (nid, 'sms');
  END IF;
  IF COALESCE((SELECT enabled FROM notification_preferences WHERE user_id = p_user AND type_code = p_type AND channel = 'email'), t.default_email) THEN
    INSERT INTO notification_deliveries (notification_id, channel) VALUES (nid, 'email');
  END IF;
END $$;

CREATE FUNCTION audit(p_action text, p_target_type text, p_target uuid, p_meta jsonb DEFAULT '{}') RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
BEGIN
  INSERT INTO audit_log (actor_user_id, actor_role, action, target_type, target_id, metadata)
  VALUES (app_user_id(),
          CASE app_actor_role() WHEN 'admin' THEN 'admin' WHEN 'system' THEN 'system'
               ELSE CASE WHEN EXISTS (SELECT 1 FROM staff_roles WHERE user_id = app_user_id() AND role = 'reviewer')
                         THEN 'reviewer' ELSE 'user' END END,
          p_action, p_target_type, p_target, p_meta);
END $$;

CREATE FUNCTION system_message(p_job uuid, p_event text, p_payload jsonb DEFAULT '{}') RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE c uuid;
BEGIN
  SELECT id INTO c FROM conversations WHERE job_id = p_job;
  IF c IS NOT NULL THEN
    INSERT INTO messages (conversation_id, job_id, kind, system_event, system_payload)
    VALUES (c, p_job, 'system', p_event, p_payload);
  END IF;
END $$;

-- refund money that is owed to the client: one refunds row against the job's funding payment
CREATE FUNCTION create_refund(p_escrow uuid, p_tx uuid, p_amount bigint, p_reason text, p_key text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE e record; pay uuid; rid uuid;
BEGIN
  SELECT * INTO e FROM escrows WHERE id = p_escrow;
  SELECT id INTO pay FROM payments WHERE escrow_id = p_escrow AND status = 'succeeded';
  INSERT INTO refunds (idempotency_key, client_user_id, job_id, escrow_id, original_payment_id,
                       ledger_transaction_id, amount_poisha, reason)
  VALUES (p_key, e.client_user_id, e.job_id, p_escrow, pay, p_tx, p_amount, p_reason)
  RETURNING id INTO rid;
  RETURN rid;
END $$;

-- =====================================================================================
-- §22  Service functions (each runs as ONE transaction; lock order:
--      jobs → escrows → proposals → payments/refunds/payouts → disputes → ledger_accounts → profiles)
-- =====================================================================================

-- ---- Jobs ---------------------------------------------------------------------------
CREATE FUNCTION create_job(p_category int, p_title text, p_description text, p_budget_poisha bigint,
                           p_duration_value int, p_duration_unit text, p_deadline_at timestamptz,
                           p_is_remote boolean, p_area_id int DEFAULT NULL,
                           p_address_line text DEFAULT NULL, p_landmark text DEFAULT NULL,
                           p_skill_ids int[] DEFAULT '{}')
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); jid uuid; dist smallint; divi smallint;
BEGIN
  PERFORM require_user_ready(u, 'client');
  PERFORM set_actor('client', u);
  IF p_budget_poisha < setting_int('budget_min_poisha') OR p_budget_poisha > setting_int('budget_max_poisha') THEN
    PERFORM gig_raise('GIG_BUDGET_OUT_OF_RANGE');
  END IF;
  IF p_deadline_at <= now() THEN PERFORM gig_raise('GIG_DEADLINE_IN_PAST'); END IF;
  IF COALESCE(array_length(p_skill_ids, 1), 0) > setting_int('max_skills_per_job') THEN
    PERFORM gig_raise('GIG_TOO_MANY_SKILLS');
  END IF;
  IF NOT p_is_remote THEN
    SELECT a.district_id, d.division_id INTO dist, divi
    FROM areas a JOIN districts d ON d.id = a.district_id WHERE a.id = p_area_id AND a.is_active;
    IF dist IS NULL THEN PERFORM gig_raise('GIG_UNKNOWN_AREA'); END IF;
    IF p_address_line IS NULL THEN PERFORM gig_raise('GIG_ADDRESS_REQUIRED'); END IF;
  END IF;
  INSERT INTO jobs (client_user_id, category_id, title, description, budget_poisha, duration_value, duration_unit,
                    deadline_at, hire_by_at, unpaid_expires_at, is_remote, division_id, district_id, area_id)
  VALUES (u, p_category, p_title, p_description, p_budget_poisha, p_duration_value, p_duration_unit,
          p_deadline_at, p_deadline_at + make_interval(secs => setting_int('hire_window_seconds')),
          now() + make_interval(secs => setting_int('unpaid_job_expiry_seconds')),
          p_is_remote, divi, dist, CASE WHEN p_is_remote THEN NULL ELSE p_area_id END)
  RETURNING id INTO jid;
  PERFORM enforce_content('job_title', p_title, jid, u);
  PERFORM enforce_content('job_description', p_description, jid, u);
  IF NOT p_is_remote THEN
    INSERT INTO job_addresses (job_id, address_line, landmark) VALUES (jid, p_address_line, p_landmark);
  END IF;
  INSERT INTO job_skills (job_id, skill_id) SELECT jid, unnest(p_skill_ids);
  RETURN jid;
END $$;

-- client starts paying: creates the escrow (with snapshots) and a payment awaiting the aggregator
CREATE FUNCTION start_checkout(p_job uuid, p_idempotency_key text, p_session_id text DEFAULT NULL)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record; e record; pid uuid; charge bigint;
BEGIN
  SELECT id INTO pid FROM payments WHERE idempotency_key = p_idempotency_key;
  IF pid IS NOT NULL THEN RETURN pid; END IF;                       -- retried request: same payment
  PERFORM require_user_ready(u, 'client');
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  IF NOT FOUND OR j.client_user_id <> u THEN PERFORM gig_raise('GIG_NOT_YOUR_JOB'); END IF;
  IF j.status <> 'posted' THEN PERFORM gig_raise('GIG_JOB_NOT_PAYABLE', j.status); END IF;
  SELECT * INTO e FROM escrows WHERE job_id = p_job FOR UPDATE;
  IF NOT FOUND THEN
    INSERT INTO escrows (job_id, client_user_id, ledger_account_id, budget_poisha, commission_rate_bps,
                         auto_release_after_seconds, payout_hold_seconds)
    VALUES (p_job, u, ledger_account('job_escrow', NULL, p_job), j.budget_poisha,
            setting_int('commission_rate_bps'), setting_int('auto_release_after_seconds'),
            setting_int('payout_hold_seconds'))
    RETURNING * INTO e;
  END IF;
  UPDATE payments SET status = 'expired' WHERE escrow_id = e.id AND status = 'pending' AND expires_at <= now();
  charge := (j.budget_poisha * setting_int('gateway_charge_bps') + 5000) / 10000;
  INSERT INTO payments (idempotency_key, client_user_id, job_id, escrow_id, escrow_amount_poisha,
                        gateway_charge_poisha, amount_poisha, aggregator_session_id, expires_at)
  VALUES (p_idempotency_key, u, p_job, e.id, j.budget_poisha, charge, j.budget_poisha + charge, p_session_id,
          now() + make_interval(secs => setting_int('checkout_ttl_seconds')))
  RETURNING id INTO pid;
  RETURN pid;
END $$;

-- aggregator confirmed the payment (call only after a server-side status query)
CREATE FUNCTION confirm_payment(p_payment uuid, p_txn_ref text, p_instrument text DEFAULT NULL,
                                p_reported_fee bigint DEFAULT NULL)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE p record; j record; e record; tx uuid; cf bigint;
BEGIN
  SELECT * INTO p FROM payments WHERE id = p_payment;                 -- read without lock to learn the job
  IF NOT FOUND THEN PERFORM gig_raise('GIG_UNKNOWN_PAYMENT'); END IF;
  SELECT * INTO j FROM jobs WHERE id = p.job_id FOR UPDATE;
  SELECT * INTO e FROM escrows WHERE id = p.escrow_id FOR UPDATE;
  SELECT * INTO p FROM payments WHERE id = p_payment FOR UPDATE;
  IF p.status = 'succeeded' THEN RETURN; END IF;                      -- duplicate webhook
  IF p.status NOT IN ('pending','expired','cancelled') THEN PERFORM gig_raise('GIG_PAYMENT_NOT_CONFIRMABLE', p.status); END IF;
  PERFORM set_actor('system', NULL);
  cf := ledger_account('client_funds', p.client_user_id);
  PERFORM post_ledger('DEPOSIT', 'deposit:' || p.id, ledger_account('aggregator_clearing'), cf, p.amount_poisha,
                      j.id, e.id, jsonb_build_object('payment_id', p.id));
  IF p.gateway_charge_poisha > 0 THEN
    PERFORM post_ledger('GATEWAY_CHARGE', 'gw_charge:' || p.id, cf, ledger_account('aggregator_clearing'),
                        p.gateway_charge_poisha, j.id, e.id, jsonb_build_object('payment_id', p.id));
  END IF;
  IF j.status = 'posted' AND e.status = 'pending_funding'
     AND NOT EXISTS (SELECT 1 FROM payments WHERE escrow_id = e.id AND status = 'succeeded') THEN
    UPDATE payments SET status = 'succeeded', succeeded_at = now(), aggregator_txn_ref = p_txn_ref,
           instrument = p_instrument, aggregator_reported_fee_poisha = p_reported_fee, version = version + 1
     WHERE id = p.id;
    tx := post_ledger('HOLD', 'hold:' || j.id, cf, e.ledger_account_id, p.escrow_amount_poisha, j.id, e.id,
                      jsonb_build_object('payment_id', p.id));
    UPDATE escrows SET status = 'held', deposited_poisha = p.escrow_amount_poisha, held_poisha = p.escrow_amount_poisha,
           funded_at = now(), version = version + 1 WHERE id = e.id;
    UPDATE jobs SET status = 'funded' WHERE id = j.id;
    INSERT INTO receipts (kind, user_id, job_id, payment_id, ledger_transaction_id, gross_poisha,
                          gateway_charge_poisha, net_poisha)
    VALUES ('client_payment', p.client_user_id, j.id, p.id, tx, p.amount_poisha, p.gateway_charge_poisha, p.escrow_amount_poisha);
    PERFORM notify(p.client_user_id, 'job_funded', j.id, 'payment', p.id);
  ELSE
    -- late or orphaned money: record it, then owe it back (gateway charge is not refunded, A2)
    UPDATE payments SET status = 'succeeded', succeeded_at = now(), aggregator_txn_ref = p_txn_ref,
           instrument = p_instrument, aggregator_reported_fee_poisha = p_reported_fee, version = version + 1
     WHERE id = p.id AND NOT EXISTS (SELECT 1 FROM payments WHERE escrow_id = e.id AND status = 'succeeded');
    IF NOT FOUND THEN PERFORM gig_raise('GIG_DUPLICATE_FUNDING_PAYMENT', 'needs manual review'); END IF;
    tx := post_ledger('UNALLOCATED_REFUND', 'refund:unallocated:' || p.id, cf,
                      ledger_account('client_refund_payable', p.client_user_id), p.escrow_amount_poisha,
                      j.id, e.id, jsonb_build_object('payment_id', p.id));
    INSERT INTO refunds (idempotency_key, client_user_id, job_id, escrow_id, original_payment_id,
                         ledger_transaction_id, amount_poisha, reason)
    VALUES ('refund:unallocated:' || p.id, p.client_user_id, j.id, e.id, p.id, tx, p.escrow_amount_poisha,
            'unallocated_payment');
  END IF;
END $$;

-- ---- Proposals ----------------------------------------------------------------------
CREATE FUNCTION apply_to_job(p_job uuid, p_cover_letter text, p_bid_poisha bigint,
                             p_delivery_value int, p_delivery_unit text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record; pid uuid;
BEGIN
  PERFORM require_user_ready(u, 'worker');
  SELECT * INTO j FROM jobs WHERE id = p_job FOR SHARE;
  IF NOT FOUND OR j.deleted_at IS NOT NULL THEN PERFORM gig_raise('GIG_UNKNOWN_JOB'); END IF;
  IF j.status <> 'funded' THEN PERFORM gig_raise('GIG_JOB_NOT_OPEN', j.status); END IF;
  IF now() >= j.deadline_at THEN PERFORM gig_raise('GIG_APPLICATIONS_CLOSED'); END IF;
  IF (SELECT count(*) FROM proposals WHERE worker_user_id = u AND status = 'pending')
     >= setting_int('max_pending_proposals_per_worker') THEN
    PERFORM gig_raise('GIG_TOO_MANY_PENDING_PROPOSALS');
  END IF;
  PERFORM set_actor('worker', u);
  INSERT INTO proposals (job_id, client_user_id, job_budget_poisha, worker_user_id, cover_letter, bid_poisha,
                         delivery_value, delivery_unit)
  VALUES (p_job, j.client_user_id, j.budget_poisha, u, p_cover_letter, p_bid_poisha, p_delivery_value, p_delivery_unit)
  RETURNING id INTO pid;
  PERFORM enforce_content('cover_letter', p_cover_letter, pid, u);
  PERFORM notify(j.client_user_id, 'proposal_received', p_job, 'proposal', pid);
  RETURN pid;
END $$;

CREATE FUNCTION edit_proposal(p_proposal uuid, p_cover_letter text, p_bid_poisha bigint,
                              p_delivery_value int, p_delivery_unit text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); pr record;
BEGIN
  SELECT * INTO pr FROM proposals WHERE id = p_proposal;
  PERFORM 1 FROM jobs WHERE id = pr.job_id FOR SHARE;
  SELECT * INTO pr FROM proposals WHERE id = p_proposal FOR UPDATE;
  IF pr.worker_user_id IS DISTINCT FROM u OR pr.status <> 'pending' THEN PERFORM gig_raise('GIG_PROPOSAL_NOT_EDITABLE'); END IF;
  PERFORM enforce_content('cover_letter', p_cover_letter, p_proposal, u);
  UPDATE proposals SET cover_letter = p_cover_letter, bid_poisha = p_bid_poisha, delivery_value = p_delivery_value,
         delivery_unit = p_delivery_unit, edited_at = now(), version = version + 1 WHERE id = p_proposal;
END $$;

CREATE FUNCTION withdraw_proposal(p_proposal uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); pr record; j record;
BEGIN
  SELECT * INTO pr FROM proposals WHERE id = p_proposal;
  SELECT * INTO j FROM jobs WHERE id = pr.job_id FOR SHARE;
  SELECT * INTO pr FROM proposals WHERE id = p_proposal FOR UPDATE;
  IF pr.worker_user_id IS DISTINCT FROM u THEN PERFORM gig_raise('GIG_NOT_YOUR_PROPOSAL'); END IF;
  IF pr.status <> 'pending' THEN PERFORM gig_raise('GIG_ONLY_PENDING_CAN_BE_WITHDRAWN'); END IF;   -- A1
  PERFORM set_actor('worker', u);
  UPDATE proposals SET status = 'withdrawn', withdrawn_at = now() WHERE id = p_proposal;
END $$;

CREATE FUNCTION decline_proposal(p_proposal uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); pr record;
BEGIN
  SELECT * INTO pr FROM proposals WHERE id = p_proposal;
  PERFORM 1 FROM jobs WHERE id = pr.job_id FOR SHARE;
  SELECT * INTO pr FROM proposals WHERE id = p_proposal FOR UPDATE;
  IF pr.client_user_id IS DISTINCT FROM u THEN PERFORM gig_raise('GIG_NOT_YOUR_JOB'); END IF;
  IF pr.status <> 'pending' THEN PERFORM gig_raise('GIG_PROPOSAL_NOT_PENDING'); END IF;
  PERFORM set_actor('client', u);
  UPDATE proposals SET status = 'rejected', rejection_reason = 'client_declined', rejected_at = now() WHERE id = p_proposal;
  PERFORM notify(pr.worker_user_id, 'proposal_rejected', pr.job_id, 'proposal', pr.id);
END $$;

-- client hires one worker: lower bid → partial refund now; job funded → assigned; others rejected; chat opens
CREATE FUNCTION hire_proposal(p_proposal uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); pr record; j record; e record; tx uuid; diff bigint; r record; conv uuid;
BEGIN
  PERFORM require_user_ready(u, 'client');
  SELECT * INTO pr FROM proposals WHERE id = p_proposal;
  IF NOT FOUND THEN PERFORM gig_raise('GIG_UNKNOWN_PROPOSAL'); END IF;
  SELECT * INTO j FROM jobs WHERE id = pr.job_id FOR UPDATE;
  SELECT * INTO e FROM escrows WHERE job_id = j.id FOR UPDATE;
  SELECT * INTO pr FROM proposals WHERE id = p_proposal FOR UPDATE;
  IF j.client_user_id <> u THEN PERFORM gig_raise('GIG_NOT_YOUR_JOB'); END IF;
  IF j.status <> 'funded' OR e.status <> 'held' THEN PERFORM gig_raise('GIG_JOB_NOT_HIRABLE', j.status); END IF;
  IF now() >= j.hire_by_at THEN PERFORM gig_raise('GIG_HIRE_WINDOW_CLOSED'); END IF;
  IF pr.status <> 'pending' THEN PERFORM gig_raise('GIG_PROPOSAL_NOT_PENDING'); END IF;
  IF pr.bid_poisha > e.held_poisha THEN PERFORM gig_raise('GIG_BID_EXCEEDS_ESCROW'); END IF;
  IF NOT EXISTS (SELECT 1 FROM users WHERE id = pr.worker_user_id AND status = 'active' AND verification_status = 'verified') THEN
    PERFORM gig_raise('GIG_WORKER_NOT_ELIGIBLE');
  END IF;

  -- money: refund the lower-bid difference now (client-initiated hire)
  PERFORM set_actor('client', u);
  diff := e.held_poisha - pr.bid_poisha;
  IF diff > 0 THEN
    tx := post_ledger('PARTIAL_REFUND', 'refund:bid_diff:' || pr.id, e.ledger_account_id,
                      ledger_account('client_refund_payable', u), diff, j.id, e.id);
    PERFORM create_refund(e.id, tx, diff, 'lower_bid_difference', 'refund:bid_diff:' || pr.id);
  END IF;
  UPDATE escrows SET agreed_price_poisha = pr.bid_poisha, refunded_poisha = refunded_poisha + diff,
         held_poisha = held_poisha - diff, version = version + 1 WHERE id = e.id;

  -- status changes
  UPDATE proposals SET status = 'accepted', accepted_at = now() WHERE id = pr.id;
  UPDATE jobs SET status = 'assigned', hired_proposal_id = pr.id, hired_worker_user_id = pr.worker_user_id,
         hired_proposal_status = 'accepted', hired_at = now(),
         start_by_at = now() + make_interval(secs => setting_int('no_show_start_seconds'))
   WHERE id = j.id;
  PERFORM set_actor('system', NULL, 'another_worker_hired');
  FOR r IN SELECT id, worker_user_id FROM proposals WHERE job_id = j.id AND status = 'pending' AND id <> pr.id LOOP
    UPDATE proposals SET status = 'rejected', rejection_reason = 'another_worker_hired', rejected_at = now() WHERE id = r.id;
    PERFORM notify(r.worker_user_id, 'proposal_rejected', j.id, 'proposal', r.id);
  END LOOP;

  INSERT INTO conversations (job_id, client_user_id, worker_user_id) VALUES (j.id, u, pr.worker_user_id)
  RETURNING id INTO conv;
  PERFORM system_message(j.id, 'hired', jsonb_build_object('agreed_price_poisha', pr.bid_poisha));
  PERFORM notify(pr.worker_user_id, 'hired', j.id, 'job', j.id);
  PERFORM set_actor('client', u);
END $$;

-- ---- Work flow ----------------------------------------------------------------------
CREATE FUNCTION mark_in_progress(p_job uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record; win bigint;
BEGIN
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  IF j.hired_worker_user_id IS DISTINCT FROM u THEN PERFORM gig_raise('GIG_NOT_HIRED_WORKER'); END IF;
  IF j.status <> 'assigned' THEN PERFORM gig_raise('GIG_WRONG_STATUS', j.status); END IF;
  IF now() >= j.start_by_at THEN PERFORM gig_raise('GIG_START_DEADLINE_PASSED'); END IF;
  SELECT unit_seconds(delivery_value, delivery_unit) INTO win FROM proposals WHERE id = j.hired_proposal_id;
  PERFORM set_actor('worker', u);
  UPDATE jobs SET status = 'in_progress', started_at = now(), due_window_seconds = win,
         due_at = now() + make_interval(secs => win) WHERE id = p_job;
  PERFORM system_message(p_job, 'marked_in_progress');
  PERFORM notify(j.client_user_id, 'marked_in_progress', p_job, 'job', p_job);
END $$;

-- "Submit Work" and "Mark Completed" both call this; at least one proof file is required (A13)
CREATE FUNCTION submit_delivery(p_job uuid, p_note text, p_file_ids uuid[]) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record; e record; did uuid; v int; n int := COALESCE(array_length(p_file_ids, 1), 0);
BEGIN
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  SELECT * INTO e FROM escrows WHERE job_id = p_job;
  IF j.hired_worker_user_id IS DISTINCT FROM u THEN PERFORM gig_raise('GIG_NOT_HIRED_WORKER'); END IF;
  IF j.status <> 'in_progress' THEN PERFORM gig_raise('GIG_WRONG_STATUS', j.status); END IF;
  IF n < 1 THEN PERFORM gig_raise('GIG_DELIVERY_NEEDS_PROOF_FILE'); END IF;
  IF n > setting_int('delivery_max_files') THEN PERFORM gig_raise('GIG_TOO_MANY_FILES'); END IF;
  IF EXISTS (SELECT 1 FROM unnest(p_file_ids) f LEFT JOIN files fl ON fl.id = f
             WHERE fl.id IS NULL OR fl.owner_user_id <> u OR fl.purpose <> 'delivery') THEN
    PERFORM gig_raise('GIG_BAD_DELIVERY_FILE');
  END IF;
  SELECT COALESCE(max(version_no), 0) + 1 INTO v FROM job_deliveries WHERE job_id = p_job;
  INSERT INTO job_deliveries (job_id, worker_user_id, version_no, note) VALUES (p_job, u, v, p_note) RETURNING id INTO did;
  INSERT INTO job_delivery_files (delivery_id, file_id, sort_order)
  SELECT did, f, (row_number() OVER ())::smallint FROM unnest(p_file_ids) f;
  PERFORM set_actor('worker', u);
  UPDATE jobs SET status = 'completed', completed_at = now(),
         auto_release_at = now() + make_interval(secs => e.auto_release_after_seconds) WHERE id = p_job;
  PERFORM system_message(p_job, 'delivery_submitted', jsonb_build_object('version', v));
  PERFORM notify(j.client_user_id, 'delivery_submitted', p_job, 'delivery', did);
  RETURN did;
END $$;

-- revision: back to in_progress; auto-release cleared; resubmission due in half the previous window (A12)
CREATE FUNCTION request_revision(p_job uuid, p_note text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record; used int; win bigint;
BEGIN
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  IF j.client_user_id <> u THEN PERFORM gig_raise('GIG_NOT_YOUR_JOB'); END IF;
  IF j.status <> 'completed' THEN PERFORM gig_raise('GIG_WRONG_STATUS', j.status); END IF;
  SELECT count(*) INTO used FROM job_deliveries WHERE job_id = p_job AND response = 'revision_requested';
  IF used >= setting_int('max_revisions') THEN PERFORM gig_raise('GIG_REVISION_LIMIT_REACHED'); END IF;
  UPDATE job_deliveries SET response = 'revision_requested', response_note = p_note, responded_at = now(),
         responded_by = u WHERE job_id = p_job AND response = 'pending';
  win := GREATEST(j.due_window_seconds / setting_int('revision_due_divisor'), 3600);
  PERFORM set_actor('client', u, 'revision_requested');
  UPDATE jobs SET status = 'in_progress', auto_release_at = NULL, due_window_seconds = win,
         due_at = now() + make_interval(secs => win) WHERE id = p_job;
  PERFORM system_message(p_job, 'revision_requested', jsonb_build_object('revision', used + 1));
  PERFORM notify(j.hired_worker_user_id, 'revision_requested', p_job, 'job', p_job);
END $$;

-- internal: release escrow to the worker (client approval, auto-release, or admin dispute decision)
CREATE FUNCTION release_job(p_job uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE j record; e record; c bigint; net bigint; tx uuid;
BEGIN
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  SELECT * INTO e FROM escrows WHERE job_id = p_job FOR UPDATE;
  IF NOT ((j.status = 'completed' AND e.status = 'held') OR (j.status = 'disputed' AND e.status = 'frozen')) THEN
    PERFORM gig_raise('GIG_NOT_RELEASABLE', j.status || '/' || e.status);
  END IF;
  IF e.held_poisha <> e.agreed_price_poisha THEN PERFORM gig_raise('GIG_ESCROW_MISMATCH'); END IF;
  c   := commission_of(e.agreed_price_poisha, e.commission_rate_bps);
  net := e.agreed_price_poisha - c;
  IF c > 0 THEN
    PERFORM post_ledger('COMMISSION', 'commission:' || p_job, e.ledger_account_id, ledger_account('platform_revenue'),
                        c, p_job, e.id);
  END IF;
  tx := post_ledger('WORKER_RELEASE', 'release:' || p_job, e.ledger_account_id,
                    ledger_account('worker_pending', j.hired_worker_user_id), net, p_job, e.id);
  UPDATE escrows SET status = 'released', commission_poisha = c, released_to_worker_poisha = net, held_poisha = 0,
         settled_at = now(), earnings_available_at = now() + make_interval(secs => e.payout_hold_seconds),
         version = version + 1
   WHERE id = e.id AND status IN ('held','frozen') AND version = e.version;
  IF NOT FOUND THEN PERFORM gig_raise('GIG_CONCURRENT_UPDATE'); END IF;
  UPDATE jobs SET status = 'payment_released', auto_release_at = NULL WHERE id = p_job;
  UPDATE gig_worker_profiles SET completed_jobs_count = completed_jobs_count + 1 WHERE user_id = j.hired_worker_user_id;
  UPDATE client_profiles SET jobs_paid_count = jobs_paid_count + 1 WHERE user_id = j.client_user_id;
  INSERT INTO receipts (kind, user_id, job_id, ledger_transaction_id, gross_poisha, commission_poisha, net_poisha,
                        commission_rate_bps)
  VALUES ('worker_release', j.hired_worker_user_id, p_job, tx, e.agreed_price_poisha, c, net, e.commission_rate_bps);
  PERFORM system_message(p_job, 'payment_released', jsonb_build_object('net_poisha', net));
  PERFORM notify(j.hired_worker_user_id, 'payment_released', p_job, 'job', p_job);
  PERFORM notify(j.client_user_id, 'payment_released', p_job, 'job', p_job, '{}', 'payment_released_client:' || p_job);
  PERFORM notify(j.client_user_id, 'review_reminder', p_job, 'job', p_job, '{}', 'review_reminder_client:' || p_job);
  PERFORM notify(j.hired_worker_user_id, 'review_reminder', p_job, 'job', p_job, '{}', 'review_reminder_worker:' || p_job);
END $$;

CREATE FUNCTION approve_delivery(p_job uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record;
BEGIN
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  IF j.client_user_id <> u THEN PERFORM gig_raise('GIG_NOT_YOUR_JOB'); END IF;
  IF j.status <> 'completed' THEN PERFORM gig_raise('GIG_WRONG_STATUS', j.status); END IF;
  UPDATE job_deliveries SET response = 'approved', responded_at = now(), responded_by = u
   WHERE job_id = p_job AND response = 'pending';
  PERFORM set_actor('client', u);
  PERFORM release_job(p_job);
END $$;

-- internal: cancel and refund everything still in escrow (gateway charge is never refunded, A2)
CREATE FUNCTION cancel_job_internal(p_job uuid, p_reason text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE j record; e record; tx uuid; amt bigint; r record; actor text := app_actor_role(); who uuid := app_user_id();
BEGIN
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  SELECT * INTO e FROM escrows WHERE job_id = p_job FOR UPDATE;
  -- pending proposals close
  PERFORM set_actor('system', NULL, 'job_closed');
  FOR r IN SELECT id, worker_user_id FROM proposals WHERE job_id = p_job AND status = 'pending' LOOP
    UPDATE proposals SET status = 'rejected', rejection_reason = 'job_closed', rejected_at = now() WHERE id = r.id;
    PERFORM notify(r.worker_user_id, 'job_cancelled', p_job, 'job', p_job);
  END LOOP;
  PERFORM set_actor(actor, who, p_reason);
  IF e.id IS NOT NULL AND e.status IN ('held','frozen') THEN
    amt := e.held_poisha;
    tx := post_ledger('FULL_REFUND', 'refund:full:' || p_job, e.ledger_account_id,
                      ledger_account('client_refund_payable', j.client_user_id), amt, p_job, e.id);
    PERFORM create_refund(e.id, tx, amt,
                          CASE p_reason WHEN 'unpaid_expired' THEN 'client_cancelled' ELSE p_reason END,
                          'refund:full:' || p_job);
    UPDATE escrows SET status = 'refunded', refunded_poisha = refunded_poisha + amt, held_poisha = 0,
           settled_at = now(), version = version + 1 WHERE id = e.id;
  ELSIF e.id IS NOT NULL AND e.status = 'pending_funding' THEN
    UPDATE payments SET status = 'cancelled' WHERE escrow_id = e.id AND status = 'pending';
    UPDATE escrows SET status = 'voided', settled_at = now(), version = version + 1 WHERE id = e.id;
  END IF;
  UPDATE jobs SET status = 'cancelled', cancellation_reason = p_reason, auto_release_at = NULL WHERE id = p_job;
  PERFORM system_message(p_job, 'job_cancelled', jsonb_build_object('reason', p_reason));
  IF j.hired_worker_user_id IS NOT NULL THEN
    PERFORM notify(j.hired_worker_user_id, 'job_cancelled', p_job, 'job', p_job, '{}', 'job_cancelled_worker:' || p_job);
  END IF;
  PERFORM notify(j.client_user_id,
                 CASE p_reason WHEN 'worker_no_show' THEN 'worker_no_show_refund'
                               WHEN 'hire_window_expired' THEN 'job_expired_refund' ELSE 'job_cancelled' END,
                 p_job, 'job', p_job, '{}', 'job_cancelled_client:' || p_job);
END $$;

-- client cancels: allowed at posted, funded (even with applications) and assigned (Q24, full refund)
CREATE FUNCTION cancel_job(p_job uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record;
BEGIN
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  IF j.client_user_id IS DISTINCT FROM u THEN PERFORM gig_raise('GIG_NOT_YOUR_JOB'); END IF;
  IF j.status NOT IN ('posted','funded','assigned') THEN PERFORM gig_raise('GIG_CANNOT_CANCEL', j.status); END IF;
  PERFORM set_actor('client', u, 'client_cancelled');
  PERFORM cancel_job_internal(p_job, 'client_cancelled');
END $$;

-- ---- Sweeps (gig_system; safe to run on several workers at once) ---------------------
CREATE FUNCTION sweep_unpaid_jobs(p_limit int DEFAULT 100) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE r record; n int := 0;
BEGIN
  FOR r IN SELECT id FROM jobs WHERE status = 'posted' AND unpaid_expires_at <= now()
           ORDER BY unpaid_expires_at LIMIT p_limit FOR UPDATE SKIP LOCKED LOOP
    -- skip jobs whose payment is still in flight
    CONTINUE WHEN EXISTS (SELECT 1 FROM payments WHERE job_id = r.id AND status = 'pending' AND expires_at > now());
    PERFORM set_actor('system', NULL, 'unpaid_expired');
    PERFORM cancel_job_internal(r.id, 'unpaid_expired');
    n := n + 1;
  END LOOP;
  RETURN n;
END $$;

CREATE FUNCTION sweep_hire_window(p_limit int DEFAULT 100) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE r record; n int := 0;
BEGIN
  FOR r IN SELECT id FROM jobs WHERE status = 'funded' AND hire_by_at <= now()
           ORDER BY hire_by_at LIMIT p_limit FOR UPDATE SKIP LOCKED LOOP
    PERFORM set_actor('system', NULL, 'hire_window_expired');
    PERFORM cancel_job_internal(r.id, 'hire_window_expired');
    n := n + 1;
  END LOOP;
  RETURN n;
END $$;

CREATE FUNCTION sweep_no_show(p_limit int DEFAULT 100) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE r record; n int := 0;
BEGIN
  FOR r IN SELECT id FROM jobs WHERE status = 'assigned' AND start_by_at <= now()
           ORDER BY start_by_at LIMIT p_limit FOR UPDATE SKIP LOCKED LOOP
    PERFORM set_actor('system', NULL, 'worker_no_show');
    PERFORM cancel_job_internal(r.id, 'worker_no_show');
    n := n + 1;
  END LOOP;
  RETURN n;
END $$;

CREATE FUNCTION sweep_auto_release(p_limit int DEFAULT 100) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE r record; n int := 0;
BEGIN
  FOR r IN SELECT id FROM jobs WHERE status = 'completed' AND auto_release_at <= now()
           ORDER BY auto_release_at LIMIT p_limit FOR UPDATE SKIP LOCKED LOOP
    PERFORM set_actor('system', NULL, 'auto_release');
    UPDATE job_deliveries SET response = 'auto_approved', responded_at = now() WHERE job_id = r.id AND response = 'pending';
    PERFORM release_job(r.id);
    n := n + 1;
  END LOOP;
  RETURN n;
END $$;

-- reminders before the three deadlines (dedupe keys make them send once)
CREATE FUNCTION sweep_reminders() RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE r record; n int := 0;
BEGIN
  FOR r IN SELECT id, hired_worker_user_id FROM jobs WHERE status = 'assigned'
           AND start_by_at <= now() + make_interval(secs => setting_int('start_reminder_before_seconds')) LOOP
    PERFORM notify(r.hired_worker_user_id, 'start_reminder', r.id, 'job', r.id, '{}', 'start_reminder:' || r.id); n := n + 1;
  END LOOP;
  FOR r IN SELECT id, client_user_id, auto_release_at FROM jobs WHERE status = 'completed'
           AND auto_release_at <= now() + make_interval(secs => setting_int('auto_release_warning_before_seconds')) LOOP
    PERFORM notify(r.client_user_id, 'auto_release_warning', r.id, 'job', r.id, '{}',
                   'auto_release_warning:' || r.id || ':' || extract(epoch FROM r.auto_release_at)::bigint); n := n + 1;
  END LOOP;
  FOR r IN SELECT id, client_user_id FROM jobs WHERE status = 'funded'
           AND hire_by_at <= now() + make_interval(secs => setting_int('hire_window_warning_before_seconds')) LOOP
    PERFORM notify(r.client_user_id, 'hire_window_ending', r.id, 'job', r.id, '{}', 'hire_window_ending:' || r.id); n := n + 1;
  END LOOP;
  RETURN n;
END $$;

-- move released earnings from pending to withdrawable after the payout hold
CREATE FUNCTION sweep_clear_earnings(p_limit int DEFAULT 100) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE r record; n int := 0;
BEGIN
  FOR r IN SELECT e.id, e.job_id, e.released_to_worker_poisha, j.hired_worker_user_id
           FROM escrows e JOIN jobs j ON j.id = e.job_id
           WHERE e.status = 'released' AND e.earnings_cleared_at IS NULL AND e.earnings_available_at <= now()
           ORDER BY e.earnings_available_at LIMIT p_limit FOR UPDATE OF e SKIP LOCKED LOOP
    PERFORM set_actor('system', NULL);
    PERFORM post_ledger('EARNINGS_CLEARED', 'cleared:' || r.job_id,
                        ledger_account('worker_pending', r.hired_worker_user_id),
                        ledger_account('worker_payable', r.hired_worker_user_id),
                        r.released_to_worker_poisha, r.job_id, r.id);
    UPDATE escrows SET earnings_cleared_at = now(), version = version + 1 WHERE id = r.id;
    n := n + 1;
  END LOOP;
  RETURN n;
END $$;

-- double-blind reviews become visible when the window ends
CREATE FUNCTION sweep_review_visibility() RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE n int;
BEGIN
  UPDATE reviews r SET visible_at = now()
  FROM jobs j
  WHERE j.id = r.job_id AND r.visible_at IS NULL
    AND j.status_changed_at + make_interval(secs => setting_int('review_window_seconds')) <= now();
  GET DIAGNOSTICS n = ROW_COUNT;
  RETURN n;
END $$;

-- ---- Reports and disputes -----------------------------------------------------------
-- "Report to GIG". Money categories open a dispute (in_progress, or completed before auto-release).
CREATE FUNCTION report_to_gig(p_job uuid, p_category text, p_description text, p_file_ids uuid[] DEFAULT '{}')
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record; e record; role text; rid uuid; did uuid;
        money boolean := p_category IN ('work_not_done','work_quality','late_or_stalled','payment_issue');
BEGIN
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  role := CASE WHEN u = j.client_user_id THEN 'client' WHEN u = j.hired_worker_user_id THEN 'worker' END;
  IF role IS NULL THEN PERFORM gig_raise('GIG_NOT_A_PARTY'); END IF;
  IF j.hired_worker_user_id IS NULL THEN PERFORM gig_raise('GIG_NO_HIRE_YET'); END IF;
  IF money AND NOT (j.status = 'in_progress' OR (j.status = 'completed' AND now() < j.auto_release_at)) THEN
    PERFORM gig_raise('GIG_DISPUTE_NOT_ALLOWED_NOW', j.status);
  END IF;
  INSERT INTO reports (job_id, client_user_id, worker_user_id, reporter_role, category, opens_dispute, description)
  VALUES (p_job, j.client_user_id, j.hired_worker_user_id, role, p_category, money, p_description)
  RETURNING id INTO rid;
  INSERT INTO report_files (report_id, file_id) SELECT rid, unnest(p_file_ids);
  PERFORM audit('report.created', 'report', rid, jsonb_build_object('category', p_category));
  IF money THEN
    SELECT * INTO e FROM escrows WHERE job_id = p_job FOR UPDATE;
    INSERT INTO disputes (job_id, escrow_id, report_id, opened_by_user_id, opened_by_role, opened_from_job_status,
                          respond_by_at, decide_by_at)
    VALUES (p_job, e.id, rid, u, role, j.status,
            now() + make_interval(secs => setting_int('dispute_response_seconds')),
            now() + make_interval(secs => setting_int('dispute_decision_seconds')))
    RETURNING id INTO did;
    UPDATE escrows SET status = 'frozen', frozen_at = now(), version = version + 1 WHERE id = e.id;
    UPDATE job_deliveries SET response = 'disputed', responded_at = now() WHERE job_id = p_job AND response = 'pending';
    PERFORM set_actor(role, u, 'dispute_opened');
    UPDATE jobs SET status = 'disputed', auto_release_at = NULL WHERE id = p_job;
    PERFORM system_message(p_job, 'dispute_opened');
    PERFORM notify(CASE role WHEN 'client' THEN j.hired_worker_user_id ELSE j.client_user_id END,
                   'dispute_opened', p_job, 'dispute', did);
    PERFORM audit('dispute.opened', 'dispute', did);
  END IF;
  RETURN rid;
END $$;

CREATE FUNCTION add_dispute_evidence(p_dispute uuid, p_note text, p_file uuid DEFAULT NULL) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); d record; j record; role text; eid uuid;
BEGIN
  SELECT * INTO d FROM disputes WHERE id = p_dispute;
  SELECT * INTO j FROM jobs WHERE id = d.job_id;
  role := CASE WHEN u = j.client_user_id THEN 'client' WHEN u = j.hired_worker_user_id THEN 'worker'
               WHEN has_permission(u, 'disputes.resolve') THEN 'admin' END;
  IF role IS NULL THEN PERFORM gig_raise('GIG_NOT_A_PARTY'); END IF;
  IF d.status <> 'waiting_for_admin' THEN PERFORM gig_raise('GIG_DISPUTE_CLOSED'); END IF;
  INSERT INTO dispute_evidence (dispute_id, submitted_by, submitted_role, note, file_id)
  VALUES (p_dispute, u, role, p_note, p_file) RETURNING id INTO eid;
  RETURN eid;
END $$;

-- admin decision: full_release (pay worker, minus commission) or full_refund (client gets escrow back)
CREATE FUNCTION resolve_dispute(p_dispute uuid, p_resolution text, p_reason text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); d record; j record; e record;
BEGIN
  IF NOT has_permission(u, 'disputes.resolve') THEN PERFORM gig_raise('GIG_ADMIN_REQUIRED'); END IF;
  SELECT * INTO d FROM disputes WHERE id = p_dispute;
  SELECT * INTO j FROM jobs WHERE id = d.job_id FOR UPDATE;
  SELECT * INTO e FROM escrows WHERE id = d.escrow_id FOR UPDATE;
  SELECT * INTO d FROM disputes WHERE id = p_dispute FOR UPDATE;
  IF u IN (j.client_user_id, j.hired_worker_user_id) THEN PERFORM gig_raise('GIG_STAFF_CONFLICT_OF_INTEREST'); END IF;
  IF d.status <> 'waiting_for_admin' THEN PERFORM gig_raise('GIG_DISPUTE_CLOSED'); END IF;
  IF p_resolution NOT IN ('full_refund','full_release') THEN PERFORM gig_raise('GIG_BAD_RESOLUTION'); END IF;
  UPDATE disputes SET status = 'resolved', resolution = p_resolution, decision_reason = p_reason,
         held_at_resolution_poisha = e.held_poisha, resolved_by_user_id = u, resolved_at = now()
   WHERE id = p_dispute;
  UPDATE reports SET status = 'resolved', handled_by = u, handled_at = now(), handling_note = p_reason WHERE id = d.report_id;
  PERFORM set_actor('admin', u, 'dispute_resolved');
  IF p_resolution = 'full_release' THEN
    PERFORM release_job(d.job_id);
  ELSE
    PERFORM cancel_job_internal(d.job_id, 'dispute_resolved');
  END IF;
  PERFORM notify(j.client_user_id, 'dispute_decision', d.job_id, 'dispute', p_dispute, '{}', 'dispute_decision_c:' || p_dispute);
  PERFORM notify(j.hired_worker_user_id, 'dispute_decision', d.job_id, 'dispute', p_dispute, '{}', 'dispute_decision_w:' || p_dispute);
  PERFORM audit('dispute.resolved', 'dispute', p_dispute, jsonb_build_object('resolution', p_resolution));
END $$;

-- admin: cancel a funded/assigned job for a policy violation (full refund)
CREATE FUNCTION admin_cancel_job(p_job uuid, p_reason text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record;
BEGIN
  IF NOT has_permission(u, 'jobs.cancel') THEN PERFORM gig_raise('GIG_ADMIN_REQUIRED'); END IF;
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  IF j.status NOT IN ('posted','funded','assigned') THEN PERFORM gig_raise('GIG_CANNOT_CANCEL', j.status); END IF;
  PERFORM set_actor('admin', u, 'admin_cancelled');
  PERFORM cancel_job_internal(p_job, 'admin_cancelled');
  PERFORM audit('job.admin_cancelled', 'job', p_job, jsonb_build_object('reason', p_reason));
END $$;

-- ---- Reviews ------------------------------------------------------------------------
CREATE FUNCTION submit_review(p_job uuid, p_rating int, p_comment text DEFAULT NULL, p_tags text[] DEFAULT '{}')
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record; role text; rid uuid; other uuid;
BEGIN
  SELECT * INTO j FROM jobs WHERE id = p_job FOR UPDATE;
  role := CASE WHEN u = j.client_user_id THEN 'client' WHEN u = j.hired_worker_user_id THEN 'worker' END;
  IF role IS NULL THEN PERFORM gig_raise('GIG_NOT_A_PARTY'); END IF;
  IF j.status <> 'payment_released' THEN PERFORM gig_raise('GIG_REVIEW_NOT_ALLOWED', j.status); END IF;
  IF now() > j.status_changed_at + make_interval(secs => setting_int('review_window_seconds')) THEN
    PERFORM gig_raise('GIG_REVIEW_WINDOW_CLOSED');
  END IF;
  INSERT INTO reviews (job_id, client_user_id, worker_user_id, reviewer_role, rating, comment)
  VALUES (p_job, j.client_user_id, j.hired_worker_user_id, role, p_rating, p_comment) RETURNING id INTO rid;
  IF p_comment IS NOT NULL THEN PERFORM enforce_content('review', p_comment, rid, u); END IF;
  INSERT INTO review_tag_links (review_id, reviewee_role, tag_code)
  SELECT rid, CASE role WHEN 'client' THEN 'worker' ELSE 'client' END, unnest(p_tags);
  -- double-blind: reveal both once both sides have reviewed
  SELECT id INTO other FROM reviews WHERE job_id = p_job AND reviewer_role <> role;
  IF other IS NOT NULL THEN
    UPDATE reviews SET visible_at = now() WHERE job_id = p_job AND visible_at IS NULL;
  END IF;
  PERFORM notify(CASE role WHEN 'client' THEN j.hired_worker_user_id ELSE j.client_user_id END,
                 'review_received', p_job, 'review', rid);
  RETURN rid;
END $$;

-- ---- Payouts and refund/payout settlement ----------------------------------------------
CREATE FUNCTION request_payout(p_amount bigint, p_payout_account uuid, p_idempotency_key text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); a record; po uuid; tx uuid; payable bigint;
BEGIN
  SELECT id INTO po FROM payouts WHERE idempotency_key = p_idempotency_key;
  IF po IS NOT NULL THEN RETURN po; END IF;
  PERFORM require_user_ready(u, 'worker');
  SELECT * INTO a FROM payout_accounts WHERE id = p_payout_account AND worker_user_id = u;
  IF NOT FOUND OR a.status <> 'active' OR a.verified_at IS NULL THEN PERFORM gig_raise('GIG_PAYOUT_ACCOUNT_NOT_READY'); END IF;
  IF now() < a.usable_after THEN PERFORM gig_raise('GIG_PAYOUT_ACCOUNT_COOLDOWN'); END IF;
  IF p_amount < setting_int('payout_min_poisha') THEN PERFORM gig_raise('GIG_BELOW_MIN_PAYOUT'); END IF;
  payable := ledger_account('worker_payable', u);
  PERFORM 1 FROM ledger_accounts WHERE id = payable FOR UPDATE;
  PERFORM set_actor('worker', u);
  po := gen_random_uuid();
  tx := post_ledger('PAYOUT_RESERVE', 'payout_reserve:' || po, payable, ledger_account('payout_in_transit', u), p_amount);
  INSERT INTO payouts (id, idempotency_key, worker_user_id, payout_account_id, destination_type, destination_masked,
                       amount_poisha, reserve_txn_id)
  VALUES (po, p_idempotency_key, u, a.id, a.destination_type, a.destination_masked, p_amount, tx);
  RETURN po;
END $$;

CREATE FUNCTION complete_payout(p_payout uuid, p_aggregator_ref text, p_fee_poisha bigint DEFAULT 0) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE p record; tx uuid;
BEGIN
  SELECT * INTO p FROM payouts WHERE id = p_payout FOR UPDATE;
  IF p.status = 'succeeded' THEN RETURN; END IF;
  IF p.status NOT IN ('requested','processing','failed_retryable') THEN PERFORM gig_raise('GIG_PAYOUT_NOT_OPEN', p.status); END IF;
  PERFORM set_actor('system', NULL);
  tx := post_ledger('PAYOUT_SENT', 'payout_sent:' || p.id, ledger_account('payout_in_transit', p.worker_user_id),
                    ledger_account('aggregator_clearing'), p.amount_poisha, NULL, NULL, jsonb_build_object('payout_id', p.id));
  IF p_fee_poisha > 0 THEN                       -- GIG pays the payout fee (A3)
    PERFORM post_ledger('AGGREGATOR_FEE_ABSORBED', 'fee_absorbed:' || p.id, ledger_account('gateway_charges_absorbed'),
                        ledger_account('aggregator_clearing'), p_fee_poisha, NULL, NULL, jsonb_build_object('payout_id', p.id));
  END IF;
  UPDATE payouts SET status = 'succeeded', settle_txn_id = tx, aggregator_payout_ref = p_aggregator_ref,
         gateway_charge_poisha = p_fee_poisha, completed_at = now() WHERE id = p.id;
  PERFORM notify(p.worker_user_id, 'payout_sent', NULL, 'payout', p.id);
END $$;

CREATE FUNCTION fail_payout(p_payout uuid, p_code text, p_permanent boolean) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE p record; tx uuid;
BEGIN
  SELECT * INTO p FROM payouts WHERE id = p_payout FOR UPDATE;
  IF p.status NOT IN ('requested','processing','failed_retryable') THEN PERFORM gig_raise('GIG_PAYOUT_NOT_OPEN', p.status); END IF;
  PERFORM set_actor('system', NULL);
  IF p_permanent THEN
    tx := post_ledger('PAYOUT_RETURNED', 'payout_returned:' || p.id, ledger_account('payout_in_transit', p.worker_user_id),
                      ledger_account('worker_payable', p.worker_user_id), p.amount_poisha, NULL, NULL,
                      jsonb_build_object('payout_id', p.id));
    UPDATE payouts SET status = 'failed', settle_txn_id = tx, failure_code = p_code, completed_at = now() WHERE id = p.id;
    PERFORM notify(p.worker_user_id, 'payout_failed', NULL, 'payout', p.id);
  ELSE
    UPDATE payouts SET status = 'failed_retryable', failure_code = p_code, attempt_count = attempt_count + 1,
           next_retry_at = now() + make_interval(secs => 900 * (attempt_count + 1)) WHERE id = p.id;
  END IF;
END $$;

CREATE FUNCTION complete_refund(p_refund uuid, p_aggregator_ref text, p_fee_poisha bigint DEFAULT 0) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE r record; tx uuid;
BEGIN
  SELECT * INTO r FROM refunds WHERE id = p_refund FOR UPDATE;
  IF r.status = 'succeeded' THEN RETURN; END IF;
  PERFORM set_actor('system', NULL);
  tx := post_ledger('REFUND_SENT', 'refund_sent:' || r.id, ledger_account('client_refund_payable', r.client_user_id),
                    ledger_account('aggregator_clearing'), r.amount_poisha, r.job_id, r.escrow_id,
                    jsonb_build_object('refund_id', r.id));
  IF p_fee_poisha > 0 THEN                       -- GIG pays the refund fee (A3)
    PERFORM post_ledger('AGGREGATOR_FEE_ABSORBED', 'fee_absorbed:' || r.id, ledger_account('gateway_charges_absorbed'),
                        ledger_account('aggregator_clearing'), p_fee_poisha, r.job_id, r.escrow_id,
                        jsonb_build_object('refund_id', r.id));
  END IF;
  UPDATE refunds SET status = 'succeeded', settle_txn_id = tx, aggregator_refund_ref = p_aggregator_ref,
         gateway_charge_poisha = p_fee_poisha, completed_at = now() WHERE id = r.id;
  INSERT INTO receipts (kind, user_id, job_id, refund_id, ledger_transaction_id, gross_poisha, net_poisha)
  VALUES ('client_refund', r.client_user_id, r.job_id, r.id, tx, r.amount_poisha, r.amount_poisha);
  PERFORM notify(r.client_user_id, 'refund_sent', r.job_id, 'refund', r.id);
END $$;

-- ---- Identity verification decision (staff) ---------------------------------------------
CREATE FUNCTION decide_verification(p_id uuid, p_decision text, p_reason_code text, p_note text, p_expected_version int)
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
  -- losing verification is not possible here (only pending → decided), see Q-B13 handling in user suspension
  PERFORM audit(CASE p_decision WHEN 'verified' THEN 'verification.approved' ELSE 'verification.rejected' END,
                'identity_verification', p_id);
  PERFORM notify(v.user_id, 'verification_result', NULL, 'identity_verification', p_id);
END $$;

-- a short-lived signed URL is created by the app only after this check + audit row succeed
CREATE FUNCTION authorize_identity_file_view(p_file uuid) RETURNS bytea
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

-- suspending/banning a user (Q-B13): pending proposals rejected; hired jobs continue to their end
CREATE FUNCTION admin_set_user_status(p_user uuid, p_status text, p_reason text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); r record;
BEGIN
  IF NOT has_permission(u, 'users.suspend') THEN PERFORM gig_raise('GIG_ADMIN_REQUIRED'); END IF;
  UPDATE users SET status = p_status WHERE id = p_user;
  IF p_status IN ('suspended','banned') THEN
    UPDATE user_sessions SET revoked_at = now(), revoked_reason = 'account_suspended'
     WHERE user_id = p_user AND revoked_at IS NULL;
    PERFORM set_actor('system', NULL, 'worker_ineligible');
    FOR r IN SELECT p.id FROM proposals p JOIN jobs j ON j.id = p.job_id
             WHERE p.worker_user_id = p_user AND p.status = 'pending' ORDER BY j.id FOR UPDATE OF p LOOP
      UPDATE proposals SET status = 'rejected', rejection_reason = 'worker_ineligible', rejected_at = now() WHERE id = r.id;
    END LOOP;
    PERFORM set_actor('admin', u);
  END IF;
  PERFORM audit('user.' || p_status, 'user', p_user, jsonb_build_object('reason', p_reason));
END $$;

CREATE FUNCTION mark_chat_read(p_conversation uuid, p_seq bigint) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); c record;
BEGIN
  SELECT * INTO c FROM conversations WHERE id = p_conversation;
  IF job_party_access(c.job_id, u, 'chat') = 'none' THEN PERFORM gig_raise('GIG_NO_CHAT_ACCESS'); END IF;
  INSERT INTO conversation_reads (conversation_id, user_id, last_read_seq, last_read_at)
  VALUES (p_conversation, u, p_seq, now())
  ON CONFLICT (conversation_id, user_id) DO UPDATE
    SET last_read_seq = GREATEST(conversation_reads.last_read_seq, EXCLUDED.last_read_seq), last_read_at = now();
END $$;

-- workspace buttons for the viewer
CREATE FUNCTION workspace_actions(p_job uuid) RETURNS TABLE (action text, enabled boolean)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
DECLARE u uuid := app_user_id(); j record; is_client boolean; is_worker boolean; revs int; pending_del boolean;
BEGIN
  SELECT * INTO j FROM jobs WHERE id = p_job;
  is_client := u = j.client_user_id;  is_worker := u = j.hired_worker_user_id;
  SELECT count(*) FILTER (WHERE response = 'revision_requested'), bool_or(response = 'pending')
    INTO revs, pending_del FROM job_deliveries WHERE job_id = p_job;
  IF is_worker THEN
    RETURN QUERY VALUES
      ('mark_in_progress', j.status = 'assigned' AND now() < j.start_by_at),
      ('submit_work',      j.status = 'in_progress'),
      ('mark_completed',   j.status = 'in_progress');
  END IF;
  IF is_client THEN
    RETURN QUERY VALUES
      ('approve_and_release', j.status = 'completed' AND COALESCE(pending_del, false)),
      ('request_revision',    j.status = 'completed' AND COALESCE(pending_del, false) AND revs < setting_int('max_revisions')),
      ('cancel_job',          j.status IN ('posted','funded','assigned'));
  END IF;
  IF is_client OR is_worker THEN
    RETURN QUERY VALUES
      ('report_to_gig', j.status IN ('assigned','in_progress','completed','payment_released','cancelled') AND j.hired_worker_user_id IS NOT NULL),
      ('open_dispute',  j.status = 'in_progress' OR (j.status = 'completed' AND now() < j.auto_release_at));
  END IF;
END $$;

-- =====================================================================================
-- §23  Row-level security (gig_app = end users; owner/definer functions bypass it)
-- =====================================================================================
ALTER TABLE jobs               ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_addresses      ENABLE ROW LEVEL SECURITY;
ALTER TABLE proposals          ENABLE ROW LEVEL SECURITY;
ALTER TABLE escrows            ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations      ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages           ENABLE ROW LEVEL SECURITY;
ALTER TABLE message_hides      ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversation_reads ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_deliveries     ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_delivery_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications      ENABLE ROW LEVEL SECURITY;
ALTER TABLE reviews            ENABLE ROW LEVEL SECURITY;
ALTER TABLE reports            ENABLE ROW LEVEL SECURITY;
ALTER TABLE disputes           ENABLE ROW LEVEL SECURITY;
ALTER TABLE dispute_evidence   ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments           ENABLE ROW LEVEL SECURITY;
ALTER TABLE refunds            ENABLE ROW LEVEL SECURITY;
ALTER TABLE payouts            ENABLE ROW LEVEL SECURITY;
ALTER TABLE payout_accounts    ENABLE ROW LEVEL SECURITY;
ALTER TABLE receipts           ENABLE ROW LEVEL SECURITY;
ALTER TABLE files              ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_status_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE review_tag_links   ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_skills         ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_attachments    ENABLE ROW LEVEL SECURITY;

CREATE POLICY jobs_read ON jobs FOR SELECT TO gig_app USING (
  (status = 'funded' AND deleted_at IS NULL)
  OR client_user_id = app_user_id()
  OR hired_worker_user_id = app_user_id()
  OR EXISTS (SELECT 1 FROM proposals p WHERE p.job_id = jobs.id AND p.worker_user_id = app_user_id()));

CREATE POLICY job_addresses_read ON job_addresses FOR SELECT TO gig_app USING (
  EXISTS (SELECT 1 FROM jobs j WHERE j.id = job_id AND j.client_user_id = app_user_id())
  OR job_party_access(job_id, app_user_id(), 'contact') <> 'none');

CREATE POLICY proposals_read ON proposals FOR SELECT TO gig_app
  USING (worker_user_id = app_user_id() OR client_user_id = app_user_id());

CREATE POLICY escrows_read ON escrows FOR SELECT TO gig_app USING (
  client_user_id = app_user_id()
  OR EXISTS (SELECT 1 FROM jobs j WHERE j.id = job_id AND j.hired_worker_user_id = app_user_id()));

CREATE POLICY conversations_read ON conversations FOR SELECT TO gig_app
  USING (job_party_access(job_id, app_user_id(), 'chat') <> 'none');

CREATE POLICY messages_read ON messages FOR SELECT TO gig_app
  USING (job_party_access(job_id, app_user_id(), 'chat') <> 'none');
CREATE POLICY messages_send ON messages FOR INSERT TO gig_app
  WITH CHECK (kind IN ('text','file') AND sender_user_id = app_user_id()
              AND job_party_access(job_id, app_user_id(), 'chat') = 'write'
              AND (file_id IS NULL OR EXISTS (SELECT 1 FROM files f WHERE f.id = file_id
                                              AND f.owner_user_id = app_user_id() AND f.purpose = 'chat')));
CREATE POLICY message_hides_read ON message_hides FOR SELECT TO gig_app
  USING (EXISTS (SELECT 1 FROM messages m WHERE m.id = message_id));

CREATE POLICY conversation_reads_read ON conversation_reads FOR SELECT TO gig_app
  USING (EXISTS (SELECT 1 FROM conversations c WHERE c.id = conversation_id));

CREATE POLICY deliveries_read ON job_deliveries FOR SELECT TO gig_app
  USING (job_party_access(job_id, app_user_id(), 'chat') <> 'none');
CREATE POLICY delivery_files_read ON job_delivery_files FOR SELECT TO gig_app
  USING (EXISTS (SELECT 1 FROM job_deliveries d WHERE d.id = delivery_id));

CREATE POLICY notifications_own ON notifications FOR SELECT TO gig_app USING (user_id = app_user_id());
CREATE POLICY notifications_mark_read ON notifications FOR UPDATE TO gig_app
  USING (user_id = app_user_id()) WITH CHECK (user_id = app_user_id());

CREATE POLICY reviews_read ON reviews FOR SELECT TO gig_app USING (
  (visible_at IS NOT NULL AND hidden_at IS NULL)
  OR (reviewer_role = 'client' AND client_user_id = app_user_id())
  OR (reviewer_role = 'worker' AND worker_user_id = app_user_id()));

CREATE POLICY reports_read ON reports FOR SELECT TO gig_app
  USING (app_user_id() IN (client_user_id, worker_user_id));
CREATE POLICY disputes_read ON disputes FOR SELECT TO gig_app
  USING (EXISTS (SELECT 1 FROM jobs j WHERE j.id = job_id AND app_user_id() IN (j.client_user_id, j.hired_worker_user_id)));
CREATE POLICY dispute_evidence_read ON dispute_evidence FOR SELECT TO gig_app
  USING (EXISTS (SELECT 1 FROM disputes d WHERE d.id = dispute_id));

CREATE POLICY payments_own        ON payments        FOR SELECT TO gig_app USING (client_user_id = app_user_id());
CREATE POLICY refunds_own         ON refunds         FOR SELECT TO gig_app USING (client_user_id = app_user_id());
CREATE POLICY payouts_own         ON payouts         FOR SELECT TO gig_app USING (worker_user_id = app_user_id());
CREATE POLICY payout_accounts_own ON payout_accounts FOR SELECT TO gig_app USING (worker_user_id = app_user_id());
CREATE POLICY receipts_own        ON receipts        FOR SELECT TO gig_app USING (user_id = app_user_id());

CREATE POLICY files_own ON files FOR SELECT TO gig_app USING (
  owner_user_id = app_user_id()
  OR purpose IN ('avatar','portfolio')
  OR (purpose = 'job_attachment' AND EXISTS (SELECT 1 FROM job_attachments a JOIN jobs j ON j.id = a.job_id WHERE a.file_id = files.id))
  OR (purpose = 'delivery' AND EXISTS (SELECT 1 FROM job_delivery_files df WHERE df.file_id = files.id))
  OR (purpose = 'chat' AND EXISTS (SELECT 1 FROM messages m WHERE m.file_id = files.id)));
CREATE POLICY files_upload ON files FOR INSERT TO gig_app WITH CHECK (owner_user_id = app_user_id());

-- status history: only the job's client and hired worker
CREATE POLICY job_status_history_read ON job_status_history FOR SELECT TO gig_app USING (
  EXISTS (SELECT 1 FROM jobs j WHERE j.id = job_id AND app_user_id() IN (j.client_user_id, j.hired_worker_user_id)));
-- review tags follow the review's own visibility (keeps double-blind intact)
CREATE POLICY review_tag_links_read ON review_tag_links FOR SELECT TO gig_app
  USING (EXISTS (SELECT 1 FROM reviews r WHERE r.id = review_id));
-- skills and attachments follow the job's visibility
CREATE POLICY job_skills_read ON job_skills FOR SELECT TO gig_app USING (EXISTS (SELECT 1 FROM jobs j WHERE j.id = job_id));
CREATE POLICY job_attachments_read ON job_attachments FOR SELECT TO gig_app USING (EXISTS (SELECT 1 FROM jobs j WHERE j.id = job_id));

-- staff and background jobs read everything (staff reads of chat/identity are audited by the app)
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['jobs','job_addresses','proposals','escrows','conversations','messages','message_hides',
                           'conversation_reads','job_deliveries','job_delivery_files','reviews','reports','disputes',
                           'dispute_evidence','payments','refunds','payouts','payout_accounts','receipts','files',
                           'notifications','job_status_history','review_tag_links','job_skills','job_attachments'] LOOP
    EXECUTE format('CREATE POLICY %I ON %I FOR SELECT TO gig_admin, gig_system USING (true)', t || '_staff_system_read', t);
  END LOOP;
END $$;

-- =====================================================================================
-- §24  Views (security_invoker: each view runs with the caller's RLS)
-- =====================================================================================
-- count buckets only (never exact counts or bids), computed over all proposals
CREATE FUNCTION job_proposal_bucket(p_job uuid) RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
  SELECT CASE WHEN n < 5 THEN 'less_than_5' WHEN n < 10 THEN '5_to_10' WHEN n < 20 THEN '10_to_20' ELSE '20_plus' END
  FROM (SELECT count(*) AS n FROM proposals WHERE job_id = p_job AND status <> 'withdrawn') c
$$;

CREATE VIEW v_job_browse WITH (security_invoker = true) AS
SELECT j.id, j.title, j.description, j.budget_poisha, j.duration_value, j.duration_unit, j.deadline_at,
       j.is_remote, j.division_id, j.district_id, j.area_id,
       c.id AS category_id, c.name_en AS category_en, c.name_bn AS category_bn,
       a.name_en AS area_en, a.name_bn AS area_bn, d.name_en AS district_en,
       j.created_at,
       job_proposal_bucket(j.id) AS proposals_bucket
FROM jobs j
JOIN categories c ON c.id = j.category_id
LEFT JOIN areas a ON a.id = j.area_id
LEFT JOIN districts d ON d.id = j.district_id
WHERE j.status = 'funded' AND j.deleted_at IS NULL AND j.deadline_at > now();

CREATE VIEW v_worker_applications WITH (security_invoker = true) AS
SELECT p.id AS proposal_id, p.worker_user_id, p.status AS proposal_status, p.rejection_reason,
       p.bid_poisha, p.delivery_value, p.delivery_unit, p.created_at AS applied_at, p.edited_at,
       p.accepted_at, p.withdrawn_at, p.rejected_at,
       j.id AS job_id, j.title, j.status AS job_status, j.budget_poisha, j.deadline_at, j.hire_by_at,
       j.is_remote, j.area_id, c.name_en AS category_en,
       (p.status = 'pending' AND j.status = 'funded') AS can_withdraw,
       (p.status = 'pending' AND j.status = 'funded') AS can_edit
FROM proposals p JOIN jobs j ON j.id = p.job_id JOIN categories c ON c.id = j.category_id;

CREATE VIEW v_job_proposals_received WITH (security_invoker = true) AS
SELECT p.id AS proposal_id, p.job_id, p.client_user_id, p.status AS proposal_status,
       p.cover_letter, p.bid_poisha, p.delivery_value, p.delivery_unit, p.created_at AS applied_at, p.edited_at,
       u.id AS worker_user_id, u.full_name AS worker_name, u.avatar_file_id,
       (u.verification_status = 'verified') AS is_verified,
       w.rating_avg, w.rating_count, w.completed_jobs_count,
       (j.budget_poisha - p.bid_poisha) AS refund_on_hire_poisha,
       (p.status = 'pending' AND j.status = 'funded' AND now() < j.hire_by_at
        AND u.verification_status = 'verified' AND u.status = 'active') AS can_hire
FROM proposals p
JOIN jobs j ON j.id = p.job_id
JOIN gig_worker_profiles w ON w.user_id = p.worker_user_id
JOIN users u ON u.id = p.worker_user_id;

CREATE VIEW v_workspace_tracker WITH (security_invoker = true) AS
SELECT j.id AS job_id, j.title, j.status, j.client_user_id, j.hired_worker_user_id,
       j.hired_at, j.start_by_at, j.started_at, j.due_at, j.completed_at, j.auto_release_at,
       e.agreed_price_poisha, e.held_poisha, e.status AS escrow_status,
       (SELECT count(*) FROM job_deliveries d WHERE d.job_id = j.id AND d.response = 'revision_requested') AS revisions_used,
       (SELECT max(version_no) FROM job_deliveries d WHERE d.job_id = j.id) AS latest_delivery_version,
       (SELECT ds.status FROM disputes ds WHERE ds.job_id = j.id) AS dispute_status
FROM jobs j JOIN escrows e ON e.job_id = j.id
WHERE j.hired_worker_user_id IS NOT NULL;

CREATE VIEW v_workspace_timeline WITH (security_invoker = true) AS
SELECT h.job_id, h.from_status, h.to_status, h.actor_role, h.reason, h.created_at
FROM job_status_history h JOIN jobs j ON j.id = h.job_id;

CREATE VIEW v_workspace_deliveries WITH (security_invoker = true) AS
SELECT d.job_id, d.id AS delivery_id, d.version_no, d.note, d.submitted_at, d.response, d.response_note, d.responded_at,
       COALESCE(array_agg(f.file_id ORDER BY f.sort_order) FILTER (WHERE f.file_id IS NOT NULL), '{}') AS file_ids
FROM job_deliveries d LEFT JOIN job_delivery_files f ON f.delivery_id = d.id
GROUP BY d.id;

CREATE VIEW v_workspace_chat WITH (security_invoker = true) AS
SELECT m.job_id, m.conversation_id, m.id, m.seq, m.kind, m.sender_user_id,
       CASE WHEN h.message_id IS NULL OR m.sender_user_id = app_user_id() THEN m.body END    AS body,
       CASE WHEN h.message_id IS NULL OR m.sender_user_id = app_user_id() THEN m.file_id END AS file_id,
       m.system_event, m.system_payload, (h.message_id IS NOT NULL) AS hidden_by_admin, m.created_at
FROM messages m LEFT JOIN message_hides h ON h.message_id = m.id;

CREATE VIEW v_release_receipt WITH (security_invoker = true) AS
SELECT r.receipt_no, r.job_id, j.title, r.user_id AS worker_user_id,
       r.gross_poisha AS agreed_price_poisha, r.commission_rate_bps, r.commission_poisha,
       r.net_poisha AS worker_net_poisha, lt.actor = 'system' AS auto_released, r.issued_at
FROM receipts r JOIN jobs j ON j.id = r.job_id JOIN ledger_transactions lt ON lt.id = r.ledger_transaction_id
WHERE r.kind = 'worker_release';

CREATE VIEW v_public_reviews WITH (security_invoker = true) AS
SELECT r.id, r.job_id, r.reviewee_role,
       CASE r.reviewee_role WHEN 'worker' THEN r.worker_user_id ELSE r.client_user_id END AS reviewee_user_id,
       split_part(ru.full_name, ' ', 1) || COALESCE(' ' || left(NULLIF(split_part(ru.full_name, ' ', 2), ''), 1) || '.', '')
         AS reviewer_display_name,
       r.rating, r.comment, r.visible_at,
       COALESCE((SELECT array_agg(t.label_en ORDER BY t.sort_order) FROM review_tag_links l
                 JOIN review_tags t ON t.code = l.tag_code AND t.for_role = l.reviewee_role
                 WHERE l.review_id = r.id), '{}') AS tags
FROM reviews r
JOIN users ru ON ru.id = CASE r.reviewer_role WHEN 'client' THEN r.client_user_id ELSE r.worker_user_id END
WHERE r.visible_at IS NOT NULL AND r.hidden_at IS NULL;

CREATE VIEW v_verification_queue AS
SELECT v.id, v.user_id, u.full_name, v.document_type, v.created_at, v.face_match_status, v.face_match_score,
       v.face_match_result, v.flag_no_face, (v.flag_duplicate_of_user_id IS NOT NULL) AS flag_duplicate,
       (SELECT count(*) FROM identity_verifications p WHERE p.user_id = v.user_id AND p.id <> v.id) AS earlier_submissions,
       v.version
FROM identity_verifications v JOIN users u ON u.id = v.user_id
WHERE v.status = 'pending'
ORDER BY (v.flag_no_face OR v.flag_duplicate_of_user_id IS NOT NULL) DESC, v.created_at;

-- balances for the signed-in user, straight from the ledger
CREATE FUNCTION my_balances() RETURNS TABLE (account_type text, balance_poisha bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = gig, public AS $$
  SELECT type, balance_poisha FROM ledger_accounts WHERE owner_user_id = app_user_id()
  UNION ALL
  SELECT 'escrow_held_as_client', COALESCE(sum(a.balance_poisha), 0)::bigint
  FROM ledger_accounts a JOIN jobs j ON j.id = a.job_id
  WHERE a.type = 'job_escrow' AND j.client_user_id = app_user_id()
  UNION ALL
  SELECT 'escrow_held_for_worker', COALESCE(sum(a.balance_poisha), 0)::bigint
  FROM ledger_accounts a JOIN jobs j ON j.id = a.job_id
  WHERE a.type = 'job_escrow' AND j.hired_worker_user_id = app_user_id()
$$;

-- =====================================================================================
-- §25  Reconciliation (run nightly; every query must return zero rows)
-- =====================================================================================
CREATE VIEW v_recon_unbalanced_transactions AS
SELECT transaction_id, sum(amount_poisha) AS total FROM ledger_entries GROUP BY transaction_id HAVING sum(amount_poisha) <> 0;

CREATE VIEW v_recon_account_balance_drift AS
SELECT a.id, a.type, a.balance_poisha, COALESCE(sum(e.amount_poisha), 0) AS ledger_sum
FROM ledger_accounts a LEFT JOIN ledger_entries e ON e.account_id = a.id
GROUP BY a.id HAVING a.balance_poisha <> COALESCE(sum(e.amount_poisha), 0);

CREATE VIEW v_recon_escrow_drift AS
SELECT e.job_id, e.held_poisha, a.balance_poisha
FROM escrows e JOIN ledger_accounts a ON a.id = e.ledger_account_id
WHERE e.held_poisha <> a.balance_poisha
   OR e.deposited_poisha  <> COALESCE((SELECT sum(amount_poisha) FROM ledger_entries le JOIN ledger_transactions lt ON lt.id = le.transaction_id
                                        WHERE le.account_id = a.id AND lt.type = 'HOLD'), 0)
   OR e.commission_poisha <> COALESCE((SELECT -sum(amount_poisha) FROM ledger_entries le JOIN ledger_transactions lt ON lt.id = le.transaction_id
                                        WHERE le.account_id = a.id AND lt.type = 'COMMISSION'), 0);

CREATE VIEW v_recon_status_mismatch AS
SELECT j.id, j.status, e.status AS escrow_status
FROM jobs j JOIN escrows e ON e.job_id = j.id
WHERE NOT (
     (j.status = 'posted' AND e.status = 'pending_funding')
  OR (j.status IN ('funded','assigned','in_progress','completed') AND e.status = 'held')
  OR (j.status = 'disputed' AND e.status = 'frozen')
  OR (j.status = 'payment_released' AND e.status = 'released')
  OR (j.status = 'cancelled' AND e.status IN ('refunded','voided')));

CREATE VIEW v_recon_rating_drift AS
SELECT w.user_id, w.rating_count, count(r.id) AS actual
FROM gig_worker_profiles w
LEFT JOIN reviews r ON r.worker_user_id = w.user_id AND r.reviewee_role = 'worker' AND r.visible_at IS NOT NULL AND r.hidden_at IS NULL
GROUP BY w.user_id HAVING w.rating_count <> count(r.id);

CREATE VIEW v_recon_stuck_sweeps AS
SELECT id, status FROM jobs
WHERE (status = 'completed' AND auto_release_at < now() - interval '1 hour')
   OR (status = 'funded'    AND hire_by_at      < now() - interval '1 hour')
   OR (status = 'assigned'  AND start_by_at     < now() - interval '1 hour');

CREATE VIEW v_recon_total_zero AS
SELECT sum(balance_poisha) AS total FROM ledger_accounts HAVING sum(balance_poisha) <> 0;

-- =====================================================================================
-- §26  Seed data
-- =====================================================================================
INSERT INTO platform_settings (key, value_int, value_text, origin, description) VALUES
 -- money and timing decided by the owner
 ('commission_rate_bps',              1000,    NULL, 'owner_decision',  '10% of the agreed price, deducted from the worker'),
 ('hire_window_seconds',              604800,  NULL, 'owner_decision',  'client may hire until deadline + 7 days'),
 ('auto_release_after_seconds',       604800,  NULL, 'owner_decision',  'auto-release 7 days after the worker marks Completed'),
 ('no_show_start_seconds',            259200,  NULL, 'owner_decision',  'worker must Mark In Progress within 3 days of hire'),
 ('max_revisions',                    2,       NULL, 'owner_decision',  'revisions per job'),
 ('revision_due_divisor',             2,       NULL, 'owner_decision',  'each resubmission window = previous window / 2'),
 -- Module 1 values given by the owner
 ('login_max_failures',               5,       NULL, 'owner_decision',  'failed logins before lockout'),
 ('lockout_seconds',                  900,     NULL, 'owner_decision',  '15 minutes'),
 ('otp_ttl_seconds',                  300,     NULL, 'owner_decision',  '5 minutes'),
 ('otp_max_attempts',                 5,       NULL, 'owner_decision',  'wrong attempts per code'),
 ('otp_resend_cooldown_seconds',      60,      NULL, 'owner_decision',  ''),
 ('otp_max_sends_per_day',            5,       NULL, 'owner_decision',  'per phone per 24 h'),
 ('reset_link_ttl_seconds',           1800,    NULL, 'owner_decision',  '30 minutes'),
 ('identity_max_bytes',               5242880, NULL, 'owner_decision',  '5 MB per identity image'),
 ('verification_max_submissions',     3,       NULL, 'owner_decision',  'per window'),
 ('verification_window_seconds',      2592000, NULL, 'owner_decision',  '30 days'),
 -- industry defaults chosen for the open questions (change any time)
 ('payout_hold_seconds',              432000,  NULL, 'industry_default','5-day security hold after release (Upwork)'),
 ('payout_min_poisha',                50000,   NULL, 'industry_default','minimum withdrawal ৳500'),
 ('payout_account_cooldown_seconds',  259200,  NULL, 'industry_default','new/changed payout account usable after 72 h'),
 ('gateway_charge_bps',               200,     NULL, 'industry_default','2% placeholder: replace with the aggregator contract rate'),
 ('checkout_ttl_seconds',             1800,    NULL, 'industry_default','checkout session lifetime'),
 ('unpaid_job_expiry_seconds',        604800,  NULL, 'industry_default','unpaid posted jobs auto-cancel after 7 days'),
 ('budget_min_poisha',                20000,   NULL, 'industry_default','minimum budget ৳200'),
 ('budget_max_poisha',                10000000,NULL, 'industry_default','maximum budget ৳1,00,000 per job'),
 ('month_seconds',                    2592000, NULL, 'industry_default','a delivery-time month = 30 days'),
 ('review_window_seconds',            1209600, NULL, 'industry_default','14-day double-blind review window (Upwork)'),
 ('dispute_response_seconds',         432000,  NULL, 'industry_default','other party has 5 days to respond (Upwork)'),
 ('dispute_decision_seconds',         1209600, NULL, 'industry_default','admin decision target: 14 days'),
 ('email_verify_ttl_seconds',         86400,   NULL, 'industry_default','24 hours'),
 ('sms_reset_token_ttl_seconds',      600,     NULL, 'industry_default','10 minutes after a correct reset OTP'),
 ('session_absolute_seconds',         2592000, NULL, 'industry_default','30 days for users'),
 ('session_idle_seconds',             604800,  NULL, 'industry_default','7 days idle for users'),
 ('staff_session_absolute_seconds',   28800,   NULL, 'industry_default','8 hours for staff (OWASP)'),
 ('staff_session_idle_seconds',       1800,    NULL, 'industry_default','30 minutes for staff (OWASP)'),
 ('reauth_sensitive_seconds',         900,     NULL, 'industry_default','re-enter password for payout/password/email changes after 15 min'),
 ('login_ip_failures_per_hour',       20,      NULL, 'industry_default','per IP'),
 ('signup_per_ip_per_hour',           5,       NULL, 'industry_default','per IP'),
 ('reset_per_identifier_per_hour',    3,       NULL, 'industry_default','per email/phone'),
 ('reset_per_ip_per_hour',            10,      NULL, 'industry_default','per IP'),
 ('face_match_threshold_bps',         8000,    NULL, 'industry_default','0.80 similarity, advisory only'),
 ('identity_retention_seconds',       15552000,NULL, 'industry_default','identity images purged 180 days after decision'),
 ('audit_retention_seconds',          157680000,NULL,'industry_default','5 years'),
 ('max_pending_proposals_per_worker', 30,      NULL, 'industry_default',''),
 ('max_skills_per_job',               10,      NULL, 'industry_default',''),
 ('max_skills_per_worker',            15,      NULL, 'industry_default',''),
 ('delivery_max_files',               10,      NULL, 'industry_default','25 MB each (files table limit)'),
 ('start_reminder_before_seconds',    86400,   NULL, 'industry_default','remind worker 24 h before start deadline'),
 ('auto_release_warning_before_seconds', 172800, NULL,'industry_default','warn client 48 h before auto-release'),
 ('hire_window_warning_before_seconds',  172800, NULL,'industry_default','warn client 48 h before hire window ends'),
 ('post_job_access_seconds',          0,       NULL, 'industry_default','0 = read-only access has no time limit'),
 ('post_job_chat_access',             NULL,    'read_only', 'industry_default','chat history read-only after the job ends'),
 ('post_job_contact_access',          NULL,    'none',      'industry_default','address and phones hidden after the job ends');

INSERT INTO job_status_transitions VALUES
  ('posted','funded','system'),
  ('posted','cancelled','client'), ('posted','cancelled','system'), ('posted','cancelled','admin'),
  ('funded','assigned','client'),
  ('funded','cancelled','client'), ('funded','cancelled','system'), ('funded','cancelled','admin'),
  ('assigned','in_progress','worker'),
  ('assigned','cancelled','client'), ('assigned','cancelled','system'), ('assigned','cancelled','admin'),
  ('in_progress','completed','worker'),
  ('in_progress','disputed','client'), ('in_progress','disputed','worker'),
  ('completed','payment_released','client'), ('completed','payment_released','system'),
  ('completed','in_progress','client'),
  ('completed','disputed','client'), ('completed','disputed','worker'),
  ('disputed','payment_released','admin'),
  ('disputed','cancelled','admin');

INSERT INTO proposal_status_transitions VALUES
  ('pending','withdrawn','worker'),
  ('pending','accepted','client'),
  ('pending','rejected','client'),
  ('pending','rejected','system');

INSERT INTO staff_role_permissions (role, permission) VALUES
  ('reviewer','verification.review'), ('reviewer','identity_files.view'), ('reviewer','content_flags.review'),
  ('reviewer','reports.view'),
  ('admin','verification.review'), ('admin','identity_files.view'), ('admin','content_flags.review'),
  ('admin','reports.view'), ('admin','disputes.resolve'), ('admin','chat.read_for_dispute'),
  ('admin','users.suspend'), ('admin','reviews.hide'), ('admin','jobs.cancel'),
  ('admin','refunds.manual_retry'), ('admin','payouts.manual_retry'), ('admin','ledger.reversal'),
  ('admin','settings.edit'), ('admin','staff.manage'), ('admin','audit.view');

INSERT INTO divisions (id, slug, name_en, name_bn, sort_order) VALUES
  (1,'barishal','Barishal','বরিশাল',1), (2,'chattogram','Chattogram','চট্টগ্রাম',2), (3,'dhaka','Dhaka','ঢাকা',3),
  (4,'khulna','Khulna','খুলনা',4), (5,'mymensingh','Mymensingh','ময়মনসিংহ',5), (6,'rajshahi','Rajshahi','রাজশাহী',6),
  (7,'rangpur','Rangpur','রংপুর',7), (8,'sylhet','Sylhet','সিলেট',8);

-- sample only: load all 64 districts and every upazila/thana from the official BBS geocode list
INSERT INTO districts (id, division_id, slug, name_en, name_bn) VALUES
  (1, 3, 'dhaka',       'Dhaka',       'ঢাকা'),
  (2, 3, 'gazipur',     'Gazipur',     'গাজীপুর'),
  (3, 3, 'narayanganj', 'Narayanganj', 'নারায়ণগঞ্জ'),
  (4, 2, 'chattogram',  'Chattogram',  'চট্টগ্রাম');

INSERT INTO areas (district_id, slug, name_en, name_bn, area_type) VALUES
  (1,'dhanmondi','Dhanmondi','ধানমন্ডি','thana'), (1,'gulshan','Gulshan','গুলশান','thana'),
  (1,'mirpur','Mirpur','মিরপুর','thana'),         (1,'mohammadpur','Mohammadpur','মোহাম্মদপুর','thana'),
  (1,'uttara','Uttara','উত্তরা','thana'),          (2,'gazipur-sadar','Gazipur Sadar','গাজীপুর সদর','upazila'),
  (3,'narayanganj-sadar','Narayanganj Sadar','নারায়ণগঞ্জ সদর','upazila'),
  (4,'panchlaish','Panchlaish','পাঁচলাইশ','thana');

INSERT INTO categories (slug, name_en, name_bn, sort_order) VALUES
  ('tutoring','Tutoring','টিউশন',1), ('delivery','Delivery & Errands','ডেলিভারি ও কাজকর্ম',2),
  ('home-repair','Home Repair','ঘর মেরামত',3), ('cleaning','Cleaning','পরিষ্কার-পরিচ্ছন্নতা',4),
  ('design','Design','ডিজাইন',5), ('it-support','IT Support','আইটি সাপোর্ট',6),
  ('photography','Photography','ফটোগ্রাফি',7), ('events','Events','ইভেন্ট',8),
  ('tailoring','Tailoring','দর্জির কাজ',9), ('writing-translation','Writing & Translation','লেখা ও অনুবাদ',10),
  ('pet-care','Pet Care','পোষা প্রাণীর যত্ন',11);
INSERT INTO categories (parent_id, slug, name_en, name_bn, sort_order)
SELECT id, s.slug, s.en, s.bn, s.o FROM categories c,
  (VALUES ('plumbing','Plumbing','প্লাম্বিং',1), ('electrical','Electrical','ইলেকট্রিক্যাল',2),
          ('ac-repair','AC Repair','এসি মেরামত',3)) AS s(slug, en, bn, o)
WHERE c.slug = 'home-repair';

INSERT INTO skills (slug, name_en, name_bn, category_id)
SELECT s.slug, s.en, s.bn, c.id FROM (VALUES
  ('pipe-fitting','Pipe fitting','পাইপ ফিটিং','plumbing'), ('wiring','House wiring','ওয়্যারিং','electrical'),
  ('math-tutor','Math tutoring','গণিত টিউশন','tutoring'), ('logo-design','Logo design','লোগো ডিজাইন','design'),
  ('dog-walking','Dog walking','কুকুর হাঁটানো','pet-care'), ('bangla-english-translation','Bangla–English translation','বাংলা–ইংরেজি অনুবাদ','writing-translation')
) AS s(slug, en, bn, cat) JOIN categories c ON c.slug = s.cat;

INSERT INTO notification_types (code, category, mandatory, default_sms, default_email) VALUES
  ('job_funded','money',true,false,true),          ('proposal_received','job',false,false,false),
  ('proposal_rejected','job',false,false,false),   ('hired','job',true,true,true),
  ('start_reminder','job',false,true,false),       ('worker_no_show_refund','money',true,true,true),
  ('marked_in_progress','job',false,false,false),  ('delivery_submitted','job',true,true,true),
  ('revision_requested','job',true,true,false),    ('auto_release_warning','money',true,true,true),
  ('payment_released','money',true,true,true),     ('hire_window_ending','job',false,false,true),
  ('job_expired_refund','money',true,true,true),   ('job_cancelled','job',true,false,true),
  ('refund_sent','money',true,true,true),          ('payout_sent','money',true,true,true),
  ('payout_failed','money',true,true,true),        ('dispute_opened','safety',true,true,true),
  ('dispute_decision','safety',true,true,true),    ('report_received','safety',false,false,false),
  ('verification_result','account',true,true,true),('review_received','review',false,false,false),
  ('review_reminder','review',false,false,true),   ('new_message','chat',false,false,false),
  ('password_changed','account',true,true,true),   ('account_locked','account',true,true,true);

INSERT INTO review_tags (code, for_role, label_en, label_bn, is_positive, sort_order) VALUES
  ('on_time','worker','On time','সময়মতো',true,1), ('skilled','worker','Skilled','দক্ষ',true,2),
  ('friendly','worker','Friendly','আন্তরিক',true,3), ('good_value','worker','Good value','ন্যায্য দাম',true,4),
  ('late','worker','Late','দেরি',false,5), ('poor_quality','worker','Poor quality','নিম্নমানের কাজ',false,6),
  ('clear_instructions','client','Clear instructions','স্পষ্ট নির্দেশনা',true,1),
  ('paid_promptly','client','Approved promptly','দ্রুত অনুমোদন',true,2),
  ('respectful','client','Respectful','শ্রদ্ধাশীল',true,3),
  ('unclear_scope','client','Unclear scope','অস্পষ্ট কাজ',false,4);

INSERT INTO content_filter_rules (name, kind, pattern, surfaces, action) VALUES
  ('bd_mobile_number', 'phone', '(\+?88)?01[3-9][0-9]{8}',
   ARRAY['job_title','job_description','cover_letter','bio','portfolio','review'], 'block'),
  ('email_address', 'email', '[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}',
   ARRAY['job_title','job_description','cover_letter','bio','portfolio','review'], 'block'),
  ('off_platform_payment', 'payment_handle', '(bkash|bikash|nagad|rocket|বিকাশ|নগদ|রকেট|send money|pay me directly)',
   ARRAY['chat','cover_letter'], 'flag');

-- system ledger accounts
DO $$ BEGIN
  PERFORM ledger_account('aggregator_clearing');
  PERFORM ledger_account('platform_revenue');
  PERFORM ledger_account('gateway_charges_absorbed');
END $$;

-- =====================================================================================
-- §27  Grants
-- =====================================================================================
-- belt and braces: nothing in the schema is callable unless granted below
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA gig FROM PUBLIC;

GRANT USAGE ON SCHEMA gig TO gig_app, gig_auth, gig_system, gig_reviewer, gig_admin;

-- reference data: readable by everyone
GRANT SELECT ON divisions, districts, areas, categories, skills, review_tags, notification_types,
                job_status_transitions, proposal_status_transitions TO gig_app, gig_system, gig_reviewer, gig_admin;

-- end users: reads go through RLS; all writes go through service functions
GRANT SELECT (id, full_name, avatar_file_id, verification_status, verified_at, status, created_at) ON users TO gig_app;
GRANT SELECT ON client_profiles, gig_worker_profiles, worker_skills, worker_portfolio_items, portfolio_item_files,
                job_skills, job_attachments, jobs, job_addresses, proposals, escrows, conversations, messages,
                message_hides, conversation_reads, job_deliveries, job_delivery_files, notifications, reviews,
                review_tag_links, reports, disputes, dispute_evidence, payments, refunds, payouts, receipts, files,
                job_status_history,
                v_job_browse, v_worker_applications, v_job_proposals_received, v_workspace_tracker,
                v_workspace_timeline, v_workspace_deliveries, v_workspace_chat, v_release_receipt, v_public_reviews
             TO gig_app;
GRANT SELECT (id, worker_user_id, destination_type, destination_masked, account_holder_name, is_default, status,
              verified_at, usable_after) ON payout_accounts TO gig_app;
GRANT INSERT ON messages, files TO gig_app;
GRANT UPDATE (read_at) ON notifications TO gig_app;

GRANT EXECUTE ON FUNCTION app_user_id(), app_actor_role(), app_reason(), set_actor(text, uuid, text),
  job_party_access(uuid, uuid, text), my_account(), job_counterpart_contact(uuid), my_balances(),
  create_job(int, text, text, bigint, int, text, timestamptz, boolean, int, text, text, int[]),
  start_checkout(uuid, text, text), apply_to_job(uuid, text, bigint, int, text),
  edit_proposal(uuid, text, bigint, int, text), withdraw_proposal(uuid), decline_proposal(uuid), hire_proposal(uuid),
  mark_in_progress(uuid), submit_delivery(uuid, text, uuid[]), request_revision(uuid, text), approve_delivery(uuid),
  cancel_job(uuid), report_to_gig(uuid, text, text, uuid[]), add_dispute_evidence(uuid, text, uuid),
  submit_review(uuid, int, text, text[]), request_payout(bigint, uuid, text), mark_chat_read(uuid, bigint),
  workspace_actions(uuid), commission_of(bigint, int), normalize_for_filter(text), job_proposal_bucket(uuid)
  TO gig_app;

-- auth service
GRANT SELECT, INSERT, UPDATE ON users, user_sessions, auth_attempts, phone_otps, email_verification_tokens,
                                password_reset_tokens, user_social_accounts, client_profiles, gig_worker_profiles TO gig_auth;
GRANT SELECT ON platform_settings TO gig_auth;
GRANT INSERT ON audit_log TO gig_auth;
GRANT INSERT ON identity_files, identity_verifications TO gig_auth;    -- verification upload service
GRANT EXECUTE ON FUNCTION app_user_id(), setting_int(text), setting_text(text) TO gig_auth;

-- background jobs and payment webhooks
GRANT SELECT ON jobs, escrows, payments, refunds, payouts, notification_deliveries, notifications,
                identity_verifications, identity_files TO gig_system;
GRANT INSERT, UPDATE ON payment_events, notification_deliveries TO gig_system;
GRANT UPDATE (status, attempt_count, next_retry_at, failure_code, failure_message, sent_at) ON payouts TO gig_system;
GRANT UPDATE (status, attempt_count, next_retry_at, failure_code, failure_message) ON refunds TO gig_system;
GRANT UPDATE (face_match_status, face_match_score, face_match_threshold, face_match_result, face_match_provider,
              document_face_found, selfie_face_found, flag_no_face, flag_duplicate_of_user_id, liveness_result,
              files_purged_at, document_number_encrypted) ON identity_verifications TO gig_system;
GRANT UPDATE (storage_key_encrypted, purged_at) ON identity_files TO gig_system;
GRANT EXECUTE ON FUNCTION app_user_id(), app_actor_role(), app_reason(), set_actor(text, uuid, text),
  confirm_payment(uuid, text, text, bigint), complete_payout(uuid, text, bigint), fail_payout(uuid, text, boolean),
  complete_refund(uuid, text, bigint), sweep_unpaid_jobs(int), sweep_hire_window(int), sweep_no_show(int),
  sweep_auto_release(int), sweep_reminders(), sweep_clear_earnings(int), sweep_review_visibility()
  TO gig_system;

-- staff
GRANT SELECT ON v_verification_queue, identity_verifications, users TO gig_reviewer;
GRANT SELECT ON content_flags TO gig_reviewer;
GRANT EXECUTE ON FUNCTION app_user_id(), app_actor_role(), set_actor(text, uuid, text), has_permission(uuid, text),
  decide_verification(uuid, text, text, text, int), authorize_identity_file_view(uuid) TO gig_reviewer;

GRANT SELECT ON ALL TABLES IN SCHEMA gig TO gig_admin;
REVOKE SELECT ON identity_files FROM gig_admin;                       -- only via authorize_identity_file_view()
GRANT INSERT ON message_hides TO gig_admin;
GRANT UPDATE (status, reviewed_by, reviewed_at) ON content_flags TO gig_admin;
GRANT UPDATE (hidden_at, hidden_by, hidden_reason) ON reviews TO gig_admin;
GRANT UPDATE (value_int, value_text) ON platform_settings TO gig_admin;
GRANT EXECUTE ON FUNCTION resolve_dispute(uuid, text, text), admin_cancel_job(uuid, text),
  admin_set_user_status(uuid, text, text), add_dispute_evidence(uuid, text, uuid), job_party_access(uuid, uuid, text),
  setting_int(text), setting_text(text) TO gig_admin;

RESET ROLE;
COMMIT;
