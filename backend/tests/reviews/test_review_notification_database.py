from sqlalchemy import text


def test_review_database_logic_and_notification_seed(pg_db):
    objects = pg_db.execute(
        text(
            """
            select
              (select count(*) from pg_proc p
               join pg_namespace n on n.oid = p.pronamespace
               where n.nspname = 'gig' and p.proname = 'submit_review') as submit_review,
              (select count(*) from pg_proc p
               join pg_namespace n on n.oid = p.pronamespace
               where n.nspname = 'gig' and p.proname = 'apply_rating') as apply_rating,
              (select count(*) from pg_trigger t
               join pg_class c on c.oid = t.tgrelid
               join pg_namespace n on n.oid = c.relnamespace
               where n.nspname = 'gig' and c.relname = 'reviews'
                 and t.tgname = 'reviews_rating') as rating_trigger,
              to_regclass('gig.v_public_reviews') as public_reviews
            """
        )
    ).mappings().one()

    assert objects["submit_review"] == 1
    assert objects["apply_rating"] == 1
    assert objects["rating_trigger"] == 1
    assert objects["public_reviews"] == "gig.v_public_reviews"

    review_types = pg_db.execute(
        text(
            """
            select count(*) from gig.notification_types
            where code in ('review_received', 'review_reminder')
            """
        )
    ).scalar_one()
    assert review_types == 2

    tag_count = pg_db.execute(text("select count(*) from gig.review_tags")).scalar_one()
    assert tag_count >= 10
