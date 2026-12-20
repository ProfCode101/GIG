"""Add the starting data that reviews and notifications need.

gig_schema.sql ships with these rows, but the earlier migrations only created the tables:
the review tags, every notification type, and the length of the review window.
Every insert uses ON CONFLICT DO NOTHING, so running it on a database that already has the rows is safe.
"""

from alembic import op

revision = "0010_review_notification_seed"
down_revision = "0009_worker_task_applications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO gig.platform_settings (key, value_int, origin, description)
        VALUES ('review_window_seconds', 1209600, 'industry_default', '14-day double-blind review window (Upwork)')
        ON CONFLICT (key) DO NOTHING
    """)
    op.execute("""
        INSERT INTO gig.notification_types (code, category, mandatory, default_sms, default_email) VALUES
            ('job_funded', 'money', true, false, true),
            ('proposal_received', 'job', false, false, false),
            ('proposal_rejected', 'job', false, false, false),
            ('hired', 'job', true, true, true),
            ('start_reminder', 'job', false, true, false),
            ('worker_no_show_refund', 'money', true, true, true),
            ('marked_in_progress', 'job', false, false, false),
            ('delivery_submitted', 'job', true, true, true),
            ('revision_requested', 'job', true, true, false),
            ('auto_release_warning', 'money', true, true, true),
            ('payment_released', 'money', true, true, true),
            ('hire_window_ending', 'job', false, false, true),
            ('job_expired_refund', 'money', true, true, true),
            ('job_cancelled', 'job', true, false, true),
            ('refund_sent', 'money', true, true, true),
            ('payout_sent', 'money', true, true, true),
            ('payout_failed', 'money', true, true, true),
            ('dispute_opened', 'safety', true, true, true),
            ('dispute_decision', 'safety', true, true, true),
            ('report_received', 'safety', false, false, false),
            ('verification_result', 'account', true, true, true),
            ('review_received', 'review', false, false, false),
            ('review_reminder', 'review', false, false, true),
            ('new_message', 'chat', false, false, false),
            ('password_changed', 'account', true, true, true),
            ('account_locked', 'account', true, true, true)
        ON CONFLICT (code) DO NOTHING
    """)
    op.execute("""
        INSERT INTO gig.review_tags (code, for_role, label_en, label_bn, is_positive, sort_order) VALUES
            ('on_time', 'worker', 'On time', 'সময়মতো', true, 1),
            ('skilled', 'worker', 'Skilled', 'দক্ষ', true, 2),
            ('friendly', 'worker', 'Friendly', 'আন্তরিক', true, 3),
            ('good_value', 'worker', 'Good value', 'ন্যায্য দাম', true, 4),
            ('late', 'worker', 'Late', 'দেরি', false, 5),
            ('poor_quality', 'worker', 'Poor quality', 'নিম্নমানের কাজ', false, 6),
            ('clear_instructions', 'client', 'Clear instructions', 'স্পষ্ট নির্দেশনা', true, 1),
            ('paid_promptly', 'client', 'Approved promptly', 'দ্রুত অনুমোদন', true, 2),
            ('respectful', 'client', 'Respectful', 'শ্রদ্ধাশীল', true, 3),
            ('unclear_scope', 'client', 'Unclear scope', 'অস্পষ্ট কাজ', false, 4)
        ON CONFLICT (code, for_role) DO NOTHING
    """)


def downgrade() -> None:
    # Seed data may already be used by real reviews and notifications, so it is left in place.
    pass