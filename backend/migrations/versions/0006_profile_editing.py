"""Profile editing: a service area for workers, the skill limit setting, and sample reference data.

gig_worker_profiles had no area column (only client_profiles.default_area_id), so a worker-only
account could not save its service area. The reference rows (divisions, districts, areas,
categories, skills) are the sample data from gig_schema.sql; they were never loaded by a migration.
"""

import sqlalchemy as sa
from alembic import op

revision = "0006_profile_editing"
down_revision = "0005_email_otp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("gig_worker_profiles", sa.Column("service_area_id", sa.Integer(), nullable=True), schema="gig")
    op.create_foreign_key(
        "gig_worker_profiles_service_area_fk",
        "gig_worker_profiles",
        "areas",
        ["service_area_id"],
        ["id"],
        source_schema="gig",
        referent_schema="gig",
    )

    op.execute("""
        INSERT INTO gig.platform_settings (key, value_int, origin, description)
        VALUES ('max_skills_per_worker', 15, 'industry_default', 'Skills a worker can list')
        ON CONFLICT (key) DO NOTHING
    """)

    # Sample reference data, copied from gig_schema.sql. Safe to run on a database that has it.
    op.execute("""
        INSERT INTO gig.divisions (id, slug, name_en, name_bn, sort_order) VALUES
          (1,'barishal','Barishal','বরিশাল',1), (2,'chattogram','Chattogram','চট্টগ্রাম',2), (3,'dhaka','Dhaka','ঢাকা',3),
          (4,'khulna','Khulna','খুলনা',4), (5,'mymensingh','Mymensingh','ময়মনসিংহ',5), (6,'rajshahi','Rajshahi','রাজশাহী',6),
          (7,'rangpur','Rangpur','রংপুর',7), (8,'sylhet','Sylhet','সিলেট',8)
        ON CONFLICT DO NOTHING;

        INSERT INTO gig.districts (id, division_id, slug, name_en, name_bn) VALUES
          (1, 3, 'dhaka',       'Dhaka',       'ঢাকা'),
          (2, 3, 'gazipur',     'Gazipur',     'গাজীপুর'),
          (3, 3, 'narayanganj', 'Narayanganj', 'নারায়ণগঞ্জ'),
          (4, 2, 'chattogram',  'Chattogram',  'চট্টগ্রাম')
        ON CONFLICT DO NOTHING;

        INSERT INTO gig.areas (district_id, slug, name_en, name_bn, area_type) VALUES
          (1,'dhanmondi','Dhanmondi','ধানমন্ডি','thana'), (1,'gulshan','Gulshan','গুলশান','thana'),
          (1,'mirpur','Mirpur','মিরপুর','thana'),         (1,'mohammadpur','Mohammadpur','মোহাম্মদপুর','thana'),
          (1,'uttara','Uttara','উত্তরা','thana'),          (2,'gazipur-sadar','Gazipur Sadar','গাজীপুর সদর','upazila'),
          (3,'narayanganj-sadar','Narayanganj Sadar','নারায়ণগঞ্জ সদর','upazila'),
          (4,'panchlaish','Panchlaish','পাঁচলাইশ','thana')
        ON CONFLICT DO NOTHING;

        INSERT INTO gig.categories (slug, name_en, name_bn, sort_order) VALUES
          ('tutoring','Tutoring','টিউশন',1), ('delivery','Delivery & Errands','ডেলিভারি ও কাজকর্ম',2),
          ('home-repair','Home Repair','ঘর মেরামত',3), ('cleaning','Cleaning','পরিষ্কার-পরিচ্ছন্নতা',4),
          ('design','Design','ডিজাইন',5), ('it-support','IT Support','আইটি সাপোর্ট',6),
          ('photography','Photography','ফটোগ্রাফি',7), ('events','Events','ইভেন্ট',8),
          ('tailoring','Tailoring','দর্জির কাজ',9), ('writing-translation','Writing & Translation','লেখা ও অনুবাদ',10),
          ('pet-care','Pet Care','পোষা প্রাণীর যত্ন',11)
        ON CONFLICT DO NOTHING;

        INSERT INTO gig.categories (parent_id, slug, name_en, name_bn, sort_order)
        SELECT c.id, s.slug, s.en, s.bn, s.o FROM gig.categories c,
          (VALUES ('plumbing','Plumbing','প্লাম্বিং',1), ('electrical','Electrical','ইলেকট্রিক্যাল',2),
                  ('ac-repair','AC Repair','এসি মেরামত',3)) AS s(slug, en, bn, o)
        WHERE c.slug = 'home-repair'
        ON CONFLICT DO NOTHING;

        INSERT INTO gig.skills (slug, name_en, name_bn, category_id)
        SELECT s.slug, s.en, s.bn, c.id FROM (VALUES
          ('pipe-fitting','Pipe fitting','পাইপ ফিটিং','plumbing'), ('wiring','House wiring','ওয়্যারিং','electrical'),
          ('math-tutor','Math tutoring','গণিত টিউশন','tutoring'), ('logo-design','Logo design','লোগো ডিজাইন','design'),
          ('dog-walking','Dog walking','কুকুর হাঁটানো','pet-care'),
          ('bangla-english-translation','Bangla–English translation','বাংলা–ইংরেজি অনুবাদ','writing-translation')
        ) AS s(slug, en, bn, cat) JOIN gig.categories c ON c.slug = s.cat
        ON CONFLICT DO NOTHING;
    """)


def downgrade() -> None:
    # Reference rows and the setting are kept: jobs and profiles may already point at them.
    op.drop_constraint("gig_worker_profiles_service_area_fk", "gig_worker_profiles", schema="gig", type_="foreignkey")
    op.drop_column("gig_worker_profiles", "service_area_id", schema="gig")
