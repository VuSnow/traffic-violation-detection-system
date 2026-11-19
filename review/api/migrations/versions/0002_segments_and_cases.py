"""Cameras, segments and cases (Part 7).

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cameras",
        sa.Column("camera_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("location", sa.String(256), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("camera_id", name=op.f("pk_cameras")),
        schema="review",
    )
    op.create_table(
        "segments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("camera_id", sa.String(64), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("video_path", sa.String(512), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("submitted_via", sa.String(8), nullable=False),
        sa.Column("submitted_by", sa.Integer(), nullable=True),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("stage", sa.String(32), nullable=True),
        sa.Column("frames_done", sa.Integer(), nullable=False),
        sa.Column("frames_total", sa.Integer(), nullable=False),
        sa.Column("service_job_id", sa.String(64), nullable=True),
        sa.Column("failure", sa.Text(), nullable=True),
        sa.Column("case_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "state IN ('received', 'queued', 'processing', 'importing', 'done', 'failed')", name=op.f("ck_segments_state_known")
        ),
        sa.CheckConstraint("submitted_via IN ('web', 'device')", name=op.f("ck_segments_submitted_via_known")),
        sa.ForeignKeyConstraint(["camera_id"], ["review.cameras.camera_id"], name=op.f("fk_segments_camera_id_cameras")),
        sa.ForeignKeyConstraint(
            ["submitted_by"], ["review.users.id"], name=op.f("fk_segments_submitted_by_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_segments")),
        schema="review",
    )
    op.create_index(op.f("ix_segments_camera_id"), "segments", ["camera_id"], schema="review")
    op.create_index(op.f("ix_segments_state"), "segments", ["state"], schema="review")
    op.create_table(
        "cases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("segment_id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.String(160), nullable=False),
        sa.Column("violation_type", sa.String(16), nullable=False),
        sa.Column("vehicle_class", sa.String(16), nullable=False),
        sa.Column("trigger_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("why", sa.Text(), nullable=False),
        sa.Column("needs_attention", postgresql.JSONB(), nullable=False),
        sa.Column("signal_source", sa.String(32), nullable=True),
        sa.Column("ocr_status", sa.String(16), nullable=False),
        sa.Column("ocr_text", sa.String(32), nullable=True),
        sa.Column("ocr_agreement", sa.Float(), nullable=True),
        sa.Column("plate", sa.String(12), nullable=True),
        sa.Column("plate_source", sa.String(8), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("reviewer_id", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("reject_reason", sa.Text(), nullable=True),
        sa.Column("evidence", postgresql.JSONB(), nullable=False),
        sa.Column("record", postgresql.JSONB(), nullable=False),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected', 'decided')", name=op.f("ck_cases_status_known")),
        sa.CheckConstraint("violation_type IN ('red_light', 'wrong_way')", name=op.f("ck_cases_violation_type_known")),
        sa.ForeignKeyConstraint(["segment_id"], ["review.segments.id"], name=op.f("fk_cases_segment_id_segments")),
        sa.ForeignKeyConstraint(["reviewer_id"], ["review.users.id"], name=op.f("fk_cases_reviewer_id_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cases")),
        sa.UniqueConstraint("event_id", name=op.f("uq_cases_event_id")),
        schema="review",
    )
    op.create_index(op.f("ix_cases_segment_id"), "cases", ["segment_id"], schema="review")
    op.create_index(op.f("ix_cases_status"), "cases", ["status"], schema="review")


def downgrade() -> None:
    op.drop_index(op.f("ix_cases_status"), table_name="cases", schema="review")
    op.drop_index(op.f("ix_cases_segment_id"), table_name="cases", schema="review")
    op.drop_table("cases", schema="review")
    op.drop_index(op.f("ix_segments_state"), table_name="segments", schema="review")
    op.drop_index(op.f("ix_segments_camera_id"), table_name="segments", schema="review")
    op.drop_table("segments", schema="review")
    op.drop_table("cameras", schema="review")
