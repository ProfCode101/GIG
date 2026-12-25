"""Create the database pieces that reviews need, from gig_schema.sql.

The reviews tables exist since 0002, but the functions, trigger and view that make reviews work were
never created, so writing a review failed. This adds them exactly as gig_schema.sql defines them:

- submit_review(): the client or hired worker reviews the other person after the payment is released.
  Both reviews stay hidden until both people have reviewed (double-blind).
- sweep_review_visibility(): publishes a lone review once the 14-day review window ends.
- apply_rating() and the reviews_rating trigger: keep each profile's star counts in step with the
  reviews that are visible and not hidden.
- v_public_reviews: the reviews anybody signed in may read on a profile.
"""

from alembic import op

revision = "0017_review_functions"
down_revision = "0016_user_safety"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.apply_rating(p_role text, p_user uuid, p_rating int, p_delta int) RETURNS void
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
        END $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.trg_reviews_rating() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
        DECLARE
          was_counted boolean := TG_OP = 'UPDATE' AND OLD.visible_at IS NOT NULL AND OLD.hidden_at IS NULL;
          now_counted boolean := NEW.visible_at IS NOT NULL AND NEW.hidden_at IS NULL;
          reviewee uuid := CASE NEW.reviewee_role WHEN 'worker' THEN NEW.worker_user_id ELSE NEW.client_user_id END;
        BEGIN
          IF TG_OP = 'UPDATE' AND (OLD.rating, OLD.reviewer_role, OLD.job_id)
                                  IS DISTINCT FROM (NEW.rating, NEW.reviewer_role, NEW.job_id) THEN
            RAISE EXCEPTION 'GIG_REVIEW_IMMUTABLE';
          END IF;
          IF now_counted AND NOT was_counted THEN PERFORM apply_rating(NEW.reviewee_role, reviewee, NEW.rating, 1); END IF;
          IF was_counted AND NOT now_counted THEN PERFORM apply_rating(NEW.reviewee_role, reviewee, NEW.rating, -1); END IF;
          RETURN NULL;
        END $$
    """)
    op.execute("DROP TRIGGER IF EXISTS reviews_rating ON gig.reviews")
    op.execute("""
        CREATE TRIGGER reviews_rating AFTER INSERT OR UPDATE ON gig.reviews
        FOR EACH ROW EXECUTE FUNCTION gig.trg_reviews_rating()
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION gig.submit_review(p_job uuid, p_rating int, p_comment text DEFAULT NULL,
                                                     p_tags text[] DEFAULT '{}')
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
        END $$
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION gig.sweep_review_visibility() RETURNS int
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = gig, public AS $$
        DECLARE n int;
        BEGIN
          UPDATE reviews r SET visible_at = now()
          FROM jobs j
          WHERE j.id = r.job_id AND r.visible_at IS NULL
            AND j.status_changed_at + make_interval(secs => setting_int('review_window_seconds')) <= now();
          GET DIAGNOSTICS n = ROW_COUNT;
          RETURN n;
        END $$
    """)
    op.execute("""
        CREATE OR REPLACE VIEW gig.v_public_reviews WITH (security_invoker = true) AS
        SELECT r.id, r.job_id, r.reviewee_role,
               CASE r.reviewee_role WHEN 'worker' THEN r.worker_user_id ELSE r.client_user_id END AS reviewee_user_id,
               split_part(ru.full_name, ' ', 1)
                 || COALESCE(' ' || left(NULLIF(split_part(ru.full_name, ' ', 2), ''), 1) || '.', '')
                 AS reviewer_display_name,
               r.rating, r.comment, r.visible_at,
               COALESCE((SELECT array_agg(t.label_en ORDER BY t.sort_order) FROM gig.review_tag_links l
                         JOIN gig.review_tags t ON t.code = l.tag_code AND t.for_role = l.reviewee_role
                         WHERE l.review_id = r.id), '{}') AS tags
        FROM gig.reviews r
        JOIN gig.users ru ON ru.id = CASE r.reviewer_role WHEN 'client' THEN r.client_user_id ELSE r.worker_user_id END
        WHERE r.visible_at IS NOT NULL AND r.hidden_at IS NULL
    """)

    # Star counts are written only by the trigger; rebuild them once from any reviews already visible.
    for table, column in (("gig_worker_profiles", "worker_user_id"), ("client_profiles", "client_user_id")):
        role = "worker" if table == "gig_worker_profiles" else "client"
        op.execute(f"""
            UPDATE gig.{table} p SET
              rating_count = s.c, rating_sum = s.total,
              rating_1 = s.r1, rating_2 = s.r2, rating_3 = s.r3, rating_4 = s.r4, rating_5 = s.r5
            FROM (
              SELECT {column} AS uid, count(*) AS c, coalesce(sum(rating), 0) AS total,
                     count(*) FILTER (WHERE rating = 1) AS r1, count(*) FILTER (WHERE rating = 2) AS r2,
                     count(*) FILTER (WHERE rating = 3) AS r3, count(*) FILTER (WHERE rating = 4) AS r4,
                     count(*) FILTER (WHERE rating = 5) AS r5
              FROM gig.reviews
              WHERE reviewee_role = '{role}' AND visible_at IS NOT NULL AND hidden_at IS NULL
              GROUP BY {column}
            ) s
            WHERE p.user_id = s.uid
        """)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS gig.v_public_reviews")
    op.execute("DROP FUNCTION IF EXISTS gig.sweep_review_visibility()")
    op.execute("DROP FUNCTION IF EXISTS gig.submit_review(uuid, int, text, text[])")
    op.execute("DROP TRIGGER IF EXISTS reviews_rating ON gig.reviews")
    op.execute("DROP FUNCTION IF EXISTS gig.trg_reviews_rating()")
    op.execute("DROP FUNCTION IF EXISTS gig.apply_rating(text, uuid, int, int)")
