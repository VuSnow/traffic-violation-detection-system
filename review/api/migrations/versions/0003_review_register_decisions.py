"""The audit trail, the register, fine rules, legal bases and decisions (Part 8).

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "case_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("case_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("data", postgresql.JSONB(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "kind IN ('approved', 'rejected', 'plate_changed', 'decision_issued')", name=op.f("ck_case_events_kind_known")
        ),
        sa.ForeignKeyConstraint(["case_id"], ["review.cases.id"], name=op.f("fk_case_events_case_id_cases")),
        sa.ForeignKeyConstraint(["actor_id"], ["review.users.id"], name=op.f("fk_case_events_actor_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_case_events")),
        schema="review",
    )
    op.create_index(op.f("ix_case_events_case_id"), "case_events", ["case_id"], schema="review")
    op.create_table(
        "fine_rules",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("violation_type", sa.String(16), nullable=False),
        sa.Column("vehicle_category", sa.String(16), nullable=False),
        sa.Column("provision", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("min_amount", sa.BigInteger(), nullable=False),
        sa.Column("max_amount", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("vehicle_category IN ('car', 'motorcycle')", name=op.f("ck_fine_rules_vehicle_category_known")),
        sa.CheckConstraint("min_amount > 0 AND min_amount <= max_amount", name=op.f("ck_fine_rules_range_valid")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fine_rules")),
        sa.UniqueConstraint("violation_type", "vehicle_category", name=op.f("uq_fine_rules_violation_type")),
        schema="review",
    )
    op.create_table(
        "legal_bases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_legal_bases")),
        sa.UniqueConstraint("position", name=op.f("uq_legal_bases_position")),
        schema="review",
    )
    op.create_table(
        "decisions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.String(32), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("case_id", sa.Integer(), nullable=False),
        sa.Column("issuer_id", sa.Integer(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("issuer", postgresql.JSONB(), nullable=False),
        sa.Column("owner", postgresql.JSONB(), nullable=False),
        sa.Column("vehicle", postgresql.JSONB(), nullable=False),
        sa.Column("violation", postgresql.JSONB(), nullable=False),
        sa.Column("fine_rule_id", sa.Integer(), nullable=False),
        sa.Column("provision", sa.String(255), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("legal_bases", postgresql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["review.cases.id"], name=op.f("fk_decisions_case_id_cases")),
        sa.ForeignKeyConstraint(["issuer_id"], ["review.users.id"], name=op.f("fk_decisions_issuer_id_users")),
        sa.ForeignKeyConstraint(["fine_rule_id"], ["review.fine_rules.id"], name=op.f("fk_decisions_fine_rule_id_fine_rules")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_decisions")),
        sa.UniqueConstraint("number", name=op.f("uq_decisions_number")),
        sa.UniqueConstraint("case_id", name=op.f("uq_decisions_case_id")),
        sa.UniqueConstraint("year", "sequence", name=op.f("uq_decisions_year")),
        schema="review",
    )
    op.execute("CREATE SCHEMA IF NOT EXISTS registry")
    op.create_table(
        "owners",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("full_name", sa.String(128), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("id_number", sa.String(12), nullable=False),
        sa.Column("address", sa.String(256), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("email", sa.String(128), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_owners")),
        sa.UniqueConstraint("id_number", name=op.f("uq_owners_id_number")),
        schema="registry",
    )
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("plate", sa.String(12), nullable=False),
        sa.Column("plate_display", sa.String(20), nullable=False),
        sa.Column("vehicle_type", sa.String(16), nullable=False),
        sa.Column("brand", sa.String(64), nullable=False),
        sa.Column("model", sa.String(64), nullable=False),
        sa.Column("color", sa.String(32), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "vehicle_type IN ('car', 'bus', 'truck', 'motorcycle')", name=op.f("ck_vehicles_vehicle_type_known")
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["registry.owners.id"], name=op.f("fk_vehicles_owner_id_owners")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vehicles")),
        sa.UniqueConstraint("plate", name=op.f("uq_vehicles_plate")),
        schema="registry",
    )
    op.create_index(op.f("ix_vehicles_owner_id"), "vehicles", ["owner_id"], schema="registry")


def downgrade() -> None:
    op.drop_index(op.f("ix_vehicles_owner_id"), table_name="vehicles", schema="registry")
    op.drop_table("vehicles", schema="registry")
    op.drop_table("owners", schema="registry")
    op.execute("DROP SCHEMA IF EXISTS registry")
    op.drop_table("decisions", schema="review")
    op.drop_table("legal_bases", schema="review")
    op.drop_table("fine_rules", schema="review")
    op.drop_index(op.f("ix_case_events_case_id"), table_name="case_events", schema="review")
    op.drop_table("case_events", schema="review")
